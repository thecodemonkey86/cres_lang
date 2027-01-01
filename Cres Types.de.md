# Cres Typen (Kapitel 4)

[English](Cres%20Types.md)

Dieses Dokument ist Kapitel 4 der Sprachspezifikation; alle Kapitel zeigt das „Cres Spezifikationsgerüst“. Es legt fest, welche Typen es gibt, welche Werte sie haben, wie sie ineinander umgewandelt werden und welche Operatoren für sie gelten. Wie Typen mit Besitz und Borrows zusammenspielen, regelt Kapitel 5 („Cres Ownership-Kernkalkül“); wie nullbare Werte geprüft werden, Kapitel 6.

Jede normative Regel trägt eine Nummer `R-4.n`. Die Konformitätstests liegen in `conformance/ch04_types/`.

## 0. Neue Festlegungen in diesem Kapitel

Die meisten Regeln folgen aus den „Cres Designentscheidungen“ (Abschnitte 2, 4, 6–11 und 18). Beim Ausformulieren mussten einige kleinere Punkte zusätzlich festgelegt werden. Sie sind am 20.11.2026 so entschieden worden, soweit kein anderes Datum dabeisteht (siehe „Cres Designentscheidungen“, Abschnitt 18):

| Nr. | Festlegung |
|---|---|
| V-4.0 | Korrektur: `i32 + ui32` hat nach der Regel „gemeinsamer Typ“ (R-4.12) den Typ `i64` und ist kein Fehler. Ein Fehler ist es nur, wenn kein gemeinsamer Typ existiert, z. B. `i64 + ui64` oder `i64 + f64`. |
| V-4.1 | `char` hat Vergleiche, aber keine Arithmetik. `cast<char>(n)` mit einem Wert, der kein Unicode-Skalarwert ist, ist in **beiden** Modi ein Programmfehler (`CastError`, R-9.2), weil ein ungültiges `char` UTF-8-Strings verderben würde. |
| V-4.2 | Schiebeoperatoren: Eine Schiebeweite außerhalb von `0` bis Bitbreite − 1 ist im Debugmodus ein Programmfehler (`OverflowError`, R-9.2); im Releasemodus wird sie modulo Bitbreite genommen. `>>` schiebt bei vorzeichenbehafteten Typen arithmetisch, sonst logisch. |
| V-4.3 | Bitoperatoren (`&`, `\|`, `^`, `~`, `<<`, `>>`) gibt es nur für Ganzzahlen und `byte`. Für `bool` gelten nur `!`, `&&`, `\|\|`, `==` und `!=`. |
| V-4.4 | Strings sind unveränderlich. `+` verbindet zwei Strings; Zahlen werden nicht automatisch zu Strings. `==` und `!=` vergleichen den Inhalt, `<`, `<=`, `>`, `>=` lexikografisch nach Unicode-Skalarwerten. |
| V-4.5 | Gleichheit von Objekten über das generische Bibliotheks-Mixin `Equatable<T>` mit der Anforderung `bool equals(T other)`. Primitive Typen, `string`, Enums ohne Daten und Tupel aus solchen Elementen (R-4.50) gelten als `Equatable`. Identität prüft die eingebaute Funktion `same(a, b)`. |
| V-4.6 | `e as C`: `C` muss echter Untertyp des statischen Typs von `e` sein, sonst Compilerfehler. Das Ergebnis ist ein Borrow `C?`; ist `e` ein `shared`-Wert und das Ziel ausdrücklich `shared`, ist es `shared C?` (Zähler + 1). Einen Downcast mit Besitzübergabe gibt es in Version 1 nicht. |
| V-4.7 | Enum-Varianten ohne Wert bekommen den Wert der vorigen Variante + 1, die erste den Wert 0. |
| V-4.8 | Arrays und Funktionstypen haben kein `==`; Tupel haben seit M50 eines (R-4.50). Tupel-Literale übernehmen die Elementtypen aus dem Kontext; sonst müssen Tupeltypen genau übereinstimmen. |
| V-4.9 | Zwischen festen Arrays und Vektoren gibt es keine automatische Umwandlung; beide werden nur automatisch als `Slice<T>` geliehen. Die Größe eines festen Arrays ist ≥ 0. |
| V-4.10 | `cast` von Ganzzahl zu Gleitkomma und von `f64` zu `f32` rundet zum nächsten darstellbaren Wert (bei Gleichstand zur geraden Mantisse) und wirft nie; zu große Werte werden ±∞. |
| V-4.11 | `null` braucht einen nullbaren Kontext: `var x = null;` ist ein Fehler. `T??` und `void?` gibt es nicht. |
| V-4.12 | (angenommen am 21.11.2026) Ein Enum-Wert entsteht ohne `new`: `Color::Red` für eine Variante ohne Daten, `Shape::Circle(2.0)` für eine mit Daten (R-4.25). |
| V-4.13 | (angenommen am 21.11.2026) Klarstellung zu R-4.12: Sind beide Operanden Ganzzahlen, kommen als gemeinsamer Typ nur Ganzzahltypen in Frage. Ohne diesen Satz hätten `i32` und `ui32` keinen gemeinsamen Typ, weil `i64` und `f64` beide passen und keiner in den anderen umgewandelt werden kann; die Tabelle in R-4.12 nennt aber `i64`. |
| V-4.14 | (angenommen am 21.12.2026) Die Länge eines festen Arrays hat denselben Wert wie die Konstante, die sie nennt: Der Compiler rechnet mit den Typen aus Abschnitt 4 wie im Debugmodus; ein Überlauf ist in beiden Modi ein Übersetzungsfehler (R-4.30). |

## 1. Übersicht

| Typart | Beispiele | Abschnitt |
|---|---|---|
| Wahrheitswert | `bool` | 2 |
| Ganzzahlen | `i8` … `i64`, `ui8` … `ui64` | 2 |
| Gleitkomma | `f32`, `f64` | 2 |
| Zeichen, Rohdaten | `char`, `byte` | 2 |
| Zeichenkette | `string` | 5 |
| Klassen und Mixins | `Foo`, `Printable`, `List<Foo>` | 6 |
| Enums | `Color`, `Shape` | 7 |
| Feste Arrays, Vektoren, Slices | `i32[16]`, `Foo[]`, `Slice<i32>` | 8 |
| Tupel | `(i32, string)` | 9 |
| Funktionstypen | `Func<i32, bool>` | 10 |
| Nullbare Typen | `Foo?`, `i32?` | 11 |
| Typ-Parameter | `T`, `T : Comparable<T>` | 12 |
| `void` | nur als Rückgabetyp und letztes Argument von `Func` | 13 |

Vor Klassen-, Array-, Tupel- und Funktionstypen kann eine Besitzform stehen (`own`, `shared`, `weak`) oder an Parametern `mut`; deren Bedeutung regelt Kapitel 5. Für die Typregeln dieses Kapitels zählt nur der Typ ohne Besitzform, außer wo es ausdrücklich gesagt ist.

**R-4.52 (shared vor kopierbaren Typen, 22.12.2026).** Vor einem kopierbaren Typ (Kapitel 5, R-5.26) ändert `shared` nichts: Zuweisung und Übergabe kopieren den Wert wie ohne `shared`. Das gilt für primitive Typen, `string` und Enums ohne Daten und ebenso für `T?` und Tupel aus kopierbaren Teilen (F-22): Nach `shared (i64, i64) u = t; t.1 = 7;` ist `u.1` unverändert, `same(t, u)` ist `false`, und ein Wert vom Typ `(i64, i64)` passt, wo `shared (i64, i64)` verlangt ist, und umgekehrt. Gebraucht wird die Form, weil `shared T` mit `T = i64` so heißt, etwa `shared i64[]` als Ergebnis von `Iter::map` (Kapitel 13, R-13.42). Das gilt auch für Orte (22.12.2026): Schreibrecht und Leihen sind die ohne `shared`. Nach `const shared (i64, i64) t = (1, 2);` ist `t.1 = 5;` ein Fehler (R-8.18), ebenso an einem gewöhnlichen Parameter, einer Schleifenvariable ohne `mut`, in einem `own`-Lambda, das `t` erfasst, und am Wertergebnis eines Aufrufs (R-8.19); an einer `case`-Bindung ändert es wie ohne `shared` nur die Bindung (R-8.24); und ein Borrow auf `t.0` sperrt `t.1` nicht. Nennt der Typ einen Typ-Parameter (`shared T`, `shared (T, i64)`), entscheidet das Typargument. Allgemeiner Code darf mit einem solchen Ort nur, was mit und ohne geteilten Wert erlaubt ist: Schreiben in ein Element verlangt das Schreibrecht ohne `shared`, und ein Borrow auf ein Element sperrt alle. Eine `mut`-Methode an einem Wert vom Typ `shared T` ist erlaubt, weil es sie nur an einem Objekt gibt, das dann geteilt ist.

**R-4.53 (Geteilte Werte, M63).** Vor einem Tupeltyp mit einem Teil, der nicht kopierbar ist, vor einem Funktionstyp und vor einem Enum mit Daten macht `shared` aus dem Wert einen *geteilten Wert*: einen Wert mit Identität, Zähler und Sperre, wie ein `shared`-Objekt einer Klasse mit einem Feld, das den Wert hält (Kapitel 5, Abschnitt 7). Er entsteht, wo ein eigener Wert an ein Ziel vom Typ `shared X` geht (V-9), auch ein Lambda-Ausdruck als Argument für einen Parameter `shared Func<…>`, und wird freigegeben, wenn der letzte Halter geht; seine Teile werden dabei genau einmal freigegeben. Alle Halter sehen denselben Wert: `same(a, b)` ist `true`, und eine Zuweisung an ein Element `a.i` ist über jeden Halter sichtbar. Wo ein Wert vom Typ `shared X` als `X` gebraucht wird, wirkt er wie ein Feld vom Typ `X` in einem `shared`-Objekt:

- `t.i` ist ein Ort (R-4.49) mit der Laufzeitprüfung für `shared` (Kapitel 5, V-1). `ref` auf ein Element, ein geliehenes Argument für einen Parameter `X`, eine Schleife über ein Element und eine Schleife über geteilte Werte mit einer Variable vom Typ `X` (`for (X x : v)`, für den jeweiligen Durchlauf, wie `ref X x = v[i]`) sperren den geteilten Wert für diese Dauer lesend, `ref mut` und ein `mut`-Argument schreibend; ein Zugriff, der dagegen verstößt, endet mit `BorrowError`.
- Ein geteilter Wert als Ergebnis eines Aufrufs oder als Element eines Vektors ist Träger eines Orts: `h.get().1 = 9;` und `v[0].1 = 9;` schreiben für alle Halter (ein eigenes Tupel als Zwischenwert ist kein Ziel, R-8.19).
- Ein geteilter Funktionswert wird aufgerufen (R-10.15), ein geteiltes Enum im `switch` gelesen (seine Daten sind nur lesbar, R-5.13), ein geteiltes Tupel in `for ((A a, B b) : v)` und `unpack()` zerlegt, ohne es zu verschieben. Seine nicht kopierbaren Teile lassen sich nicht herausnehmen (R-5.3, V-9).
- `==`, `hash` und `compareTo` eines geteilten Tupels vergleichen die Elemente (R-4.50), auch in allgemeinem Code mit `Equatable`, `Hashable` und `Comparable`; die Identität fragt `same`. `copy(s)` liefert einen eigenen Wert mit kopiertem Inhalt, wenn sich dessen Teile kopieren lassen (Kapitel 7, R-7.11); bei einem Funktionswert bleibt es ein Fehler (R-10.15).

In allgemeinem Code mit `shared T` entscheidet das Typargument, ob ein geteilter Wert entsteht: `(null, 2)` wird als `(Box?, i64)` einer und bleibt als `(i64?, i64)` eine Kopie (R-4.52). Die Typargumente einer Klasse gelten dafür auch in ihren statischen Methoden und in einem `own`-Lambda einer ihrer Methoden (Kapitel 7, R-7.27). Ein geteilter Wert erfüllt `Equatable`, `Hashable` und `Comparable`, wenn sein Inhalt sie erfüllt, wie ein Verweis auf ein geteiltes Objekt (R-4.42; geändert am 24.12.2026): `Map<shared (Key, i64), V>` sucht nach den Elementen des Tupels. Über Threads geht kein geteilter Wert (Kapitel 16, R-16.7).

## 2. Primitive Typen

**R-4.1 (Wertebereiche).**

| Typ | Werte |
|---|---|
| `bool` | `true`, `false` |
| `i8`, `i16`, `i32`, `i64` | Zweierkomplement mit 8, 16, 32, 64 Bit |
| `ui8`, `ui16`, `ui32`, `ui64` | 0 bis 2ⁿ − 1 mit n = 8, 16, 32, 64 |
| `f32`, `f64` | IEEE 754 binary32 bzw. binary64, einschließlich ±0, ±∞ und NaN |
| `char` | Unicode-Skalarwerte: 0 bis 0x10FFFF ohne 0xD800 bis 0xDFFF |
| `byte` | 8 Bit Rohdaten |

**R-4.2 (Kopie).** Werte primitiver Typen werden bei Zuweisung, Übergabe und Rückgabe kopiert. Sie haben keine Besitzform. `own` vor einem kopierbaren Typ (Kapitel 5, R-5.26) ist erlaubt und ändert am Wert nichts; an einem Parameter gehört es wie sonst zur Signatur (R-7.13, R-10.13; entschieden am 23.12.2026).

**R-4.3 (bool).** Bedingungen von `if`, `while`, `do`-`while`, `for` und `? :` sowie die Operanden von `!`, `&&` und `||` müssen den Typ `bool` haben. Zwischen `bool` und anderen Typen gibt es keine Umwandlung, auch nicht mit `cast`.

**R-4.4 (char, V-4.1).** Für `char` sind `==`, `!=`, `<`, `<=`, `>` und `>=` definiert (nach Skalarwert), aber keine Arithmetik. `cast<T>(c)` mit einem Ganzzahltyp `T` liefert den Skalarwert (mit Bereichsprüfung nach R-4.9). `cast<char>(n)` ist in beiden Modi ein Programmfehler (`CastError`, R-9.2), wenn `n` kein Skalarwert ist.

**R-4.5 (byte).** `byte` ist ein eigener Typ für Rohdaten. Erlaubt sind `==`, `!=`, `<`, `<=`, `>`, `>=` und die Bitoperatoren (V-4.3); Arithmetik ist ein Fehler. `cast<ui8>(b)` und `cast<byte>(u)` mit `u : ui8` wandeln verlustfrei um und werfen nie. Andere Umwandlungen von und zu `byte` gibt es nicht.

## 3. Umwandlungen zwischen Zahltypen

**R-4.6 (automatische Umwandlung).** Ein Zahlwert wird automatisch in einen anderen Zahltyp umgewandelt, wenn jeder Wert des Quelltyps im Zieltyp exakt darstellbar ist. Das ergibt genau diese Umwandlungen:

| Von | Automatisch nach |
|---|---|
| `i8` | `i16`, `i32`, `i64`, `f32`, `f64` |
| `i16` | `i32`, `i64`, `f32`, `f64` |
| `i32` | `i64`, `f64` |
| `i64` | – |
| `ui8` | `ui16`, `ui32`, `ui64`, `i16`, `i32`, `i64`, `f32`, `f64` |
| `ui16` | `ui32`, `ui64`, `i32`, `i64`, `f32`, `f64` |
| `ui32` | `ui64`, `i64`, `f64` |
| `ui64` | – |
| `f32` | `f64` |
| `f64` | – |

`bool`, `char` und `byte` werden nie automatisch umgewandelt. Die automatische Umwandlung gilt bei Zuweisung, Initialisierung, Argumentübergabe, Rückgabe und für Operanden (R-4.12).

**R-4.7 (Literale).** Ein Zahlliteral hat den Typ, den der Kontext verlangt. Der Compiler prüft, ob der Wert passt (`i8 b = 300;` ist ein Fehler; `f32 x = 0.1;` ist erlaubt und rundet). Ohne Kontext ist ein Ganzzahlliteral `i32`, bei zu großem Wert `i64`, und ein Gleitkommaliteral `f64`; passt der Wert auch nicht in `i64`, ist das Literal ein Fehler (`var x = 9223372036854775808;`, ergänzt am 24.12.2026). Gleitkommaliterale dürfen einen Exponenten haben (`6.022e23`, `2.5E-3`, siehe Kapitel 2); ist der Wert im Zieltyp nicht endlich darstellbar (`f32 x = 1.0e39;`), ist das ein Fehler. Gerundet wird wie beim Einlesen mit `parse` (Kapitel 13, R-13.11), mit jeder Ziffer des Literals (präzisiert am 24.12.2026). Ein Ganzzahlliteral im Gleitkommakontext darf beliebig lang sein; sein Wert wird direkt auf den Zieltyp gerundet und ebenso geprüft (`f64 x = -18446744073709551615;` ist nach dem Runden −2⁶⁴, `-0` ist +0). Steht ein Literal als Operand neben einem Wert eines anderen Zahltyps, ist dieser Typ der Kontext (`x + 1` mit `x : i8` rechnet in `i8`); die Schiebeweite von `<<` und `>>` ist davon ausgenommen: Ihr Kontext ist immer `i32` (R-4.16). Ein Gleitkommaliteral nimmt nie einen Ganzzahltyp an: `m + 2.5` mit `m : i32` ist ein Fehler, man schreibt `cast<f64>(m) + 2.5` (ergänzt am 24.12.2026).

**R-4.8 (explizite Umwandlung).** `cast<T>(e)` wandelt zwischen Zahltypen in jede Richtung um, außerdem zwischen `char` und Ganzzahlen (R-4.4), `byte` und `ui8` (R-4.5) sowie Enums mit Zahlwerten und Ganzzahlen (R-4.27). Diese Werte haben keinen Besitzer; `own` vor `T` ist deshalb ein Fehler (`cast<own i64>(n)`; entschieden am 23.12.2026).

**R-4.9 (cast zwischen Ganzzahlen).** Passt der Wert in den Zieltyp, bleibt er erhalten. Sonst: Programmfehler im Debugmodus (R-9.2, R-12.5), im Releasemodus werden die unteren Bits behalten (Zweierkomplement).

**R-4.10 (cast von Gleitkomma zu Ganzzahl).** Die Nachkommastellen werden abgeschnitten (Rundung zur Null). Liegt das Ergebnis außerhalb des Zieltyps oder ist der Wert NaN: Programmfehler im Debugmodus (R-9.2, R-12.5); im Releasemodus Sättigung auf den größten bzw. kleinsten Wert des Zieltyps, NaN wird 0.

**R-4.11 (cast zu Gleitkomma, V-4.10).** Ganzzahl → Gleitkomma und `f64` → `f32` runden zum nächsten darstellbaren Wert, bei Gleichstand zur geraden Mantisse. Zu große Werte werden ±∞. Diese Umwandlungen werfen nie.

## 4. Operatoren auf primitiven Typen

**R-4.12 (gemeinsamer Typ, V-4.0).** Für zweistellige arithmetische Operatoren und Vergleiche werden beide Operanden in ihren **gemeinsamen Typ** umgewandelt: den Typ `T`, in den beide automatisch umgewandelt werden können (R-4.6) und der selbst in jeden anderen solchen Typ umgewandelt werden kann; sind beide Operanden Ganzzahlen, kommen nur Ganzzahltypen in Frage (V-4.13). Gibt es keinen, ist der Ausdruck ein Fehler und verlangt einen `cast`. Beispiele:

| Operanden | Gemeinsamer Typ |
|---|---|
| `i8`, `i32` | `i32` |
| `i8`, `ui8` | `i16` |
| `i32`, `ui32` | `i64` |
| `i32`, `f32` | `f64` |
| `i64`, `ui64` | keiner – Fehler |
| `i64`, `f64` | keiner – Fehler |
| `ui64`, `f32` | keiner – Fehler |

Dadurch werden auch gemischte Vergleiche mathematisch richtig ausgewertet: `cast<i32>(-1) < cast<ui32>(3_000_000_000)` ist `true`.

**R-4.13 (Arithmetik).** `+`, `-`, `*`, `/`, `%` und das einstellige `-` gibt es für Ganzzahl- und Gleitkommatypen. Das Ergebnis hat den gemeinsamen Typ. `++` und `--` gibt es nur für Ganzzahltypen (R-8.8). Einstelliges `-` auf einem vorzeichenlosen Typ ist ein Fehler.

**R-4.14 (Überlauf).** Liegt das mathematische Ergebnis einer Ganzzahloperation außerhalb des Ergebnistyps, ist das im Debugmodus ein Programmfehler (`OverflowError`, R-9.2, R-12.5), der sich nicht fangen lässt; der Releasemodus rechnet modulo 2ⁿ weiter. Das gilt auch für `i32::MIN / -1`. `<<` ist davon ausgenommen (R-4.16).

**R-4.15 (Division).** Ganzzahldivision rundet zur Null; `a % b` hat das Vorzeichen von `a`, und es gilt `(a / b) * b + a % b == a`. Ganzzahldivision und ganzzahliges `%` durch 0 sind in beiden Modi ein Programmfehler (`DivisionError`, R-9.2). Gleitkommaoperationen folgen IEEE 754 (Division durch 0 ergibt ±∞ oder NaN) und werfen nie, auch `%` durch 0 nicht. `%` auf Gleitkommazahlen ist der Rest der zur Null gerundeten Division (`fmod` in C), nicht die Operation `remainder` aus IEEE 754: Für endliche `a` und `b` ungleich 0 ist `a % b` gleich `a − n · b` mit dem zur Null gerundeten Quotienten `n`, exakt berechnet, und hat das Vorzeichen von `a` (`7.0 % 4.0` ist 3, `-7.0 % 4.0` ist −3, `5.5 % -2.0` ist 1.5). `a % 0.0`, `±∞ % b` und jeder Rest mit NaN sind NaN; `a % ±∞` ist `a` für endliches `a`.

**R-4.16 (Bitoperatoren, V-4.2, V-4.3).** `&`, `|`, `^`, `~` gibt es für Ganzzahltypen (gemeinsamer Typ) und für `byte`. `<<` und `>>` haben den Typ des linken Operanden; der rechte ist eine Ganzzahl beliebigen Ganzzahltyps und wird nicht an den linken angepasst. Die Schiebeweite hat den Kontext `i32`, unabhängig vom linken Operanden: Ein Literal dort ist `i32` und muss in `i32` passen (R-4.7; `a << 2147483648` ist ein Fehler); eine Schiebeweite mit eigenem Typ wie `i64 n` behält ihn. Liegt die Schiebeweite außerhalb von 0 bis Bitbreite − 1: Programmfehler im Debugmodus (R-9.2, R-12.5), im Releasemodus wird sie modulo Bitbreite genommen. `>>` ist bei vorzeichenbehafteten Typen arithmetisch, sonst logisch. `<<` füllt rechts mit Nullen auf; herausgeschobene Bits entfallen in beiden Modi, und das verbleibende Bitmuster wird im Typ des linken Operanden gelesen. Das ist kein Überlauf nach R-4.14: Mit `i8 a = 64;` ist `a << 1` in beiden Modi −128.

**R-4.17 (Vergleiche).** `==`, `!=`, `<`, `<=`, `>`, `>=` gibt es für Zahltypen (gemeinsamer Typ), `char` und `byte`; `==` und `!=` zusätzlich für `bool`. Das Ergebnis ist `bool`. Vergleiche mit NaN sind außer `!=` immer `false`.

## 5. string

**R-4.18 (Werte).** Ein `string` ist eine unveränderliche Folge von Unicode-Skalarwerten, intern UTF-8. Strings sind implizit geteilt und nehmen nicht an Besitz und Borrows teil (Kapitel 5); Zuweisung und Übergabe kopieren nur den Verweis.

**R-4.19 (Zugriff).**

| Ausdruck | Typ | Bedeutung |
|---|---|---|
| `s.length` | `i64` | Anzahl der Zeichen (Skalarwerte) |
| `s[i]` | `char` | i-tes Zeichen, ab 0 |
| `s.byteLength` | `i64` | Anzahl der Bytes der UTF-8-Darstellung |
| `s.byteAt(i)` | `byte` | i-tes Byte, ab 0 |
| `for (char c : s)` | | Iteration über die Zeichen |

Ein Index außerhalb des Bereichs ist ein Programmfehler (`IndexError`, R-9.2). `s[i] = c` ist ein Fehler, weil Strings unveränderlich sind. `s.length` und `s[i]` können bei UTF-8 Zeit proportional zur Länge brauchen; eine Implementierung darf dafür Hilfsdaten zwischenspeichern.

**R-4.20 (Operatoren, V-4.4).** `a + b` verbindet zwei Strings. Andere Operanden werden nicht automatisch umgewandelt (`"n=" + 3` ist ein Fehler). `==` und `!=` vergleichen den Inhalt; `<`, `<=`, `>`, `>=` vergleichen lexikografisch nach Skalarwerten.

## 6. Klassen und Mixins

**R-4.21 (Nominale Typen).** Jede Klasse und jedes Mixin ist ein eigener Typ. Zwei Klassentypen sind nur gleich, wenn sie dieselbe Deklaration und dieselben Typargumente haben.

**R-4.22 (Untertypen).** `C <: D` gilt, wenn
- `C = D`, oder
- `C` direkt von `D` erbt (`class C : D`), oder
- `C` das Mixin `D` importiert (`import D;`), oder
- es ein `E` gibt mit `C <: E` und `E <: D`.

Ein Wert vom Typ `C` darf überall stehen, wo `D` verlangt wird; das gilt mit derselben Besitzform (Kapitel 5, Abschnitt 4.4). Wird dabei ein `own`-Objekt übergeben, wird es verschoben. Primitive Typen und `string` sind keine Untertypen; ihre Werte werden aber in `Equatable<T>`, `Comparable<T>` und `Hashable` umgewandelt, soweit sie das Mixin von selbst erfüllen (Kapitel 13, R-13.8). Ein Zahlliteral zählt dabei mit seinem Standardtyp (R-4.7): `Equatable<i32> e = 1;` ist erlaubt, `Equatable<i64> e = 1;` ein Fehler (präzisiert am 30.12.2026).

**R-4.23 (Downcast, V-4.6).** `e as C` prüft zur Laufzeit, ob das Objekt, das `e` bezeichnet, den Typ `C` hat (oder einen Untertyp davon). Zum Typ gehören seine Typargumente (R-4.43): `b as Box<string>` ist `null`, wenn `b` eine `Box<i64>` bezeichnet.
- `C` ist ein Klassen- oder Mixin-Typ ohne `?` und echter Untertyp des statischen Typs von `e`; sonst ist der Ausdruck ein Fehler. Vor `C` steht keine Besitzform, auch nicht `own`: Die Form des Ergebnisses folgt aus `e` (`own` entschieden am 23.12.2026).
- Ist `e` ein Ort, ist das Ergebnis ein Borrow vom Typ `C?`: `ref Circle? c = s as Circle;`. Er gilt als Borrow auf `e` im Sinne von Kapitel 5.
- Ist `e` vom Typ `shared D`, ist das Ergebnis `shared C?`. Ein Ziel, das ausdrücklich `shared` ist, oder `var` erhöht den Zähler: `shared Circle? c = s as Circle;`; `ref Circle? c = s as Circle;` leiht und sperrt das Objekt. `Circle? c = s as Circle;` ist ein Fehler, weil aus `shared` nie `own` wird (V-9).
- Passt der Typ nicht, ist das Ergebnis `null`. `as` wirft nie.
- Einen Downcast, der Besitz übergibt (`own Base` → `own Derived`), gibt es in Version 1 nicht. Ist `e` nicht `shared`, darf das Ergebnis deshalb an keiner Stelle stehen, die ihren Wert besitzt: `Circle? c = s as Circle;` und `var c = s as Circle;` sind Fehler, ebenso eine Zuweisung, ein `own`-Argument, `return`, das Ergebnis eines Lambdas, ein Element eines Literals und ein Ziel `shared Circle?`. Das gilt auch, wenn `e` kein Ort ist (`make() as Circle`). Erlaubt sind `ref`, ein geliehener Parameter `Circle?`, der Vergleich mit `null` und `?.`.
- Eine Auswahl mit einem eigenen Zweig zählt dabei als nicht `shared`, auch wenn ein anderer Zweig geteilt ist und sie deshalb den Typ `shared D` hat (R-8.9): Mit eigenem `a` und geteiltem `s` ist `shared Circle? c = (b ? a : s) as Circle;` ein Fehler, ebenso mit `new Circle()` als eigenem Zweig. Geliehen ist der Downcast erlaubt: als gewöhnliches Argument, mit `?.` und im Vergleich mit `null`. Soll das Ergebnis bleiben, kommt die Auswahl zuerst in eine Variable, die dabei auch das eigene Objekt übernimmt: `shared Shape t = b ? a : s; shared Circle? c = t as Circle;` (entschieden am 28.12.2026, F-43).

**R-4.24 (Gleichheit von Objekten, V-4.5).** `a == b` und `a != b` sind für Objekte nur erlaubt, wenn die Klasse von `a` das Bibliotheks-Mixin `Equatable<T>` importiert und `b` ein Argument für dessen `equals` ist. `b` muss kein Objekt sein: Es wird behandelt wie das Argument von `equals(T other)`, ein Literal passt sich also an `T` an. Importiert die Klasse `Equatable` mit mehreren Typargumenten, wird unter ihnen gewählt wie unter Überladungen (R-7.17); ein mehrdeutiger Vergleich ist ein Fehler. `a == b` bedeutet dann `a.equals(b)`, `a != b` bedeutet `!a.equals(b)`; auch geliehen und gesperrt sind die Operanden wie Empfänger und Argument dieses Aufrufs (Kapitel 5, 4.2). Die rechte Seite darf den linken Operanden deshalb nicht ersetzen. Vergleiche eines nullbaren Werts mit `null` sind immer erlaubt (Kapitel 6). Die eingebaute Funktion `same(a, b)` liefert `true`, wenn `a` und `b` dasselbe Objekt bezeichnen; sie nimmt zwei Borrows auf Objekte (R-5.9).

## 7. Enums

**R-4.25 (Varianten).** Ein Enum ist ein nominaler Typ mit einer festen Menge von Varianten. Eine Variante trägt entweder Daten (`Circle(f64 radius)`) oder einen festen Zahlwert (`Red = 1`) oder nichts. Ein Enum mit Zahlwerten hat keine Varianten mit Daten. Die Daten einer Variante heißen verschieden. Ein Wert entsteht ohne `new` als `E::V` oder, mit Daten, als `E::V(a₁, …, aₙ)`; die Argumente werden wie bei einem Konstruktor übergeben (V-4.12).

**R-4.26 (Zahlwerte, V-4.7).** Zahlwerte sind Ganzzahlliterale, auch negativ, im Bereich von `i32` und innerhalb eines Enums eindeutig. Eine Variante ohne Wert in einem Enum ohne Daten hat den Wert der vorigen Variante + 1, die erste den Wert 0.

**R-4.27 (Umwandlung).** Enums werden nie automatisch umgewandelt. Für ein Enum ohne Daten liefert `cast<T>(e)` mit einem Ganzzahltyp `T` den Zahlwert der Variante (Bereichsprüfung nach R-4.9). `cast<E>(n)` liefert die Variante mit dem Wert `n`; gibt es keine, ist das in beiden Modi ein Programmfehler (`CastError`, R-9.2). Für Enums mit Daten gibt es keine Umwandlung.

**R-4.28 (Gleichheit).** `==` und `!=` sind für Enums ohne Daten erlaubt und vergleichen die Variante. Enums mit Daten vergleicht man mit `switch`.

**R-4.29 (Besitz).** Ein Enum-Wert besitzt seine Daten. `mut` vor den Daten einer Variante ist deshalb ein Fehler (`V(mut Box b)`; ergänzt am 24.12.2026). Enums ohne Daten werden wie primitive Werte kopiert; Enums mit Daten verhalten sich wie Objekte (Kapitel 5).

## 8. Feste Arrays, Vektoren und Slices

**R-4.30 (Typen).** `T[N]` ist ein festes Array mit `N` Elementen; `N` ist ein Ganzzahlliteral oder eine `static const`-Ganzzahlkonstante ≥ 0 und höchstens der größte Wert von `i64` (präzisiert am 24.12.2026). `T[]` ist ein Vektor. `Slice<T>` ist eine geliehene Sicht auf einen Ausschnitt eines festen Arrays oder Vektors. Alle Elemente haben den Typ `T`. `T[N]` und `T[M]` sind nur bei `N = M` derselbe Typ.

Die Konstante steht in der eigenen Klasse oder einer Basisklasse (`N`) oder in einer genannten Klasse (`C::N`); sie muss an dieser Stelle sichtbar sein (R-7.2). Als Länge taugt sie, wenn ihr Wert ein Konstantenausdruck ist (V-4.14): Ganzzahlliterale, andere solche Konstanten, `T::MIN` und `T::MAX` eines Ganzzahltyps, `cast<T>(e)` auf einen Ganzzahltyp, `-`, `~`, `+`, `*`, `/`, `%`, `&`, `|`, `^`, `<<`, `>>` und Klammern. Gerechnet wird mit den Typen und Regeln der Abschnitte 3 und 4 wie im Debugmodus. Ist der Ausdruck dort ein Programmfehler (Überlauf, Division durch 0, Schiebeweite, `cast` außerhalb des Bereichs), ist schon die Konstante in beiden Modi ein Übersetzungsfehler (Kapitel 7, R-7.3), und das Array wird nicht noch einmal gemeldet: Mit `static const i8 A = 100;` und `static const i8 N = A + A;` steht der Fehler an `A + A` und nicht an `i32[N]` (geändert am 24.12.2026). Ein negativer Wert und einer außerhalb von `i64` sind Fehler am Array.

**R-4.31 (Umwandlungen, V-4.9).** `T[N]` und `T[]` werden automatisch als `Slice<T>` geliehen (lesend; mit `mut` veränderbar). Zwischen `T[N]` und `T[]` gibt es keine automatische Umwandlung. Arrays sind invariant: `Circle[]` ist kein `Shape[]`. Die Besitzform der Elemente muss dabei übereinstimmen: `Box[]` ist kein `Slice<shared Box>` und `shared Box[N]` kein `Box[N]`, denn sonst entstünden geteilte Verweise auf Objekte, die mit ihrem Behälter freigegeben werden (Kapitel 5, V-9). Vor einem kopierbaren Elementtyp bedeutet die Form nichts (R-4.52); `i64[]` ist auch ein `Slice<shared i64>`. Zwischen `i64[]` und `shared i64[]` als Vektoren wird dagegen nicht umgewandelt (R-4.43; präzisiert am 1.1.2027).

**R-4.32 (Literale).** Ein Array-Literal `[a, b, c]` hat den Typ, den der Kontext verlangt; jedes Element wird in den Elementtyp umgewandelt. Bei festen Arrays muss die Anzahl stimmen. Gibt der Kontext keinen Elementtyp vor (`var v = […];`, die Quelle einer Schleife oder einer Kette, ein Argument, aus dem ein Typ-Parameter erst abgeleitet wird), ist das Literal ein Vektor, und sein erstes Element bestimmt den Elementtyp: Es hat dort den Typ, den es ohne Kontext hat (R-4.7), und jedes weitere wird in ihn umgewandelt (präzisiert am 24.12.2026). In einem Argument einer generischen Methode gilt das für einen Typ-Parameter nur, wenn für ihn nicht nur Zahlliterale im Literal stehen; sonst legen alle Zahlen zusammen ihn fest (R-4.44): `h([1, 2.5])` mit `h<T>(T[] v)` hat `T = f64` (präzisiert am 28.12.2026). `[n, null]` mit `n : i64?` ist also ein `i64?[]` und `[new A(), new B()]` mit `B <: A` ein `A[]`; `[null, n]` (R-4.40), `[new B(), new A()]` (R-4.22) und `[1, 2.5]` (R-4.7) sind Fehler. `[]` braucht einen Kontext.

**R-4.33 (Länge und Index).** `.length` hat den Typ `i64`. Indizes sind Ganzzahlen, die automatisch in `i64` umgewandelt werden können; ein Index außerhalb von `0` bis `length − 1` ist ein Programmfehler (`IndexError`, R-9.2). Arrays haben kein `==` (V-4.8).

**R-4.51 (Slices nur als Parameter und lokale Variable, präzisiert am 15.12.2026).** Eine Slice ist ein Borrow (R-4.30) und wird nicht Teil eines anderen Werts. `Slice<T>` und `Slice<T>?` sind Typen von Parametern (auch eines Lambdas und in `Func<Slice<T>, R>`) und von lokalen Variablen. An jeder anderen Stelle sind sie ein Fehler: als Element eines Vektors, eines festen Arrays, eines Tupels oder einer Slice, als Feld, als Daten einer Enum-Variante, als Typargument, mit `shared` oder `weak` und als Rückgabetyp, auch `ref Slice<T>`. Das gilt ebenso, wenn der Typ abgeleitet wird, gleich wie tief die Slice darin steht: `var t = (v[0..1], 1);`, `var q = [v[0..1]];`, `f(v[0..1])` und `f((v[0..1], 1))` mit `f<T>(T x)` und ein Lambda, das eine Slice oder ein Tupel mit einer Slice liefert. Der Grund ist die Leihe: Sie hängt an der lokalen Variable (Kapitel 5, „Lokale Slices“); ein Wert, der die Slice enthielte, überlebte sie und läse eine Quelle, die inzwischen geändert oder freigegeben ist. Statt einer Slice gibt man ihre Grenzen weiter, oder man kopiert die Elemente. Die Abschnitte von `chunked` und `windowed` (Kapitel 13, R-13.119) sind Slices, solange die Kette läuft; ein Ergebnis der Kette sind sie nicht, also auch nicht über `first()`, `minBy`, `toVector()` oder `groupBy` und nicht in einem Tupel, das `map` liefert.

## 9. Tupel

**R-4.34 (Typen).** `(T₁, …, Tₙ)` mit n ≥ 2 ist ein Tupeltyp. Zwei Tupeltypen sind gleich, wenn sie gleich viele Elemente mit jeweils gleichen Typen haben. Es gibt keine Untertypen zwischen Tupeln, und ein Tupelwert wird nicht automatisch umgewandelt (R-4.6), weder bei einer Zuweisung noch beim Zerlegen: Mit `a : (i32, i32)` sind `(i64, i64) b = a;` und `(i64 x, i64 y) = a;` Fehler, ebenso `(Animal, i32) t = d;` mit `d : (Dog, i32)`. Ein Tupel-Literal übernimmt dagegen die Elementtypen aus dem Kontext (R-4.35, V-4.8) und wandelt jedes Element einzeln um: `(i32 x, i32 y) = a; (i64, i64) b = (x, y);`. Ob zwei Tupel gleich sind und wie sie sich ordnen, regelt R-4.50.

**R-4.35 (Verwendung).** Tupel entstehen als Rückgabewert (`(i32, string) f()`) oder als Literal (`(1, "a")`). Ein Tupel-Literal übernimmt die Elementtypen aus dem Kontext (V-4.8), auch aus einem nullbaren Ziel `(T₁, …, Tₙ)?` (M50). Ein Tupel wird zerlegt: `(i32 a, string b) = t;` oder `(a, b) = t;`. Ein Tupel, das in einer Sammlung liegt, zerlegt `for ((T₁ x₁, …, Tₙ xₙ) : c)` (Kapitel 8, R-8.23) und in einer Kette `unpack()` (Kapitel 13, R-13.126), ohne es zu verschieben: Jedes Element ist dann ein lesender Borrow wie ein Borrow auf ein Feld (Kapitel 5), bei Grundtypen und `string` eine Kopie, als `shared T x` über einem Element vom Typ `shared T` ein eigener Verweis (ergänzt am 24.12.2026), und das Tupel bleibt, wo es ist (M49); mit `mut` vor einem Teil und vor der Quelle ist der Teil der Ort seines Elements (R-8.23, M54). Ein einzelnes Element liest der Elementzugriff `t.0` (R-4.49), ohne das Tupel zu zerlegen; Vergleich und Hash regelt R-4.50.

**R-4.36 (Besitz).** Ein Tupel besitzt seine Elemente. Beim Zerlegen gehen sie an die neuen Variablen über. Mit derselben Schreibweise lässt sich ein `own`-Objekt einer Klasse ohne Destruktor in seine Felder zerlegen (Kapitel 5, R-5.25).

**R-4.49 (Elementzugriff).** `t.i` mit einer Ganzzahl `i` ohne Endung, ohne führende Null und ohne `_`, `0 ≤ i < n`, ist das Element `i` eines Tupels `t` vom Typ `(T₁, …, Tₙ)` und hat den Typ `Tᵢ₊₁`. Es ist ein Ort wie ein Feld `x.f` (Kapitel 5, M54): gelesen bei Grundtypen und `string` eine Kopie, sonst ein Borrow mit derselben Leihe wie `t`. Sein Schreibrecht folgt dem von `t` (R-8.19): Ist `t` schreibbar (eine eigene lokale Variable, ein `mut`-Parameter, eine `ref mut`-Bindung, eine Schleifenvariable mit `mut`, ein Feld über ein veränderliches `this` oder Objekt, ein Element `v[k]` eines veränderlichen Vektors, wieder ein Element `u.j`), dann sind `t.i = e;`, `t.i += e;`, `t.i++`, `f(mut t.i)` und `ref mut T r = mut t.i;` erlaubt, über ein Objekt im Tupel auch `t.i.f = e;` und der Aufruf einer `mut`-Methode `t.i.m()`; sonst sind sie Fehler mit der Regel, die das Schreibrecht nimmt, wie bei einem Feld. Eine `const`-Variable und eine statische Konstante sind mit ihren Elementen unveränderlich (R-8.18); auch die Felder eines Objekts in einem Element einer `const`-Variable sind so wenig schreibbar wie die eines Objekts in der Variable selbst (`const` gilt tief; entschieden am 17.12.2026). Hält die Variable selbst einen geteilten Wert (R-4.53), ist nur der Verweis konstant (R-8.18): Nach `const shared (Box, i64) t = …;` sind `t.1 = 7;` und `t.0.v = 7;` erlaubt. Ein `shared`-Verweis in einem Element hebt `const` dagegen nicht auf: Mit `const (shared Box, i64) t` ist `t.0.v = 7;` ein Fehler (präzisiert am 22.12.2026). Die Zuweisung an ein Element mit Besitz gibt den alten Wert frei. Aus `t.i` wird nicht verschoben, auch nicht aus einem eigenen Tupel; dafür gibt es das Zerlegen (R-4.36) und wie bei Feldern `replace(mut t.i, neu)` und bei einem nullbaren Element `take(mut t.i)` (V-3). Ein Borrow auf `t.i` ist eine Leihe auf den Pfad `t.i`: Er sperrt `t` und `t.i`, nicht `t.j` (Kapitel 5). Eine Kopie eines kopierbaren Tupels ist unabhängig (R-5.26): Nach `b = a; b.0 = 9;` ist `a.0` unverändert. `t?.i` ist kein Zuweisungsziel, und ein Aufruf bleibt keines (R-8.19). Ein Tupelelement unter einem Aufruf ist dagegen ein Ziel wie ein Feld darunter (entschieden am 17.12.2026): `m.at(k).0 = e;`, `m.at(k).0 += e;` und `m.at(k).0++` schreiben in das Element, wenn das Ergebnis `ref mut T` ist; unter einem Ergebnis `ref T` sind sie Fehler wie jedes Schreiben (R-5.24). Ein Element eines Ergebnisses `ref T` oder `ref mut T` lässt sich binden wie das Ergebnis selbst und bei `ref mut T` als `mut`-Argument übergeben (`ref mut i64 a = mut m.at(k).0;`, `inc(mut m.at(k).0)`); die Leihe ist die auf den Empfänger (R-5.24). Ein Element eines Tupelliterals oder eines Aufrufs, der einen Wert liefert, ist weder Ziel noch `mut`-Argument (R-8.19), außer das Ergebnis ist ein geteilter Wert (`h.get().1 = 9;`, R-4.53). Eine Variable vom Tupeltyp ist erst zugewiesen, wenn sie als Ganzes zugewiesen ist (R-4.46). Wie ein Feld wird ein Element nicht verengt (Kapitel 6, R-6.4). `t?.i` an einem `(T₁, …, Tₙ)?` liefert `Tᵢ₊₁?` (Kapitel 6). Ein Index außerhalb ist ein Fehler beim Übersetzen; einen berechneten Index gibt es nicht. Eine Ziffernfolge hinter `.` oder `?.` ist eine Ganzzahl, auch wenn Leerraum oder ein Kommentar dazwischen steht: `t.0.1` und `t. 0.1` sind Element 1 von Element 0. Ein Exponent ist dort ein Fehler (`t.0.1e5`; präzisiert am 24.12.2026). Einen Funktionswert in einem Element ruft `t.i(…)` auf wie einen in einem Feld (Kapitel 10, R-10.17). Andere Typen als Tupel haben keinen Elementzugriff, auch `Entry` nicht. Welche Schritte ein Pfad hat und was jeder vom Schreibrecht, von der Leihe und von der Sperre behält, fasst die Tabelle in Kapitel 5, Abschnitt 3.1 zusammen (M59).

**R-4.50 (Vergleich und Hash).** Ein Tupeltyp erfüllt `Equatable`, `Hashable` und `Comparable` von selbst, wenn jedes seiner Elemente sie erfüllt (Kapitel 13, R-13.6 bis R-13.8), auch als Schranke eines Typ-Parameters (R-4.42). `a == b` verlangt zwei Tupel desselben Typs; es vergleicht die Elemente von links mit `==` und hört beim ersten Unterschied auf. `compareTo` ordnet lexikographisch nach `compareTo` der Elemente (Gleitkommazahlen nach R-13.7); `<`, `<=`, `>` und `>=` folgen daraus. Bei einem Element NaN fallen beide auseinander, anders als bei einzelnen Zahlen (R-4.17): `==` hält NaN für ungleich zu NaN, `compareTo` für gleich. Mit `t : (f64, i32)` und NaN in `t.0` ist also `t == t` falsch, `t <= t` und `t >= t` sind wahr (präzisiert am 24.12.2026). `hash` verknüpft die Hashwerte der Elemente; die Formel ist nicht Teil der Regel (R-13.8). Damit sind Tupel Schlüssel von `Map`, `Set`, `SortedMap` und `SortedSet`, Elemente von `sort`, `sorted()` und `distinct()` und Schlüssel von `minBy` und `maxBy`; `min()` und `max()` einer Kette bleiben bei Zahlen und `string` (R-13.112). Ein Tupel mit einem Element ohne die Eigenschaft (eine Klasse ohne `Equatable`, ein `Func`, ein Vektor, `bool` bei `Comparable`) erfüllt sie nicht; dann sind `==` bzw. `<` Fehler. Ein Tupel-Literal auf einer Seite übernimmt die Elementtypen der anderen Seite (R-4.35): `t == (1, "a")` mit `t : (i64, string)`.

## 10. Funktionstypen

**R-4.37 (Func).** `Func<P₁, …, Pₙ, R>` ist der Typ einer Funktion mit Parametern `P₁ … Pₙ` und Rückgabetyp `R`; `Func<R>` hat keine Parameter. `void` darf nur an letzter Stelle stehen. Parameter können wie Methodenparameter markiert sein (`Func<mut Foo, void>`, `Func<own Foo, void>`; Kapitel 10, R-10.13). Funktionstypen sind strukturell und invariant: `Func<A, B>` und `Func<C, D>` sind nur bei `A = C` und `B = D` gleich.

**R-4.38 (Werte).** Werte eines Funktionstyps entstehen nur aus Lambdas. Ein Parameter vom Typ `Func<…>` nimmt normale und `own`-Lambdas; Variablen, Felder und Rückgabewerte nehmen nur `own`-Lambdas (Kapitel 5, Abschnitt 7). Funktionstypen haben kein `==`.

## 11. Nullbare Typen

**R-4.39 (Bildung, V-4.11).** Zu jedem Typ `T` außer `void` gibt es den nullbaren Typ `T?`; er enthält alle Werte von `T` und `null`. `T??` gibt es nicht, auch nicht mit Leerraum oder einem Kommentar zwischen den Fragezeichen (`i32? ?`; präzisiert am 24.12.2026). Nullbar werden auch primitive Typen (`i32?`), Tupel (`(i32, string)?`), Arrays (`Foo[]?`) und Typen mit Besitzform (`shared Foo?`, `weak Foo?`). `Foo?[]` ist ein Vektor nullbarer Elemente, `Foo[]?` ein nullbarer Vektor.

**R-4.40 (Umwandlung).** `T` wird automatisch in `T?` umgewandelt; die Umwandlung zurück geht nur über die Prüfungen aus Kapitel 6. Lässt sich `S` automatisch in `T` umwandeln, dann auch `S?` in `T?`: `i32?` in `i64?`, `Circle?` in `Shape?`, `i32[]?` in `Slice<i32>?` (F-57, ergänzt am 1.1.2027). Das Literal `null` braucht einen Kontext mit nullbarem Typ; `var x = null;` ist ein Fehler. Einen solchen Kontext gibt es auch dort nicht, wo der Typ erst aus dem Wert abgeleitet wird: `var t = (null, 1);`, `f([null])` mit `f<T>(T x)` und `map((i64 x) => null)` in einer Kette sind Fehler.

**R-4.41 (weak).** `weak Foo` ist ein Verweis, der nie `null` ist, dessen Ziel aber freigegeben sein kann. `w.lock()` liefert deshalb immer `shared Foo?`. Ein `weak`-Wert entsteht nur aus `shared` oder `weak` (Kapitel 5, V-6, V-13); `weak Foo w = new Foo();` ist ein Fehler. Das gilt für jeden Zweig einer Auswahl: `weak Foo? w = c ? a : s;` mit eigenem `a` und geteiltem `s` ist ein Fehler, obwohl die Auswahl den Typ `shared Foo` hat (Kapitel 8, R-8.9; entschieden am 29.12.2026). Auch ein Vergleich mit `==`, `!=`, `<`, `<=`, `>` oder `>=` verlangt vorher `lock()`; ohne `lock()` lässt sich nur ein nullbarer `weak`-Verweis mit `null` vergleichen (präzisiert am 24.12.2026). `weak` braucht einen Typ mit Identität. Vor einem Tupel mit einem nicht kopierbaren Teil, einem Funktionstyp und einem Enum mit Daten verweist `weak X` auf den geteilten Wert (R-4.53), und `lock()` liefert `shared X?`, solange ein Halter lebt. Vor einem ausgeschriebenen kopierbaren Typ (Kapitel 5, R-5.26) ist `weak` ein Fehler: `weak i64`, `weak (i64, i64)`, `weak (shared Box, i64)`, `weak Color` mit einem Enum ohne Daten (F-23). Nennt der Typ einen Typ-Parameter (`weak T`, `weak (T, i64)`), ist er erlaubt, und der Typ nach dem Einsetzen aller Typargumente entscheidet: Ist er kopierbar, hält der Verweis eine Kopie, und `lock()` liefert sie immer; sonst verweist er auf den geteilten Wert. `weak (T, Box)` mit `T = i64` und einer Klasse `Box` ist deshalb ein Verweis, obwohl `i64` kopierbar ist.

## 12. Typ-Parameter

**R-4.42 (Constraints).** Ein Typ-Parameter `T` steht für einen beliebigen Typ außer `void`, auch für primitive Typen. Mit Constraints `T : M₁ & … & Mₙ` muss das Typargument Untertyp jedes `Mᵢ` sein. Im Rumpf sind auf `T` nur die Operationen erlaubt, die die Constraints zusagen; `==` verlangt `T : Equatable<T>`. Primitive Typen, `string`, Enums ohne Daten und Tupel aus solchen Elementen (R-4.50) erfüllen `Equatable` von selbst; was das bedeutet, steht in Kapitel 13 (R-13.8). Erfüllt `X` eine der Schranken `Equatable`, `Comparable` und `Hashable`, so erfüllt auch `shared X` sie (`shared P` also `Comparable<shared P>`, wenn `P` `Comparable<P>` erfüllt), in den Sammlungen und Ketten der Bibliothek wie in eigenem Code: Die Methoden dieser Mixins leihen nur, verglichen und gehasht wird das Objekt, und nach der Identität fragt `same`. Einen anderen Mixin, den `X` importiert, erfüllt `shared X` nicht, denn dessen Methoden können `mut` sein oder ihr Argument übernehmen. `weak X` erfüllt keine dieser Schranken, auch nicht als `weak T` oder als Element eines Tupels, weil das Objekt schon freigegeben sein kann (geändert am 24.12.2026). Die eingebaute Einschränkung `Transferable` erfüllt jeder übertragbare Typ (R-16.7, R-16.8), die eingebaute Schranke `Copyable` jeder kopierbare Typ (R-5.26, R-7.29). Ein Wert vom Typ `T` lässt sich im generischen Rumpf nur kopieren, wenn `T` die Schranke `Copyable` trägt, aus seiner Deklaration oder aus einer `where`-Klausel der Methode (R-7.30); sonst ist ein Typ-Parameter kein kopierbarer Typ (R-5.26).

**R-4.43 (Invarianz).** Generische Typen sind invariant: `List<Circle>` ist kein Untertyp von `List<Shape>`, auch wenn `Circle <: Shape`. Ebenso sind `List<shared i32>` und `List<i32>` verschiedene Typen, auch für `as` (R-4.23), obwohl `shared` vor `i32` an einem Wert nichts ändert (R-4.52; präzisiert am 30.12.2026).

**R-4.44 (Ableitung).** Bei generischen Methoden werden die Typargumente nur aus den Argumenten abgeleitet. Lässt sich ein Typ-Parameter nicht eindeutig ableiten, ist das ein Fehler. Die Reihenfolge der Argumente spielt keine Rolle. Einen Typ-Parameter `T` legt die erste dieser Stufen fest, auf der ein Argument einen Typ für ihn nennt (präzisiert am 28.12.2026):

1. Argumente, deren Typ genau gelten muss, weil `T` im Parametertyp unter einem anderen Typ steht (`T[]`, `Box<T>`, `(T, i32)`, `Func<T>`, aber nicht `T?` und `shared T`), und die Parametertypen eines Lambdas. An `Equatable<T>` und `Comparable<T>` nennt auch ein Wert eines primitiven Typs oder ein `string` seinen Typ, wenn er an das Mixin passt (R-4.22), ein Zahlliteral oder eine Auswahl aus Zahlliteralen den Typ, den sie ohne Zusammenhang haben: Mit `f<T>(Equatable<T> x)` hat `f(1)` `T = i32` (F-60, ergänzt am 1.1.2027). Ein Wert, dessen Typ selbst ein Typ-Parameter ist, nennt an einem Mixin, was die Mixins seiner Schranken dort sagen (R-7.24): Im Rumpf von `class K<U : Comparable<U>>` hat `f(x)` mit `U x` `T = U`. Nennen die Schranken verschiedene Typen, nennt er keinen, wie eine Klasse mit zwei solchen Importen (R-7.28; F-73, ergänzt am 1.1.2027). Ein Wert, der `null` sein kann, nennt auf dieser Stufe dasselbe wie ohne das `?`; ob er passt, entscheidet erst die Übergabe.
2. An solchen Stellen ein Array- oder Tupel-Literal mit seinem Typ ohne Kontext (R-4.32) und ein Lambda mit seinem Rückgabetyp (R-10.3), wenn für `T` nicht nur Zahlliterale darin stehen (`[n, 1]`, `() => n`). Ein Lambda mit Blockrumpf zählt immer hier: `() => { return 1; }` nennt `i32`. Von einem Tupel-Literal zählt an einem Tupeltyp jedes Element für sich: Mit `f<T>((T, T) x)`, `i64 l` und `i8 b` hat `f((1, l))` `T = i64`, und `f((l, b))` ist ein Fehler, weil zwei Elemente verschiedene Typen nennen (F-62, ergänzt am 1.1.2027).
3. Argumente für einen Parameter vom Typ `T`, `T?`, `shared T` oder `weak T`, die keine Zahlliterale sind. Für `T?` nennt ein Wert vom Typ `Circle?` den Typ `Circle`; was ein geteilter Wert nennt, sagt R-7.28. Ein Array- oder Tupel-Literal zählt hier als Ganzes: `one([1, 2])` mit `one<T>(T x)` hat `T = i32[]`. Gibt es kein solches Argument, gilt der Funktionstyp eines Lambdas (R-10.4).
4. Die Zahlliterale, alle zusammen, auch die in Array- und Tupel-Literalen und als Ergebnis eines Lambdas mit Ausdrucksrumpf. Eine Auswahl (`? :`, `??`, Klammern), die nur aus Zahlliteralen kommen kann, zählt wie diese: Mit `f<T>(T x, T y)` und `i8 b` hat `f(b, yes ? 1 : 2)` `T = i8` (F-59, ergänzt am 1.1.2027). Eine Zahl in einem Tupel-Literal zählt auch dann, wenn ein anderes Element nichts nennt: `(1, null)` hat an `(T, T[]?)` `T = i32` (Wortlaut präzisiert am 1.1.2027). Nennt erst diese Stufe `T`, ist `T` `f64`, wenn ein Gleitkommaliteral dabei ist, sonst `i64`, wenn eine Zahl nicht in `i32` passt, sonst `i32`.

Nennen zwei Argumente auf derselben Stufe verschiedene Typen, ist das ein Fehler, auch wenn sich der eine in den anderen umwandeln ließe: `f<T>(T a, T b)` mit einem `i8` und einem `i64`. Ein Argument ohne eigenen Typ (`null`, `[]`, `(n, null)`) nennt keinen; an einem Tupeltyp zählen die Elemente von `(n, null)` trotzdem einzeln, wo immer das Literal steht, auch in einem Array-Literal und als Ergebnis eines Lambdas: Mit `f<T>((T, T[]?)[] x)` und `i64 l` hat `f([(l, null)])` `T = i64` (F-112, ergänzt am 1.1.2027). Eine verengte Variable zählt mit ihrem engen Typ (Wortlaut präzisiert am 1.1.2027). Steht `T` fest, werden die übrigen Argumente übergeben wie bei jedem Aufruf: Zahlliterale passen sich an (R-4.7), andere Werte werden umgewandelt (R-4.6). Mit `g<T>(T a, T[] b)`, `i8 n` und `i64[] v` ist `T` in `g(n, v)` deshalb `i64`, in `g(n, [1])` aber `i8`, und `g(n, [300])` ist ein Fehler. In `f(1, 2147483648)` ist `T` der Typ `i64`, in `f(1, 2.5)` der Typ `f64`.

## 13. void

**R-4.45 (void).** `void` ist nur als Rückgabetyp einer Methode und als letztes Typargument von `Func` erlaubt. Es gibt keine Werte und keine Variablen vom Typ `void`. Auch abgeleitet kommt er an keiner anderen Stelle vor: `(print("x"), 1)`, `[print("x")]` und `map((string s) => print(s))` in einer Kette sind Fehler.

## 14. Initialisierung und Typinferenz

**R-4.46 (Sichere Initialisierung).** Eine lokale Variable muss auf jedem Weg zugewiesen sein, bevor sie gelesen wird. Es gibt keine Standardwerte; `i32 x; print(x);` ist ein Fehler. `x++` und `x--` lesen die Variable, bevor sie schreiben; vor der ersten Zuweisung sind sie ein Fehler wie `x += 1`.

**R-4.47 (Felder).** Ein nullbares Feld ohne Initialisierer ist `null`. Jedes andere Feld ohne Initialisierer muss im Konstruktor gesetzt werden, bevor `this` anders verwendet wird und bevor der Basiskonstruktor läuft (V-10 aus Kapitel 5, R-7.6).

**R-4.48 (var).** `var x = e;` gibt `x` den Typ von `e`, einschließlich Besitzform: `var f = new Foo();` ist `own Foo`, `var s = t;` mit `t : shared Foo` ist `shared Foo`. Ein Literal ohne weiteren Kontext bekommt den Standardtyp aus R-4.7, ein Array-Literal den aus R-4.32. `var` verlangt einen Initialisierer.

## 15. Konformitätstests

Die Testprogramme liegen in `conformance/ch04_types/`. Die Syntax prüft `cres-grammar/tools/run_tests.py`, die Semantik `crescc test` und als Gegenprobe `cresc test`.

| Regeln | Akzeptiert | Abgelehnt |
|---|---|---|
| R-4.3 bool | `a01_primitive.cres` | `n01_int_as_condition.cres`, `n02_cast_to_bool.cres` |
| R-4.4, R-4.5 char, byte | `a01_primitive.cres` | `n03_byte_arithmetic.cres`, `n04_char_arithmetic.cres` |
| R-4.2, R-4.8, R-4.23 `own` vor kopierbaren Typen, in `cast` und hinter `as` (24.12.2026) | Laufzeit `l68_own_where_a_value_is_owned.cres` | `n126_own_after_as.cres`, `n127_own_in_cast.cres` |
| R-4.6, R-4.7 Umwandlung, Literale | `a02_conversions.cres`; Laufzeit `l56_borrow_of_wider_type.cres` | `n05_i64_to_f64.cres`, `n06_literal_out_of_range.cres` |
| R-4.7 Ganzzahlliterale ohne Kontext und über `i64` (24.12.2026) | Laufzeit `l64_long_integer_literals.cres` | `n114_literal_without_context_above_i64.cres` bis `n117_long_literal_in_integer_context.cres` |
| R-4.7 Vorzeichen des Exponenten (30.12.2026) | Laufzeit `l78_exponent_sign_optional.cres` | – |
| R-4.7 Gleitkommaliteral neben einer Ganzzahl (24.12.2026) | – | `n130_float_literal_beside_integer.cres` |
| R-4.12, R-4.17 gemeinsamer Typ, Vergleich mit NaN | `a02_conversions.cres`; Laufzeit `l55_nan_compared_with_other_types.cres` | `n07_no_common_type.cres` |
| R-4.12, R-4.13 `i32` und `ui32` mit `f32` (24.12.2026) | Laufzeit `l53_int_with_f32_uses_f64.cres` | – |
| R-4.13, R-4.14 Arithmetik | Laufzeit `l61_product_overflow_names_number.cres` | `n08_unsigned_negation.cres` |
| R-4.12, R-4.13, R-4.14 Arithmetik bis an die Grenzen jedes Ganzzahltyps (29.12.2026) | Laufzeit `l75_integer_operations_at_limits.cres`; Kapitel 12, Laufzeit `l52_operations_beyond_every_limit.cres` | – |
| R-4.4, R-4.5, R-4.8, R-4.9, R-4.10 `cast` bis an die Grenzen jedes Typs (29.12.2026) | Laufzeit `l76_cast_at_limits.cres`; Kapitel 12, Laufzeit `l53_cast_beyond_every_limit.cres` | – |
| R-4.16 `<<` und `>>` an den Grenzen jedes Ganzzahltyps (29.12.2026) | Laufzeit `l77_shifts_at_limits.cres`; Kapitel 12, Laufzeit `l71_shift_width_outside_every_type.cres` | – |
| R-4.19, R-4.20 string | `a03_string.cres` | `n09_assign_to_string_index.cres`, `n10_string_plus_number.cres` |
| R-4.23, R-4.24 as, Gleichheit | `a04_classes.cres`; Laufzeit `l51_downcast_type_arguments.cres`, `l52_equality_with_other_type.cres`; Kapitel 5: `a10_downcast_borrows.cres`, Laufzeit `l56_shared_downcast_locked.cres`, `l57_downcast_keeps_owner.cres` | `n11_as_unrelated_type.cres`, `n12_equality_without_equatable.cres`, `n73_as_shared_target_from_owner.cres` bis `n75_as_weak_target.cres`; Kapitel 5: `n111_shared_downcast_to_variable.cres`, `n116_downcast_to_variable.cres` bis `n125_downcast_element_in_vector.cres`, einer Auswahl `n450_downcast_of_choice_with_own_side.cres` bis `n462_downcast_of_choice_with_own_side_before_fallback.cres` |
| R-4.25 – R-4.28 Enums | `a05_enums.cres` | `n13_duplicate_enum_value.cres`, `n14_compare_data_carrying_enum.cres`, `n110_duplicate_enum_data_name.cres` |
| R-4.29 `mut` vor den Daten einer Variante (24.12.2026) | – | `n129_mut_payload.cres` |
| R-4.31 Arrays | `a06_arrays_tuples.cres` | `n15_array_covariance.cres`, `n28_slice_ownership.cres` |
| R-4.30 Länge eines festen Arrays (24.12.2026) | `a12_largest_array_length.cres` | `n120_array_length_out_of_range.cres`, `n121_array_length_beyond_64_bits.cres` |
| R-4.32 Elementtyp eines Literals ohne Kontext | Laufzeit `l62_array_literal_element_type.cres`; Kapitel 5: Laufzeit `l261_choice_as_first_element_of_literal.cres` | `n101_null_before_nullable_element.cres`, `n112_array_literal_first_element_derived_class.cres`, `n113_array_literal_first_element_integer.cres` |
| R-4.52 shared vor kopierbaren Typen | Laufzeit `l32_shared_basic_values.cres`, `l43_shared_copyable_pair.cres`, `l47_noop_shared_places.cres`, `l48_generic_shared_mut_method.cres`, `l71_nullable_place_with_shared_copyable.cres` | `n89_noop_shared_const_element.cres`, `n90_noop_shared_const_element_ref_mut.cres`, `n91_noop_shared_parameter_element.cres`, `n92_noop_shared_loop_variable_element.cres`, `n93_noop_shared_case_binding_returned.cres`, `n94_noop_shared_captured_element.cres`, `n95_noop_shared_result_element_target.cres`, `n96_noop_shared_result_element_mut_argument.cres`, `n97_generic_shared_tuple_element_target.cres`, `n98_generic_shared_tuple_borrow_blocks_sibling.cres` |
| R-4.53 Geteilte Werte | Laufzeit `l34_shared_tuple_two_holders.cres`, `l35_shared_tuple_weak.cres`, `l36_shared_tuple_loop_borrow_error.cres`, `l37_shared_tuple_ref_borrow_error.cres`, `l38_shared_tuple_ref_mut_borrow_error.cres`, `l39_shared_enum_with_data.cres`, `l40_shared_tuple_compare_hash_copy.cres`, `l41_shared_weak_type_parameter.cres`, `l42_shared_values_at_places.cres`, `l44_shared_tuple_result_target.cres`, `l45_shared_tuple_loop_and_call_result.cres`, `l46_shared_tuple_result_range_target.cres`, `l66_shared_tuple_locked_while_comparing.cres`, `l72_chosen_shared_tuple_locked_during_call.cres`, `l73_copy_of_shared_tuple_and_enum.cres`; Kapitel 10: Laufzeit `l08_shared_function_value.cres`; Kapitel 7: Laufzeit `l26_class_type_arguments_static.cres` | `n87_shared_tuple_unpack.cres` |
| R-4.41 weak vor kopierbaren Typen (F-23) | `a10_weak_type_parameter.cres`, `a11_weak_before_enum.cres`, `a14_weak_enum_declared_later.cres`; Laufzeit `l41_shared_weak_type_parameter.cres`, `l49_generic_weak_mixed_tuple.cres` | `n85_weak_before_copyable_type.cres`, `n86_weak_before_copyable_tuple.cres`, `n88_weak_before_plain_enum.cres`, `n111_weak_before_enum.cres` |
| R-4.41 Vergleich erst nach `lock()` (24.12.2026) | Laufzeit `l65_compare_after_lock.cres` | `n118_compare_weak_references.cres` |
| R-4.41 Auswahl mit einem eigenen Zweig (29.12.2026) | Kapitel 5: Laufzeit `l262_weak_from_choice_of_shared_sides.cres` | Kapitel 5: `n472_weak_from_choice_with_own_side.cres` bis `n485_weak_from_coalesce_with_nullable_own_side.cres` |
| R-4.42 Enums unter Schranken (30.12.2026) | – | `n141_plain_enum_under_comparable.cres`, `n142_enum_with_data_under_equatable.cres` |
| R-4.42 `shared X` und `weak X` unter Schranken (24.12.2026) | Kapitel 13: Laufzeit `l275_shared_elements_under_constraints.cres`, `l276_shared_tuple_as_key.cres` | `n119_compare_tuple_with_weak_part.cres`; Kapitel 7: `n166_shared_argument_own_mixin.cres`, `n167_weak_type_parameter_under_constraint.cres`; Kapitel 13: `n173_contains_of_weak_elements.cres` |
| R-4.51 Slices nur als Parameter und lokal | Kapitel 5: `a08_slice_positions.cres`; Laufzeit `l12_slice_parameters_and_locals.cres` | `n131_slice_result_of_second_lambda.cres`; Kapitel 5: `n69_slice_in_tuple.cres`, `n70_slice_in_inferred_tuple.cres`, `n71_slice_from_tuple_literal.cres`, `n72_vector_of_slices.cres`, `n73_slice_in_vector_literal.cres`, `n74_array_of_slices.cres`, `n75_slice_field.cres`, `n76_slice_in_enum_variant.cres`, `n77_slice_return_type.cres`, `n78_ref_slice_return_type.cres`, `n79_slice_type_argument.cres`, `n80_slice_inferred_type_argument.cres`, `n81_func_returning_slice.cres`, `n82_chain_lambda_returning_slice.cres`, `n83_chain_first_slice.cres`, `n84_chain_vector_of_slices.cres`, `n85_shared_slice.cres`, `n86_slice_of_slices.cres`, `n364_slice_in_tuple_type_argument.cres` bis `n371_chain_map_not_null_slice.cres` |
| R-4.33, R-4.51 Index und Grenzen | Laufzeit `l57_slice_index_near_largest_number.cres`, `l58_slice_of_objects_index_near_largest_number.cres`, `l59_borrow_index_error_names_bounds.cres` | – |
| R-4.34, R-4.35 Tupel | `a06_arrays_tuples.cres`, `l14_tuple_rebuilt_with_other_types.cres`, `l30_tuple_literal_shares_element.cres` | `n43_tuple_element_count_differs.cres`, `n45_tuple_value_widened.cres`, `n46_tuple_element_upcast.cres`, `n47_tuple_destructured_into_wider_types.cres` |
| R-4.49 Elementzugriff | `l17_tuple_element_access.cres`, `l60_vector_of_long_tuples.cres` | `n49_tuple_element_out_of_range.cres`, `n50_tuple_element_leading_zero.cres`, `n52_tuple_element_moved.cres`, `n53_entry_element_access.cres`, `n55_element_access_on_non_tuple.cres` |
| R-4.49 Nummer hinter Leerraum, Exponent, zu große Nummer (24.12.2026) | Laufzeit `l67_tuple_element_after_blank.cres` | `n125_tuple_element_with_exponent.cres`, `n128_large_tuple_element_number.cres` |
| R-4.49 Element als Ort (M54) | Laufzeit `l25_tuple_element_assigned.cres`, `l26_tuple_element_places.cres`, `l27_tuple_element_of_map_value.cres`, `l28_tuple_element_of_result_bound.cres` | `n57_tuple_element_read_borrow.cres`, `n58_tuple_element_of_const.cres`, `n59_tuple_element_loop_without_mut.cres`, `n60_tuple_element_safe_target.cres`, `n61_tuple_element_of_call.cres`, `n62_tuple_element_before_assignment.cres`, `n63_tuple_element_static_const.cres`, `n64_tuple_element_of_ref_result.cres`, `n65_tuple_literal_element_assigned.cres`, `n66_tuple_literal_element_target.cres`, `n67_tuple_element_of_value_result_mut.cres`, `n68_tuple_element_replace_ref_result.cres`, `n69_tuple_element_borrow_blocks_receiver.cres` |
| R-4.49 tief geschachtelte und breite Tupel (24.12.2026) | Laufzeit `l54_deep_and_wide_tuple_places.cres` | – |
| R-4.50 Vergleich und Hash | `l18_tuple_equality_order_hash.cres`, `l63_nan_in_tuple.cres` | `n16_tuple_comparison.cres`, `n54_tuple_less_without_comparable.cres`, `n143_tuple_under_mixin_constraint.cres` |
| R-4.40 null | `a07_nullable.cres`; Laufzeit `l50_null_in_literals_with_context.cres` | `n17_var_null.cres`, `n99_null_in_inferred_tuple.cres` bis `n101_null_before_nullable_element.cres`, `n106_null_in_type_argument.cres`, `n107_null_in_result_type_argument.cres`; Kapitel 10: `n50` bis `n52`; Kapitel 13: `n122`, `n123`, `n126`, `n127` |
| R-4.39 zweites Fragezeichen (24.12.2026) | `a13_nullable_at_every_level.cres` | `n122_second_question_mark.cres`, `n123_second_question_mark_in_field.cres`, `n124_second_question_mark_in_type_argument.cres` |
| R-4.43 Invarianz | Laufzeit `l80_downcast_shared_type_argument.cres` | `n18_generic_covariance.cres`, `n140_shared_number_type_argument.cres` |
| R-4.44 Ableitung (28.12.2026) | Laufzeit `l74_type_argument_from_numbers.cres`; Kapitel 7, Laufzeit `l18_overload_resolution.cres`, `l39_type_argument_from_lambda.cres` | `n132_number_outside_type_named_by_argument.cres`, `n133_array_literals_name_two_types.cres`, `n134_lambda_results_name_two_types.cres`, `n135_lambdas_of_two_types_for_type_parameter.cres`, `n136_type_argument_lent_shared_of_another_class.cres`, `n137_null_alone_names_no_type_argument.cres`, `n138_empty_array_names_no_type_argument.cres`, `n139_vectors_name_two_types.cres` |
| R-4.44 Tupel-Literal ohne eigenen Typ in einem Array-Literal und als Ergebnis eines Lambdas (§24ag, 1.1.2027) | Laufzeit `l88_tuple_without_type_inside_literal_and_lambda.cres` | – |
| R-4.44 Schranken eines Typ-Parameters, Zahlen in Tupel-Literalen neben anderen Elementen, Werte, die `null` sein können (§24ae, 1.1.2027) | Laufzeit `l86_type_argument_from_constraints_of_type_parameter.cres`, `l87_number_in_tuple_literal_beside_other_elements.cres` | `n149_constraints_name_two_types.cres`, `n150_constraint_without_the_mixin_of_the_parameter.cres`, `n151_nullable_vector_names_type_but_does_not_fit.cres` |
| R-4.44 Auswahlen, Mixins und Tupel-Literale, R-4.32 Array-Literal für `Slice<T>?`, R-4.41 `weak T?` (§24ad, 1.1.2027) | Laufzeit `l81_type_argument_from_choice_of_numbers.cres`, `l82_type_argument_from_number_at_mixin.cres`, `l83_type_argument_from_tuple_elements.cres`, `l84_array_literal_for_nullable_slice.cres`, `l85_shared_elements_of_tuple_literal_name_types.cres` | `n144_tuple_elements_name_two_types.cres`, `n145_bool_names_no_type_at_comparable.cres`, `n146_vector_and_choice_name_two_types.cres`, `n147_choice_with_null_names_its_type.cres`, `n148_own_nullable_object_for_weak_parameter.cres` |
| R-4.46 Initialisierung | `a07_nullable.cres` | `n19_read_before_assignment.cres`, `n29_increment_before_assignment.cres` |
| R-4.45 void | – | `n20_void_before_end.cres`, `n102_void_in_inferred_vector.cres` bis `n105_void_of_safe_call_in_vector.cres`, `n108_void_in_type_argument.cres`, `n109_void_names_no_type_argument.cres`; Kapitel 13: `n124`, `n125` |
