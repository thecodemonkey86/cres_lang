# Cres Designentscheidungen

[English](Cres%20Design%20Decisions.md)

Stand: 21.11.2026. Dieses Dokument hält fest, was für die Sprache Cres entschieden ist und was noch offen ist. Es ist die Grundlage für das Dokument „Cres Spezifikationsgerüst“. Bis zum Meilenstein M16 hieß die Sprache R++ (Abschnitt 28).

Status-Kürzel: **[E]** ausdrücklich entschieden, **[A]** vorgeschlagen und ohne Einwand angenommen, **[O]** offen.

## 1. Ziele

- [E] Debugmodus: Code wird interpretiert oder per JIT in einer VM ausgeführt, für kurze Entwicklungszyklen.
- [E] Releasemodus: Kompilierung zu nativen Executables.
- [E] Bestimmte Fehlerklassen sind formal ausgeschlossen (siehe Abschnitt 4 und 5).
- [E] Objektorientiert mit Klassen; Syntax nah an C/C++/Java/C#, aber einfacher.
- [E] Keine Makros, aber bedingte Kompilierung. Keine Headerdateien.
- [A] Beide Modi teilen sich Frontend und Zwischenrepräsentation. Typ- und Ownership-Prüfung laufen auch im Debugmodus.
- [A] Der Debug-Interpreter dient als Referenzimplementierung, gegen die der native Compiler getestet wird.

## 2. Basistypen

- [E] `void`, `bool`, `char`, `byte`, `string`
- [E] Ganzzahlen: `i8`, `i16`, `i32`, `i64`, `ui8`, `ui16`, `ui32`, `ui64`
- [E] Gleitkomma: `f32`, `f64`
- [E] Primitive Werte werden immer kopiert.
- [E] Strings sind implizit shared (vom Ownership-Mechanismus ausgenommen) und intern UTF-8.
- [A] `char` ist ein 32-Bit-Unicode-Skalarwert.
- [A] Längen und Indizes haben den Typ `i64`; es gibt keinen eigenen Typ wie `usize`.
- [A] Integer-Überlauf: Exception im Debugmodus, definierter Wraparound im Releasemodus.
- [E] Konvertierung zwischen Zahltypen: automatisch nur, wenn jeder Wert des Quelltyps im Zieltyp exakt erhalten bleibt, z. B. `i8` → `i32`, `ui32` → `i64`, `i32` → `f64`, `f32` → `f64`. Nicht automatisch: alle Downcasts sowie `i32` ↔ `ui32`, `i64` → `f64`, `i32` → `f32`.
- [E] Explizite Casts: `cast<i32>(x)`.
- [E] Passt der Wert bei `cast` nicht in den Zieltyp: Exception im Debugmodus, Abschneiden der oberen Bits im Releasemodus (wie beim Integer-Überlauf).
- [E] Zahlliterale bekommen ihren Typ aus dem Kontext; der Compiler prüft, ob der Wert passt (`i8 b = 300;` ist ein Fehler). Ohne Kontext: Ganzzahlen `i32`, bei zu großem Wert `i64`; Gleitkommazahlen `f64`.
- [E] Ziffern dürfen mit `_` getrennt werden (`1_000_000`), aber nicht am Anfang oder Ende. Typ-Suffixe wie `42i64` gibt es nicht.
- [E] `bool` ist strikt: Bedingungen müssen `bool` sein; zwischen Zahlen und `bool` gibt es keine Umwandlung, auch nicht mit `cast`.
- [E] `byte` ist ein eigener Typ für Rohdaten: Vergleiche und Bitoperationen ja, Arithmetik nein. Umwandlung zu und von `ui8` mit `cast`.
- [E] Gemischte Arithmetik: Beide Operanden werden in ihren gemeinsamen Typ umgewandelt (der kleinste Typ, in den beide automatisch umgewandelt werden können; `i8 + i32` → `i32`). Gibt es keinen, ist der Ausdruck ein Fehler. Ganzzahldivision und `%` durch 0 werfen in beiden Modi; Division rundet zur Null; `%` hat das Vorzeichen des Dividenden; Gleitkomma nach IEEE 754.
- [E] `cast` von Gleitkomma zu Ganzzahl schneidet die Nachkommastellen ab. Außerhalb des Bereichs oder bei NaN: Exception im Debugmodus, Sättigung im Releasemodus (NaN wird 0).
- [E] `string`: `s.length` ist die Anzahl der Zeichen, `s[i]` liefert das i-te `char`. Zusätzlich `s.byteLength` und `s.byteAt(i)` für die UTF-8-Bytes.

## 3. Ownership und Borrowing

- [E] Drei Besitzformen: `own` (eindeutiger Besitz, Übergabe per Move), `shared` (Referenzzählung), `weak` (schwache Referenz, gegen Zyklen). Shared wird nie implizit abgeleitet.
- [E] Parameter ohne Markierung sind geliehen (Borrow) und nur lesbar. Objekte werden nie implizit kopiert; Kopieren ist explizit.
- [E] Borrows dürfen nicht in Feldern gespeichert werden. Es gibt deshalb keine Lifetime-Annotationen.
- [A] Folge daraus: Felder und lokale Variablen ohne Markierung besitzen ihr Objekt eindeutig. `own` steht nur an Parametern und Lambdas; `shared` und `weak` können überall stehen.
- [E] Veränderbar geliehen wird mit dem Schlüsselwort `mut` vor dem Parametertyp markiert: `void rename(mut Foo f)` (geändert am 22.11.2026, vorher `Foo& f`).
- [A] An der Aufrufstelle steht ebenfalls `mut`: `rename(mut foo)`.
- [A] Nur geliehene Parameter werden markiert. Lokale Variablen und Felder sind ohne Markierung veränderbar.
- [E] Lokale Variablen, die nur leihen, werden mit `ref` deklariert: `ref Foo f = list[0];`, veränderbar `ref mut Foo g = mut x;` (siehe Abschnitt 17).
- [A] Methoden, die `this` verändern, werden mit `mut` nach der Parameterliste markiert: `void setName(string n) mut { ... }`. Unmarkierte Methoden lesen nur.
- [A] Exklusivität: Solange ein `mut`-Borrow besteht, ist kein anderer Zugriff auf das Objekt erlaubt.

## 4. Null-Sicherheit

- [E] Typen sind standardmäßig nicht nullbar. Nullbare Typen tragen ein Fragezeichen: `Foo?`.
- [E] Der Compiler meldet einen Fehler, wenn ein nullbarer Wert ohne vorherige Prüfung dereferenziert wird. Null-Dereferenzierungen sind damit ausgeschlossen.
- [E] Prüfung per Typverengung: Nach `if (x != null)` gilt `x` im Block als nicht nullbar; nach `if (x == null) { return; }` gilt das für den Rest der Funktion.
- [E] Kurzformen: `x?.methode()` ruft nur auf, wenn `x` nicht null ist; `x ?? ersatz` liefert `ersatz`, wenn `x` null ist.
- [E] Es gibt keinen Operator, der die Prüfung überspringt (kein `x!`).
- [A] Die Verengung gilt nur für lokale Variablen und Parameter. Ein nullbares Feld muss vor dem Zugriff in eine lokale Variable geholt werden.
- [E] Auch primitive Typen und Tupel können nullbar sein (`i32?`, `(i32, string)?`); mit Besitzformen `shared Foo?` und `weak Foo?`. `weak Foo` ohne `?` ist ein Verweis, dessen Ziel freigegeben sein kann; `lock()` liefert immer `shared Foo?`.

## 5. Ausgeschlossene Fehlerklassen

- [A] Zur Compilezeit: Use-after-free, Double-free, Null-Dereferenzierung, ungültige Iteratoren.
- [A] Zur Laufzeit per Exception: Indexfehler bei Arrays.
- [E] Präzisierung (21.11.2026): Solche Laufzeitprüfungen der Sprache lösen keine fangbare Exception aus, sondern einen Programmfehler, der das Programm nach dem Aufräumen beendet (Abschnitt 22).
- [A] Data Races: in Version 1 dadurch ausgeschlossen, dass jedes Objekt zu genau einem Thread gehört (Abschnitt 12).

## 6. Funktionen und Rückgabewerte

- [E] Klassische Definition ohne `fn`: `<Rückgabetyp> name(<Typ> p1, <Typ> p2) { ... }`
- [E] Mehrere Rückgabewerte in Tupel-Schreibweise: `(i32, string) f()` und `(i32 a, string b) = f();`
- [E] Tupel werden in Version 1 nur zerlegt; einen Elementzugriff wie `t.0` gibt es nicht. Ein Tupel besitzt seine Elemente.
- [E] Keine frei definierbaren Funktionen außerhalb von Klassen; höchstens eingebaute Funktionen wie `print`. Einzige Ausnahme ist `main`.
- [E] Statische Methoden mit dem Keyword `static`.
- [E] Statische Member werden mit `::` angesprochen, Instanzmember mit `.`: `Math::max(a, b)`, `Shape::PI`, `List<Foo>::create()`. Dasselbe gilt für Enum-Varianten (`Color::Red`, `case Shape::Circle(r):`) und Array-Größen aus anderen Klassen (`i32[Limits::N]`). Grund ist die Lesbarkeit: Ein statischer Zugriff ist auf den ersten Blick erkennbar, und Paketpfad und Member-Zugriff sind klar getrennt (`my.pkg.Registry::count()`).
- [E] `main` wird gesondert behandelt: Sie darf auch außerhalb einer Klasse definiert werden und gibt den Exit-Code zurück. Die Projektdatei nennt die Sourcedatei, die `main` enthält.
- [E] Signatur von `main`: `i32 main(string[] args)`.
- [E] Statische Felder gibt es in Version 1 nur als Konstanten (`static const`). Veränderbare statische Felder wären globaler Zustand und vertragen sich nicht mit Exklusivität und der Thread-Regel.

## 7. Arrays, Vektoren und Slices

- [E] Drei getrennte Typen: feste Arrays, dynamische Arrays (Vektoren) und Slices.
- [E] Festes Array: `i32[16]` oder `i32[N]` mit einer `static const`-Konstante `N`. Die Größe steht zur Compilezeit fest; die Elemente liegen direkt in der Variable oder im Objekt. Kein `push` oder `pop`.
- [E] Vektor: `T[]` wächst dynamisch mit Methoden wie `push`.
- [E] Array-Literale `[1, 2, 3]` werden zu dem Typ, den der Kontext verlangt; bei festen Arrays muss die Länge passen.
- [E] Slice: Bibliothekstyp `Slice<T>`, eine geliehene Sicht auf einen Ausschnitt eines festen Arrays oder Vektors. Veränderbar als Parameter `mut Slice<T> s`.
- [E] Slices sind Borrows: erlaubt als Parameter und lokale Variablen, nie als Felder. Deshalb braucht es keine Lifetimes.
- [E] Solange ein Slice auf einen Vektor besteht, kann der Vektor nicht wachsen oder schrumpfen (Exklusivitätsregel).
- [E] Bereiche mit `..`, Ende exklusiv: `a[1..3]`, `a[..3]`, `a[1..]`, `a[..]`. Grenzen außerhalb des Arrays werfen eine Exception.
- [E] Feste Arrays und Vektoren werden automatisch als Slice geliehen: `sum(fixed)` und `sum(vec)` rufen dieselbe Methode `sum(Slice<i32> values)` auf.
- [E] Alle drei Typen haben `.length`, geprüften Indexzugriff und funktionieren in `for (x : a)`.
- [A] Einheitlicher Elementtyp; ein leeres `[]` bekommt seinen Typ aus dem Kontext.
- [A] Zugriff außerhalb der Grenzen wirft eine Exception; es gibt keine Lücken.
- [A] Ein Array besitzt seine Elemente. `arr[i]` liefert bei Objekten einen Borrow; Herausnehmen aus einem Vektor nur über `pop()` / `remove(i)` oder per Kopie.
- [A] `push` und andere verändernde Methoden brauchen `mut`-Zugriff.

## 8. Klassen und Vererbung

- [E] Klassen mit `constructor(...)`, Sichtbarkeit über Abschnitte `public:`, `private:`, `protected:`.
- [E] Explizite Kopie über `copy(MyClass other) { ... }`.
- [E] Aufruf der Kopie: `Foo b = copy(a);` liefert ein neues Objekt mit eindeutigem Besitz, auch wenn `a` `shared` oder nur geliehen ist. Hat die Klasse kein `copy(...)`, ist das ein Compilerfehler; so lassen sich Klassen gegen Kopieren sperren.
- [E] Vererbung in C#-Schreibweise: `class A : B`.
- [E] Objekterzeugung mit `new`: `Foo f = new Foo(...);`
- [A] Einfachvererbung plus Mixins; Überschreiben nur mit dem Keyword `override`.
- [E] Aufruf des Basiskonstruktors wie in C#: `constructor(i32 x) : base(x) { ... }`
- [E] Destruktor: `destructor() { ... }`
- [E] Klassen können virtuelle und abstrakte Methoden haben, die in Subklassen überschrieben bzw. implementiert werden.
- [E] Schreibweise wie in C#: Keywords `virtual` und `abstract`. Methoden ohne `virtual` sind nicht überschreibbar. Eine Klasse mit abstrakten Methoden wird als `abstract class` deklariert und kann nicht mit `new` erzeugt werden. `override` ist auch beim Implementieren einer abstrakten Methode Pflicht.
- [E] Properties wie in C# (`int number {get; set;}`): auf eine spätere Version zurückgestellt.
- [E] Downcasts als prüfende Abfrage mit dem neuen Schlüsselwort `as`: `ref Circle? c = s as Circle;` liefert `null`, wenn `s` kein `Circle` ist; danach greift die Null-Prüfung.
- [E] `==` auf Objekten ist nur erlaubt, wenn die Klasse das Mixin `Equatable` importiert; dann ruft `==` die Methode `equals` auf. Vergleich mit `null` ist immer erlaubt. Identität prüft die eingebaute Funktion `same(a, b)`.

## 9. Mixins

- [E] Ein Mixin bringt nur Methoden mit, keinen eigenen Zustand. `import MyMixin;` in der Klasse wirkt so, als wären die Methoden direkt dort definiert.
- [E] Ein Mixin deklariert seine Anforderungen an die Klasse als Methoden ohne Rumpf. Der Compiler prüft das Mixin an der Definition und beim Import nur noch die Anforderungen.
- [E] Ein Mixin ist zugleich ein Typ: Es ersetzt Interfaces und dient als Constraint für Typ-Parameter (`class List<T : Printable>`).
- [A] Namenskonflikte zwischen Mixins oder mit der Klasse sind ein Compilerfehler, der explizit aufgelöst werden muss.
- [E] Aufgelöst wird ein Konflikt, indem die Klasse die Methode selbst mit `override` definiert; darin ruft `Printable::describe()` gezielt die Fassung eines Mixins auf (Abschnitt 20).

## 10. Typ-Parameter

- [E] Typ-Parameter sind möglich, ohne die Probleme von C++-Templates und Java-Type-Erasure.
- [A] Umsetzung: Generics werden an der Definition gegen ihre Constraints geprüft. Im Interpreter bleiben Typargumente zur Laufzeit erhalten, im Release wird pro Typ eigener Code erzeugt.
- [E] Mehrere Constraints werden mit `&` verbunden: `class SortedList<T : Comparable & Printable>`.
- [E] Statischer Zugriff an einem generischen Typ: `List<Foo>::create()`.
- [E] Generische Typen sind invariant: `List<Circle>` ist kein `List<Shape>`.
- [E] Generische Methoden: `static T max<T : Comparable>(T a, T b) { ... }`. Typargumente werden beim Aufruf nur aus den Argumenten abgeleitet, nie ausgeschrieben (`max<i32>(a, b)` wäre ein Vergleich). Lässt sich ein Typ-Parameter nicht ableiten, ist das ein Compilerfehler.

## 11. Kontrollstrukturen, Enums, Exceptions, Lambdas

- [E] `if`, `for`, `while`, `do`-`while`, `switch`-`case` wie in der C-Familie.
- [A] `switch` ohne Fallthrough und mit Prüfung auf Vollständigkeit.
- [A] Enums mit optionalen Daten pro Variante.
- [E] Varianten ohne Daten dürfen einen festen Zahlwert tragen: `enum Color { Red = 1, Green = 2 }`. `cast<i32>(c)` liefert den Wert (ohne Angabe die Position), `cast<Color>(n)` wirft, wenn kein Wert passt. `==` gibt es für Enums ohne Daten.
- [A] Als eigenständige Ausdrucksanweisung sind nur Aufrufe, Zuweisungen und `++`/`--` erlaubt (wie Java/C#).
- [E] Zuweisungen (auch `+=` usw.) sind nur Anweisungen, keine Ausdrücke; `++` und `--` dürfen auch in Ausdrücken stehen (Abschnitt 21).
- [E] Exceptions.
- [A] Exceptions sind ungeprüft (keine `throws`-Listen); `try`/`catch`/`finally`; Destruktoren laufen beim Unwinding.
- [E] Geworfen werden nur `own`-Objekte von Unterklassen von `cres.core.Exception`; Programmfehler sind nicht fangbar (Abschnitt 22).
- [E] Lambdas in C#-Schreibweise: `(i32 a) => ausdruck` oder `(i32 a) => { ... }`. Keine Capture-Liste.
- [E] Normales Lambda: erfasst Variablen automatisch per Borrow (lesend oder verändernd, je nach Rumpf) und darf nur als Argument übergeben, nicht gespeichert werden.
- [E] `own`-Lambda (`own (i32 x) => x + offset`): erfasst per Wert. Primitive Werte werden kopiert, Strings und `shared`-Objekte geteilt, `own`-Objekte hineinverschoben. Nur `own`-Lambdas dürfen zurückgegeben oder gespeichert werden.
- [E] Funktionstypen: `Func<Param1, ..., Rückgabetyp>`. Parameter tragen dieselben Markierungen wie Methodenparameter: `Func<mut Foo, void>` leiht veränderbar, `Func<own Foo, void>` übernimmt (Abschnitt 23).
- [E] Schleife über Arrays: `for (string c : colors) { ... }`; das Element ist geliehen. Verändernd: `for (mut Foo f : mut list) { ... }`.
- [E] Funktionstypen ohne Rückgabewert: `Func<i32, void>`; ohne Parameter: `Func<void>` bzw. `Func<string>`. `void` ist als Typargument nur an letzter Stelle von `Func` erlaubt.

## 12. Threads und C-Anbindung

- [A] Version 1: Jedes Objekt gehört zu einem Thread; Übergabe an einen anderen Thread nur per `own`.
- [A] C-Anbindung (FFI): zurückgestellt, bis der Sprachkern steht.
- [E] C-Anbindung als Meilenstein M10 (beschlossen am 27.11.2026; die Regeln folgen in einem eigenen Kapitel der Spezifikation):
  - Deklaration als `extern`-Klasse: `extern("z") class Zlib { static ui32 crc32(ui32 crc, byte[] data); }`. Sie enthält nur statische Methoden ohne Rumpf; der Name in Klammern ist die C-Bibliothek ohne Vorsilbe und Endung (`z` → `libz.so`, `z.dll`). `extern` wird ein reserviertes Wort.
  - Über die Grenze gehen Werte und Handles: Ganzzahlen, `f32`, `f64`, `bool` und `byte`; `string` als kopiertes UTF-8 mit abschließendem Nullbyte; `byte[]` geliehen für die Dauer des Aufrufs als Zeiger und Länge (`mut byte[]`, wenn C hineinschreibt); undurchsichtige Handles als Typ, der nur als `own` besteht und beim Freigeben eine genannte C-Funktion aufruft. Keine Zeiger in Cres, keine Callbacks, keine Structs als Wert, keine variadischen Funktionen.
  - Sicherheitsgrenze je Projekt: Nur ein Projekt mit `native: true` in `cres.yaml` darf `extern`-Klassen deklarieren. Wer eine solche Bibliothek nutzt, gibt sie in `dependencies` ausdrücklich frei (`allowNative: true`); sonst ist die Anforderung ein Fehler. `project` und `cres.lock` zeigen, welche Bibliotheken C-Code mitbringen. R-12.6 (kein undefiniertes Verhalten) gilt für alles außerhalb des aufgerufenen C-Codes.
  - Beide Compiler führen C-Aufrufe aus: Der Interpreter von `cresc` bleibt die Referenz (R-12.3) und lädt die Bibliothek zur Laufzeit (`libloading`, Aufruf über `libffi`); `crescc` erzeugt direkte C-Aufrufe und bindet die Bibliothek beim Bauen.
- [E] V-15.1 bis V-15.9 (Kapitel 15, angenommen am 27.11.2026): Handle-Typen als eigene Deklaration `extern("lib") handle H(freeFn);` mit `handle` als Schlüsselwort nur nach `extern(…)`; Methodenname gleich C-Symbol, kein Überladen; `byte[]` wird in C zu Zeiger und `size_t`; ein von C zurückgegebener String gehört weiter C und wird kopiert; alle Bibliotheken werden vor `main` geladen, eine fehlende ist im Releasemodus ein Fehler beim Bauen und im Debugmodus ein Programmfehler beim Start (neuer Punkt in R-12.5); Standard- und Fehlerausgabe werden vor jedem C-Aufruf geleert; `nativePaths` in `cres.yaml`; Freigabe Kante für Kante, eine Bibliothek bringt C-Code mit, wenn sie `native` ist oder von einer solchen abhängt; neue Art von Programmfehler `NativeError`.
- [E] Threads als Meilenstein M11 (beschlossen am 27.11.2026; die Regeln folgen in einem eigenen Kapitel der Spezifikation):
  - Zwei Arten, einen Thread zu starten: `Thread::spawn(own lambda)` liefert ein `own Thread<T>`, dessen `join()` das Ergebnis als `own T` zurückgibt; ein Bereich startet Threads, die Daten des umgebenden Blocks lesend leihen dürfen, und endet erst, wenn alle seine Threads geendet haben. Was in einen anderen Thread gelangt, ist ein `own`-Wert oder eine lesende Leihe, deren Baum keine `shared`- oder `weak`-Referenzen enthält (R-12.12); Strings bekommen einen atomaren Zähler.
  - Threads tauschen Daten nur über Kanäle: `Channel<T>` mit `send(own T)` und `receive()`; Werte wandern per `own`. Es gibt keinen geteilten veränderlichen Zustand, keinen Mutex und keine atomaren Werte; jedes Objekt gehört weiter genau einem Thread. Aufgehoben durch M25 (2.12.2026, siehe unten).
  - Beide Compiler führen echte Threads des Betriebssystems aus; der Interpreter `cresc` bleibt die Referenz (R-12.3) und wird dafür threadfest. Konformitätstests prüfen nur, was die Sprache festlegt (Reihenfolge innerhalb eines Kanals, Ergebnisse nach `join`), nicht die Verzahnung.
  - Eine Ausnahme, die einen Thread verlässt, beendet ihn; `join()` wirft sie im wartenden Thread erneut. Ein Programmfehler beendet wie bisher das ganze Programm.
- [E] V-16.1 bis V-16.11 (Kapitel 16, angenommen am 27.11.2026): `Thread` ohne und `Task<T>` mit Ergebnis, weil `void` kein Typargument ist; `spawnWith(input, body)` für veränderliche Arbeitsdaten; Kanäle als Tupel aus `Sender<T>` und `Receiver<T>` mit innerer Synchronisation, Schließen durch Freigabe, `send` liefert `bool`, `receive` liefert `T?`; eingebaute Einschränkung `Transferable`; jede Ausnahmeklasse muss übertragbar sein; neue Art von Programmfehler `ThreadError`, auch für eine erkannte Verklemmung; mehrere erlaubte Verhalten mit Threads, geordnet nur durch Start, `join`, Bereichsende und Kanäle; ein Programmfehler bricht alle anderen Threads an ihrer nächsten Abbruchstelle ab, und jeder Thread wird abgewickelt, bevor das Programm endet; `Thread::sleep`; `Scope.spawn` ohne Handle.
- [E] Thread-Pools als Meilenstein M12 (beschlossen am 28.11.2026; die Regeln ergänzen Kapitel 16):
  - `ThreadPool::open(i64 n)` liefert ein `own ThreadPool` mit höchstens `n` Arbeitsthreads (`n < 1` ist ein `ThreadError`). `start(own lambda)` und `submit(own lambda)` nehmen Aufgaben an und prüfen ihr Lambda wie `Thread::spawn` (R-16.9). `submit` liefert ein gewöhnliches `own Task<T>`, für das `join`, das erneute Werfen einer Ausnahme und R-16.4 unverändert gelten; ein Task darf seinen Pool überdauern. `wait()` wartet auf alle angenommenen Aufgaben; die Freigabe des Pools wartet ebenso und beendet dann seine Arbeitsthreads. Es gibt keinen globalen Pool und kein Verwerfen angenommener Aufgaben.
  - Begrenzte Bereiche: `Thread::scope(n, lambda)` führt höchstens `n` Threads des Bereichs gleichzeitig aus; die lesenden Leihen aus R-16.12 gelten unverändert, ein Bereich hat weiter kein Handle.
  - Verklemmung: Eine Aufgabe in der Warteschlange zählt bei R-16.19 als Thread, der nicht weitermachen kann, solange alle Arbeitsthreads ihres Pools oder Bereichs belegt sind. Warten diese alle, ist das ein `ThreadError`; der Pool wächst nicht von selbst.
  - `Thread::cores()` liefert die Zahl der Prozessorkerne, mindestens 1.
  - `crescc` führt `Thread::spawn` und Bereiche intern mit wiederverwendeten Arbeitsthreads aus (leichte Threads nach R-16.23); das ändert nur die Leistung.
- [E] Auswahl, Zeitgrenzen und nebenläufige Prozesse als Meilenstein M14 (beschlossen am 28.11.2026; die Regeln ergänzen Kapitel 16 und den Abschnitt `cres.process` im Kapitel Standardbibliothek):
  - Zeitgrenzen über `cres.time.Duration`: `Receiver.tryReceive()` und `receiveWithin(d)` liefern `T?`; nach `null` sagt `isClosed()`, ob der Kanal leer und jeder Sender freigegeben ist. Das ist endgültig, weil jeder Kanal genau einen Empfänger hat (V-16.3); einen eigenen Ergebnistyp gibt es nicht. `Thread`, `Task` und `ThreadPool` erhalten `waitWithin(d)`, das liefert, ob alles geendet hat; `Thread::sleep(Duration)` ergänzt `sleep(i64)`. Warten mit Zeitgrenze zählt bei R-16.19 nicht als Warten; Programme, deren Ausgabe vom Ablauf einer Zeitgrenze abhängt, haben mehrere erlaubte Verhalten (V-16.8).
  - Auswahl ohne neue Syntax: `Select` in `cres.sync`. `add(r)` meldet einen geliehenen Empfänger an und liefert seinen Index; `wait()` liefert den Index eines bereiten Empfängers (ein Wert liegt an oder der Kanal ist geschlossen), `waitWithin(d)` dasselbe als `i64?` mit `null` nach Ablauf. Danach nimmt `tryReceive()` den Wert ohne Wettlauf, weil niemand sonst aus diesem Kanal empfängt. Welcher von mehreren bereiten Empfängern gemeldet wird, ist nicht festgelegt. `Select.wait()` ohne Zeitgrenze zählt bei R-16.19 als Warten.
  - Nebenläufige Prozesse: `Process::start(program, args, workDir)` liefert ein `own Child`, dessen Standardeingabe (Text schreiben) sowie Standard- und Fehlerausgabe (Text zeilenweise lesen wie `TextReader`) sich als eigene `own`-Enden herausnehmen und an andere Threads übergeben lassen, damit beide Ausgaben gleichzeitig gelesen werden können. `wait()` liefert den Exit-Code, `waitWithin(d)` ihn als `i32?`, `kill()` beendet den Prozess. Die Freigabe eines laufenden `Child` schließt seine Standardeingabe und wartet auf sein Ende wie die Freigabe eines Thread-Handles (R-16.4); wer nicht warten will, ruft vorher `kill()`. Programm, Argumente, Arbeitsverzeichnis, Exit-Code und Fehler beim Start wie bei `run` (R-13.43). Warten auf einen Prozess und Lesen aus seinen Ausgaben zählen bei R-16.19 nicht als Warten, wie das Lesen von Eingabe.
  - Beide Compiler führen das aus: Der Interpreter `cresc` bleibt die Referenz (R-12.3) und lässt beim Warten mit Zeitgrenze, in `Select.wait()` und beim Lesen aus einem Prozess andere Threads laufen; `crescc` wartet auf Bedingungsvariablen mit Zeitgrenze und liest die Ströme über die Pipes des Systems.
- [E] V-16.16 bis V-16.22 (Kapitel 16, angenommen am 28.11.2026): Zeitgrenzen als geliehenes `Duration` auf der monotonen Uhr, null oder negativ heißt nur prüfen; kein eigener Ergebnistyp, `isClosed()` unterscheidet „geschlossen“ von „nichts da“; `waitWithin` an Handles verbraucht nichts und wirft nicht, an Pools wirkt es bei `true` wie `wait()`; Warten mit Zeitgrenze, auf Prozesse und an ihren Enden zählt nicht als Verklemmung; `Select.add` leiht den Empfänger nur für den Aufruf und merkt sich den Kanal, weil Borrows nie in Feldern stehen; Bereitschaft bleibt bis zum Empfang, welcher bereite Kanal gemeldet wird, ist nicht festgelegt; ein Kanal ohne Empfänger ist nie bereit.
- [E] Netzwerk mit `cres.net` als Meilenstein M15 (beschlossen am 28.11.2026; die Regeln folgen als neuer Abschnitt 25 im Kapitel Standardbibliothek):
  - Umfang: TCP, UDP und Namensauflösung über IPv4 und IPv6, blockierend; nebenläufige Verbindungen laufen in eigenen Threads nach Kapitel 16. Keine neue Syntax, kein geteilter veränderlicher Zustand.
  - Adressen: `IpAddress` als Wert mit `parse`, `toString`, `isV4` und `isLoopback`; `SocketAddress` aus Adresse und Port. `Dns::resolve(host)` liefert `IpAddress[]` in der Reihenfolge des Systems; ein Name ohne Adresse ist eine `NetException`.
  - TCP: `TcpStream::connect(host, port)` und `connectWithin(host, port, d)` probieren die Adressen der Reihe nach und liefern ein `own TcpStream`. Wie beim `Child` (R-13.64) lassen sich Lese- und Schreibende mit `takeReader()` und `takeWriter()` als eigene `own`-Werte herausnehmen und an verschiedene Threads geben, damit Senden und Empfangen gleichzeitig laufen. Gelesen und geschrieben werden Bytes und Text als UTF-8, Text auch zeilenweise wie mit `TextReader`. Lesen mit Zeitgrenze (`readWithin`, `readLineWithin`) liefert `null` nach Ablauf; danach sagt `atEnd()`, ob die Gegenseite fertig ist, wie `isClosed()` am `Receiver`. `shutdownWrite()` oder die Freigabe des Schreibendes meldet der Gegenseite das Ende; die Freigabe des letzten Teils schließt die Verbindung.
  - Server: `TcpListener::bind(host, port)`, Port 0 wählt einen freien Port, den `localAddress()` nennt; `accept()` liefert ein `own TcpStream`, `acceptWithin(d)` ein `TcpStream?`; `peerAddress()` nennt die Gegenseite.
  - UDP: `UdpSocket::bind(host, port)`, `sendTo(SocketAddress, Slice<byte>)`, `receive()` liefert ein `own Datagram` mit Daten und Absender, `receiveWithin(d)` ein `Datagram?`. Ein Datagramm hat höchstens 65.507 Bytes; Verlust, Verdopplung und Reihenfolge wie im Netz, Programme, deren Ausgabe davon abhängt, haben mehrere erlaubte Verhalten (V-16.8).
  - Fehler: `NetException` ist eine `IOException`; `path` trägt das Ziel als `host:port`, der Wortlaut ist nicht festgelegt (V-13.12).
  - `TcpStream`, seine Enden, `TcpListener` und `UdpSocket` lassen sich weder mit `new` erzeugen noch kopieren, sind übertragbar (R-16.7) und intern synchronisiert wie die Enden eines `Child` (R-13.62). Warten in `connect`, `accept`, beim Lesen und in `receive` zählt bei R-16.19 nicht als Warten, wie das Lesen von Eingabe.
  - Beide Compiler führen das aus: `cresc` bleibt die Referenz (R-12.3), baut auf `std::net` und gibt beim Warten den Interpreter für andere Threads frei; `crescc` nutzt in `cres_rt.c` Winsock 2 unter Windows (Start beim ersten Gebrauch) und BSD-Sockets unter POSIX, Namensauflösung über `getaddrinfo`, Zeitgrenzen über `poll` bzw. `WSAPoll`. Eingebaut sind nur Sockets, Auflösung sowie Lesen und Schreiben von Bytes mit Frist; Zeilen, UTF-8 und das Lesen von Adressen sind Cres-Quelltext.
- [E] HTTPS und `cres.http` als Meilenstein M18 (beschlossen am 29.11.2026; die Regeln folgen als neue Abschnitte 26 und 27 im Kapitel Standardbibliothek):
  - TLS: `cres.tls` mit `Tls::connect(host, port, config)` und `connectWithin(host, port, config, d)`, die ein `own TcpStream` liefern, über TCP, TLS 1.2 oder neuer. Der Client prüft Zertifikatskette und Hostnamen gegen den Zertifikatsspeicher des Systems; `TlsConfig.trust(pem)` nimmt zusätzlich Zertifizierungsstellen als PEM-Text an. Die Prüfung lässt sich nicht abschalten. Server: `TlsListener::bind(host, port, config)` mit Zertifikat und Schlüssel als PEM (`TlsConfig::server(certPem, keyPem)`), `accept()` und `acceptWithin(d)` wie bei `TcpListener`; der Handshake läuft in `accept`. Lesen, Schreiben, herausnehmbare Enden, `shutdownWrite()` und Zeitgrenzen wie bei `TcpStream`.
  - Fehler: Handshake, Prüfung und gestörte Verbindungen ergeben eine `TlsException`, eine `NetException`; `path` trägt das Ziel als `host:port`, der Wortlaut ist nicht festgelegt (V-13.12).
  - HTTP: `cres.http` mit `Url` (`parse`, Schemata `http` und `https`), `Headers` (Namen ohne Rücksicht auf Groß- und Kleinschreibung, Reihenfolge bleibt, Namen dürfen mehrfach vorkommen), `Request` und `Response` mit Methode bzw. Status, Kopfzeilen und Body als Bytes oder als Text in UTF-8. `HttpClient` mit `get(url)` und `send(own Request)`, Zeitgrenzen für Verbindung und Antwort, höchstens 5 Weiterleitungen und keine von `https` auf `http`; beim Lesen `Content-Length` und `chunked`. Ein Status ab 400 ist keine Exception; Netzfehler, eine abgelaufene Zeitgrenze und fehlerhafte Antworten ergeben eine `HttpException`, eine `NetException`.
  - Server: `HttpServer` über einen `TcpListener` oder `TlsListener`; ein Handler-Lambda bekommt die `Request` geliehen und liefert ein `own Response`; `accept()` liefert eine übertragbare `HttpConnection`, sodass eine Verbindung nach Kapitel 16 in einem eigenen Thread beantwortet werden kann. Eine Exception im Handler wird zur Antwort 500, der Server läuft weiter. HTTP/1.1 mit `Connection: close`.
  - Nicht in M18: HTTP/2, Keep-Alive, Kompression, Cookies, Proxies, Client-Zertifikate, ALPN.
  - Beide Compiler führen das aus: `cresc` bleibt die Referenz (R-12.3) und nutzt `native-tls` (SChannel unter Windows, OpenSSL unter Linux); `crescc` nutzt in `cres_tls.h` SChannel unter Windows und unter Linux OpenSSL 3, das erst beim ersten Gebrauch geladen wird (`dlopen` von `libssl.so.3`). So braucht das Bauen aus dem Startpunkt weiter nur einen C-Compiler, und nur Programme, die TLS wirklich nutzen, brauchen die Bibliothek. Eingebaut sind nur Handshake, Prüfung sowie Lesen und Schreiben verschlüsselter Bytes; `cres.http` ist Cres-Quelltext.
- [E] Geteilter Zustand als Meilenstein M25 (beschlossen am 2.12.2026; die Regeln ergänzen Kapitel 16), hebt den Ausschluss aus M11 auf:
  - `Mutex<T>` und `RwLock<T>` mit übertragbarem `T` besitzen ihren Wert; Code darauf läuft nur in dem Thread, der die Sperre hält. Zugriff nur über ein Lambda, das den Wert für die Dauer des Aufrufs leiht (`lock`, `lockWhen` als Ersatz für Bedingungsvariablen, `lockWhenWithin`, `read`, `write`); die Sperre wird nie als Objekt herausgegeben. Damit braucht es keine neue Form von Leihe und keine neue Syntax.
  - `AtomicI64` und `AtomicBool` mit `load`, `store`, `add` (mit Überlaufprüfung), `swap` und `compareSet`, nur sequenziell konsistent.
  - Alle vier sind innen synchronisierte, übertragbare Handles wie `Sender`; `clone()` liefert ein weiteres Handle auf denselben Zustand.
  - Erneutes Anfordern einer gehaltenen Sperre ist ein `ThreadError`; das Warten auf eine Sperre zählt bei der Verklemmungsregel R-16.19. Eine Ausnahme im Rumpf gibt die Sperre frei, ohne sie zu vergiften.

## 13. Quelldateien und Projektstruktur

- [E] Nur Sourcedateien. `package my.pkg;` am Dateianfang.
- [E] Paketnamen dürfen keine Schlüsselwörter enthalten (`package my.package;` ist ein Fehler).
- [E] Optionale `using`-Anweisungen, um Klassen ohne vollständig qualifizierten Namen zu verwenden.
- [E] Der Paketname muss dem Verzeichnis relativ zum Quellordner entsprechen: `src/my/pkg/Foo.cres` enthält `package my.pkg;`.
- [E] Projektdatei `cres.yaml` im Projektverzeichnis mit den Einträgen `name`, `version`, `type` (`executable` oder `library`), `main` (nur bei Programmen: Sourcedatei mit `main`), `sources` (Quellordner), `dependencies` und `symbols` (eigene Symbole je Modus).
- [E] Abhängigkeiten werden in `dependencies` eingetragen: lokal mit `name` und `path`, aus dem zentralen Verzeichnis mit `name` und `version` (Abschnitt 13b).
- [E] Die Pakete einer Bibliothek beginnen mit ihrem Namen (`mathlib.geometry`). So können zwei Bibliotheken nie dasselbe Paket enthalten.
- [E] Nur direkt eingetragene Abhängigkeiten sind verwendbar. Typen aus den Abhängigkeiten einer Bibliothek kann ein Projekt nur nutzen, wenn es diese selbst einträgt.
- [E] Bibliotheken werden in der Zwischenrepräsentation ausgeliefert, die Debug- und Releasemodus gemeinsam nutzen. Nur so kann der Release-Compiler generische Typen einer Bibliothek für neue Typargumente erzeugen.
- [E] Präzisierung (21.11.2026): Weil `#if` vor dem Parsen aufgelöst wird, hängt die Zwischenrepräsentation von Modus und Betriebssystem ab. Eine Bibliothek wird deshalb als Quelltext veröffentlicht; die Zwischenrepräsentation wird daraus je Kombination gebaut (Abschnitt 13b). Der Compiler hat damit für generische Typen immer die Zwischenrepräsentation zur Verfügung.
- [E] Bedingte Kompilierung über Zeilen, die mit `#` beginnen: `#if debug`, `#else`, `#endif`. Inaktive Zweige werden beim Parsen übersprungen, also weder syntaktisch noch semantisch geprüft.
- [E] Zusätzlich `#elif`; Bedingungen mit `!`, `&&`, `||` und Klammern, z. B. `#if debug && !windows`.
- [E] Vordefinierte Symbole: genau eines von `debug` oder `release`, dazu das Betriebssystem (`windows`, `linux`, `macos`). Eigene Symbole nur in der Projektdatei, nicht im Code; es gibt kein `#define`.

## 13a. Export

- [E] `export` vor `class`, `mixin` oder `enum` macht einen Typ in anderen Projekten nutzbar. Ohne `export` ist ein Typ nur im eigenen Projekt sichtbar.
- [E] Member werden nicht einzeln exportiert. In einem anderen Projekt sichtbar ist ein Member, wenn sein Typ exportiert und der Member `public` ist; für Unterklassen in anderen Projekten zusätzlich `protected`.
- [E] Öffentliche Member exportierter Typen dürfen in ihrer Signatur nur exportierte Typen verwenden; sonst meldet der Compiler einen Fehler.

## 13b. Zentrales Verzeichnis für Bibliotheken

Entschieden am 21.11.2026. Punkte mit [A] stammen aus dem Vorschlag und wurden ohne Einwand übernommen.

- [E] Namen mit Besitzer: Eine Bibliothek im Verzeichnis heißt `besitzer.name` (`acme.json`); der Besitzer ist ein Benutzer- oder Organisationskonto. Die Pakete der Bibliothek beginnen mit diesem Namen (`acme.json.parser`). Besitzer- und Bibliotheksnamen dürfen keine Schlüsselwörter enthalten.
- [E] Versionsauflösung nach Minimal Version Selection (wie Go): Jede Abhängigkeit nennt eine Mindestversion; für jede Bibliothek wird die höchste genannte Mindestversion genommen. Pro Programm gibt es jede Bibliothek nur in einer Version; verlangen Abhängigkeiten verschiedene Hauptversionen, ist das ein Fehler. Zwei Hauptversionen nebeneinander gibt es nur unter verschiedenen Namen (`acme.json2`).
- [E] Veröffentlicht wird Quelltext. Das Verzeichnis baut daraus reproduzierbar die Zwischenrepräsentation für die sechs Standardkombinationen (`debug`/`release` × `windows`/`linux`/`macos`). Der Compiler lädt die passende Variante; bei eigenen Symbolen oder fehlender Variante baut er sie selbst.
- [A] Versionen folgen Semantic Versioning. `cres publish` vergleicht die exportierte Schnittstelle (exportierte Typen mit ihren `public`- und `protected`-Membern) mit der Vorversion; entfernte oder geänderte Teile verlangen eine neue Hauptversion, neue Teile eine neue Nebenversion. Sonst lehnt das Verzeichnis die Veröffentlichung ab.
- [A] Sperrdatei `cres.lock` mit exakter Version und Prüfsumme jeder Bibliothek. Ein öffentliches Protokoll aller veröffentlichten Prüfsummen macht nachträgliches Austauschen erkennbar.
- [A] Veröffentlichte Versionen sind unveränderlich; statt zu löschen, werden sie als zurückgezogen markiert. Bestehende Sperrdateien bauen weiter.
- [A] Eintrag in `cres.yaml`: `dependencies` mit `name` und `version` (Mindestversion) oder `path`; optional `registry` für ein eigenes oder gespiegeltes Verzeichnis.
- [A] Nicht in Version 1: optionale Funktionen einer Bibliothek (wie `features` in Cargo), mehrere Versionen derselben Bibliothek in einem Programm, Skripte, die beim Bauen laufen.
- [E] Die Standardbibliothek steht unter dem reservierten Besitzer `cres` (`cres.collections`, `cres.io`); niemand sonst kann unter `cres` veröffentlichen. Ihr Umfang folgt in Kapitel 13.
- [E] Das Verzeichnis im Netz (beschlossen am 29.11.2026, Meilenstein M18; die Regeln folgen als Abschnitt 5b in Kapitel 11):
  - `registry` in `cres.yaml` und `CRES_REGISTRY` nehmen außer einem Ordner auch eine URL an: `https` immer, `http` nur für eine Adresse auf dem eigenen Rechner.
  - `crescc registry serve <ordner>` stellt ein Verzeichnis im Dateisystem (R-11.26) lesend über HTTPS (oder HTTP auf Loopback) bereit, mit Port, Zertifikat und Schlüssel als Optionen. Veröffentlicht und zurückgezogen wird weiter mit `crescc publish` und `withdraw` auf dem Rechner des Verzeichnisses; Konten und Veröffentlichen über das Netz gibt es in M18 nicht.
  - Protokoll unter `/v1/`: die Versionen einer Bibliothek mit Marke für zurückgezogene, ein Manifest je Version mit Pfad und SHA-256 jeder Datei, die einzelnen Dateien und das Protokoll der Prüfsummen.
  - Das öffentliche Protokoll der Prüfsummen ist eine Folge von Einträgen (laufende Nummer, Bibliothek, Version, Prüfsumme der Bibliothek, Hash des vorigen Eintrags). `publish` und `withdraw` hängen an, nichts wird geändert. Der Client merkt sich den letzten gesehenen Eintrag und lehnt ein Protokoll ab, das nicht mit dem bekannten beginnt.
  - Geladene Bibliotheken liegen in einem Cache (`CRES_CACHE`, sonst ein Ordner im Benutzerverzeichnis). Eine Bibliothek wird erst nach der Prüfung gegen Manifest, Protokoll und `cres.lock` verwendet. Liegt alles Gesperrte im Cache, baut der Compiler ohne Netz.
  - Nicht in M18: Signaturen, vorgebaute Zwischenrepräsentationen, Spiegel und die Verbindung mehrerer Verzeichnisse.

## 14. Variablen und Konstanten

- [E] `const` kennzeichnet Konstanten.
- [E] Typinferenz mit `var`: Der Typ ergibt sich aus dem Initialisierungsausdruck.
- [E] Pro Deklaration genau eine Variable; `i32 a, b;` gibt es nicht. Mehrere Variablen auf einmal werden nur per Tupel-Deklaration eingeführt: `(i32 a, string b) = f();`
- [E] Im `for`-Kopf ist auch eine Tupel-Deklaration erlaubt: `for ((i32 i, i32 j) = (0, n); i < j; i++, j--) { ... }`
- [E] Lokale `const`-Variablen dürfen zur Laufzeit berechnet werden, aber nicht neu zugewiesen werden.
- [E] `const` gilt tief: Auf einem `const`-Objekt dürfen keine `mut`-Methoden aufgerufen werden.
- [E] `const`-Felder werden nur im Konstruktor gesetzt. `static const` verlangt einen Wert, der zur Compilezeit feststeht.
- [E] Parameter tragen kein `const`; ohne `mut` sind sie ohnehin nur lesbar.
- [E] Sichere Initialisierung: Lokale Variablen müssen vor dem ersten Lesen auf jedem Weg zugewiesen sein; es gibt keine Standardwerte. Nullbare Felder ohne Initialisierer sind `null`; alle anderen setzt der Konstruktor.

## 15. Eingebaute Funktionen und Standardbibliothek

- [E] `assert` wird in beiden Modi geprüft und wirft bei `false` (Abschnitt 19).
- [E] Eingebaute Funktionen in Version 1: `print(string)` und `assert(bool, string)`, dazu `replace` und `take` für Felder (Abschnitt 17, V-3) und `same(a, b)` für die Identität von Objekten (Abschnitt 8) und `fail(text)` für einen bewussten Programmfehler (Abschnitt 22).
- [E] Umfang der Standardbibliothek: erster Schnitt, der für einen selbstübersetzenden Compiler reicht (Abschnitt 24).

## 16. Befunde aus dem Grammatiktest

Die Grammatik liegt als „Cres.g4“ vor und ist getestet. Beim Umsetzen wurden folgende Punkte festgelegt und anschließend bestätigt:

- [E] Lambdas stehen auf Ausdrucksebene. Der Rumpf reicht bis zum Ende des umgebenden Ausdrucks; als Operand oder für einen direkten Aufruf muss ein Lambda geklammert werden. Ohne diese Regel ist `(i32 x) => x + 1` mehrdeutig.
- [E] Case-Marken sind Literale, Konstanten- oder Variantennamen und Varianten mit Bindungen (`case Circle(r):`, qualifiziert `case Shape::Circle(r):`), keine beliebigen Ausdrücke. Sonst wäre `Circle(r)` zugleich Aufruf und Muster.
- [E] Schiebeoperatoren bestehen aus zwei Tokens, damit `List<List<i32>>` lesbar ist. Nebenwirkung: `a > > b` mit Leerzeichen wird akzeptiert.
- [E] Links von `=` steht nur ein Name, Feld-, Indexzugriff oder Tupel.

Befunde aus dem Test, inzwischen entschieden:

- [E] Schlüsselwörter in Paketnamen sind verboten (siehe Abschnitt 13).
- [E] Die Kopie wird mit `copy(a)` aufgerufen (siehe Abschnitt 8).
- [E] `List<Foo>::create()` ist erlaubt (siehe Abschnitt 10; ursprünglich mit `.`, seit 20.11.2026 mit `::`).
- [E] Alle Schlüsselwörter bleiben reserviert, auch `shared`, `weak`, `own`, `base` und `cast`. Einzige Ausnahme ist `main`.

## 17. Festlegungen aus dem Ownership-Kernkalkül

Beim Ausarbeiten von Kapitel 5 („Cres Ownership-Kernkalkül“) sind folgende Punkte aufgetaucht und am 18.11.2026 entschieden worden. Begründungen stehen dort in Abschnitt 2.

- [E] V-1: `shared`-Objekte sind veränderbar. Die Exklusivität wird für sie zur Laufzeit geprüft; ein Konflikt wirft `BorrowError`, in beiden Modi.
- [E] V-2: Zugriffe gehen nie direkt durch ein `shared`- oder `weak`-Feld; der Compiler legt dafür eine lokale Hilfsvariable an. Im Quelltext schreibt man weiterhin `this.next.name()`.
- [E] V-3: Aus Feldern wird nicht herausbewegt. Dafür gibt es zwei eingebaute Funktionen: `replace(mut x.f, neu)` setzt den neuen Wert und liefert den alten; `take(mut x.f)` gibt es nur für nullbare Felder, setzt das Feld auf `null` und liefert den alten Wert.
- [E] V-4 (geändert am 21.11.2026): Methoden dürfen Borrows zurückgeben, die von `this` ausgehen (`ref V get(K k)`, veränderbar `ref mut V at(K k) mut` mit `return mut …;`). An der Aufrufstelle gilt der Borrow als Loan auf den Empfänger bis zum Ende der Anweisung oder, mit `ref` gebunden, bis zum Blockende. Borrows auf Parameter zurückzugeben bleibt verboten. Kernkalkül R-5.23, R-5.24; im FCres-Modell geprüft.
- [E] V-5: Ein Move in nur einem `if`-Zweig ist erlaubt; danach gilt die Variable als verschoben, freigegeben wird per Drop-Flag.
- [E] V-6: `weak` entsteht nur aus `shared`; Zugriff über `w.lock()` mit Ergebnis `shared T?`.
- [E] V-7: Freigabereihenfolge: lokale Variablen rückwärts; bei Objekten erst Destruktor, dann Felder rückwärts, Basisklasse zuletzt.
- [E] V-8: Ein lesender Borrow schützt nur, was über `own`-Kanten erreichbar ist; über `shared` erreichte Objekte bleiben veränderbar (mit Laufzeitprüfung nach V-1).
- [E] V-9: `shared`-Werte werden bei Zuweisung und Übergabe implizit kopiert (Zähler + 1). Aus `own` wird `shared` nur bei ausdrücklichem `shared`-Ziel (Variable, Feld oder Parameter); aus `shared` wird nie `own`, dafür gibt es `copy(s)`.
- [E] V-10: Im Konstruktor müssen alle Felder gesetzt sein, bevor `this` anders als zum Setzen von Feldern verwendet wird.
- [E] V-11: Eine Exception, die einen Destruktor verlässt, beendet das Programm.
- [E] Benannte lokale Borrows (20.11.2026): `ref Foo f = list[0];` leiht lesend, `ref mut Foo g = mut x.child;` veränderbar; das `mut` steht wie bei Parametern und Aufrufen vor Typ und Initialisierer. Der Borrow gilt bis zum Ende des umgebenden Blocks, wie bei lokalen Slices. Der Initialisierer muss ein Ort sein (Variable, Feld- oder Indexzugriff). `ref` gibt es nur bei lokalen Variablen, nicht an Feldern, Parametern, im `for`-Kopf, mit Besitzform oder mit `var`. `ref` ist ein reserviertes Wort.

## 18. Festlegungen aus Kapitel 4 (Typen)

Beim Ausformulieren von Kapitel 4 („Cres Typen“) mussten kleinere Punkte zusätzlich festgelegt werden; sie sind am 20.11.2026 entschieden worden. Einzelheiten stehen dort in Abschnitt 0.

- [E] V-4.0: `i32 + ui32` hat den gemeinsamen Typ `i64` und ist kein Fehler (Korrektur des ursprünglichen Beispiels); Fehler nur ohne gemeinsamen Typ (`i64 + ui64`).
- [E] V-4.1: `char` hat Vergleiche, keine Arithmetik; `cast<char>(n)` mit ungültigem Skalarwert wirft in beiden Modi.
- [E] V-4.2: Schiebeweite außerhalb des Bereichs: Exception im Debug, modulo Bitbreite im Release; `>>` arithmetisch bei vorzeichenbehafteten Typen.
- [E] V-4.3: Bitoperatoren nur für Ganzzahlen und `byte`; `bool` hat nur `!`, `&&`, `||`, `==`, `!=`.
- [E] V-4.4: Strings unveränderlich; `+` nur zwischen Strings; `==` nach Inhalt, `<` lexikografisch nach Skalarwerten.
- [E] V-4.5: Gleichheit über das generische Mixin `Equatable<T>` mit `bool equals(T other)`; primitive Typen, `string` und Enums ohne Daten sind von selbst `Equatable`.
- [E] V-4.6: `as` verlangt einen echten Untertyp; Ergebnis ist ein Borrow `C?` oder bei `shared`-Ziel `shared C?`; kein Downcast mit Besitzübergabe.
- [E] V-4.7: Enum-Varianten ohne Wert: vorheriger Wert + 1, die erste 0.
- [E] V-4.8: Tupel, Arrays und Funktionstypen haben kein `==`; Tupel-Literale übernehmen Elementtypen aus dem Kontext. Geändert am 12.12.2026 (M50): Tupel haben `==`, `<` und `hash`, wenn ihre Elemente es erlauben (R-4.50), einen Elementzugriff `t.0` als lesenden Ort (R-4.49) und zerlegende Lambda-Parameter (R-10.19).
- [E] V-4.9: Keine automatische Umwandlung zwischen `T[N]` und `T[]`; Arraygröße ≥ 0.
- [E] V-4.10: Umwandlung zu Gleitkomma rundet zum nächsten Wert und wirft nie.
- [E] V-4.11: `null` braucht einen nullbaren Kontext (`var x = null;` ist ein Fehler); kein `T??`, kein `void?`.
- [E] R-4.16 und R-4.7 (präzisiert am 14.12.2026, Prüfbericht vom 14.12.2026): Die Schiebeweite hat den Kontext `i32`; ein Literal dort muss in `i32` passen, eine Schiebeweite mit eigenem Typ behält ihn. Vorher stand „kein Kontext“, wonach `a << 2147483648` mit einer Schiebeweite vom Typ `i64` gültig gewesen wäre; alle drei Implementierungen lehnten es schon ab. Kein Programm ändert sich.
- [E] R-4.16 und R-4.14 (präzisiert am 14.12.2026, Prüfbericht): `<<` füllt mit Nullen auf und verwirft herausgeschobene Bits in beiden Modi; das ist kein Überlauf nach R-4.14 (`i8 a = 64; a << 1` ist −128). Grund: Schieben arbeitet auf dem Bitmuster, Debug- und Releasemodus bleiben gleich, und `cres.random` setzt das schon voraus. So verhielten sich alle drei Implementierungen.
- [E] R-4.15 (präzisiert am 14.12.2026, Prüfbericht): `%` auf Gleitkommazahlen ist der Rest der zur Null gerundeten Division (`fmod`), mit dem Vorzeichen des linken Operanden wie bei Ganzzahlen, und wirft nie; `a % 0.0` ist NaN. Der Verweis auf IEEE 754 allein hätte dessen `remainder` bedeutet (`7.0 % 4.0` wäre −1), und der Satz über `%` durch 0 nannte den Typ nicht. So verhielten sich alle drei Implementierungen, wie C, Java, C# und Rust.

## 19. Festlegungen aus Kapitel 6 (Null-Sicherheit)

Entschieden am 20.11.2026; Einzelheiten in „Cres Null-Sicherheit“.

- [E] Volle Flussanalyse für die Verengung: rechte Seite von `&&` und `||`, `!`, `? :`, `else`-Zweige, `while`- und `for`-Bedingungen und jeder Zweig, der nicht normal endet (`return`, `throw`, `break`, `continue`).
- [E] `assert(c, text)` ist in beiden Modi aktiv und verengt danach wie eine erfüllte Bedingung.
- [E] `x == null` und `x != null` mit nicht nullbarem `x` sind Fehler; ebenso `?.` und `??` auf nicht nullbaren Werten.
- [E] Ein generisches `T?` fällt mit `T` zusammen, wenn `T` selbst nullbar ist (`T = Foo?` ergibt `T? = Foo?`).
- [E] Eine Verengung endet mit der nächsten Zuweisung an die Variable; danach gilt der Typ des neuen Werts. Nach einem `if` ohne Ausstieg gilt die Schnittmenge beider Wege.
- [E] Nullbare Felder werden zum Prüfen geholt: `own`-Felder mit `ref` (oder herausgenommen mit `take`), `shared`-Felder per Kopie. Array-Elemente werden nie verengt, sondern ebenfalls mit `ref` geholt.
- [E] `x?.m()` hat den Typ `R?`; bei `void` nur als Anweisung. Bei `null` wird der Rest der Kette übersprungen. `a ?? b` ist `T`, wenn `b` nicht nullbar ist, sonst `T?`; `b` wird nur bei `null` ausgewertet.
- [E] Kein `??=` in Version 1.
- [E] `this`, Ergebnisse von `new`, Literale außer `null` und Parameter ohne `?` sind nie `null`.
- [E] (16.12.2026, V-6.2) Weist ein Lambda einer erfassten Variable einen nullbaren Wert zu, endet ihre Verengung außen ab der Stelle des Lambdas, auch im selben Ausdruck, und in seinem Rumpf schon am Anfang, weil es mehrmals laufen kann. Ein Ziel oder Behälter, der nach dem Wert bzw. Index neu bestimmt wird (R-8.4), darf nicht unter einer Variable liegen, deren Verengung so endet. Verworfen: jede solche Zuweisung abzulehnen, und das Ende der Verengung erst beim Aufruf, dem das Lambda übergeben wird.

## 20. Festlegungen aus Kapitel 7 (Klassen, Mixins, Typ-Parameter)

Entschieden am 21.11.2026; Einzelheiten in „Cres Klassen und Generics“.

- [E] Methoden und Konstruktoren dürfen überladen werden. Varianten dürfen sich nicht nur im Rückgabetyp oder nur in Besitz- und Borrow-Markierungen unterscheiden; eine statische und eine Instanzmethode dürfen nicht gleich heißen.
- [E] Auflösung nach Rangfolge pro Argument: genau gleicher Typ, dann Literal- und Zahlanpassung, dann Upcast, dann `T` → `T?`. Gewählt wird die Variante, die nirgends schlechter und mindestens einmal besser ist; nicht-generische Varianten schlagen generische; sonst Mehrdeutigkeitsfehler.
- [E] Zusatzregel (beim Ausformulieren ergänzt, am 21.11.2026 angenommen): Bei gleichem Rang gewinnt der speziellere Parametertyp (der sich automatisch in den anderen umwandeln lässt, z. B. `i32` vor `i64`, `Circle` vor `Shape`). Ohne sie wäre `f(x)` mit `x : i8` bei `f(i32)` und `f(i64)` mehrdeutig.
- [E] Ein Mixin-Konflikt wird gelöst, indem die Klasse die Methode selbst mit `override` definiert; `M::m()` ruft darin die Fassung des Mixins `M` auf, `base.m()` die der Basisklasse.
- [E] `copy` ist virtuell: `copy(a)` kopiert nach der tatsächlichen Klasse. Hat eine Klasse `copy`, muss jede Unterklasse ein eigenes `copy` haben; der Basisanteil wird mit dem `copy` der Basisklasse kopiert.
- [E] Member vor dem ersten Sichtbarkeits-Label sind `private`.
- [E] Hat eine Klasse keinen Konstruktor, gibt es einen parameterlosen, wenn jedes Feld einen Initialisierer hat oder nullbar ist.
- [E] `override` verlangt exakt gleiche Parametertypen, Besitzformen, `mut`-Modus und Rückgabetyp; die Sichtbarkeit darf nicht enger werden. Überschriebene Methoden bleiben virtuell; kein `sealed` in Version 1.
- [E] Mixins dürfen andere Mixins importieren. Sie haben keine statischen Methoden und keine Konstanten; alle Methoden sind `public`.
- [E] Generische Erzeugung über den Constraint `new()` wie in C#: `class Pool<T : new()>` erlaubt `new T()`; das Typargument braucht einen parameterlosen Konstruktor.
- [E] Virtuelle Aufrufe sind im Konstruktor erst nach vollständiger Initialisierung erlaubt und dann dynamisch; im Destruktor ebenfalls dynamisch.

## 21. Festlegungen aus Kapitel 8 (Anweisungen und Ausdrücke)

Entschieden am 21.11.2026; Einzelheiten in „Cres Anweisungen und Ausdrücke“.

- [E] Zuweisungen und Verbundzuweisungen sind nur Anweisungen (und im `for`-Kopf); `x = y = 0;` und `if ((x = f()) != null)` gibt es nicht. `++` und `--` dürfen in Ausdrücken stehen: `i++` liefert den alten, `++i` den neuen Wert.
- [E] Auswertung von links nach rechts; Empfänger vor Argumenten; bei Zuweisungen erst die Teile des Ziels, dann die rechte Seite.
- [E] `x op= e` bedeutet `x = x op e` mit einmaliger Auswertung von `x`; das Ergebnis muss automatisch in den Typ von `x` passen.
- [E] Methoden mit Rückgabetyp müssen auf jedem Weg mit `return` oder `throw` enden.
- [E] `switch` über Ganzzahlen, `char`, `string` und Enums; doppelte Marken sind Fehler; ohne `default` nur bei vollständigen Enums. Gebundene Daten sind Borrows.
- [E] `break` direkt in einem `case` beendet das `switch` (wie in C/Java); `continue` gilt immer der Schleife.
- [E] Typ von `c ? a : b`: gemeinsamer Zahltyp oder der Typ des Zweigs, in den der andere automatisch übergeht; keine Suche nach gemeinsamer Basisklasse.
- [E] `(a, b) = (b, a);` wertet erst die rechte Seite aus; Tauschen funktioniert.
- [E] `for (x : c)` läuft über Arrays, Vektoren, Slices, Strings und Klassen mit dem Bibliotheks-Mixin `Iterable<T>`.
- [E] Ein unbenutztes Ergebnis eines Aufrufs ist ein Fehler. Absichtliches Verwerfen: `discard list.pop();`. Methoden mit `nodiscard` können auch mit `discard` nicht verworfen werden.
- [E] Unerreichbarer Code erzeugt eine Warnung; damit kennt die Spezifikation neben Fehlern auch Warnungen.
- [E] Keine Sprungmarken (`break outer;`) und keine Bereiche auf Strings in Version 1.
- [E] V-8.1: Lokale Variablen dürfen andere lokale Variablen und Parameter nicht verdecken; Felder schon (beim Ausformulieren ergänzt, am 21.11.2026 angenommen).
- [E] V-8.2: `nodiscard` gehört zur Signatur und muss beim Überschreiben und beim Erfüllen einer Anforderung übernommen werden; an `void`-Methoden ist es ein Fehler (beim Ausformulieren ergänzt, am 21.11.2026 angenommen).
- [E] R-8.4 (präzisiert am 14.12.2026, Prüfbericht vom 14.12.2026): Bei einem Tupelziel wird zuerst die rechte Seite ausgewertet; die Teilausdrücke jedes Ziels (Empfänger, Index) werden erst unmittelbar vor seinem Schreiben ausgewertet, von links nach rechts. `(i, a[i]) = (1, 42);` schreibt mit `i == 0` deshalb nach `a[1]`. Das ist umgekehrt zur einfachen Zuweisung, die zuerst das Ziel bestimmt; die Regel sagt es jetzt ausdrücklich. Grund: Die Werte müssen vor dem ersten Schreiben feststehen (Tauschen), und Ziele der Reihe nach zu bestimmen und zu schreiben braucht keine gemerkten Orte. So verhielten sich alle drei Implementierungen.

## 22. Festlegungen aus Kapitel 9 (Exceptions)

Entschieden am 21.11.2026; Einzelheiten in „Cres Exceptions“.

- [E] Zwei Arten: Exceptions (mit `throw` ausgelöst, mit `catch` fangbar) und Programmfehler (Index, Überlauf, Division durch 0, ungültiger `cast`, `assert`, `BorrowError`, Exception aus einem Destruktor, `fail`). Programmfehler sind nicht fangbar: Destruktoren und `finally` laufen noch, dann endet das Programm. So verzweigen Debug und Release nie unterschiedlich.
- [E] Geworfen werden nur `own`-Objekte von Unterklassen von `cres.core.Exception` (Felder `message`, `cause`, `suppressed`).
- [E] Ein `finally`-Block darf nicht mit `return`, `break` oder `continue` verlassen werden; ein direktes `throw` darin ist ein Fehler.
- [E] Wirft ein Aufruf im `finally`, während schon eine Exception läuft, ersetzt die neue die alte; die alte wird in `suppressed` der neuen gespeichert.
- [E] Der erste passende `catch` fängt; ein `catch` hinter einem `catch` seiner Oberklasse erzeugt eine Warnung (unerreichbar).
- [E] Die `catch`-Variable besitzt die Exception; `throw e;` wirft sie weiter (Move).
- [E] Wirft ein Konstruktor, werden gesetzte Felder und ein fertiger Basisanteil freigegeben; der Destruktor der Klasse selbst läuft nicht.
- [E] Exit-Codes: ungefangene Exception 1, Programmfehler 2; Meldung auf der Fehlerausgabe.
- [E] Stacktrace im Debugmodus immer, im Releasemodus der Implementierung überlassen.
- [E] Kein `using`/try-with-resources; Aufräumen über Destruktoren.
- [E] Neue eingebaute Funktion `fail(text)`: löst einen Programmfehler aus und kehrt nie zurück (zählt wie `throw` für Verengung, Rückgabe und Erreichbarkeit).
- [E] Ein `try` braucht mindestens ein `catch` oder ein `finally`.

## 23. Festlegungen aus Kapitel 10 (Lambdas)

Entschieden am 21.11.2026; Einzelheiten in „Cres Lambdas“.

- [E] Erfasste Werte eines `own`-Lambdas sind unveränderlich; ein Aufruf verändert das Lambda nie. Veränderlicher Zustand liegt in einem erfassten `shared`-Objekt, das über den Verweis veränderbar bleibt (wie V-8).
- [E] In `Func` tragen Parameter die Markierungen von Methodenparametern: `Func<Foo, …>` lesend, `Func<mut Foo, …>` veränderbar, `Func<own Foo, …>` übernommen. `mut` ist nur dort erlaubt.
- [E] Ein `own`-Lambda darf `this` nicht verwenden; man holt Werte vorher in lokale Variablen.
- [E] Ein `own`-Lambda ohne erwarteten Typ bekommt seinen `Func`-Typ aus Parametern und Rumpf: `var f = own (i32 x) => x + 1;` ist `Func<i32, i32>`.
- [E] Ein `own`-Lambda kann keine Borrow-Variable eines Objekttyps erfassen; man schreibt vorher `copy(x)`.
- [E] Ein normales Lambda leiht eine Variable veränderbar, wenn der Rumpf sie verändert, sonst lesend; die Borrows gelten für die Dauer des Aufrufs. Außer als Argument darf es nur geklammert direkt aufgerufen werden.
- [E] Ein `own`-Lambda erfasst beim Auswerten des Lambda-Ausdrucks; `own`-Werte werden hineinverschoben.
- [E] Funktionswerte sind `own`-Objekte: Zuweisen verschiebt, `shared` ist möglich, `copy` nicht.
- [E] Rückgabetyp aus dem Ausdrucksrumpf bzw. als gemeinsamer Typ aller `return`-Werte; gegen einen erwarteten `Func`-Typ wird geprüft.
- [E] Aufruf mit `f(args)`, auch über Felder und Parameter; liest nur. Ein `Func`-Parameter ohne `own` darf beliebig oft aufgerufen und weitergegeben, aber nicht gespeichert werden.
- [E] Lambdas liefern keine Borrows.

## 24. Festlegungen aus Kapitel 13 (Standardbibliothek, erster Schnitt)

Entschieden am 21.11.2026; Einzelheiten in „Cres Standardbibliothek“.

- [E] Der erste Schnitt umfasst genau, was ein in Cres geschriebener, selbstübersetzender Compiler braucht. Bis dahin bleiben die Bibliotheken unter `cres` auf Version 0.x und dürfen sich ändern.
- [E] Module: `cres.core` (Exceptions, `Equatable`, `Comparable`, `Hashable`, `Iterable`), `cres.text` (String-Methoden, `StringBuilder`, Zeichenklassen), `cres.fmt` (Zahlen ↔ Text), `cres.collections` (Vektor-Methoden, `Map`, `Set`, Sortieren), `cres.io` (Dateien, Verzeichnisse, Pfade, Konsole), `cres.env` (Umgebungsvariablen, Plattform).
- [E] Iteration eigener Klassen über ein Cursor-Protokoll: `Iterable<T, C>` mit `begin`, `done`, `next` und `ref T at(C)`. Der Cursor ist ein gewöhnlicher Wert; die Schleife leiht die Sammlung. Iterator-Objekte gibt es nicht, weil sie Borrows in Feldern bräuchten.
- [E] Primitive Typen und `string` haben eingebaute Methoden und statische Member: `n.toString()`, `s.substring(1, 3)`, `i32::parse(s)`, `i64::MAX`.
- [E] `N::parse(s)` wirft eine `FormatException`; `N::tryParse(s)` liefert `N?`.
- [E] V-13.1: Mehrere Bibliotheken unter `cres`, mit dem Compiler ausgeliefert, ohne Eintrag in `cres.yaml`; `cres.core` ist ohne `using` sichtbar.
- [E] V-13.2: Deterministische Iteration: `Map` und `Set` in Einfügereihenfolge, `Dir::list` sortiert.
- [E] V-13.3: Kein `exit`; den Exit-Code liefert `main`.
- [E] V-13.4: `print(text)` schreibt mit Zeilenumbruch; ohne Umbruch `Console::write`.
- [E] V-13.5: `get(k)` liefert `ref V?`; `at(k)` verlangt einen vorhandenen Schlüssel, sonst Programmfehler.
- [E] V-13.6: Eine Borrow-Methode darf auch über `ref`-Variablen, Schleifenelemente und weitere Borrow-Aufrufe zurückgeben, die von `this` ausgehen (im FCres-Modell noch nicht abgebildet).
- [E] V-13.7: `<`, `<=`, `>`, `>=` für Typen mit `Comparable` rufen `compareTo` auf.

## 24a. Ausbau der Standardbibliothek und cres.random

Entschieden am 23.11.2026; Einzelheiten in „Cres Standardbibliothek“, Abschnitte 9 und 10.

- [E] V-13.9: Neue Pakete unter `cres` ergänzen die Bibliothek, ohne den ersten Schnitt zu ändern; sie bleiben bis zur Selbstübersetzung auf 0.x. Beim Portieren aus anderen Sprachen: kein `Optional`/`Result` (`T?`, `try…`, Exceptions leisten das), Leihen vor Verbrauchen, Determinismus, gleiches Verhalten in beiden Modi (kein Verlass auf das Überlaufverhalten des Releasemodus). Neue Pakete werden, wo möglich, in Cres selbst geschrieben und dienen als Lasttest für M6.
- [E] Der Ausbau folgt einer Roadmap in drei Phasen (Arbeitsstand): A neben M6 (Vektor-Algorithmen, `Deque`, `cres.math`, `cres.random`, Text- und IO-Ausbau), B nach der Selbstübersetzung (`cres.iter`, `cres.regex` nach RE2-Art, `cres.json`, `cres.time`, `cres.encoding`, `cres.hash` mit SHA-256 für `cres.lock`), C mit den Threads (`cres.sync` mit Channels per `own`, `cres.process`, `cres.net`).
- [E] R-13.23: `cres.random.Random` ist ein seedbarer Generator mit festgelegtem Algorithmus: Seeding durch SplitMix64, Schritt durch `xoshiro256**`; gleicher Seed liefert auf jeder Plattform und in beiden Modi dieselbe Folge. Die Arithmetik modulo 2⁶⁴ wird ohne Überlauf gerechnet.
- [E] R-13.24: `nextUi64()`, `nextInt(bound)` (gleichverteilt ohne Modulo-Bias durch Verwerfen; `bound ≤ 0` ist ein `FailError`), `nextFloat()` in `[0, 1)` mit 53 Bit, `nextBool()` als oberstes Bit.
- [E] R-13.25: `shuffle<T>(mut T[] v)` mischt mit Fisher-Yates über `remove`/`insert`; ein Tausch zweier Indizes ist nicht möglich (V-3, Überlappung unbekannter Indizes). Feste Arrays lassen sich in Version 1 nicht mischen.
- [E] V-13.10: Vektor-Algorithmen, die in Cres schreibbar sind, kommen als statische generische Methoden der Hilfsklasse `Vectors`, nicht als eingebaute Methoden auf `T[]` (eingebaute Methoden erzeugen bis zum Nachziehen in M6 eine Divergenz). Eingebaute Methoden bleiben, was Cres nicht effizient ausdrücken kann (`sort`). Veränderbare Algorithmen nutzen `remove`/`insert` und sind quadratisch; das genügt für die Referenz.
- [E] R-13.26: `Vectors.binarySearch` (Comparable, aufsteigend sortierter Slice, Position oder `null`) und `Vectors.equals` (Equatable, elementweiser Vergleich; füllt die Lücke, dass Arrays kein `==` haben).
- [E] R-13.27: `Vectors.reverse`, `retain` (Prädikat) und `dedup` (aufeinanderfolgende Duplikate) verändern `mut T[]` über `remove`/`insert`; funktionieren für jeden Elementtyp, auch `own`-Objekte.
- [E] R-7.26 auch für Methodenaufrufe durchgesetzt: Bisher prüfte `cresc` Constraints nur bei Klassen-Instanziierung, nicht bei generischen Methoden; ein Aufruf wie `binarySearch` mit einem Typ ohne `Comparable` wurde angenommen und scheiterte erst zur Laufzeit. Beim Schreiben von `Vectors` aufgefallen und in `cresc` (`body.rs`) und im Compiler in Cres (`Checker.cres`) behoben; neuer Test `n08_vectors_ohne_comparable`. Die Spezifikation (R-7.26) verlangte die Prüfung bereits.
- [E] V-13.11: `cres.math` liefert `f64`-Funktionen. Runden und `clamp` sind reiner Cres-Quelltext; `sqrt` ist eingebaut (korrekt gerundet nach IEEE 754, Muster `fail("eingebaut")` ohne M6-Divergenz). Transzendente Funktionen folgen später (plattformabhängig, nicht bitgleich).
- [E] R-13.28: `Math.PI`/`Math.E`, `sqrt` (korrekt gerundet, `x < 0` → NaN), `floor`/`ceil`/`trunc`/`round` (exakt ganzzahlig, `round` bei .5 von null weg); NaN/±∞/±0 bleiben erhalten.
- [E] R-13.29: `Math.clamp(x, lo, hi)` begrenzt auf `[lo, hi]`; `lo > hi` ist ein `FailError`, NaN bleibt NaN.
- [E] R-13.30: `cres.text.Text` (reiner Cres-Quelltext nach dem Muster von `Fmt`) ergänzt die String-Methoden um `lines` (CRLF-fähig, kein abschließendes Leerzeilen-Element), `removePrefix`/`removeSuffix`, `repeat` (`n < 0` → `FailError`) und `splitLimit` (höchstens limit Teile, letzter Teil ist der Rest; `limit < 1` oder leerer sep → `FailError`).
- [E] R-13.31: `File` erhält `appendText`, `copyFile`, `moveFile`, `delete`, `size` (eingebaut, Dateisystemzugriff; `IOException` bei Fehlern). `copy` ist ein Schlüsselwort, daher `copyFile`/`moveFile`. `copyFile`/`moveFile` ersetzen ein vorhandenes Ziel. Mtime und gepuffertes Lesen folgen später (Mtime braucht `cres.time`).
- [E] R-13.32: `Deque<T>` (reiner Cres-Quelltext, vektorbasiert, `Iterable<T, i64>`) mit `pushFront`/`pushBack`, `popFront`/`popBack` (leer → `IndexError`), `front`/`back` (`ref T?`), `length`/`isEmpty`/`clear`. Operationen am Anfang sind linear; ein Ringpuffer wäre eine spätere eingebaute Variante.
- [E] R-13.33: `Map.getOrPut(own K key, Func<V> factory)` liefert `ref mut V`; fehlt der Schlüssel, wird `factory()` eingesetzt (nur dann aufgerufen). Eingebaut, damit auch `own`-Schlüssel gehen (eine reine Cres-Fassung müsste den verschobenen Schlüssel nach `put` erneut verwenden).

- [E] V-13.37 (angenommen am 26.11.2026): `Math.pow`, `Math.exp`, `Math.log`, `Math.sin`, `Math.cos` und `Math.tan` als eingebaut (`fail("eingebaut")`, Dispatch in `stdlib.rs`); Ergebnisse plattformabhängig, nicht bitgleich; innerhalb einer Plattform deterministisch, beide Modi gleich.
- [E] V-13.38 (angenommen am 26.11.2026): `Vectors.count<T : Equatable<T>>(Slice<T> s, T x)` als statische generische Methode der Hilfsklasse `Vectors`; zählt die Vorkommen von `x`, leerer Slice ergibt `0`.
- [E] V-13.39 (angenommen am 26.11.2026): `Vectors.any<T>(Slice<T> s, Func<T, bool> predicate)`, `Vectors.all<T>(…)` und `Vectors.none<T>(…)` als statische generische Methoden; Prädikate über den Slice, leere Slice: `any` → `false`, `all` → `true`, `none` → `true`.
- [E] V-13.40 (angenommen am 26.11.2026): `cres.text.Text` ergänzt die Text-Hilfen um `isBlank` (über `trim`), `substringBefore`/`substringAfter` (über `splitLimit` mit `limit = 2`) sowie `capitalize`, `toUpperCase` und `toLowerCase` (über `substring` und die Builtins `toUpper`/`toLower`); reiner Cres-Quelltext, V-13.10, Muster `Fmt`.
- [E] V-13.41 (angenommen am 26.11.2026): `cres.math.Math` ergänzt um die Transzendenten `log10`, `hypot`, `atan2`, `sinh`, `cosh` und `tanh` (eingebaut, Dispatch in `stdlib.rs`, plattformabhängig, nicht bitgleich, V-13.11) sowie die Umrechnungen `toDegrees`/`toRadians` (reiner Cres-Quelltext, Arithmetik über `Math::PI`).
- [E] V-13.42 (angenommen am 26.11.2026): `cres.iter.Iter` (reiner Cres-Quelltext, V-13.10, Muster von `Vectors`) ergänzt `cres.iter` um die Lazy-Operationen `map`, `filter`, `take`, `flatMap` und `chain` über `Slice<shared T>` mit Ergebnis `shared T[]` (Elemente geteilt statt verschoben, R-5.3); Porte: Rust `Iterator`, Kotlin Sequence, C++20 ranges.
- [E] Standardbibliothek Phase B als Meilenstein M13 (beschlossen am 28.11.2026; die Regeln folgen als neue Abschnitte im Kapitel Standardbibliothek):
  - `cres.time`: `Duration` in Nanosekunden, monotones `Instant`, `SystemTime` seit 1970 in UTC, `DateTime` nach UTC und nach der lokalen Zeitzone des Systems (nur deren Versatz, keine Zeitzonendatenbank), ISO 8601. Eingebaut sind nur die Uhren und der lokale Versatz; Programme, deren Ausgabe von Uhr oder Zeitzone abhängt, haben mehrere erlaubte Verhalten.
  - `cres.regex`: RE2-Teilmenge (Klassen, gierige und nicht gierige Quantoren, `{m,n}`, Alternativen, nummerierte und benannte Gruppen, Anker, `\d` `\w` `\s`, Unicode), keine Rückverweise und kein Lookaround; Pike-VM in Cres mit linearer Laufzeit in der Länge der Eingabe.
  - `cres.encoding`: Base64 (Standard und URL, mit und ohne Auffüllung), Hex und UTF-16 in Cres.
  - Dazu `chunked`, `windowed`, `zip` (nach V-13.53 in `cres.iter.Iter` statt `Vectors`) und die Änderungszeit von Dateien.
- [E] V-13.43 (angenommen am 28.11.2026): `Duration`, `Instant`, `SystemTime` und `DateTime` sind unveränderliche Klassen; jede Operation liefert einen neuen `own`-Wert. `Duration`, `Instant` und `SystemTime` importieren `Comparable` und `Hashable`, lassen sich also sortieren und als Schlüssel einer `Map` verwenden. Version 1 hat keine Werttypen; es sind gewöhnliche Klassen mit einem Feld vom Typ `i64`.
- [E] V-13.44 (angenommen am 28.11.2026): Die Auflösung ist eine Nanosekunde in einem `i64`. Das reicht für etwa ±292 Jahre: Eine `SystemTime` liegt zwischen 1677-09-21 und 2262-04-11 (UTC). Rechnen darüber hinaus ist ein Überlauf (R-4.14) wie bei `i64`.
- [E] V-13.45 (angenommen am 28.11.2026): `DateTime` rechnet im proleptischen gregorianischen Kalender mit einem festen Versatz zu UTC in ganzen Minuten. Die lokale Zeitzone wird nur als ihr Versatz zu einem gegebenen Zeitpunkt gelesen (`SystemTime.toLocal()`), Sommerzeit eingeschlossen; es gibt keine Zeitzonen-Datenbank und keinen Zonennamen.
- [E] V-13.46 (angenommen am 28.11.2026): Text folgt nur der erweiterten Form von ISO 8601: `2026-11-28T14:05:09Z`, `2026-11-28T15:05:09.25+01:00`, Dauern als `PT1H30M` oder `-PT0.5S`.
- [E] V-13.47 (angenommen am 28.11.2026): Leftmost-first wie in RE2, Perl, Java und Go: Von den Treffern, die an der am weitesten links möglichen Stelle beginnen, gilt der, den ein zurücksetzendes Verfahren zuerst fände; Alternativen werden von links nach rechts versucht, ein gieriger Quantor versucht zuerst mehr Wiederholungen, ein genügsamer weniger. Die Pike-VM berechnet dasselbe Ergebnis, indem sie ihre Fäden in Vorrangordnung hält.
- [E] V-13.48 (angenommen am 28.11.2026): Positionen sind Indizes von Unicode-Skalarwerten (`char`) wie bei `substring` und `s[i]` (R-4.19, R-13.13), im Text wie im Muster.
- [E] V-13.49 (angenommen am 28.11.2026): `\d`, `\w`, `\s` und `\b` gelten nur für ASCII wie in RE2: `[0-9]`, `[0-9A-Za-z_]`, `[\t\n\f\r ]`. `.` und Klassen treffen jeden Skalarwert. Unicode-Eigenschaften (`\p{L}`), Schalter wie `(?i)` und mehrzeilige Anker werden zurückgestellt.
- [E] V-13.50 (angenommen am 28.11.2026): Grenzen statt langsamer Fälle: Eine Wiederholungszahl über 1000 und ein Programm mit mehr als 100.000 Anweisungen sind Fehler des Musters.
- [E] V-13.51 (angenommen am 28.11.2026): Fehler sind eine `EncodingException : FormatException` mit der Position des ersten ungültigen Zeichens (bei UTF-16: dem Byte-Versatz). Leerraum, Zeilenumbrüche und Füllbits ungleich null sind ungültig (RFC 4648, Abschnitt 3.5: kanonische Kodierung).
- [E] V-13.52 (angenommen am 28.11.2026): `Base64::encode` verwendet das Standardalphabet mit Auffüllung, `encodeUrl` das URL-Alphabet ohne Auffüllung; `decode` verlangt die Auffüllung, `decodeUrl` nimmt das URL-Alphabet mit und ohne sie an. Eine Bytereihenfolge-Marke (BOM) schreibt `Utf16` weder, noch entfernt es sie.
- [E] V-13.53 (angenommen am 28.11.2026): Die Sichten kommen nach `cres.iter.Iter`, nicht nach `Vectors`, wie der Beschluss zu M13 sagte: Wie `map` und `chain` (V-13.42) liefern sie neue Vektoren, deren Elemente mit der Quelle geteilt sind; so funktionieren sie für jeden Elementtyp, ohne aus der Quelle zu verschieben (R-5.3).
- [E] V-13.54 (angenommen am 28.11.2026): Die Enden eines `Child` sind eigene `own`-Werte, die man einmal herausnimmt (`takeInput`, `takeOutput`, `takeErrorOutput`), keine Felder und keine Leihen; so können zwei Threads Standard- und Fehlerausgabe gleichzeitig lesen, und ein Ende darf sein `Child` überdauern.
- [E] V-13.55 (angenommen am 28.11.2026): Ein nicht herausgenommenes Ende wird bei `wait`, `waitWithin` oder der Freigabe geschlossen; eine Ausgabe wird dann gelesen und verworfen. Ein Prozess kann so nicht an einer vollen Pipe hängen, die niemand liest. Die Ausgaben an die Konsole des Aufrufers durchzureichen bleibt `call` vorbehalten.
- [E] V-13.56 (angenommen am 28.11.2026): Schreiben in eine geschlossene Standardeingabe liefert `false` wie `send`, statt eine Ausnahme zu werfen; unter POSIX ist `SIGPIPE` für das Programm abgeschaltet.
- [E] V-13.57 (angenommen am 28.11.2026): Ströme sind Text in UTF-8 mit Ersatz durch U+FFFD wie bei `run`; Byteströme sind zurückgestellt.
- [E] V-13.58 (angenommen am 28.11.2026): `kill()` beendet sofort (`SIGKILL`, `TerminateProcess`); der Exit-Code ist danach überall 137 (128 + 9 nach R-13.43, unter Windows als Exit-Code von `TerminateProcess` gesetzt). Während der Abwicklung nach einem Programmfehler beendet die Freigabe eines `Child` den Prozess, statt auf ihn zu warten.
- [E] V-13.59 (angenommen am 28.11.2026): `IpAddress` und `SocketAddress` sind Werte mit genau einem kanonischen Text (IPv4 in Punktschreibweise, IPv6 nach RFC 5952 ohne eingebettete IPv4-Adresse), damit beide Compiler dieselbe Adresse ausgeben, was immer das System liefert; einen Zonenindex gibt es nicht. `parse` liefert `null` statt einer Ausnahme, wie `tryParse`.
- [E] V-13.60 (angenommen am 28.11.2026): Die Enden eines `TcpStream` werden herausgenommen wie die eines `Child` (V-13.54). Ein Stream, der seine Enden behält, liest und schreibt selbst, damit einfache Clients ohne Prüfung auf `null` auskommen; nach dem Herausnehmen sind die passenden Member des Streams ein Programmfehler, weil sonst zwei Besitzer ein Ende benutzten.
- [E] V-13.61 (angenommen am 28.11.2026): Schreiben auf eine geschlossene Verbindung liefert `false` wie `send` und `ProcessWriter.write` (V-13.56); eine von der Gegenseite abgebrochene Verbindung gilt beim Lesen als zu Ende. Nur gescheiterte Auflösung, Verbindung oder Bindung und unerwartete Fehler des Systems sind eine `NetException`, eine Unterklasse von `IOException`, deren `path` das Ziel ist.
- [E] V-13.62 (angenommen am 28.11.2026): Lesen mit Zeitgrenze liefert nach Ablauf `null`; danach sagt `atEnd()`, ob das Ende gesehen war, wie `isClosed()` nach `receiveWithin` (V-16.17). Es wartet nicht und kennt deshalb nur ein Ende, das ein Lesen gesehen hat.
- [E] V-13.63 (angenommen am 28.11.2026): Verbinden und Binden nehmen die Adressen eines Namens in der Reihenfolge des Systems. Konformitätstests benutzen nur die Loopback-Schnittstelle und Port 0 und prüfen UDP nur dort, wo Verlust auf Loopback das Ergebnis nicht ändert; ein Datagramm hat höchstens 65.507 Bytes.
- [E] V-13.64 (angenommen am 29.11.2026): Eine TLS-Verbindung ist ein `TcpStream`, keine eigene Klasse. Code, der liest und schreibt, die Enden herausnimmt oder Zeitgrenzen setzt, läuft unverändert über TLS, und `cres.http` braucht nur einen Weg für `http` und `https`. Die Verschlüsselung ist eine Eigenschaft des Laufzeitobjekts hinter dem Stream.
- [E] V-13.65 (angenommen am 29.11.2026): TLS nimmt die Umsetzung des Systems: SChannel unter Windows, OpenSSL 3 unter Linux und macOS, das `crescc` erst beim ersten Gebrauch lädt. Cres setzt selbst keine Kryptographie um, es gilt der Zertifikatsspeicher des Systems, und Sicherheitsupdates kommen mit dem System. Wortlaut der Fehlermeldungen und die genaue Liste der Verfahren können deshalb zwischen Systemen abweichen (V-13.12).
- [E] V-13.66 (angenommen am 29.11.2026): Die Prüfung lässt sich nicht abschalten. Testserver und eigene Zertifizierungsstellen werden stattdessen mit `trust(pem)` vertraut; ein Schalter würde aus Beispielen in Produktionscode übernommen.
- [E] V-13.67 (angenommen am 29.11.2026): `cres.http` ist Cres-Quelltext über `cres.net` und `cres.tls` mit einer Anfrage je Verbindung. Beim Zerlegen von HTTP passieren leicht Fehler; in Cres geschrieben prüft es die Sprache, es verhält sich in beiden Compilern gleich und ist ein Test für die Standardbibliothek. Keep-alive und HTTP/2 können folgen, ohne die Schnittstellen zu ändern.
- [E] V-13.68 (angenommen am 7.12.2026): V-13.10 wird genauer gefasst: Eingebaut ist, was sich in Cres nicht oder nicht mit der richtigen Laufzeit ausdrücken lässt (`reserve`, `swap`, `append`, `addAll`, `lastIndexOf`, `isEmpty` an eingebauten Typen, die Methoden der Zahlen). Alles andere ist Cres-Quelltext in `Vectors`, `Fmt`, `Math`, `Iter` und den Klassen selbst, damit es in allen Implementierungen gleich arbeitet.
- [E] V-13.69 (angenommen am 7.12.2026): Methoden, die Elemente kopieren (`addAll`, `chars`), verlangen Elemente, die sich kopieren lassen: Grundwerte, `string` und `shared`-Elemente, wie `Iter` (R-13.42). Für alle Elementtypen gibt es die verschiebende Form `append(own T[] other) mut`. Ein Aufruf von `addAll` mit Elementen, die sich nur verschieben lassen, wird abgelehnt (R-13.100), statt still zu kopieren oder aus einem geliehenen Abschnitt zu verschieben.
- [E] V-13.70 (angenommen am 7.12.2026): `string` erhält `lastIndexOf` (mit und ohne Startstelle), `trimStart`, `trimEnd`, `isEmpty`, `chars`, `equalsIgnoreCase` und `compareIgnoreCase`. Die letzten beiden vergleichen Zeichen für Zeichen nach `char.toLower()`, ohne Sprachregeln und ohne Normalisierung: Das Ergebnis ist auf jedem System gleich, und Vergleiche nach Sprachregeln bleiben eine eigene Bibliothek.
- [E] V-13.71 (angenommen am 7.12.2026): `StringView` erhält `indexOf(part, start)`, `lastIndexOf`, `contains`, `trimStart` und `isEmpty`; `StringBuilder` erhält `isEmpty`, `appendInt`, `appendFloat` und `truncate`. `appendInt` und `appendFloat` sind Cres-Quelltext über `toString()`; den Zwischenstring zu vermeiden bleibt einer späteren Messung überlassen.
- [E] V-13.72 (angenommen am 7.12.2026, bei der Umsetzung geändert): Eine Methode `slice` an Vektoren gibt es nicht: Die Bereichssyntax `v[a..b]` aus Kapitel 4 liefert bereits einen geliehenen `Slice<T>`, und eine zweite Schreibweise brächte nichts. `isEmpty()` und `lastIndexOf(T x)` gibt es an `T[]`; an `Slice<T>` und `T[N]` sind sie zurückgestellt, bis sich ein Bedarf zeigt.
- [E] V-13.73 (angenommen am 7.12.2026): `T[]` erhält `append`, `addAll`, `reserve` und `swap`. `Vectors::reverse` und `Random.shuffle` verwenden `swap`; damit ist `shuffle` linear statt quadratisch, bei gleichen Ergebnissen für denselben Startwert.
- [E] V-13.74 (angenommen am 7.12.2026): `Vectors` erhält `minIndex`, `maxIndex`, `sumInt` und `sumFloat`. Stellen statt Elemente, weil eine Stelle auch für Elemente geht, die sich nicht kopieren lassen.
- [E] V-13.75 (angenommen am 7.12.2026, bei der Umsetzung verkleinert): `Map` und `Set` erhalten `isEmpty()`. `keys()`, `values()`, `Set.addAll` und `toVector()` sind zurückgestellt: Eine generische Klasse kann noch nicht sagen „eine Kopie von `K`, falls `K` sich kopieren lässt" (eine Schranke `shared K` erfüllt `Equatable<shared K>` nicht, R-7.26), und eine Beschränkung auf Grundtypen bräuchte eine eigene Regel. Der Weg bleibt, mit `for` zu durchlaufen und zu sammeln.
- [E] V-13.76 (angenommen am 7.12.2026): `f32` und `f64` erhalten `isNaN`, `isInfinite`, `isFinite` und die Konstanten `NAN`, `INFINITY`, `NEGATIVE_INFINITY`, `EPSILON`. Ganzzahltypen erhalten `parse`/`tryParse` mit Basis, `toString(radix)`, `popCount`, `leadingZeros`, `trailingZeros` und `sign`. Eine Basis außerhalb von 2 bis 36 ist eine `ArgumentException`, kein Programmfehler, weil die Basis oft aus einer Eingabe stammt.
- [E] V-13.77 (angenommen am 7.12.2026): `char` erhält `digitValue(radix)`; `Fmt::padLeft`/`padRight` erhalten ein Füllzeichen; `Math` erhält `powInt` und `gcd`. `Text` erhält kein `padStart`/`padEnd`; `Fmt` bleibt der eine Ort für das Auffüllen.
- [E] V-13.78 (angenommen am 7.12.2026): `Env` erhält `currentDir`, `tempDir`, `vars`, `set` und `unset`; `File` erhält `readText` und `readBytes`, `Dir` erhält `remove`, `Path` erhält `stem` und `isAbsolute`. `set` und `unset` ändern den Prozess selbst, unter einer Sperre der Laufzeit zusammen mit `get`; Variablen je Kindprozess bleiben zurückgestellt. `Path::isAbsolute` arbeitet rein textuell und auf jedem System gleich, damit Programme und Tests nicht davon abhängen, wo sie laufen.
- [E] V-13.79 (angenommen am 7.12.2026): `Iter` bleibt bei `shared`-Elementen und sofortiger Auswertung. `map` und `flatMap` erhalten einen zweiten Typparameter für das Ergebnis; jeder bestehende Aufruf bleibt gültig, weil die Typen abgeleitet werden. Neu sind `skip`, `takeWhile`, `skipWhile`, `sumInt`, `sumFloat`, `minBy`, `maxBy`, `sortedBy` und `groupBy`. Träge Iteratoren bleiben zurückgestellt.
- [E] V-13.80 (angenommen am 8.12.2026): `Map` erhält `keys()` und `values()`, `Set` erhält `toVector()` und `addAll(Slice<T>)`. Sie sind eingebaut und liefern Kopien; sie verlangen einen kopierbaren Typ (R-5.26), sonst ist der Aufruf ein Fehler nach R-13.100. Grund: In Cres-Quelltext scheitert das Kopieren eines Werts vom Typ `K` an R-7.24, und die Fassung über `shared K` aus M36 passte nicht auf `Map<string, i64>`.
- [E] R-5.26 (angenommen am 8.12.2026): „Kopierbarer Typ“ ist ein Begriff der Sprache: primitive Typen, `string`, Enums ohne Daten, `shared`- und `weak`-Typen sowie `T?` und Tupel daraus. Das ist die Menge, die beide Compiler schon bisher nicht verschieben; die Regel ändert kein Programm. Welche Bibliotheksmethoden ihn verlangen, bleibt eine feste Liste (R-13.100). Eine Schranke `Copyable`, das Kopieren von Werten eines Typ-Parameters im generischen Rumpf und Methoden mit eigenen Schranken an generischen Klassen sind ein eigener, späterer Meilenstein; die Schranke soll dieselbe Menge erfüllen, sodass `m.keys()` dann unverändert gilt und nur die Meldung von R-13.100 zu R-7.26 wechselt.
- [E] V-13.81 (angenommen am 8.12.2026): `Slice<T>` und `T[N]` erhalten `isEmpty()` und `lastIndexOf` wie `T[]`.
- [E] V-13.82 (angenommen am 8.12.2026): `Env` arbeitet unter Windows mit den Breitzeichenfunktionen (`GetEnvironmentVariableW`, `_wputenv_s`, `GetEnvironmentStringsW`); Namen und Werte sind auf jedem System beliebiger Text ohne NUL. C-Bibliotheken, die `getenv` rufen, sehen unter Windows weiter die ANSI-Sicht.
- [E] V-13.83 (angenommen am 8.12.2026): `StringBuilder.appendInt` und `appendFloat` sind eingebaut. Gemessen am 8.12.2026 (Windows, MSVC, release, 10 Millionen Aufrufe): 255 ms gegen 582 ms für `append(n.toString())`, also 2,3-mal schneller; die Schwelle von 1,5 ist erreicht.
- [E] R-7.17 (präzisiert am 8.12.2026): Ein Argument aus `? :`, `??` oder Klammern, dessen Enden alle Zahlliterale sind, wird wie ein Literal eingestuft, mit dem schlechtesten Rang seiner Enden. Grund: `f(b ? 0 : 1)` für einen vorzeichenlosen Parameter scheiterte bei mehreren Varianten mit „No overload matches“, obwohl jedes Ende passt.
- [E] R-8.19 (präzisiert am 8.12.2026, Fehlerbericht vom 8.12.2026): Die Regel trennt gewöhnliche, `mut`- und `own`-Parameter. Eine Zuweisung an einen `mut`-Parameter mit primitivem Typ oder `string` wirkt am Ort des Aufrufers, auf jedem Weg aus dem Aufruf. Vorher ging die Änderung in allen drei Implementierungen verloren, und R-8.19 widersprach Kapitel 5. Umgesetzt als Kopie hinein und Endwert zurück; weil der Ort während des Aufrufs veränderbar geliehen ist (R-5.10), ist das von einem Verweis nicht zu unterscheiden.
- [E] R-8.24 (präzisiert am 8.12.2026, Fehlerbericht): Ein Name als Marke ist eine Enum-Variante oder eine Konstante mit Literalwert, jeder andere Name ein Fehler; doppelte Marken werden nach ihrem Wert verglichen; höchstens ein `default`. Vorher traf `case seven` nie, `case 0` und `case -0` galten als verschieden, und bei zwei `default` wählten Interpreter und natives Programm verschieden.
- [E] R-8.4 (präzisiert am 8.12.2026, Fehlerbericht): Ein Tupelziel steht nur links von `=`, übernimmt seine Typen in ein Tupel-Literal rechts und nennt jede Variable und jeden Feldpfad höchstens einmal; Elemente mit Index bleiben mehrfach erlaubt, weil sich ihre Gleichheit erst zur Laufzeit zeigt.
- [E] R-6.18 und R-4.46 (durchgesetzt am 8.12.2026, Fehlerbericht): Ein Ersatzwert von `??`, der weder zu `T` noch zu `T?` passt, ist ein Fehler; `++` und `--` verlangen eine zugewiesene Variable. Die Regeln bestanden, die Prüfung fehlte.
- [E] V-13.84 (angenommen am 8.12.2026): `cres.http` verlässt die Standardbibliothek und wird die externe Bibliothek `creslib.http` (Repository `cres_http`, Paket `creslib.http`, Regeln H-1 bis H-8 in ihrer README, früher R-13.86 bis R-13.93). Die Standardbibliothek behält, was ein Programm nicht selbst schreiben kann (Netz, TLS), und was der Compiler braucht; ein HTTP-Client und -Server sind gewöhnlicher Cres-Quelltext über `cres.net` und `cres.tls` (V-13.67) und können sich eigenständig entwickeln. Der Compiler darf nur von der Standardbibliothek abhängen und behält deshalb eine eigene Kopie als `compiler.http` (`cres-compiler/front/src/compiler/http/Http.cres`) für das Verzeichnis im Netz (R-11.32 ff.) und `crescc registry serve`. Die Regelnummern R-13.86 bis R-13.93 werden nicht wieder vergeben; die Tests `l93` bis `l95` sind als `t01` bis `t03` in die Bibliothek gezogen.
- [E] V-13.85 (angenommen am 8.12.2026): `cres.regex` verlässt die Standardbibliothek und wird die externe Bibliothek `creslib.regex` (Repository `cres_regex`, Paket `creslib.regex`, Regeln RE-1 bis RE-5 in ihrer README, früher R-13.53 bis R-13.57), wie zuvor `cres.http` (V-13.84). Das Paket ist reiner Cres-Quelltext, eingebaut ist nichts und kein Compiler benutzt es; es braucht deshalb keine Kopie im Compiler. V-13.47 bis V-13.50 gelten für die Bibliothek weiter. Die Regelnummern R-13.53 bis R-13.57 werden nicht wieder vergeben; die Tests `a14`, `n16` und `l57` bis `l63` sind in die Bibliothek gezogen.
- [E] R-7.29 (angenommen am 9.12.2026, M38): `Copyable` ist eine eingebaute Schranke in `cres.core`, als leeres Mixin deklariert wie `Transferable`, aber kein Typ von Werten und nicht mit `import` zu übernehmen. Erfüllt wird sie nur nach R-5.26, denn Kopierbarkeit hängt an der Form des Typs (`shared Foo` ist kopierbar, `Foo` nicht), nicht an der Klasse. Ein Typ-Parameter mit `Copyable` ist kopierbar; im generischen Rumpf werden seine Werte kopiert und lassen sich aus Feldern, Elementen und Borrows lesen. Zur Laufzeit war nichts zu ändern: Die allgemeinen Fassungen in `CGen`, `cresi` und `cresc` unterscheiden schon bisher nach dem tatsächlichen Wert und verschieben nur besessene Objekte, die ein kopierbarer Typ nie enthält.
- [E] R-7.30 (angenommen am 9.12.2026, M38): Eine Methode einer generischen Klasse oder eines Mixins kann mit `where` eigene Schranken für Typ-Parameter der Klasse angeben. Nur an Methoden mit Rumpf, die weder `virtual` noch `abstract` noch `override` sind, damit jeder Aufruf die statisch geprüfte Methode wählt; an abstrakten Methoden und Anforderungen schließt die Grammatik `where` schon aus. `where` ist nur nach der Parameterliste ein Schlüsselwort (in `cres-compiler` ist es ein Variablenname). Geprüft wird am Aufruf gegen die Typargumente des Empfängers; im Rumpf gelten die Schranken zusätzlich zu denen der Klasse.
- [E] R-13.100 und R-13.105 (präzisiert am 9.12.2026, M38): `Map.keys`, `Map.values`, `Set.toVector` und `Set.addAll` sind mit `where … : Copyable` deklariert und bleiben eingebaut; `addAll` an `T[]` verhält sich so. Die Sonderprüfung in beiden Compilern entfällt, die Meldung wechselt von R-13.100 zu R-7.26.
- [E] R-13.104 (bestätigt am 9.12.2026, M38): `Iter` bleibt bei `shared`-Elementen. Die Fassung mit `Slice<T>` und `T : Copyable` ließ bestehende Aufrufe andere Typen ableiten (`string[]` statt `shared string[]`, `Map<K, T[]>` statt `Map<K, shared T[]>`, Ablehnung nach R-4.31 in vier Tests); nach dem Plan bleibt `Iter` dann, wie es ist.

## 24b. Ketten statt Iterator-Objekten (M39)

Entschieden am 9.12.2026; Einzelheiten in „Cres Standardbibliothek“, Abschnitt 30.

- [E] R-13.109: Verzögerte Iteration kommt als **Ketten** (`xs.seq().filter(p).map(f).sum()`), die keine Werte sind. Ein Iterator-Objekt im üblichen Sinn lässt sich in Cres nicht schreiben: Es müsste einen Borrow seiner Quelle in einem Feld halten (ausgeschlossen durch Grundsatz 2 des Kernkalküls) und seine Lambdas speichern (normale Lambdas dürfen nur Argument sein oder direkt aufgerufen werden, R-10.7; `own`-Lambdas erfassen per Wert und erzwängen `shared`-Quellen). Eine Kette besteht nur innerhalb eines Ausdrucks oder einer Schleife; so bleibt die Quelle geliehen wie bei for-each, und die Lambdas erfassen per Borrow.
- [E] R-13.110: Der Compiler verschmilzt eine Kette vor der Prüfung zu einer Schleife (eine Umschreibung in beiden Compilern, `Desugar.cres` in `front` und `desugar.rs` in `cresc`); Prüfung, `CGen`, `cresi` und `cresc` brauchen keinen eigenen Knoten und geben dieselben Meldungen. Normale Lambdas mit Ausdrucksrumpf werden eingesetzt.
- [E] `Iter` bleibt bei sofortiger Auswertung (R-13.42); `flatMap`, `concat` und `toSet` auf Ketten, Ketten als Werte und `mutSeq()` gehören nicht zu M39.
- [E] M43 (11.12.2026): `flatMap`, `concat` und `toSet` (R-13.111, R-13.112, R-13.114). Eine geschachtelte Kette wird mit umgeschrieben statt als Wert übergeben: Der Rumpf des Lambdas von `flatMap` wird eine innere Schleife, das Argument von `concat` eine zweite Schleife nach der ersten, und die Stufen nach `concat` stehen in einem Rumpf, den beide Schleifen einsetzen. Sprünge, die die Kette beenden, verlassen alle Schleifen über einen Merker (Cres hat kein `break` mit Marke, R-8.25). Das Element nach `concat` hat in beiden Teilen denselben Hilfsnamen, so findet die Prüfung einen abweichenden Elementtyp an `concat` (R-13.114). Bei `toSet` legt das erste Element den Typ der Menge fest, über `Sets::from` mit einem Vektor aus diesem einen Element, das den Elementtyp ableitet; die weiteren Elemente kommen direkt hinzu, und eine leere Kette nimmt den Weg über einen leeren Vektor desselben Typs. Die Umschreibung braucht keinen Typ im Text und keinen Vektor aller Elemente. Verworfen: ein Lambda mit Blockrumpf oder ein Funktionswert für `flatMap` (es würde je Element aufgerufen und könnte die Kette nicht von innen beenden).
- [E] M45 (11.12.2026): `enumerate`, `zip`, `distinct`, `distinctBy` und `toMap` (R-13.111, R-13.112, R-13.116, R-13.117). M39 hatte `zip` und `enumerate` ausgeschlossen, weil ein Paar mit einem Borrow ein Tupel mit einem Borrow wäre (Kernkalkül, Grundsatz 2; R-4.36). Seit die Umschreibung jedes Element als lokale Variable bindet, braucht es kein Paar: Ein Element hat **Teile**, die einzeln gebunden und freigegeben werden, und die Lambdas danach haben einen Parameter je Teil; `for` zerlegt sie mit `for ((T₁ x₁, T₂ x₂) : kette)`. Erst `first`, `find` und `toVector` machen aus den Teilen ein Tupel aus Kopien oder eigenen Werten. Die rechte Seite von `zip` wird **ziehend** umgeschrieben: Ihr Zustand (Index, Cursor, Zähler, Merker ihrer Stufen) liegt vor der Schleife, an der Stelle von `zip` holt ein Block ihr nächstes Element. Wie sie durchlaufen wird, hängt von ihrem Typ ab; die stille Prüfung aus M41 meldet ihn an der Stelle von `zip` (Vektor, Grundtyp-Vektor, `string`, Cursor nach R-13.9). Deshalb erlaubt die rechte Seite nur Stufen, die ein Element in einem Schritt annehmen oder verwerfen (R-13.117). `at(cursor)` an der rechten Quelle meint wie bei `for` die Methode aus `Iterable`, auch bei `Map<i64, V>`, wo eine eigene `at(K)` sie sonst verdeckt (R-7.17). `distinct` und `toMap` legen Menge bzw. Map wie `toSet` (M43) beim ersten Element über `Sets::from` bzw. `Maps::from` an. Verworfen: ein Tupel als Element (Borrows in Werten), `zip` über einen Vektor aller rechten Elemente (Speicher, Auswertung ohne Verzögerung) und ein Fehler für eine Endoperation im Argument von `zip` (ihr Ergebnis ist ein gewöhnlicher Wert).
- [E] M46 (11.12.2026): sammelnde Stufen `sorted`, `sortedDescending`, `sortedBy`, `sortedByDescending`, `sortedWith`, `reversed`, `chunked` und `windowed` (R-13.118, R-13.119), `groupBy` und `countBy` (R-13.112), Zerlegung über Map-Einträge (R-8.23). Eine sammelnde Stufe teilt die Kette in Abschnitte; Borrows auf die Quelle werden als Stellen (Index oder Cursor) abgelegt und sind nach der Stufe wieder derselbe Borrow, so dass das Sortieren nicht kopierbarer Objekte keine Kopie braucht. Andere Borrows werden nach R-5.26 kopiert; damit bleibt die Umschreibung die einzige Absenkung. `compareTo` auf `f32` und `f64` folgt nun der Gesamtordnung von `sort` (R-13.7), damit `sorted` und `sort` bei NaN übereinstimmen.
- [E] M49 (12.12.2026): Zerlegen von Tupeln in `for` (R-8.23), `unpack` (R-13.126), `partition`, `minBy`, `maxBy` und `groupBy(key, value)` (R-13.112), `thenBy` und `thenByDescending` (R-13.127). Ein Element eines Tupels wird als lesender Borrow erreichbar, so wie ein Feld: Die Umschreibung bindet das Tupel unter einem Hilfsnamen und seine Elemente über einen Memberzugriff mit einem Namen, den nur die Umschreibung schreiben kann (`$0`, `$1`, …); die Prüfung gibt ihm den Typ eines Elements des Tupels bzw. von Schlüssel und Wert eines `Entry`, die Laufzeiten lesen ihn als Sicht auf den Platz. Wie viele Teile `unpack` liefert, weiß nur die Prüfung: Wie bei `zip` meldet die stille Prüfung aus M41 die Zahl an der Stelle von `unpack`; ohne Rückmeldung nimmt die Umschreibung zwei an. Ein eigenes Tupel vor `unpack` wird nicht zerlegt, sondern für den Durchlauf aufbewahrt, so dass alle Teile Borrows bleiben und denselben Regeln folgen wie Teile aus der Quelle (eine Endoperation kopiert sie). `thenBy` ist keine eigene Stufe, sondern erweitert die Schlüssel der sammelnden Stufe davor; die Reihenfolge kommt aus `Vectors::sortOrderWith` mit einem Vergleich über die Schlüsselpuffer. `minBy` und `maxBy` vergleichen mit `compareTo` wie `sortedBy`, so dass `minBy(k)` dasselbe Element liefert wie `sortedBy(k).first()` und `maxBy(k)` dasselbe wie `sortedByDescending(k).first()`, auch bei NaN-Schlüsseln. Verworfen: ein Elementzugriff `t.0` (dafür nicht nötig), ein Hilfsaufruf `$tupat(t, i)` statt des Memberzugriffs (er bräuchte einen eigenen Knoten in allen drei Absenkungen) und das Zerlegen eines eigenen Tupels an `unpack` (eine Tupel-Deklaration braucht geschriebene Typen, die die Umschreibung nicht kennt).
- [E] M41 (9.12.2026): Ob eine Kette beginnt, entscheiden die Namensauflösung und der statische Typ des Empfängers, nicht die Form des Textes: `x.seq()` beginnt keine, wenn der Typ von `x` eine eigene Methode `seq()` ohne Parameter hat, `Seq::range` keine, wenn `Seq` nicht `cres.core.Seq` ist. Beide Compiler behalten die Umschreibung vor der Prüfung und klären die fraglichen Fälle mit einer stillen Prüfung über die Dateien mit Kandidaten: Sie meldet, welche Kandidaten keine Ketten sind und welche Quellen Orte sind; die betroffenen Dateien werden mit diesen Antworten neu umgeschrieben. Verworfen: ein eigener Knoten `Seq<T>` in der Prüfung, weil ihm drei Absenkungen folgen müssten. Eine Quelle mit Wirkung wird vor der Schleife gebunden (`var`, bei einem Ort `ref var`), so wird sie genau einmal ausgewertet, auch bei `take(0)`.

## 24c. Grundwert-Orte (M40)

Entschieden am 9.12.2026; Einzelheiten in „Cres Anweisungen und Ausdrücke“ (R-8.19, R-8.23), im Kernkalkül („Primitive Borrows“) und in „Cres Standardbibliothek“ (R-13.10).

- [E] Ein veränderbarer Borrow auf einen primitiven Wert oder einen `string` hat dieselbe Bedeutung wie ein `mut`-Parameter: Jede Zuweisung wirkt am Ort. Das gilt für `for (mut T x : mut c)`, für `ref mut T x = mut ort;` und für Ergebnisse `ref mut T`, die den Ort liefern statt einer Kopie. Die Laufzeiten kennen dafür einen Wert „Ort“ (Objekt und Platz).
- [E] Eine Schleifenvariable ohne `mut` ist nur lesbar, auch bei einem primitiven Typ. Bestehender Code hatte keine Zuweisung an eine solche Variable; die Änderung lehnt nur Programme ab, deren Zuweisung bisher ohne Wirkung blieb.
- [E] Ein Aufruf ist kein Zuweisungsziel, auch nicht mit dem Ergebnis `ref mut T` (`counts.at(key) += 1;` ist ein Fehler). Der Ort wird erst gebunden oder als `mut`-Argument übergeben. Gründe: Zuweisungen bleiben auf Namen, Felder und Elemente beschränkt, wie in Kapitel 8 festgelegt; die Lebensdauer des Orts ist an einer Bindung sichtbar; und ein Ausdruck, der aussieht wie ein Wert, ändert nichts.
- [E] In generischem Code entscheidet der Wert zur Laufzeit: Ein `mut`-Argument mit einem Typparameter als Typ schreibt einen Grundwert oder `string` zurück, ein Objekt nicht. Damit ändert auch `Mutex<i64>.lock((mut i64 n) => …)` den Zustand, was vorher in allen drei Implementierungen verloren ging.

## 24d. Text-Interpolation (M44)

Entschieden am 11.12.2026; Einzelheiten in Kapitel 2 (Spezifikationsgerüst), „Cres Anweisungen und Ausdrücke“ (R-8.29) und „Cres Standardbibliothek“ (R-13.115).

- [E] Text mit eingesetzten Werten kommt als Literal `$"…{ausdruck:angabe}…"`, nicht als Bibliotheksfunktion `format("{} …", a, b)`. Diese bräuchte variadische Methoden, die Cres nicht hat, und fände eine falsche Anzahl oder Angabe erst zur Laufzeit; das Literal prüft Typ und Angabe beim Übersetzen und kostet nicht mehr als die Verkettung von Hand.
- [E] Das Präfix `$` ist nötig, weil viele bestehende Literale `{` enthalten (vor allem C-Text im Compiler); gewöhnliche Literale bleiben unverändert.
- [E] Ein `:` beginnt die Formatangabe nur einzeln und außerhalb von Klammern; `::` bleibt der statische Zugriff, und `a ? b : c` steht in Klammern (sonst ein Syntaxfehler mit Hinweis).
- [E] Der Parser schreibt das Literal sofort in eine Verkettung mit `toString()` und Aufrufen von `cres.fmt.Fmt` um; kein späterer Schritt (Prüfung, `CGen`, `cresi`, `cresc`) braucht einen eigenen Knoten. Der Aufruf, der einen Platzhalter in Text wandelt, trägt eine Markierung; an ihr meldet die Prüfung Fehler unter R-8.29 und R-13.115 am Platzhalter statt als fehlende Methode.
- [E] `x` schreibt eine negative Zahl als `-` und Betrag (`toString(16)`), nicht als Zweierkomplement wie `Fmt::hex`: Der Text hängt so nicht von der Breite des Typs ab, und `0` füllt wie bei Dezimalzahlen hinter dem Vorzeichen auf.
- [E] `+` ist erlaubt und zeigt das Vorzeichen immer (nicht zusammen mit `x`); `-` ohne Breite ist ein Fehler statt ohne Wirkung.
- [E] Verworfen für M44: eine Breite aus einem Ausdruck, Ausrichtung zur Mitte, Tausendertrenner, wissenschaftliche Schreibweise, Formatangaben für eigene Klassen (ein Mixin `Formattable`) und `toString` an Enums, Vektoren und Tupeln.

## 24e. Tupel als Orte (M54)

Entschieden am 14.12.2026; Einzelheiten in „Cres Typen“ (R-4.35, R-4.49), „Cres Anweisungen und Ausdrücke“ (R-8.4, R-8.19, R-8.23) und Kapitel 5 (V-3, V-7, R-5.23).

- [E] Ein Tupelelement ist ein Ort wie ein Feld; sein Schreibrecht folgt dem des Tupels. Die Sperre aus M49, die jedes Schreiben über ein Element ablehnte, entfällt. Damit braucht das Ändern eines Elements keinen Neubau des Tupels, und ein Objekt in einem Tupel ist nicht mehr eingefroren.
- [E] Eine `const`-Variable und eine statische Konstante sind mit ihren Elementen unveränderlich: Ein Pfad nur aus Elementen unter ihnen ist nicht schreibbar (R-8.18). Die Felder eines Objekts in einem Element bleiben so schreibbar wie die eines Objekts in der Variable selbst. Geändert am 17.12.2026 (F-1, Abschnitt 24f): `const` gilt tief, auch für diese Felder.
- [E] Ein Aufruf bleibt kein Zuweisungsziel, auch nicht über ein Element (`m.at(k).0 = e;`; geändert am 17.12.2026, F-9 in Abschnitt 24f: ein Tupelelement unter einem Aufruf ist ein Ziel); `mut`-Argumente und `ref mut`-Bindungen über ein Element eines Aufrufergebnisses bleiben erlaubt wie seit M40.
- [E] Präzisiert am 15.12.2026 (Fehlerbericht zu cedc0ce): Das Schreiben über ein Aufrufergebnis braucht das Ergebnis `ref mut T` oder `shared T`; unter `ref T` ist nichts schreibbar, und ein Zwischenwert ist weder ein `mut`-Argument noch über ein Element ein Ziel (R-8.19, Kapitel 5 „Schreibrecht eines Ergebnisses“). Bis dahin prüfte keiner der beiden Prüfer die Wurzel eines Pfads, die ein Aufruf oder ein Literal ist; `k.items().clear()` in einer Schleife über denselben Vektor las deshalb nativ freigegebene Objekte. Ein Objekt in einem Zwischenwert bleibt änderbar (`new B().bump();`). Wörtlich nach R-8.19 sind jetzt auch `f(mut new B())` und ein `shared`-Wertergebnis als `mut`-Argument Fehler.
- [E] Am 16.12.2026 entschieden: `ref` und `ref mut` binden jeden Ort aus Feldern, Elementen und Tupelelementen unter einem Ergebnis `ref T` oder `ref mut T`, das sich selbst binden lässt (`ref mut i64 b = mut m.at(1).id;`, `ref mut i64 c = mut k.items()[0];`; Kapitel 5 „Schreibrecht eines Ergebnisses“). Die Leihe gilt wie beim Ergebnis dem Empfänger bis zum Blockende; der Loan verbietet jede Änderung an allem, was über `own`-Kanten erreichbar ist, und hält damit auch den Ort darunter gültig. Bis dahin ließen sich nur das Ergebnis und Tupelelemente darin binden, obwohl dasselbe in zwei Schritten (`ref mut Box x = mut m.at(1); ref mut i64 b = mut x.id;`) und als Bereich (`Slice<i64> s = k.view().ns[0..1];`) schon erlaubt war. Ausgenommen bleiben Orte unter einem Zwischenwert (V-7) und unter einem Ergebnis vom Typ `shared T`, das ein Wert ist und zuerst an eine Variable gebunden wird. Erwogen wurde, beim Fehler zu bleiben und nur die Meldung zu verbessern; die Grenze hatte aber keinen Grund in der Sicherheit, und die Laufzeiten setzten die neuen Formen ohne Änderung richtig um.
- [E] Präzisiert am 15.12.2026: Eine lokale Slice ist immer lesend und wird nur bei ihrer Deklaration gesetzt (Kapitel 5 „Lokale Slices“, R-8.19). Bis dahin nahmen beide Prüfer das Schreiben über sie und eine spätere Zuweisung an; `s[0] = new B(2);` gab ein Objekt frei, das `ref B r = v[0];` noch las, und `s = k[0..1]; k.clear(); s[0].id` stürzte nativ ab. Eine schreibbare lokale Form (`ref mut Slice<T> s = mut v[0..2];`) wurde erwogen und nicht eingeführt: Dafür gibt es den Parameter `mut Slice<T>`.
- [E] Präzisiert am 15.12.2026: `Slice<T>` und `Slice<T>?` gibt es nur als Parameter und lokale Variable (R-4.51), wie in Abschnitt 7 entschieden; nicht als Element, Feld, Typargument oder Rückgabetyp, auch nicht abgeleitet. Eine nullbare lokale Slice leiht wie jede andere, und ein Bereich eines Zwischenwerts lässt sich nicht binden (Kapitel 5 „Lokale Slices“). Bis dahin nahmen beide Prüfer diese Formen an, ohne die Quelle zu leihen; `(Slice<B>, i64) t = (v[0..1], 1); v.clear(); t.0[0].id` las ein freigegebenes Objekt. Erwogen wurde, Tupel, Vektoren und nullbare Variablen mit Slices leihen zu lassen; ohne Lebenszeiten an Typen endete das an der ersten Methodengrenze.
- [E] Entschieden am 15.12.2026: Ein Bereich über ein Feld eines `shared`-Objekts (`k.bs[0..1]` mit `shared K k`) sperrt das Objekt zur Laufzeit wie das Feld selbst, als lokale Slice bis zum Blockende, als Argument für den Aufruf und als Quelle einer Schleife oder Kette, bis sie endet (Kapitel 5 „Sperren für Bereiche“). Bis dahin sperrten ihn alle drei Laufzeiten nicht, und `Slice<B> r = k.bs[0..1]; j.clr(); r[0].id` las mit `shared K j = k;` ein freigegebenes Objekt. Bei zwei möglichen Quellen (`?:`, `??`) sind beide gesperrt; erwogen wurde, nur die gewählte zu sperren, doch dann hinge vom Wert der Bedingung ab, ob ein Programm `BorrowError` wirft, und die statische Prüfung leiht ohnehin beide. `k.bs.clear()` und die anderen eingebauten Methoden, die einen Vektor ändern, prüfen die Sperre jetzt ebenfalls.
- [E] Am 16.12.2026 entschieden: Auch die Formen, die schon ohne Bereich nicht sperrten, sperren jetzt (Kapitel 5 „Sperren für Pfade durch `shared`-Verweise“). Das sind ein Pfad durch ein `shared`-Feld, -Element oder -Ergebnis (`h.k.bs`, `ks[0].bs`, `make().bs`), ein ganzer Vektor als Ergebnis `ref T` oder aus `?:` und `??`, als Argument eines Konstruktors oder Funktionswerts und als Empfänger von `partitionPoint` oder `sortBy`, und ein Index, dessen Auswertung das Objekt ändert (`k.rows[0][j.clr1()]`). Bis dahin lasen solche Programme freigegebene Objekte oder endeten mit einem irreführenden `IndexError`. Gesperrt ist das Objekt hinter dem letzten `shared`-Verweis auf dem Pfad, nicht jedes davor: Die anderen halten nur den Verweis, und das Objekt bleibt am Leben, solange die Sperre gilt. Der Preis: Programme, die ein Objekt änderten, aus dem sie gerade liehen, und damit Glück hatten, werfen jetzt `BorrowError`: `k.ns.push(k.nextId())`, `p.toks[p.advance()]` und `for (K x : ks)` mit einer Änderung am Objekt von `x` in der Schleife. Nicht erfasst sind Typparameter (die Sperre hängt am statischen Typ) und das Lesen eines Werts über einen Pfad ohne Leihe; beides wurde gegen die Kosten zur Laufzeit abgewogen.
- [E] Präzisiert am 16.12.2026: V-9 („aus `shared` wird nie `own`“) gilt für jeden Ausdruck, nicht nur für Variablen (Kapitel 5 „Geteilte Werte und besitzende Ziele“). Bis dahin prüften beide Prüfer nur Namen; `K x = H::sh(k);`, `K? x = m.get(1);`, `K x = h.k;` und `K x = ks[0];` wurden angenommen. Eine solche Variable sperrte zur Laufzeit nicht, und `ref B[] q = x.bs; j.clr(); q[0].id` las ein freigegebenes Objekt. `c ? a : b` und `a ?? b` sind jetzt geteilt, sobald eine Seite es ist; bisher entschied die Reihenfolge der Zweige. Das Ergebnis von `as` auf einen `shared`-Wert ist `shared C?`, wie R-4.23 es für ein `shared`-Ziel schon sagte.
- [E] Präzisiert am 16.12.2026: Der Downcast eines Werts, der nicht `shared` ist, ist immer eine Leihe und darf in keinen Besitzer gehen (R-4.23, V-4.6). Die Regel stand schon da, aber beide Prüfer nahmen `Circle? c = s as Circle;` und `keep(s as Circle)` an. Das Objekt hatte dann zwei Besitzer; gab der eine es ab, las der andere ein freigegebenes Objekt, und das native Programm stürzte ab. `var c = s as Circle;` ist ebenfalls ein Fehler und macht nicht stillschweigend eine Leihe, wie bei einem Aufruf, der `ref T` liefert (R-5.24).
- [E] Am 16.12.2026 entschieden: Ruft die rechte Seite einer Zuweisung etwas auf, wird der Ort des Ziels danach mit denselben Indizes neu bestimmt (R-8.4). Bis dahin merkte sich das native Programm die Adresse des Ziels vor der rechten Seite; `w.rows[0][0] = H::mw(mut w);` schrieb in einen freigegebenen Vektor, wenn `mw` ihn leerte, `cresc` endete mit einem internen Fehler, und `cresi` meldete `IndexError`. Erwogen und verworfen: das Objekt des Ziels während der rechten Seite zu sperren, weil dann verbreitete Programme wie `k.ns[0] = k.nextId();` `BorrowError` würfen; und das Ziel erst nach der rechten Seite auszuwerten, weil das die Reihenfolge der Auswertung in R-8.4 umkehrte. Ein Ziel, das an einem Aufrufergebnis oder an `?:` oder `??` beginnt, lässt sich nicht neu bestimmen und bleibt geliehen. Dieselbe Regel gilt für den Behälter vor `[`, wenn der Index etwas aufruft.
- [E] Am 16.12.2026 entschieden: Ein `mut`-Argument mit Grundtyp oder `string` sperrt das `shared`-Objekt, in dem sein Ort liegt, für den Aufruf schreibend, wie es `mut B[]`, `mut`-Tupel und `ref mut i64 x = mut k.ns[0];` schon taten (Kapitel 5 „Sperren für `mut`-Argumente mit Grundtyp“). Bis dahin prüfte der Aufruf nur, ob das Objekt frei war; `f(mut k.ns[0], j)` schrieb den Endwert nativ in freigegebenen Speicher, wenn `f` den Vektor über `j` leerte. Der Preis: Auch ein Aufruf, der über `j` nur liest, wirft jetzt `BorrowError`. Den Ort vor dem Zurückschreiben neu zu bestimmen, hätte dem Parameter eine andere Bedeutung gegeben als jedem anderen `mut`-Borrow.
- [E] Zerlegung mit `mut` nur über Arrays, Vektoren und Slices; über Ketten, Einträge, Klassen mit `Iterable` und in Lambda-Parametern bleibt sie ein Fehler. Die veränderliche Zerlegung über `Map` und `SortedMap` (V-13.x des Plans) ist zurückgestellt.
- [E] Fragen aus M53: (1) Zwischenwerte einer Anweisung werden an ihrem Ende freigegeben, der zuletzt entstandene zuerst, auch in Bedingungen und nach `base(…)` (V-7, R-8.29, R-12.11). (2) `return mut e;` in einer Methode ohne Ergebnis `ref mut` ist ein Fehler (R-5.23). (3) Zwei Meldungen an derselben Stelle mit derselben ersten Regel und demselben Text sind eine, mit den vereinigten weiteren Regeln in der Reihenfolge ihres Auftretens (beide Compiler, der Sprachserver).

## 24f. Fragen an die Spezifikation aus M55

Entschieden am 17.12.2026; die Fragen F-1 bis F-13 stehen mit ihren Fällen im Aussagenkatalog, Abschnitt 4. Einzelheiten in „Cres Typen“ (R-4.49), „Cres Anweisungen und Ausdrücke“ (R-8.8, R-8.16, R-8.18, R-8.19, R-8.27) und Kapitel 5 (V-3, „Schreibrecht eines Ergebnisses“, „Ziele von Zuweisungen“).

- [E] F-1: `const` gilt tief, auch für die Felder eines Objekts in einem Element (`const (B, i64) t; t.0.v = 7;` ist ein Fehler, R-8.18). Dabei fiel auf, dass beide Prüfer auch `const B t; t.v = 7;` und `t.v.bump()` über ein Feld annahmen, obwohl R-8.18 das immer verbot: Sie prüften `const` nur für einen Pfad aus Elementen. Jetzt ist jedes Schreiben über einen Pfad unter einer `const`-Variable ein Fehler, außer durch einen `shared`-Verweis (V-2).
- [E] F-2: Ein nullbarer Objekttyp `T?` ist ein Objekttyp im Sinn von R-8.19: Das Objekt hinter einem `mut`-Parameter oder einer `ref mut`-Variable vom Typ `T?` lässt sich nicht ersetzen, auch nicht durch `null`.
- [E] F-3: Für den Operanden von `++` und `--` gelten dieselben Einschränkungen wie für ein Zuweisungsziel (R-8.8).
- [E] F-4: `replace` und `take` nehmen jeden Ort, der `mut`-Argument sein darf und dessen Wert ersetzt werden darf, auch eine Variable, ein Element und ein Ergebnis `ref mut T` mit Grundtyp; nicht das Objekt hinter einem Borrow (V-3).
- [E] F-5: Aus einer `const`-Variable darf verschoben werden; der neue Besitzer bestimmt, ob das Objekt veränderbar ist. `const` schützt die Variable, nicht das Objekt für seine ganze Lebensdauer.
- [E] F-6: `ref` bindet ein Ergebnis `ref T` oder `ref mut T` lesend, `ref mut` nur ein Ergebnis `ref mut T`; die Leihe auf den Empfänger hat den Modus der Methode (R-5.24).
- [E] F-7: R-8.8 „Der Operand wird nur einmal ausgewertet“ gilt in beiden Sprachfassungen (in M55 ergänzt).
- [E] F-8: Eine statische Konstante und ihre Elemente sind Orte zum lesenden Binden (`ref i64 b = K::SC;`, R-8.16). Beide Prüfer lehnten das bis dahin ab; alle drei Laufzeiten führten es ohne Änderung richtig aus.
- [E] F-9: Ein Tupelelement unter einem Aufruf ist ein Ziel wie ein Feld oder ein Vektorelement darunter (`m.at(k).0 = e;`, `+=`, `++`), wenn das Ergebnis `ref mut T` ist. Der Aufruf selbst bleibt keines. Die Ausnahme aus 24e hatte keinen Grund in der Sicherheit: Ein Feld und ein Vektorelement unter demselben Ergebnis waren schon Ziele.
- [E] F-10: Unter einem Ergebnis `ref T` und über eine `ref`-Variable bleibt auch das Objekt hinter einem `shared`-Feld nur lesbar (`s.peek().leaf.bump();` ist ein Fehler). Wer schreiben will, kopiert zuerst den Verweis (`shared Leaf x = s.peek().leaf;`), der als eigener Ort schreibbar ist (V-2, V-8). Erwogen wurde, das Schreiben direkt zu erlauben; das hätte beide Prüfer geändert, ohne etwas zu ermöglichen, was mit der Kopie nicht schon geht.
- [E] F-11: `ref` ohne `mut` darf einen Pfad mit `?.` binden (`ref Item? x = b?.item;`); die Variable ist dann ein Borrow oder `null`, wie nach `as` (R-4.23). `ref mut` über `?.` bleibt ein Fehler.
- [E] Präzisiert am 19.12.2026 (zu F-11): Eine lesende `ref`-Bindung durch `?.` oder `as` leiht den Ort, an dem der Pfad beginnt, bis zum Blockende, wie jede andere `ref`-Bindung (R-8.16, R-5.17/k). Das folgte schon aus F-11 und R-4.23, aber beide Prüfer behielten keine Leihe, wenn der Pfad an einem Ergebnis `ref T` begann (`ref Item? x = s.get()?.item;`) oder ein `as` in der Mitte hatte (`ref Item? x = (v as Box)?.item;`), und sie nahmen einen Pfad unter einem Zwischenwert an (`ref Item? x = make()?.item;`). Ein Pfad über einen Wert vom Typ `shared T` bleibt erlaubt (`w.lock()?.items`): Die Laufzeit sperrt das Objekt hinter dem letzten solchen Verweis und hält es am Leben. Der Empfänger oder die Variable ließ sich dann ändern, solange `x` lebte, und `x` las ein freigegebenes Objekt. Gefunden über einen überlebenden Mutanten des Prüfers (`element_of_call`, M55).
- [E] F-12: R-8.4 bleibt, wie es steht: Die Objekte auf dem Pfad des Ziels bleiben bis zum Ende der Anweisung am Leben. Alle drei Laufzeiten gaben ein Objekt, das die rechte Seite auf dem Pfad ersetzte, sofort frei; jetzt halten sie es bis zum Ende der Anweisung (Nacharbeit B-1, am selben Tag umgesetzt). Sichtbar ist das an der Reihenfolge der Destruktoren.
- [E] F-13: Unerreichbarer Code wird auf Namen und Typen geprüft, nicht auf die Regeln für Besitz und Leihen; er läuft nie (R-8.27). Beide Prüfer verhielten sich schon so.

## 24g. Fragen an die Spezifikation aus M56

- [E] F-14 (entschieden am 18.12.2026): Hält `y : own C` beim Zerlegen `(S₁ x₁, …) = move y;` (R-5.25) ein Objekt einer Unterklasse von `C`, wird es bis `C` freigegeben wie bei `drop`: Erst laufen die Destruktoren seiner Klasse aufwärts am vollständigen Objekt (`C` und seine Basisklassen haben keinen), dann werden die Felder hinter denen von `C` rückwärts freigegeben; die Felder von `C` gehen an die Variablen (Kalkül E-Zerlegen, V-15). Bis dahin gingen die übrigen Felder in Modell, crescc und cresc verloren, und ein Destruktor der Unterklasse lief nie (I-1 verletzt); gefunden beim Beweis von Satz 5.1 in Lean. Erwogen wurde, das Zerlegen nur zu erlauben, wenn keine Klasse von `C` erbt: rein statisch, aber es lehnt sichere Programme ab und braucht das ganze Programm. Eine Laufzeitprüfung der Klasse wurde verworfen, weil sie ohne `shared` einen Laufzeitfehler brächte (Satz 5.3).

- [E] F-15 (entschieden am 18.12.2026): Abschnitt 3.1 des Kalküls setzte eine wohlgeformte Klassentabelle stillschweigend voraus. Ausdrücklich gilt jetzt: Klassennamen verschieden, jede Basisklasse bekannt, keine zyklische Vererbung, die Namen in `felder(C)` verschieden (kein geerbtes Feld erneut deklariert), die Methodennamen einer Klasse verschieden, jede Klasse in einem Feld- oder Parametertyp bekannt; Verstöße meldet R-5.22. Ohne diese Bedingungen sind `felder(C)` und die Unterklassenrelation nicht wohldefiniert, und der Beweis von Satz 5.1 in Lean braucht sie (Feldzugriff über den Index in `felder(C)`, Endlichkeit der Basisklassenkette). Das Modell lehnte diese Programme schon ab; neu sind die Tests `n26` bis `n29`.

## 24h. Fragen an die Spezifikation aus M59

- [E] F-16 (entschieden am 20.12.2026): Eine lesende `ref`-Bindung eines Orts, der an einem Zwischenwert beginnt und auf dessen Pfad ein Wert vom Typ `shared T` liegt (ein Ergebnis vom Typ `shared T`, ein `shared`-Feld oder -Element), ist mit und ohne `?.` oder `as` erlaubt: `ref i64 w = s.both().id;` wie `ref Item? x = s.both()?.item;`. Die Laufzeit hält den letzten `shared`-Verweis bis zum Blockende und sperrt das Objekt dahinter wie unter einer `shared`-Variablen (R-5.17/g); das tat sie in beiden Fällen schon. `ref mut` bindet dort weiter nicht (R-5.24/m, Test `n131`). Kapitel 5 (Kalkül), R-5.24/m und R-5.17/k angepasst; beide Prüfer und das Modell `fr-model/places`; Tests `l115`, `l116`.

## 24i. Fragen an die Spezifikation aus M61

- [E] F-17 (entschieden am 20.12.2026): Der Destruktor von `BufferedWriter` und `TextWriter` schreibt die Bytes im Puffer an den inneren Strom aus. Scheitert das, gehen sie ohne Ausnahme verloren, wie bei `fclose` und wie beim Schreiben auf eine geschlossene Verbindung (V-13.61); eine Ausnahme aus dem Destruktor beendete das Programm (V-11). Wer Fehler sehen will, ruft vorher `flush()`, das wirft. Während der Abwicklung nach einer Ausnahme gilt dasselbe.
- [E] F-18 (entschieden am 20.12.2026): `writeBytes` aus `ByteWriter` wirft, wenn nicht alles geschrieben werden kann: im Netz eine `NetException` (auch auf eine geschlossene oder abgebrochene Verbindung und nach `shutdownWrite`), an einen Prozess, der seine Standardeingabe geschlossen oder geendet hat, eine `IOException`. Generischer Code über `ByteWriter` sieht so jeden Fehler. `write`, `writeText` und `writeLine` behalten ihr Verhalten und liefern `false` (V-13.61 gilt nur für sie).
- [E] F-19 (entschieden am 20.12.2026): Die Übertragbarkeit nach R-16.7 ist der größte Fixpunkt der Regeln. Ein Mixin-Typ ist übertragbar, solange keine importierende Klasse aus einem anderen Grund nicht übertragbar ist (ein Feld mit `shared` oder `weak` oder eines nicht übertragbaren Typs, in ihr, einer Basis- oder Unterklasse); ein Feld vom Typ des Mixins selbst, auch über andere Klassen und Mixins im Kreis, macht ihn nicht unübertragbar. Beide Prüfer berechnen das gleich; Test in `ch16_threads`.

Festlegungen bei der Umsetzung von M61 (21.12.2026); Einzelheiten in „Cres Standardbibliothek“, Abschnitt 33.

- [E] V-13.86 (angenommen am 21.12.2026): Die gemeinsame Schnittstelle der Byteströme sind Mixins (`ByteReader`, `ByteWriter`, `Seekable`), keine Basisklasse: Die Klassen der Enden lassen sich nicht ableiten (R-13.62, R-13.70), ein Mixin können sie importieren. Die Anforderungen heißen `readInto` und `writeBytes`, weil `read` und `write` an den Enden schon andere Signaturen haben (R-7.21). Text gehört nicht in die Mixins, sondern in `TextReader` und `TextWriter` darüber. Es gibt kein `close()`; die Freigabe schließt. Hilfsklassen der Umsetzung (`Streams`, `LineBuffer`, `StreamLines`, `FileLines`) sind nicht exportiert (R-11.10).
- [E] V-13.87 (angenommen am 21.12.2026): `FileReader` liest ohne Puffer in der Laufzeit, abweichend vom Entwurf von M61: Jeder `readInto` ist ein Lesen beim System. Große Stücke (`copyTo`, `readToEnd`) brauchen keinen Puffer, kleine bekommen ihn mit `BufferedReader` in Cres-Quelltext; zwei Puffer hintereinander kopierten doppelt, und `position()` und `seek` bleiben so ohne Sonderfall. `FileWriter` puffert 64 KiB in der Laufzeit, weil viele kleine `writeBytes` sonst je ein Schreiben beim System wären.
- [E] V-13.88 (angenommen am 21.12.2026): `File::openTextReader` bleibt eingebaut, `TextReader::of` ist Cres-Quelltext. Gemessen am 21.12.2026 (Windows, 1 Million Zeilen, 100 MB): Nativ ist `readLine` über `TextReader::of` schneller als der eingebaute Weg (191 gegen 358 ms), in `cresi` aber 7,3-mal so langsam (100.000 Zeilen: 2,06 s gegen 0,28 s). Der Compiler liest seine Quelltexte nicht zeilenweise, andere Programme in `cresi` schon. `TextReader` erhält `readAll()` für beide Wege.
- [E] V-13.89 (angenommen am 21.12.2026): Die Ströme der Konsole sind Bytes. Unter Windows stehen Standardeingabe, -ausgabe und Fehlerausgabe in allen drei Implementierungen im Binärmodus; `print` und `Console::write` schreiben seit jeher LF, nicht CR LF.
- [E] V-13.90 (angenommen am 21.12.2026, setzt F-18 um): `writeBytes` der Verbindungen und von `ProcessWriter` wirft, wo `write` `false` liefert. Der `path` der `NetException` ist das Ziel der Verbindung wie in R-13.78, der der `IOException` das Programm; `message` ist nicht festgelegt (V-13.12).
- [E] V-13.91 (angenommen am 21.12.2026, setzt F-17 um): Der Destruktor von `BufferedWriter` fängt jede Ausnahme des Ausschreibens und verwirft sie; er ruft nicht `flush()` des inneren Stroms. Nach einem gescheiterten `flush()` ist der Puffer leer, damit weder ein zweites `flush()` noch der Destruktor einen Teil doppelt schreibt.

## 24j. Fragen an die Spezifikation aus M62

- [E] F-20 (entschieden am 21.12.2026): Zeitgrenzen kommen zu allgemeinen Strömen über eine einstellbare Lesegrenze am Ende, nicht über ein Mixin. `TcpStream` und `TcpReader` erhalten `setReadTimeout(Duration? timeout)`; damit gilt sie auch über TLS (V-13.64). Wartet ein Lesen ohne eigene Zeitangabe (`readInto`, `read`, `readLine`, `readAll`) länger als die Grenze auf das nächste Byte, wirft es eine `TimeoutException` (eine `NetException`); kein Byte geht verloren, die Verbindung bleibt benutzbar, das nächste Lesen setzt fort. `readWithin` und `readLineWithin` behalten ihre eigene Zeit und liefern `null`. So bleiben Puffer, Text, entpackende Leser und HTTP allgemein über `ByteReader` und haben trotzdem eine Grenze; ein Mixin mit `readIntoWithin` hätte von jeder Hülle eine zweite Fassung verlangt. Prozesse und Konsole bleiben ohne Grenze. Nicht gewählt: keine neue Grenze (HTTP mit eigener Klasse für den Körper); ein eigenes Mixin.
- [E] F-21 (entschieden am 21.12.2026): `TextReader` und `TextWriter` lesen und schreiben eine feste Menge von Zeichensätzen, in Cres-Quelltext in `cres.encoding`: UTF-8, UTF-16 LE und BE, Latin-1 (ISO 8859-1), Windows-1252 und ASCII. Sie sind streng wie die vorhandenen Decoder (V-13.10): Ungültige Bytes und nicht darstellbare Zeichen werfen eine `EncodingException`, nichts wird ersetzt. Das Ergebnis ist in allen Laufzeiten und auf allen Systemen gleich. Nicht gewählt: die Codepages des Systems (eingebaute Funktionen in drei Laufzeiten, das Ergebnis hinge vom Rechner ab); nur UTF-16 und Latin-1.
- [E] V-13.92 (entschieden am 21.12.2026): Kompression und Archive gehören nicht in die Standardbibliothek. Sie entstehen als externe Bibliothek `creslib.compress` unter `cres_libraries`, in reinem Cres-Quelltext wie `Sha256` (V-13.10): CRC-32, Adler-32, deflate, zlib und gzip als Ströme über `ByteReader` und `ByteWriter`, dazu ZIP und tar als letzter, abtrennbarer Teil von M62. Die Standardbibliothek bleibt schlank (wie bei `cres.http` und `cres.regex`, V-13.84, V-13.85), alle Laufzeiten erzeugen dieselben Bytes, und die Laufzeit bleibt ohne fremden Code. Der Preis ist das Tempo im Debugmodus: Gemessen am 21.12.2026 läuft CRC-32 in Cres-Quelltext nativ mit rund 570 MB/s, in `cresi` mit rund 0,37 MB/s. Nicht gewählt: ein Paket `cres.compress` der Standardbibliothek, das `cresi` über den Wirt aufruft; eingebauter Code in C und Rust. `creslib.http` hängt nicht von `creslib.compress` ab, damit der Zwilling `compiler.http` gleich bleibt.
- [E] V-13.93 (angenommen am 21.12.2026, setzt F-20 um): Die Lesegrenze liegt in der Laufzeit am Leseende der Verbindung, nicht in einem Feld der Cres-Klasse. So gilt sie je Warten auch in `readLine` und `readAll`, die in der Laufzeit mehrmals warten, geht ohne Zutun mit `takeReader()` mit, und alle drei Laufzeiten werfen die `TimeoutException` an derselben Stelle. `TimeoutException` ist eine `NetException`, damit Code, der Netzfehler fängt, sie mitfängt und ihr `path` das Ziel ist. Eine Grenze für das Schreiben, für Prozesse und für die Konsole gibt es nicht: Dort wartet das System, und ein abgebrochenes Schreiben hätte einen Teil schon gesendet. Ob Bytes eines unvollständigen TLS-Datensatzes das Warten neu beginnen lassen, bleibt offen, weil die Bibliotheken unter den Laufzeiten es verschieden halten; ein Programm kann den Unterschied nur mit einer Gegenseite sehen, die einen Datensatz über mehr als die Grenze verteilt.
- [E] V-13.94 (angenommen am 21.12.2026): Die sammelnden Hilfen des Mixins `ByteReader` sind nach einer Ausnahme nicht fortsetzbar. `readFully`, `readToEnd` und `skip` liefern ihr Ergebnis erst am Schluss; wirft `readInto` vorher, geht es verloren (bei `readFully` stehen die Bytes in `buf`, aber nicht ihre Zahl). Verworfen wurde eine Ausnahme, die das Teilergebnis trägt: Sie machte aus jeder `IOException` zwei Arten und aus drei kleinen Hilfen eine Schnittstelle mit Zustand. Fortsetzbar sind die Klassen, die Zustand haben: `BufferedReader` und `TextReader`. Die Probe zu M62 hat für jede Stelle der Ausnahme geprüft, dass sie kein Byte verlieren oder doppelt liefern (666 Fälle), und keinen Fehler gefunden; die Regel R-13.145 hält fest, was der Quelltext seit M61 tut.
- [E] V-13.95 (angenommen am 21.12.2026, setzt F-21 um): Windows-1252 folgt der Tabelle des Herstellers. Die fünf unbelegten Bytes 0x81, 0x8D, 0x8F, 0x90 und 0x9D sind ein Fehler, und die Steuerzeichen U+0080 bis U+009F sind nicht darstellbar. Der Standard der Browser bildet sie stattdessen aufeinander ab; das wäre nicht streng (V-13.10) und machte aus jedem Bytestrom gültigen Text. Die Codecs von Python halten es wie Cres, und gegen sie ist geprüft.
- [E] V-13.96 (angenommen am 21.12.2026): `TextReader::detect` bestimmt den Zeichensatz beim ersten Lesen, nicht beim Erzeugen. Über einer Verbindung mit Lesegrenze kann das Lesen der ersten Bytes scheitern; dann bleibt der Leser, wie er war, und der nächste Versuch erkennt die BOM (R-13.145). Ohne BOM liest `detect` UTF-8 und rät nicht. `of` mit einem Zeichensatz lässt eine BOM stehen: Wer den Zeichensatz nennt, bekommt jedes Byte als Text, und `Charsets::decode` und der `TextReader` liefern für dieselben Bytes dasselbe. Die Stelle in einer `EncodingException` zählt Bytes ab dem Anfang des Stroms, die BOM eingeschlossen, damit sie in einer Datei auffindbar ist. Ein `TextWriter` schreibt keine BOM, weil sie für UTF-8 meist unerwünscht ist; `Charsets::bom` liefert sie dem, der sie will.
- [E] V-13.97 (angenommen am 21.12.2026): `TextReader` hält den Weg mit Zeichensatz als drittes Feld neben Datei und Strom, und `cres.io` nennt damit `cres.encoding`. Ein Programm, das `File` benutzt, übersetzt deshalb `Charsets`, `Utf16`, `Base64` und `Hex` mit: 124 KB mehr C-Code (40 %), das fertige Programm wird 9 KB größer (1,3 %), und der kalte Bau dauert 0,8 % länger. `Encoding.cres` aufzuteilen sparte davon 0,5 KB und unterblieb. Eine eigene Klasse neben `TextReader` wurde verworfen: Code, der Zeilen liest, soll nicht wissen müssen, in welchem Zeichensatz. Der Zweig für den Zeichensatz steht in `readLine` in einem eigenen Member; mit drei geliehenen Feldern in einer Funktion las der Weg ohne Zeichensatz nativ 13 bis 17 % langsamer.

## 25. Festlegungen aus Kapitel 1, 11, 12 und 14

Entschieden am 21.11.2026; Einzelheiten in „Cres Einleitung“, „Cres Pakete und Projekte“, „Cres Ausführungsmodell“ und „Cres Konformitätstests“.

- [E] `using` bindet einzelne Typen ein (`using a.b.C;`) oder unter anderem Namen (`using X = a.b.C;`); keine Platzhalter.
- [E] Eine Datei darf beliebig viele Typen enthalten, ihr Name ist frei; nur das Verzeichnis muss zum Paket passen. Dateien direkt im Quellordner gehören zum Wurzelpaket ohne `package`-Zeile.
- [E] Pakete eines Projekts dürfen sich gegenseitig verwenden; der Abhängigkeitsgraph zwischen Projekten ist zyklenfrei.
- [E] Namensauflösung: lokale Namen → Member → Typ-Parameter → eigenes Paket → `using` → `cres.core`. Zwei gleichnamige `using` sind ein Fehler bei Verwendung.
- [E] Stacküberlauf und Speichermangel sind Programmfehler (Exit-Code 2).
- [E] Gleitkomma bitgenau nach IEEE 754 in beiden Modi, ohne FMA-Zusammenfassung und erweiterte Genauigkeit.
- [E] Version 1 ist einfach-threaded; die Thread-Regeln bleiben normativ, eine Thread-Bibliothek kommt später.
- [E] Die Testsuite hat neben akzeptierten und abgelehnten Programmen Laufzeittests mit erwarteter Ausgabe und erwartetem Exit-Code je Modus.
- [E] Der Testlauf prüft, welche Regeln in keinem Testkopf genannt werden, und meldet die Lücken.
- [E] Eine Implementierung ist konform, wenn sie alle Tests der Suite besteht.
- [E] V-12.1: `args` enthält die Argumente ohne den Programmnamen (angenommen am 21.11.2026).
- [E] V-12.2: Mindestens 10 000 verschachtelte Methodenaufrufe sind garantiert (angenommen am 21.11.2026).
- [E] Gleitkommaliterale dürfen einen Exponenten haben, aber nur nach Ziffern mit Punkt: `1.0e10`, `2.5E-3`; `1e10` bleibt ein Syntaxfehler, damit jedes Gleitkommaliteral an seinem Punkt erkennbar ist (entschieden am 21.11.2026).

## 26. Regelabdeckung der Konformitätstests

Am 21.11.2026 beim Schließen der Lücken in der Regelabdeckung; Einzelheiten in „Cres Konformitätstests“.

- [E] Tests, die mehrere Dateien oder Projekte brauchen, sind Verzeichnisse mit `cres.yaml` (Projekttests); in YAML markiert `# FEHLER` die Fehlerzeile.
- [E] Ein abgelehnter Test darf an einem Syntaxfehler oder einer Direktive scheitern, wenn der erste Fehler in der markierten Zeile liegt.
- [E] Regeln, die sich nicht mit einem Testprogramm prüfen lassen, stehen mit Begründung in einer Liste in Kapitel 14 und zählen nicht als Lücke.
- [E] Nach einer Direktive darf ein Zeilenkommentar stehen (`#if debug // …`).
- [E] V-4.12 (angenommen am 21.11.2026): Enum-Werte entstehen ohne `new`: `Color::Red`, `Shape::Circle(2.0)`. Bisher war nicht festgelegt, wie ein Wert mit Daten erzeugt wird.
- [E] V-9.1 (angenommen am 21.11.2026): Jede Art von Programmfehler hat einen festen Namen für die Meldung (`IndexError`, `OverflowError`, `DivisionError`, `CastError`, `AssertError`, `BorrowError`, `DestructorError`, `FailError`, `StackOverflowError`, `OutOfMemoryError`). Laufzeittests prüfen diese Namen; bisher waren nur drei davon beispielhaft genannt.
- [E] V-14.1 (angenommen am 21.11.2026): Laufzeittests können Kommandozeilenargumente und Standardeingabe festlegen (`// Argumente: …`, `// Eingabe: "…"`).

## 27. Erste Implementierung

Entschieden am 21.11.2026; Einzelheiten in „Cres Implementierungsplan“.

- [E] Die erste Implementierung (Frontend, Debug-Interpreter als Referenz, später JIT und Releasemodus) wird in Rust geschrieben. Sie bleibt der Bootstrap-Compiler, bis Cres sich selbst übersetzt.
- [E] Aufbau und Meilensteine nach „Cres Implementierungsplan“ (angenommen am 21.11.2026 mit dem Beginn von M1): Cargo-Workspace `cresc/`, Parser von Hand (rekursiver Abstieg und Vorrangparser), gemeinsame Zwischenrepräsentation, Interpreter mit Prüfmodus für die Invarianten aus Kapitel 5, Meilensteine M1 bis M6.
- [E] Die negativen Grammatiktests und die Lesarten liegen als Dateien in `cres-grammar/tests/neg` und `tests/parse_probes`; der ANTLR-Testlauf und der Rust-Parser lesen dieselben Dateien.
- [E] Meilenstein M1 ist abgeschlossen: Der Rust-Parser erkennt dieselbe Sprache wie `Cres.g4`, geprüft mit allen Grammatik- und Konformitätstests und einem Differenztest an mutierten Programmen.
- [E] Meilenstein M2 ist abgeschlossen: Projekte, Namensauflösung und Typprüfung; alle Konformitätstests außer denen für M3 bestehen.
- [E] V-4.13 (angenommen am 21.11.2026): Klarstellung zu R-4.12, dass bei zwei Ganzzahlen nur Ganzzahltypen gemeinsamer Typ sein können (sonst hätte `i32`, `ui32` keinen).
- [E] V-8.3 (angenommen am 21.11.2026): Eine Klassenmethode, die eine `nodiscard`-Anforderung erfüllt, muss `nodiscard` nicht wiederholen; ihr Ergebnis bleibt `nodiscard`.
- [E] Meilenstein M3, erster Teil: Flussanalyse für Verengung, sichere Initialisierung, Moves und Borrows sowie Warnungen; alle 242 Konformitätstests bestehen. Offen ist der Vergleich mit dem FCres-Modell.
- [E] V-12 (Kapitel 5, angenommen am 21.11.2026): Ein Zweig, der nicht normal endet, trägt zum Zustand nach `if`, `switch`, Schleife oder `try` nichts bei, wie bei der Verengung (R-6.8).
- [E] V-6.1 (Kapitel 6, angenommen am 21.11.2026): Für R-6.3, R-6.16 und R-6.18 zählt bei Variablen der deklarierte Typ; eine Verengung macht `v?.m()`, `v ?? w` und `v == null` nicht zum Fehler.
- [E] V-14.2 (Kapitel 14, angenommen am 21.11.2026): Eine Meldung darf neben der verletzten Regel begründende Regeln nennen; ein abgelehnter Test ist erfüllt, wenn eine davon die erwartete ist.
- [E] Meilenstein M3 ist abgeschlossen: Flussanalyse in `cresc`, alle Konformitätstests bestehen, und `cresc` beurteilt übersetzte FCres-Programme wie das Modell (5000 Zufallsprogramme ohne Abweichung).
- [E] V-13 (Kapitel 5, angenommen am 21.11.2026): Ein `own`-Wert an einem `weak`-Ziel ist ein Fehler (R-4.41); `weak` entsteht nur aus `shared` oder `weak`.
- [E] Meilenstein M4 ist begonnen: Debug-Interpreter `cres-interp`, `cresc run`; alle Laufzeittests außer zweien, die eingebaute Teile der Bibliothek brauchen (M5), bestehen in beiden Modi.
- [E] V-14 (Kapitel 5, angenommen am 22.11.2026): Lesart von V-7 bei Vererbung – erst alle Destruktoren (Klasse bis Basis), dann alle Felder in umgekehrter Reihenfolge; ebenso beim Aufräumen nach einem werfenden Konstruktor.
- [E] Implementierungsplan (angenommen am 22.11.2026): Die Zwischenrepräsentation kommt erst mit JIT bzw. Releasemodus; bis dahin führt der Interpreter den geprüften AST aus.
- [E] Meilenstein M4 ist abgeschlossen: Debug-Interpreter mit Prüfmodus für die Invarianten aus Kapitel 5; alle Laufzeittests mit `print` und `cres.core` bestehen in beiden Modi; Ausführung gleich wie im FCres-Modell bis auf einen erklärten Fall.
- [E] Meilenstein M5, erster Teil: eingebaute Teile der Standardbibliothek im Interpreter; alle 245 Konformitätstests bestehen in beiden Modi.
- [E] V-15 (Kapitel 5, angenommen am 22.11.2026): Ein `own`-Objekt einer Klasse ohne Destruktor lässt sich mit `(K k, V v) = e;` in seine Felder zerlegen (R-5.25); Moves aus einzelnen Feldern bleiben verboten (V-3).
- [E] Meilenstein M5 ist abgeschlossen: Standardbibliothek eingebaut, Typargumente zur Laufzeit, Hash-Index; alle 255 Konformitätstests bestehen in beiden Modi.
- [E] V-14.3 (Kapitel 14, angenommen am 22.11.2026): Laufzeittests laufen in einem frischen, leeren Arbeitsverzeichnis, das sie beschreiben dürfen.
- [E] Meilenstein M6 ist begonnen: Der Compiler in Cres entsteht in `cres-compiler/`, Schritt für Schritt und jeweils gegen `cresc` verglichen; erster Teil ist der Lexer.
- [E] M6: Der Parser in Cres baut einen einheitlichen Syntaxbaum (Art, Text, Position, Kinder) statt einer Klasse je Knotenart; verglichen wird über eine gemeinsame Textform.
- [E] M6: Das Laden von Projekten ist nach Cres übertragen und gleichwertig zu `cresc`; falsche Formen in `cres.yaml` (keine Liste, kein Text) sind Fehler nach R-11.13.
- [E] V-13.8 (Kapitel 13, angenommen am 22.11.2026): `File::exists(path)` und `Path::absolute(p)` in `cres.io`.
- [E] M6: Die Deklarationsphase ist nach Cres übertragen; Typen sind dort unveränderliche, geteilte Werte (`shared Ty`).
- [E] M6: Die Prüfung der Rümpfe ist nach Cres übertragen; der Prüfer besitzt das Programm und leiht die Syntaxbäume. Die Angaben für die Ausführung folgen mit dem Codegenerator.
- [E] Schlüsselwort `mut` (angenommen am 22.11.2026): Veränderbarkeit wird wie in Rust mit `mut` markiert statt mit `&`, das zugleich bitweises Und und Verbindung von Constraints war. `mut` steht vor dem Typ (`mut Foo f`, `Func<mut Foo, void>`, `ref mut Foo g`, `ref mut V at(K k)`), vor dem Ausdruck (`rename(mut foo)`, `= mut x`, `return mut …;`, `for (mut Foo f : mut list)`) und nach der Parameterliste verändernder Methoden (`void clear() mut`). `mut` ist ein reserviertes Wort. `&` bedeutet nur noch bitweises Und und verbindet Constraints (`T : A & B`).
- [E] Meilenstein M7 (angenommen am 24.11.2026): Die Geschwindigkeit des übersetzten Codes entsteht durch Ausbau des C-Codegenerators aus M6; er wird der Releasemodus nach R-12.1, statt einer eigenen Zwischendarstellung oder LLVM. Jeder Schritt hält den Fixpunkt der Selbstübersetzung und alle Vergleiche mit `cresc`.
- [E] Meilenstein M19 (beschlossen am 29.11.2026): Der Compiler `crescc` selbst wird schneller, weil der Abstand zu `cresc` bei `diagnose` von 0,85 (M7) auf 0,98 geschrumpft ist. Ansatz ist der erzeugte Code für Objektreferenzen, Felder, Enums, Temporäre und Speicher sowie gezielte Änderungen am Compiler-Quelltext nach Profil; Ziel ist höchstens das 0,8-Fache von `cresc`. `cresc` bleibt dabei unverändert. Paralleles Parsen mit Threads ist zurückgestellt. Umgesetzt am 29.11.2026: Nach Enums, Index- und Feldzugriffen und geliehenen Referenzparametern lag das Verhältnis bei 0,90; wie für diesen Fall vorgesehen, kam das parallele Parsen hinzu (ein Pool mit höchstens acht Threads, Ergebnisse in der Reihenfolge der Dateien, sodass Diagnosen und Fixpunkt unverändert bleiben). Ergebnis 0,73; `crescc c --release` für den Compiler 22 % schneller. `-DCRES_NATCHECK` erkennt Zugriffe nach der Freigabe über überschriebene, verzögert wiederverwendete Blöcke und eine Prüfung, ob das Objekt lebt, statt über eine Generationsnummer, die jedes Objekt vergrößert hätte.
- [E] Meilenstein M20 (beschlossen am 29.11.2026): Werkzeuge für Entwickler in `crescc`: Formatierer `crescc fmt` mit einem festen Stil (neues Dokument „Cres Werkzeuge“), Sprachserver `crescc lsp` nach dem Language Server Protocol (Diagnosen, Definition, Hover, Dokumentsymbole, Formatieren), `crescc build -g` mit `#line` für Debugger und eine Erweiterung für VS Code im Repository. Der Formatierer arbeitet auf Tokens statt auf dem Syntaxbaum, damit Kommentare und inaktive `#if`-Zweige erhalten bleiben. `cresc` bekommt nur `Console::read`, das das Protokoll braucht. Zurückgestellt: Fehlererholung im Parser, inkrementelle Prüfung, Vervollständigung, Umbenennen, ein Debug-Adapter.
- [E] M20 umgesetzt (29.11.2026): Der Formatierstil („Cres Werkzeuge“, T-1.1 bis T-1.10) ändert nur Leerraum und lässt Zeilenumbrüche, wie sie sind; es gibt keine Zeilenbreite und keinen automatischen Umbruch. Abstände um Operatoren, deren Rolle vom Zusammenhang abhängt (`<`, `>`, `?`, `:`, `+`, `-`, `*`, `&`, `!`), bleiben, wie sie geschrieben sind, weil der Formatierer auf Tokens ohne Syntaxbaum arbeitet. Der Sprachserver prüft nach jeder Änderung das ganze Projekt neu; `#line` steht bei `-g` vor jeder C-Zeile einer Anweisung.
- [E] `cresc` als Sicherheitsnetz (beschlossen am 30.11.2026): Am 30.11.2026 wurde die Rust-Implementierung `cresc` entfernt und am selben Tag wiederhergestellt. Die primäre Implementierung ist `crescc`, in Cres geschrieben; sein Interpreter ist die Referenz nach R-12.3. `cresc` ist die unabhängige zweite Implementierung, die ihn gegenprüft, und ist anders als nach M21 nicht mehr eingefroren: Jede neue Sprach- und Bibliotheksfunktion wird in beiden umgesetzt. Die Standardbibliothek bleibt in `cresc/std` und wird von beiden genutzt. Einzelheiten in M23 des Implementierungsplans.

## 28. Name der Sprache

Entschieden am 28.11.2026; Ablauf in [Umbenennung von R++ in Cres](Cres%20Renaming.de.md).

- [E] Die Sprache heißt künftig **Cres** (ausgesprochen „Kress“), für *Corrosion-Resistant Steel*: eine Anspielung auf Rust, dessen Ownership und Borrowing die Sprache ohne Lifetime-Annotationen übernimmt. Das C verweist auf die Syntax der C-Familie. Gründe: „R++“ ist mehrfach vergeben, legt eine Erweiterung der Statistiksprache R nahe und ist schlecht zu suchen; die Endung `.rpp` gehört zu Projektdateien von REAPER.
- [E] Schreibweise: „Cres“ für die Sprache, klein für Werkzeuge, Dateien und Pakete.
- [E] Neue Namen: Endung `.cres`, Manifest `cres.yaml`, Sperrdatei `cres.lock`, Standardbibliothek `cres.*`, Werkzeuge `cresc` (Rust-Referenz) und `crescc` (selbst übersetzender Compiler), Ordner `cresc/`, `cres-compiler/` und `cres-grammar/`, Grammatik `Cres.g4`, Umgebungsvariablen und Makros `CRES_*`, C-Laufzeit `cres_rt.c` mit Symbolen `cres_*`. FR++ heißt FCres, das Repository `cres_lang`.
- [E] Die Kennungen `R-…` und `V-…` bleiben; „R“ steht für Regel.
- [E] Die alten Namen werden ohne Übergangsfrist entfernt. README und Designentscheidungen erwähnen „früher Cres“.
- [E] Umgesetzt als Meilenstein M16 vor weiteren Funktionen, in drei Stufen, nach denen der Bootstrap aus dem eingecheckten Startpunkt jeweils weiter funktioniert.
- [E] Abweichend davon in einem Durchgang umgesetzt (28.11.2026): `cresc` führt den umbenannten Compiler aus und erzeugt so den neuen Startpunkt, wie der Workflow `bootstrap.yml`. Die Übergangsstufe mit beiden Namen und das Aufräumen danach entfallen; jeder Commit hat einen passenden Startpunkt.
