# Cres Klassen, Mixins und Typ-Parameter (Kapitel 7)

[English](Cres%20Classes%20and%20Generics.md)

Dieses Dokument ist Kapitel 7 der Sprachspezifikation; alle Kapitel zeigt das „Cres Spezifikationsgerüst“. Es legt fest, wie Klassen, Konstruktoren, Destruktoren und Kopien aufgebaut sind und wie Vererbung und Überschreiben, Überladen, Mixins und generische Typen und Methoden arbeiten. Welche Typen daraus entstehen und wie sie zueinander stehen, regelt Kapitel 4; Besitz und Borrows Kapitel 5; `export` Kapitel 11.

Alle Festlegungen sind entschieden (siehe „Cres Designentscheidungen“, Abschnitte 8–10 und 20). Jede normative Regel trägt eine Nummer `R-7.n`. Die Konformitätstests liegen in `conformance/ch07_classes/`.

## 1. Klassen

**R-7.1 (Aufbau).** Eine Klasse besteht aus Feldern, Methoden, Konstruktoren, höchstens einem Destruktor, höchstens einer Kopierdeklaration `copy(…)`, Mixin-Importen und Sichtbarkeits-Labels. Feldnamen sind innerhalb der Klasse und ihrer Basisklassen eindeutig, Parameternamen innerhalb einer Methode oder eines Konstruktors. Ein Feld und eine Methode dürfen nicht gleich heißen; die geerbten Methoden und die der importierten Mixins zählen dabei mit.

**R-7.2 (Sichtbarkeit).** Ein Label `public:`, `protected:` oder `private:` gilt für alle folgenden Member bis zum nächsten Label. Member vor dem ersten Label sind `private`.
- `public`: überall sichtbar, wo die Klasse sichtbar ist.
- `protected`: in der Klasse und in allen Unterklassen, auch in anderen Projekten (Kapitel 11).
- `private`: nur im Rumpf der Klasse selbst, dort aber für alle ihre Objekte.

Mixin-Importe stehen außerhalb der Sichtbarkeitsregeln; die Methoden eines Mixins sind immer `public` (R-7.18).

**R-7.3 (Felder).** Ein Feld kann einen Initialisierer haben (`i32 count = 0;`). Initialisierer werden beim Erzeugen in Deklarationsreihenfolge ausgewertet (R-7.6). Ein Initialisierer liest von `this` nur Felder der eigenen Klasse, die weiter oben stehen und selbst einen haben; ein anderes Feld, ein geerbtes, ein Methodenaufruf auf `this` und `this` selbst sind dort ein Fehler (R-7.7). `static const`-Felder brauchen einen Wert, der zur Compilezeit feststeht; veränderbare statische Felder gibt es nicht. Für diesen Wert gilt (ergänzt am 24.12.2026):
- Er führt keinen Code des Programms aus. Erlaubt sind Literale, andere Konstanten, Enum-Varianten ohne Daten, Operatoren, `cast<T>(…)`, `length`, Indizes und Tupel, Vektoren und feste Arrays aus solchen Werten. Ein Aufruf, auch der einer Enum-Variante mit Daten, `new`, ein Lambda, `++`, `--` und ein Interpolationsliteral mit Platzhalter (R-8.29) sind darin ein Fehler (`++` und `--` ergänzt am 30.12.2026).
- Der Compiler rechnet ihn aus, mit den Typen und Regeln aus Kapitel 4 wie im Debugmodus. Ein Programmfehler darin (Überlauf, Division durch 0, Schiebeweite, `cast` außerhalb des Bereichs, Index) ist in beiden Modi ein Übersetzungsfehler an dem Teilausdruck, auch wenn niemand die Konstante liest. Ein Zweig von `?:`, `??`, `&&` und `||`, der nicht ausgewertet wird, zählt nicht: Mit `static const i32 M = 0;` ist `static const i32 N = M == 0 ? 0 : 100 / M;` erlaubt.
- Eine Konstante darf nicht von sich selbst abhängen, weder direkt noch über andere Konstanten. Dabei zählt jeder Name im Initialisierer, auch in einem Zweig, der nicht ausgewertet wird. Gemeldet wird ein solcher Kreis einmal, an der Konstante, die zuerst deklariert ist.
- Ihr Typ enthält kein `shared` und kein `weak`, auch nicht in einem Teil (Element, Tupelteil, Typ unter `?`): Über einen solchen Verweis wäre die Konstante veränderbar, und jeder Thread erreichte dasselbe Objekt. `shared` vor einem kopierbaren Typ ändert nichts (Kapitel 4, R-4.52) und bleibt erlaubt.
- Sie bleibt, wo sie ist: Aus einer Konstante und ihren Teilen wird nicht verschoben. `Box[] v = K::ALL;` ist ein Fehler (Kapitel 5, R-5.3; Kapitel 8, R-8.18); `copy(K::ALL)` liefert einen eigenen Wert, und ein Parameter ohne `own` und `ref` leihen sie.

**R-7.4 (this).** In Methoden, Konstruktoren, Destruktor und `copy` bezeichnet `this` das aktuelle Objekt. In einer Methode ohne `mut` ist es ein lesender Borrow, in einer `mut`-Methode, im Konstruktor, im Destruktor und in `copy` ein veränderbarer Borrow (Kapitel 5). Statische Methoden haben kein `this`.

## 2. Konstruktoren

**R-7.5 (Konstruktoren).** Eine Klasse kann mehrere Konstruktoren mit verschiedenen Parameterlisten haben; `new C(args)` wählt einen nach den Regeln für Überladen (Abschnitt 5). Hat eine Klasse keinen Konstruktor, bekommt sie einen parameterlosen, wenn jedes Feld einen Initialisierer hat oder nullbar ist; sonst ist `new C()` ein Fehler.

**R-7.6 (Ablauf der Erzeugung).** `new C(args)` läuft in dieser Reihenfolge ab (geändert am 24.12.2026):
1. Die Feldinitialisierer der Klasse in Deklarationsreihenfolge.
2. Der Rumpf des Konstruktors bis zum Ende der ersten Anweisung auf seiner obersten Ebene, nach der jedes nicht nullbare Feld der Klasse gesetzt ist (R-7.7). Haben schon alle einen Wert, ist das keine Anweisung.
3. Der Basiskonstruktor nach denselben Schritten: der mit `: base(…)` genannte, sonst der parameterlose der Basisklasse. Hat die Basisklasse keinen parameterlosen Konstruktor, ist `: base(…)` Pflicht; auch der ohne `: base(…)` gerufene muss sichtbar sein (R-7.2).
4. Der Rest des Rumpfs.

Die Argumente von `: base(…)` werden erst in Schritt 3 ausgewertet. Sie sehen die Parameter und die eigenen Felder, nicht die Variablen des Rumpfs. Der Basiskonstruktor kann über eine virtuelle Methode auch die eigenen Felder ändern (R-7.8); solange er läuft, ist deshalb keines von ihnen geliehen, auch nicht an ein Argument. Ein Argument kann Zahlen und Texte daraus lesen, `: base(box)` mit einem Feld `Box box` ist ein Fehler (R-5.9). Endet der Rumpf in Schritt 2 mit `throw` oder `fail`, läuft der Basiskonstruktor nicht.

```cres
class Shape {
public:
    string text;

    constructor(string name) {
        text = name;
        text = $"{name} with area {area()}";
    }

    virtual i64 area() { return 0; }
}

class Rect : Shape {
public:
    i64 w;
    i64 h;

    constructor(i64 w, i64 h) : base("rectangle") {
        this.w = w;
        this.h = h;      // the last own field: now the constructor of Shape runs, area() reads w and h
        print(text);     // rectangle with area 12
    }

    override i64 area() { return w * h; }
}
```

**R-7.7 (Vollständige Initialisierung).** Am Ende des Konstruktors und an jedem `return` darin ist jedes nicht nullbare Feld zugewiesen, auf jedem Weg durch den Rumpf (präzisiert am 22.12.2026). Es gelten dieselben Wege wie bei lokalen Variablen (R-4.46, R-9.17): Ein Ziel in einem Tupel, jeder Zweig von `switch` und eine Zuweisung vor `break` zählen, ein Weg über `throw` oder `fail` braucht nichts zu setzen, und ein `finally`-Block um ein `return` herum läuft noch vor dem Ende. Bevor das der Fall ist, darf `this` nur zum Setzen und Lesen bereits gesetzter Felder verwendet werden: keine Methodenaufrufe auf `this`, keine Übergabe von `this` (Kapitel 5, V-10). Nullbare Felder ohne Initialisierer sind `null`.

Der Basisanteil entsteht erst mit dem Basiskonstruktor (R-7.6). Vorher, also auch in den Argumenten von `: base(…)`, darf ein Konstruktor ein geerbtes Feld weder lesen noch setzen und `this` nicht anders verwenden, auch wenn alle eigenen Felder gesetzt sind; ein `return` ist dort ein Fehler. In einem Feldinitialisierer gelten nur die Felder als gesetzt, die R-7.3 nennt.

**R-7.8 (Virtuelle Aufrufe).** Ist `this` vollständig initialisiert, sind Aufrufe virtueller Methoden im Konstruktor dynamisch: Es läuft die Fassung der tatsächlichen Klasse. Das gilt auch im Basiskonstruktor. Er läuft erst, wenn jede Unterklasse ihre Felder gesetzt hat (R-7.6); eine Methode der Unterklasse findet dort also ein vollständiges Objekt vor, nur der Rest des Rumpfs der Unterklasse steht noch aus.

## 3. Destruktor und Kopie

**R-7.9 (Destruktor).** Ein Destruktor `destructor() { … }` hat keine Parameter und wird nie direkt aufgerufen. Bei der Freigabe laufen die Destruktoren von der tatsächlichen Klasse bis zur obersten Basisklasse, danach werden die Felder freigegeben (Kapitel 5, V-7). Aufrufe virtueller Methoden im Destruktor sind dynamisch, denn die Felder abgeleiteter Klassen leben zu diesem Zeitpunkt noch. Verlässt eine Exception einen Destruktor, endet das Programm (V-11).

**R-7.10 (Kopierdeklaration).** `copy(C other) { … }` legt fest, wie eine Kopie von `C` entsteht. `other` ist ein lesender Borrow der eigenen Klasse, bei einer generischen Klasse mit ihren Typ-Parametern (`copy(Pair<A, B> other)`): Ein anderer Typ, `mut`, `own`, `shared`, `weak` und `?` sind an dieser Stelle Fehler (präzisiert am 24.12.2026). Der Rumpf initialisiert `this` wie ein Konstruktor, nach denselben Schritten (R-7.6, R-7.7): Auch die Feldinitialisierer der Klasse laufen vor ihm, mit ihren Nebenwirkungen. An die Stelle des Basiskonstruktors tritt das `copy` der Basisklasse mit demselben `other`: Es läuft, sobald alle eigenen Felder gesetzt sind. Hat die Basisklasse keines, ist `copy` in der Unterklasse ein Fehler.

**R-7.11 (Kopie ist virtuell).** `copy(a)` wählt die Kopierdeklaration nach der tatsächlichen Klasse des Objekts. Das Ergebnis hat den statischen Typ von `a` als `own`-Wert und ist ein vollständiges Objekt der tatsächlichen Klasse. Deshalb gilt: Hat eine Klasse ein `copy`, muss jede Unterklasse ein eigenes `copy` haben. Hat die statische Klasse von `a` kein `copy`, ist `copy(a)` ein Fehler. `a` ist geliehen wie ein Argument, solange die Kopierdeklarationen laufen; liegt `a` in einem `shared`-Objekt, ist es so lange lesend gesperrt (Kapitel 5).

Für jeden anderen Typ von `a` und für die Teile gilt (ergänzt am 24.12.2026):
- Einen Vektor, ein festes Array, ein Tupel, einen Wert vom Typ `T?` und ein Enum mit Daten kopiert `copy(a)` mit allen Teilen, jeden nach denselben Regeln; Quelle und Kopie sind danach unabhängig. Lässt sich ein Teil nicht kopieren, ist `copy(a)` ein Übersetzungsfehler, gleich wie tief er steht: Mit `Set<string>[] v` hat `copy(v)` keinen Sinn, weil `Set` kein `copy` hat.
- Ein Wert eines kopierbaren Typs (Kapitel 5, R-5.26) wird kopiert wie beim Zuweisen. Ein Teil vom Typ `shared X` oder `weak X` behält also sein Ziel, und nur sein Zähler steigt: Nach `shared Foo[] w = copy(v);` halten beide Vektoren dieselben Objekte.
- Nur das `shared` vor dem ganzen Wert fällt weg: `copy(s)` an einem Wert vom Typ `shared X` liefert einen eigenen Wert vom Typ `X` (Kapitel 5, V-9). `copy(w)` an einem Wert vom Typ `weak X` ist ein Fehler, denn sein Ziel kann schon freigegeben sein; erst `w.lock()` liefert es (Kapitel 4, R-4.41).
- Kein `copy` haben ein Wert vom Typ eines Mixins, denn die Klasse des Objekts kann eine ohne `copy` sein, die Klassen der Standardbibliothek (`Map`, `Set`, `StringBuilder`, `Thread`, …), ein Handle (Kapitel 15, R-15.10), ein Funktionswert (Kapitel 10, R-10.15) und eine Slice, die nur ein Borrow ist (Kapitel 4, R-4.51; einen Vektor aus ihren Elementen liefert `toVector()`).
- Ein Wert vom Typ eines Typ-Parameters lässt sich nur mit der Schranke `Copyable` kopieren, dann wie beim Zuweisen (R-7.24, R-7.29).
- Wirft das `copy` eines Teils eine Exception, werden die schon fertigen Kopien der anderen Teile freigegeben, und die Exception verlässt `copy(a)`. Die Quelle bleibt, wie sie war.

## 4. Vererbung und Überschreiben

**R-7.12 (Vererbung).** Eine Klasse erbt von höchstens einer Klasse (`class A : B`); `B` ist eine Klasse, kein Mixin. Vererbungszyklen sind ein Fehler, ebenso Zyklen aus Importen von Mixins, auch mit anderen Typargumenten (`mixin M<T> { import M<T[]>; }`). Die Unterklasse erbt alle Felder und Methoden.

**R-7.13 (virtual, abstract, override).**
- Nur Methoden mit `virtual` oder `abstract` können überschrieben werden. Eine überschriebene Methode bleibt überschreibbar; ein `sealed` gibt es in Version 1 nicht.
- Eine Methode, die eine geerbte überschreibt oder eine abstrakte implementiert, trägt `override`. Ohne `override` ist eine gleichnamige Methode mit gleicher Parameterliste (R-7.16) ein Fehler.
- `override` verlangt dieselben Parametertypen einschließlich Besitzformen und `mut`, denselben `mut`-Modus der Methode und denselben Rückgabetyp. `own` vor einem `shared`- oder `weak`-Typ zählt dabei nicht, weil ein solcher Parameter den Wert auch ohne `own` behält (Kapitel 5, V-9): `shared Item x` überschreibt `own T x` mit `T = shared Item` und erfüllt ihn ebenso in einer Anforderung (R-7.20; ergänzt am 24.12.2026). Die Sichtbarkeit darf nicht enger werden (`public` bleibt `public`). Bei einer generischen Methode kommen gleich viele Typ-Parameter in derselben Reihenfolge mit denselben Schranken dazu; ihre Namen dürfen sich unterscheiden (`k<U : Copyable>(U x)` überschreibt `k<T : Copyable>(T x)`). `k<A, B>(B x, A y)` überschreibt `k<T, U>(T x, U y)` nicht und darf auch nicht daneben stehen, denn die Listen sind gleich (R-7.16; F-69, ergänzt am 1.1.2027).
- Statische Methoden sind nie virtuell. Eine statische Methode überschreibt deshalb nichts, sondern verdeckt eine geerbte statische mit gleicher Parameterliste (R-7.16), auch wenn sich die beiden in `own`, `shared`, `weak`, `mut` oder den Typ-Parametern unterscheiden: Ein Aufruf über die Unterklasse meint nur ihre eigene. Mit `f(C x)` in der Basisklasse und `f(own C x)` in der Unterklasse `K` ist `K::f(c)` also nicht mehrdeutig. Rückgabetyp und `nodiscard` der geerbten gelten für sie nicht; über die Basisklasse bleibt diese erreichbar (F-75, ergänzt am 1.1.2027).

**R-7.14 (Abstrakte Klassen).** Eine Klasse mit mindestens einer abstrakten Methode, ob eigen, geerbt oder als nicht erfüllte Mixin-Anforderung, muss `abstract class` sein. Abstrakte Klassen können Konstruktoren haben, die eine Unterklasse mit `: base(…)` ruft, aber nicht mit `new` erzeugt werden, auch nicht in ihren eigenen Methoden.

**R-7.15 (Aufruf von Basis-Fassungen).** In einer Methode der Klasse ruft `base.m(…)` die Fassung von `m` aus der Basisklasse auf und `M::m(…)` die aus dem importierten Mixin `M`, beide jeweils für `this`. Hat die Fassung keinen Rumpf (eine abstrakte Methode oder eine Anforderung des Mixins), ist der Aufruf ein Fehler. Außerhalb der Klasse und für andere Objekte als `this` gibt es diese Aufrufe nicht.

## 5. Überladen

**R-7.16 (Überladene Methoden).** Mehrere Methoden oder Konstruktoren einer Klasse dürfen gleich heißen, wenn sich ihre Parameterlisten unterscheiden. Nicht erlaubt sind Varianten, die sich nur
- im Rückgabetyp,
- in Besitzform oder Borrow-Markierung der Parameter (`f(Foo x)` neben `f(own Foo x)`, `f(mut Foo x)`, `f(shared Foo x)` oder `f(weak Foo x)`, ebenso `f(Foo? x)` neben `f(shared Foo? x)`) oder
- in Namen, Reihenfolge, Zahl oder Schranken ihrer Typ-Parameter (`f<T>(T x)` neben `f<U>(U x)`, `f<T : Comparable<T>>(T x)` oder `f<T, U>(T x)`, ebenso `f<T, U>(T x, U y)` neben `f<A, B>(B x, A y)`; F-69, ergänzt am 1.1.2027)

unterscheiden. Innerhalb eines Typs zählt die Form: `f(Foo[] x)` und `f(shared Foo[] x)` sind zwei Varianten (`shared` und `weak` ergänzt am 24.12.2026), auch vor einem kopierbaren Typ, an dem `shared` nichts ändert (`f(i64[] x)` neben `f(shared i64[] x)`). Eine statische und eine Instanzmethode dürfen nicht gleich heißen, auch wenn die andere geerbt oder abstrakt ist oder aus einem Mixin kommt: Eine statische Methode überschreibt nichts und erfüllt keine Anforderung. Die ganze Regel gilt auch für die Methoden und Anforderungen eines Mixins untereinander. Geerbte und aus Mixins importierte Methoden zählen bei der Auflösung mit.

**R-7.17 (Auflösung).** Bei einem Aufruf kommen alle sichtbaren Varianten mit dem Namen und der passenden Anzahl von Argumenten in Frage. Vor dem Rangvergleich scheidet eine Variante aus, solange eine andere passt, wenn sich ihre Typargumente nicht ableiten lassen (R-4.44), wenn ein abgeleitetes Typargument nicht erlaubt ist (eine Slice, R-4.51) oder eine Schranke nicht erfüllt (R-7.26) oder wenn der Empfänger ihre `where`-Klausel nicht erfüllt (R-7.30; F-58, F-67, ergänzt am 1.1.2027). Mit `f<T>(T x)` und `f(Slice<i32>? x)` wählt `f(v[0..1])` deshalb die zweite. Passt keine andere, wird das nicht erlaubte Typargument, die unerfüllte Schranke oder die unerfüllte `where`-Klausel gemeldet, sonst, dass keine Variante passt. Das entscheidet sich allein nach den Köpfen der Methoden. Die Pflicht aus R-16.14 (Kapitel 16) entsteht erst aus den Rümpfen und lässt keine Variante ausscheiden: Öffnet der Rumpf von `f<T>(T x)` einen `Channel<T>`, meint `f(q)` mit `i32? q` neben `f(i64? x)` trotzdem die erste und ist ein Fehler (F-71, ergänzt am 1.1.2027). Ebenso scheidet eine Variante aus, deren Markierungen das Argument nicht erfüllen kann: `mut` steht am Argument genau dann, wenn der Parameter es verlangt (Kapitel 5, R-5.9), und an einen Parameter mit `own`, `shared` oder `weak` muss das Argument seinen Wert abgeben können (R-5.3, V-9, R-4.41), bei einer Auswahl jeder Zweig; ein normales Lambda kann das nie (R-10.16). Ein Lambda ist kein Ort und passt deshalb zu keinem `mut`, und ein `weak`-Wert passt nur zu einem `weak`-Parameter. Bleibt von den passenden Varianten dabei keine übrig, zählen diese alle wieder mit, damit die Meldung nennt, was am Aufruf fehlt (ergänzt am 24.12.2026, Wortlaut präzisiert am 1.1.2027). Für jedes Argument bekommt jede Variante einen Rang:

| Rang | Argument → Parameter |
|---|---|
| 0 – genau | gleicher Typ (Besitzform nach Kapitel 5 erfüllbar); Literal mit seinem Standardtyp (`1` → `i32`, `1.0` → `f64`); Vektor oder Array → `Slice` mit demselben Elementtyp; `null` → nullbarer Typ; Lambda, das nach R-10.14 passt |
| 1 – Zahlanpassung | Literal passt in einen anderen Zahltyp; automatische Zahlumwandlung (Kapitel 4, R-4.6) |
| 2 – Upcast | Klasse → Basisklasse oder Mixin (R-4.22); Wert eines primitiven Typs oder `string` → `Equatable<T>`, `Comparable<T>` oder `Hashable`, ein Zahlliteral mit seinem Standardtyp (R-4.22; F-48, ergänzt am 30.12.2026) |
| 3 – nullbar | `T` → `T?`, auch mit einem Literal oder Lambda als Argument (zusammen mit einem der obigen Ränge zählt der schlechtere); `S?` → `T?` zählt dagegen wie `S` → `T` (R-4.40; F-57, ergänzt am 1.1.2027) |

Haben zwei Varianten bei einem Argument denselben Rang, ist die mit dem **spezielleren** Parametertyp besser: dem, der sich automatisch in den anderen umwandeln lässt (`i32` vor `i64`, `Circle` vor `Shape`, `i32[]` vor `Slice<i32>`). Verglichen werden die Typen nach dem Einsetzen der Typargumente. Sind sie gleich, entscheidet das Argument nichts: Mit `f<T>(T x)` und `f<T>(T[] x)` ist `f([1, 2])` mehrdeutig. Vektoren und Tupel werden nicht nach ihren Teilen verglichen: Mit `f(i32[] x)` und `f(i64[] x)` ist `f([b])` mit `i8 b` mehrdeutig (F-64, ergänzt am 1.1.2027).

Gewählt wird die Variante, die bei keinem Argument schlechter und bei mindestens einem besser ist als jede andere. Bei Gleichstand gewinnt eine nicht-generische Variante gegen eine generische. Gleichstand heißt, dass keine der beiden bei einem Argument besser ist: Mit `f<T>(T x, Hashable y)` und `f(Hashable x, i32 y)` ist `f(1, 2)` mehrdeutig, weil jede bei einem anderen Argument besser ist (F-63, ergänzt am 1.1.2027). Gibt es keine solche Variante, ist der Aufruf mehrdeutig und ein Fehler; man hilft mit `cast` oder einer Variable des gewünschten Typs.

Zusammengesetzte Argumente zählen nach ihren Teilen, denn diese passen sich an den Parameter an (R-4.7, R-4.32, R-4.35; neu gefasst am 24.12.2026):
- Ein **Array- oder Tupel-Literal** bekommt den schlechtesten Rang seiner Elemente, beliebig tief, ein Array-Literal gegen einen Vektor, ein Array passender Länge oder eine Slice, ein Tupel-Literal gegen ein Tupel mit gleich vielen Elementen: Bei `f(i32[])` und `f(i64[])` wählt `f([1, 1])` die erste und `f([1, 3000000000])` die zweite Variante. `[]` passt zu jedem Vektor und jeder Slice genau. Passt ein Element nicht, passt das Literal nicht. Es zählen nur die Elemente, nicht der Typ des ganzen Literals: `[l, n]` mit `i64 l` und `i32 n` hat an `i64[]` den Rang 1 (F-65, ergänzt am 1.1.2027).
- Bei **`? :`, `??` und Klammern** zählt zuerst der Typ des ganzen Ausdrucks ohne Zusammenhang. Hat er keinen oder passt dieser nicht, zählt der schlechteste Rang der Enden. Links von `??` zählen sie ohne das `?`, und `null` ist dort kein Ende, denn es ist nie der Wert des Ganzen: Mit `f(ui8)` und `f(string)` wählt `f((b ? 1 : null) ?? 2)` die erste Variante (F-70, ergänzt am 1.1.2027). Passt eines der Enden nicht, passt das Argument nicht. Auch dann brauchen die Enden einen gemeinsamen Typ (R-8.9). Mit `f(ui8)` und `f(string)` wählt `f(b ? 0 : 1)` deshalb `f(ui8)`, und `f(b ? 1 : 300)` ist ein Fehler.
- Ein **Lambda** passt nur zu einem Funktionstyp mit genau seinen Parametertypen, in dessen Rückgabetyp sich sein Ergebnis umwandeln lässt (R-10.18). Zwischen Funktionstypen gibt es weder Rang noch Umwandlung: Bei `f(Func<i32>)` und `f(Func<string>)` wählt `f(() => "a")` die zweite, bei `f(Func<i32>)` und `f(Func<i64>)` ist `f(() => 1)` mehrdeutig.

Im Rumpf einer generischen Klasse passt zu einem Parameter vom Typ-Parameter `T` nur ein Wert vom Typ `T`: Mit `put(T)` und `put(string)` wählt `put("a")` dort die zweite Variante (ergänzt am 24.12.2026).

Erst die Typargumente können zwei Methoden einer generischen Klasse gleich machen, etwa `at(K key)` und `at(i64 cursor)` mit `K = i64`. Erfüllt genau eine davon eine Anforderung eines Mixins, meint ein Aufruf die andere (`Map`, R-13.17). Sonst ist der Aufruf mehrdeutig (ergänzt am 24.12.2026).

Beispiele:
- Bei `f(i32)` und `f(i64)` wählt `f(1)` `f(i32)` (genau), und `f(x)` mit `x : i8` ebenfalls (beide Zahlanpassung, `i32` ist spezieller).
- Bei `f(i64)` und `f(f64)` ist `f(1)` mehrdeutig: Beides ist Zahlanpassung, und weder `i64` noch `f64` lässt sich automatisch in den anderen umwandeln.
- Bei `f(Shape)` und `f(Circle)` wählt `f(circle)` `f(Circle)`.
- Bei `f(Hashable)` und `f(i32?)` wählt `f(1)` `f(Hashable)`, bei `f(Hashable)` und `f(i64)` `f(i64)`. Zu `f(Equatable<i64>)` passt `f(1)` nicht: Das Literal zählt dort als `i32`.

## 6. Mixins

**R-7.18 (Aufbau).** Ein Mixin enthält Instanzmethoden mit Rumpf, Anforderungen (Methoden ohne Rumpf) und Importe anderer Mixins. Es hat keine Felder, keine Konstruktoren, keinen Destruktor, kein `copy`, keine statischen Methoden und keine Konstanten. Alle seine Methoden sind `public`. Ein Mixin kann Typ-Parameter haben (`mixin Equatable<T>`).

**R-7.19 (Prüfung an der Definition).** Die Rümpfe eines Mixins werden einmal geprüft, an der Definition. `this` hat dabei den Typ des Mixins; verfügbar sind nur die eigenen Methoden, die Anforderungen und die Methoden importierter Mixins.

**R-7.20 (Import).** `import M;` in einer Klasse wirkt so, als stünden die Methoden von `M` in der Klasse. Jede Anforderung von `M` muss von einer Methode der Klasse erfüllt werden: eigen, geerbt oder aus einem anderen Mixin, mit genau der Signatur der Anforderung, bei einer generischen Methode einschließlich der Schranken (R-7.13). Sie ist `public`, denn über den Mixin-Typ ruft sie jeder (R-7.18, R-7.22). `override` ist an ihr erlaubt, aber nicht nötig; nur wenn eine abstrakte Basisklasse die Anforderung offen gelassen hat, ist es Pflicht, weil sie dort als abstrakte Methode gilt (R-7.13; ergänzt am 24.12.2026). Importiert ein Mixin ein anderes, gehen dessen Methoden und Anforderungen mit über. Wird dasselbe Mixin auf mehreren Wegen importiert, zählt es einmal; das gilt auch, wenn schon die Basisklasse es importiert: Es bleibt bei ihren Fassungen, der Import bringt den Rumpf des Mixins nicht noch einmal mit. Die Typargumente gehören zur Identität eines generischen Mixins: `Source<i32>` und `Source<i32>` sind dasselbe Mixin, `Source<i32>` und `Source<string>` sind zwei. Eine abstrakte Klasse darf Anforderungen offen lassen (R-7.14); sie gelten dann als abstrakte Methoden und müssen spätestens von der ersten konkreten Unterklasse erfüllt werden.

**R-7.21 (Konflikte).** Bringen zwei importierte Mixins, ein Mixin und die Klasse oder ein Mixin und die Basisklasse eine Methode mit Rumpf mit gleichem Namen und gleicher Parameterliste (R-7.16) mit, ist das ein Fehler, es sei denn, die Klasse definiert diese Methode selbst mit `override`. Darin kann sie eine Fassung gezielt aufrufen (`Printable::describe()`, R-7.15). Ihre eigene Fassung tritt für jede dieser Mixin-Methoden ein und muss deshalb zu jeder passen, wie es R-7.13 von einer überschreibenden Methode verlangt: gleiche Signatur, und sie bleibt `public` (präzisiert am 24.12.2026). Das gilt auch neben einer Methode der Basisklasse, die sie überschreibt. Gleiche Namen mit verschiedenen Parametertypen sind kein Konflikt, sondern Überladungen. Zwei Fassungen desselben generischen Mixins mit verschiedenen Typargumenten sind zwei Mixins (R-7.20): Bringen `Source<i32>` und `Source<string>` beide `values()` mit, ist das ein Konflikt, unabhängig von der Reihenfolge der Importe und auch dann, wenn sich nur der Rückgabetyp unterscheidet.

**R-7.22 (Mixin als Typ).** Ein Mixin ist ein Typ (Kapitel 4, R-4.22). Über einen Wert vom Mixin-Typ lassen sich seine Methoden und Anforderungen aufrufen; der Aufruf geht an die Fassung der tatsächlichen Klasse, die diese Methode ersetzt oder diese Anforderung erfüllt. Importiert die Klasse ein generisches Mixin mit mehreren Typargumenten, entscheiden die des statischen Typs: Über `Source<i32>` erreicht der Aufruf die Fassung zu `Source<i32>`, auch in generischem Code über `Source<T>` und über die Schranke `S : Source<T>`. Mixin-Methoden mit `virtual` können in Unterklassen überschrieben werden.

## 7. Typ-Parameter

**R-7.23 (Deklaration).** Klassen, Mixins und Methoden können Typ-Parameter haben. Die Typ-Parameter einer Deklaration heißen verschieden. Ein Constraint ist ein Mixin-Typ, `new()`, `Transferable` (R-16.8) oder `Copyable` (R-7.29); mehrere werden mit `&` verbunden: `class Pool<T : Comparable<T> & new()>`.

**R-7.24 (Prüfung an der Definition).** Ein generischer Rumpf wird einmal für alle Typargumente geprüft. Auf Werten vom Typ `T` sind nur erlaubt:
- die Methoden der Mixins aus den Constraints und die Umwandlung in diese Mixins und in die, die sie importieren (R-4.42), als Argument mit Rang 2 (R-7.17): Mit `T : Comparable<T>` passt ein Wert vom Typ `T` an `Comparable<T>` und `Equatable<T>`, aber nicht an `Hashable` (F-68, ergänzt am 1.1.2027),
- Zuweisung, Move und Borrow nach Kapitel 5,
- `==` und `!=`, wenn `T : Equatable<T>` (Kapitel 4, R-4.42),
- `new T()`, wenn `T : new()`,
- das Kopieren eines Werts, wenn `T : Copyable` (R-7.29): Zuweisen und Übergeben kopieren statt zu verschieben, und aus einem Feld, einem Element oder einem Borrow (`ref T`) lässt sich ein Wert lesen; ohne die Schranke ist auch `copy(x)` ein Fehler (R-7.11),
- `T?` und die Null-Prüfungen aus Kapitel 6.

Im Rumpf einer Methode mit `where`-Klausel (R-7.30) gelten deren Schranken zusätzlich zu denen der Klasse.

**R-7.25 (new()).** Das Typargument zu einem Parameter mit `new()` muss eine nicht abstrakte Klasse mit einem sichtbaren parameterlosen Konstruktor sein (R-7.5). Primitive Typen erfüllen `new()` nicht. Ein Typ-Parameter erfüllt es nur, wenn er selbst `new()` als Schranke trägt, aus seiner Deklaration oder aus einer `where`-Klausel (präzisiert am 30.12.2026).

**R-7.26 (Instanziierung).** Bei jeder Verwendung eines generischen Typs oder Aufruf einer generischen Methode prüft der Compiler, ob die Typargumente die Constraints erfüllen. Das gilt auch für den Typ der Basisklasse, für Importe und für die Typen von Feldern, Parametern und Ergebnissen, gleich wo die Klassen und Enums stehen, die sie nennen (präzisiert am 30.12.2026). Beim Aufruf einer Methode mit `where`-Klausel prüft er außerdem die Typargumente des Empfängers gegen die Schranken aus `where` (R-7.30). Generische Typen sind invariant (R-4.43). Ob der Compiler für ein Typargument eigenen Code erzeugt oder die Typargumente zur Laufzeit mitführt, ist am Verhalten nicht zu sehen (präzisiert am 24.12.2026).

**R-7.27 (Statische Member).** Statische Methoden und Konstanten einer generischen Klasse werden mit Typargumenten angesprochen: `List<Foo>::create()`. Eine statische Konstante darf nicht von einem Typ-Parameter abhängen. Im Rumpf einer statischen Methode stehen die Typ-Parameter der Klasse für die Typargumente, mit denen sie angesprochen wurde: `new T()` (R-7.25), `new Keep<T>()` und ein Ziel `shared T` (Kapitel 4, R-4.53) richten sich nach ihnen, auch wenn die Methode ohne Klassennamen aus der Klasse selbst gerufen wird. Dasselbe gilt in einem `own`-Lambda einer Methode der Klasse, das kein `this` hat (R-10.10): Es nimmt die Typargumente bei der Erfassung mit (M63).

**R-7.28 (Generische Methoden).** Typargumente einer generischen Methode werden nur aus den Argumenten abgeleitet, nie ausgeschrieben. Lässt sich ein Typ-Parameter nicht eindeutig ableiten, ist das ein Fehler. Welche Argumente ihn festlegen und welche danach umgewandelt werden oder sich anpassen, sagt R-4.44. `shared` und `weak` gehören zum abgeleiteten Typ, wo sie in einem Teil des Argumenttyps stehen und wo der Parameter den Wert übernimmt: Mit `shared P[]` für `T[]` und mit einem `shared P` für `own T` oder `own T?` ist `T` der Typ `shared P`. Ein nur geliehenes Argument vom Typ `shared P` nennt für den Parameter `T` dagegen `P`, neben einem anderen, das auf derselben Stufe `shared P` nennt, ebenfalls `shared P`. Nennt ein anderes etwas Drittes, gilt R-4.44: Mit `f<T>(T x, T y)` ist `f(s, e)` mit `shared Circle s` und `Shape e` ein Fehler. An `shared T` und `weak T` steht die Form schon am Parameter, auch unter `?`: `shared Circle` nennt dort `Circle` und `shared Circle?` nennt `Circle?`. Ein `weak (P?)` gibt es für einen Wert, der `null` sein kann, nicht: `f<T>(weak T x)` nimmt kein `shared Circle?`, `f<T>(weak T? x)` nimmt es mit `T = Circle`. Steht `T` für `shared P`, nimmt ein Parameter `T` auch ein eigenes Objekt; es wird dabei verschoben und geteilt (R-4.52, V-9), und ein nur geliehenes ist dort ein Fehler (R-5.3; F-61, F-66, präzisiert am 1.1.2027). Importiert die Klasse eines Arguments das Mixin des Parameters mit mehreren Typargumenten, legt das Argument einen Typ-Parameter nur fest, wo sie alle denselben Typ ergeben; die Reihenfolge der Importe zählt nicht. Ein als Argument übergebenes Lambda trägt immer seine Parametertypen bei und, wo ein Typ-Parameter der Methode im Rückgabetyp des Funktionsparameters steht, seinen Rückgabetyp (R-10.3). Ist der Parameter selbst vom Typ `T`, ist `T` der ganze Funktionstyp des Lambdas (R-10.4; ergänzt am 24.12.2026); `void` wird nie als Typargument abgeleitet (R-4.42).

**R-7.29 (Copyable).** `Copyable` ist eine eingebaute Schranke in `cres.core`, ohne `using` sichtbar. Sie ist als leeres Mixin deklariert, aber kein Typ von Werten, und keine Klasse und kein Mixin kann sie mit `import` übernehmen. Erfüllt wird sie nicht über Untertypen (R-4.42), sondern nach R-5.26: Ein Typargument erfüllt `Copyable`, wenn es ein kopierbarer Typ ist, also ein primitiver Typ, `string`, ein Enum ohne Daten, `shared T`, `weak T` oder `T?` oder ein Tupel aus kopierbaren Typen. Ein Typ-Parameter erfüllt sie, wenn er selbst `Copyable` als Schranke trägt, aus seiner Deklaration oder aus einer `where`-Klausel. Kopierbarkeit hängt an der Form des Typs, nicht an seiner Klasse: `shared Foo` ist kopierbar, `Foo` nicht. Im generischen Rumpf wird der Wert eines Typ-Parameters mit `Copyable` kopiert wie ein Wert des tatsächlichen Typarguments (R-7.24): Grundwerte und `string` werden kopiert, `shared`- und `weak`-Verweise erhöhen den Zähler (V-9).

```cres
class Cell<T : Copyable> {
public:
    T[] history = [];
    T at(i64 i) { return history[i]; }   // Kopie aus einem Element
}
```

**R-7.30 (where).** Eine Methode einer generischen Klasse oder eines generischen Mixins kann mit `where` nach der Parameterliste (und nach `mut`) eigene Schranken für Typ-Parameter der Klasse angeben: `V[] values() where V : Copyable { … }`. Erlaubt sind alle Schranken aus R-7.23, mit `&` verbunden; Schranken für mehrere Typ-Parameter werden mit `,` getrennt (`where K : Copyable, V : Copyable`). Jeder Name muss ein Typ-Parameter der Klasse oder des Mixins sein; die eigenen Typ-Parameter der Methode werden in `<…>` eingeschränkt. Im Rumpf gelten die Schranken der Klasse und die aus `where`. Die Klasse bleibt für jedes Typargument gültig; erst der Aufruf verlangt die Schranke: Am Aufruf werden die Typargumente des Empfängers gegen die Schranken aus `where` geprüft (R-7.26), und in einem generischen Rumpf erfüllt ein offener Typ-Parameter sie nur, wenn er dort dieselbe Schranke trägt. Eine Methode mit `where` hat einen Rumpf und ist weder `virtual` noch `abstract` noch `override`; eine Anforderung eines Mixins ist sie nicht. So wählt jeder Aufruf die statisch geprüfte Methode, und kein Verteiler ruft eine Fassung, deren Schranken eine Unterklasse nicht kennt. `where` ist nur an dieser Stelle ein Schlüsselwort, sonst ein Name.

## 8. Konformitätstests

Die Testprogramme liegen in `conformance/ch07_classes/`. Die Syntax prüft `cres-grammar/tools/run_tests.py`, die Semantik `crescc test` und als Gegenprobe `cresc test`.

| Regeln | Akzeptiert | Abgelehnt |
|---|---|---|
| R-7.1 Aufbau | – | `n96_duplicate_parameter.cres`, `n97_duplicate_constructor_parameter.cres`, `n102_field_named_like_mixin_method.cres`, `n103_import_brings_name_of_inherited_field.cres` |
| R-7.2 Sichtbarkeit | `a01_classes.cres` | `n01_private_access_from_outside.cres`, `n02_default_visibility_is_private.cres` |
| R-7.3 Statische Konstanten | `a09_static_const_without_shared_part.cres`; Laufzeit `l42_static_const_unevaluated_branches.cres`, `l43_static_const_conversions.cres`, `l54_static_const_forms.cres`, `l60_static_const_tuple_comparisons.cres` | `n57_static_const_calls.cres`, `n162_static_const_interpolation.cres`, `n163_static_const_variant_with_data.cres`, `n121_static_const_shared.cres` bis `n123_static_const_vector_of_shared.cres`, `n130_static_const_overflow.cres` bis `n140_static_const_cycle_in_branch.cres`, `n165_static_const_from_long_literal.cres`, `n174_static_const_array_of_shared.cres`, `n176_static_const_equal_zeros_in_tuple.cres` bis `n180_static_const_shared_enum.cres` |
| R-7.3, R-7.5 – R-7.8 Konstruktoren | `a01_classes.cres`, `a08_base_constructor_after_fields.cres`, `a10_base_arguments_free_after_base_constructor.cres` | `n03_no_default_constructor.cres`, `n04_missing_base_call.cres`, `n05_uninitialized_field.cres`, `n69_constructor_returns_early.cres` bis `n84_field_lent_to_base_constructor.cres`, `n88_private_base_constructor.cres`, `n89_private_base_constructor_without_call.cres`, `n172_field_lent_during_implicit_base_constructor.cres`, `n173_first_field_read_without_parameters.cres`; Laufzeit `l25_constructor_sets_fields_on_every_path.cres`, `l27_base_constructor_after_own_fields.cres`, `l28_base_constructor_calls_down.cres`, `l62_constructors_that_only_store.cres` |
| R-7.6 Zwischenwerte in Feldinitialisierern (24.12.2026) | Laufzeit `l55_temporaries_of_field_initializers.cres` | – |
| R-7.10, R-7.11 `copy` | `a03_copy.cres` | `n06_missing_copy_in_subclass.cres`, `n90_copy_reads_inherited_field.cres`, `n124_copy_parameter_other_class.cres` bis `n129_copy_parameter_other_type_argument.cres`, `n141_copy_vector_of_class_without_copy.cres` bis `n152_copy_slice.cres`, `n175_copy_of_enum_with_uncopyable_inner_enum.cres`; Laufzeit `l29_copy_order.cres`, `l44_copy_parts_with_copy.cres` bis `l48_copy_failure_releases_parts.cres`, `l52_initializers_before_copy_body.cres` |
| R-7.12 Zyklen von Mixins | – | `n100_mixin_import_cycle.cres`, `n101_mixin_imports_itself_wider.cres` |
| R-7.13 – R-7.15 Überschreiben | `a02_inheritance.cres`; Laufzeit `l30_call_reaches_fulfilling_method.cres`, `l34_generic_method_fulfils_and_overrides.cres` | `n07_missing_override.cres`, `n08_non_virtual.cres`, `n09_different_mode.cres`, `n10_narrower_visibility.cres`, `n11_instantiate_abstract_class.cres`, `n85_base_call_without_body.cres` bis `n87_abstract_class_creates_itself.cres`, `n91_mixin_call_before_fields.cres`, `n111_override_with_stricter_constraint.cres`, `n155_override_with_shared_parameter.cres` |
| R-7.16, R-7.17 Überladen | `a05_overloading.cres` | `n12_return_type_only.cres`, `n13_ownership_only.cres`, `n14_ambiguous.cres`, `n31_literal_branch_does_not_fit.cres`, `n93_static_method_beside_abstract_method.cres` bis `n95_static_method_beside_requirement.cres`, `n104_mixin_declares_method_twice.cres`, `n105_mixin_requirement_beside_body.cres`, `n113_overload_empty_literal_ambiguous.cres` bis `n118_overload_no_marker_fits.cres`, `n160_overload_by_shared_form.cres`, `n161_overload_by_nullable_shared_form.cres`; Laufzeit `l13_argument_typed_by_parameter.cres`, `l14_literal_branches_overload.cres`, `l19_unmet_bound_drops_candidate.cres`, `l35_overload_with_literals.cres` bis `l37_overload_by_markers.cres`, `l40_overload_type_parameter_exact.cres`, `l51_overload_exact_type.cres`; R-4.44: `n60_inference_fixed_types_differ.cres`, `n61_inference_fixed_types_differ_reversed.cres` |
| R-7.17, R-7.27 Fehler in einem Argument statt „keine passende Methode“ (24.12.2026) | – | `n168_unknown_name_in_overloaded_call.cres`, `n169_unknown_method_in_overloaded_argument.cres`, `n170_unknown_name_in_inferred_call.cres` |
| R-7.3 `++` und `--` im Wert einer Konstante (30.12.2026) | – | `n181_static_const_initializer_increments.cres`, `n182_static_const_initializer_decrements_after.cres` |
| R-7.17, R-4.22 Zahlliteral an einem Mixin-Parameter (30.12.2026) | Laufzeit `l63_number_for_mixin_parameter.cres`, `l64_number_for_mixin_parameter_of_base.cres` | `n183_number_for_two_mixin_parameters.cres`, `n184_number_for_mixin_of_other_type.cres` |
| R-7.17 zwei Konstruktoren in einer Zeile (24.12.2026) | Laufzeit `l49_constructors_on_one_line.cres` | – |
| R-7.17 Literal, das in keinen Parametertyp passt (24.12.2026) | – | `n164_no_overload_for_long_literal.cres` |
| R-7.17 durch Typargumente gleiche Methoden (24.12.2026) | Laufzeit `l41_overloads_made_equal.cres` | `n120_overloads_made_equal.cres` |
| R-7.17, R-7.28, R-4.44 Auflösung gegen das Referenzmodell (1.1.2027) | Laufzeit `l68_overload_ranks_and_ties.cres`, `l69_overload_weak_and_choices.cres`, `l70_type_argument_from_two_imports.cres`, `l71_overload_argument_without_type.cres`, `l72_overload_null_and_wide_literal.cres`, `l73_overload_shapes_of_arguments.cres` | `n198_overload_marker_missing.cres`, `n199_overload_bound_before_lambda.cres`, `n200_overload_weak_value_for_objects.cres`, `n201_overload_choice_with_own_branch_for_weak.cres`, `n202_class_for_parameter_of_other_class.cres`, `n203_number_for_mixin_of_wider_type.cres`, `n204_void_is_no_type_argument.cres`, `n205_wrong_number_of_arguments.cres`, `n209_no_overload_with_this_number_of_arguments.cres`, `n210_error_in_argument_before_wrong_number.cres`, `n211_nested_empty_array_names_no_type.cres`, `n212_slice_variable_as_type_argument.cres`, `n214_wrong_lambda_at_same_function_type.cres`, `n215_unknown_name_in_lambda_for_void.cres`, `n216_lambda_parameter_of_another_type.cres`, `n217_lambda_parameter_with_mut.cres`, `n218_unknown_parameter_type_beside_base_class.cres` |
| R-7.17, R-7.24, R-7.28, R-7.30 Entscheidungen zu Auflösung und Ableitung (§24ad, 1.1.2027) | Laufzeit `l74_variants_without_valid_type_argument.cres`, `l75_overload_nullable_values.cres`, `l76_shared_arguments_name_types.cres`, `l77_type_parameter_at_its_constraints.cres`, `l78_null_left_of_coalesce_is_no_end.cres`, `l79_choice_with_null_does_not_fit_mixin.cres`, `l80_ranks_of_ends_and_elements.cres` | `n226_each_variant_better_once.cres`, `n227_equal_types_after_inference.cres`, `n228_vectors_are_not_compared_by_elements.cres`, `n229_rank_of_literal_from_elements_only.cres`, `n230_nullable_shared_for_weak_type_parameter.cres`, `n231_borrowed_object_for_shared_type_argument.cres`, `n232_shared_object_beside_base_class.cres`, `n233_type_parameter_at_mixin_beside_its_constraint.cres`, `n234_only_fitting_variant_with_unmet_where.cres`, `n237_where_clause_with_unknown_type_argument.cres` |
| R-7.15 `base.m()` bei einem Mixin mit Rumpf (1.1.2027) | Laufzeit `l82_base_call_reaches_body_from_second_mixin.cres` | – |
| R-7.13, R-7.17 statische Methoden verdecken geerbte mit gleicher Parameterliste; Auflösung nur nach den Köpfen (§24ae, 1.1.2027) | Laufzeit `l81_static_method_hides_inherited_one.cres`; Kapitel 8: `a12_discard_result_of_hiding_static_method.cres` | `n238_hidden_static_method_does_not_stand_in.cres`; Kapitel 8: `n449_discard_inherited_static_nodiscard.cres`; Kapitel 16: `n118_channel_duty_does_not_drop_a_variant.cres` |
| R-7.16, R-7.13, R-7.21 gleiche Parameterlisten trotz anderer Typ-Parameter (§24ad, 1.1.2027) | `a12_overloads_by_use_of_type_parameters.cres`, `a13_overloads_by_type_parameter_of_class.cres` | `n219_type_parameters_in_another_order.cres`, `n220_more_type_parameters.cres`, `n221_override_with_type_parameters_in_another_order.cres`, `n222_more_type_parameters_than_inherited.cres`, `n223_mixin_method_with_type_parameters_in_another_order.cres`, `n224_two_mixins_with_type_parameters_in_another_order.cres`, `n225_mixin_beside_inherited_method_with_more_type_parameters.cres`, `n235_static_and_instance_method_with_one_name.cres`, `n236_override_with_unused_type_parameter.cres` |
| R-7.4, R-7.25, R-7.27 die gewählte Variante an ihrem Empfänger (1.1.2027) | – | `n206_instance_method_in_static_method.cres`, `n207_static_method_through_object.cres`, `n208_where_new_unsatisfied_at_call.cres`, `n213_unknown_type_in_where.cres` |
| R-7.18 – R-7.22 Mixins | `a04_mixins.cres`; Laufzeit `l31_mixin_with_different_type_arguments.cres`, `l32_mixin_imported_again.cres`, `l50_override_on_requirement.cres`, `l53_own_parameter_with_shared_type.cres` | `n15_mixin_conflict.cres`, `n16_missing_requirement.cres`, `n17_static_mixin_member.cres`, `n58_generic_mixin_two_type_arguments.cres`, `n59_generic_mixin_two_type_arguments_reversed.cres`, `n106_mixin_against_inherited_method.cres` bis `n110_override_fits_base_but_not_mixin.cres`, `n112_requirement_with_other_constraint.cres`, `n153_requirement_met_by_private_method.cres`, `n154_requirement_met_by_inherited_protected_method.cres`, `n156_requirement_with_shared_parameter.cres` bis `n159_mixin_method_made_private.cres` |
| R-7.23 – R-7.28 Generics | `a06_generics.cres`; Laufzeit `l26_class_type_arguments_static.cres`, `l33_many_type_arguments.cres`, `l38_type_arguments_keep_shared.cres`, `l39_type_argument_from_lambda.cres`, `l61_type_argument_lent_and_taken_shared.cres` | `n18_new_without_constraint.cres`, `n19_unsatisfied_constraint.cres`, `n20_method_without_constraint.cres`, `n92_type_argument_from_two_imports.cres`, `n98_duplicate_type_parameter.cres`, `n99_duplicate_method_type_parameter.cres`, `n119_type_argument_shared_and_own.cres`, `n197_constant_with_function_of_type_parameter.cres` |
| R-7.25, R-7.26 Schranken im Kopf einer Klasse, im Import, an Feldern und in Signaturen, auch mit einem Typ-Parameter als Typargument (30.12.2026) | `a11_bounds_in_heads.cres` | `n185_constraint_in_class_head.cres` bis `n193_constraint_beside_where_method_new.cres` |
| R-7.26 Schranke mit einem anderen Typargument (30.12.2026) | – | `n196_constraint_with_another_argument.cres` |
| R-11.8 unbekannter Typ in einer Schranke (30.12.2026) | – | `n194_unknown_constraint.cres`, `n195_unknown_type_in_constraint.cres` |
| R-7.26 `shared X` und `weak X` als Typargument (24.12.2026) | Laufzeit `l56_comparison_of_elements_locks_objects.cres` | `n166_shared_argument_own_mixin.cres`, `n167_weak_type_parameter_under_constraint.cres` |
| R-7.29 Copyable | Laufzeit `l15_copyable_type_parameter.cres` | `n32_copyable_owned_class.cres`, `n33_copyable_enum_with_data.cres`, `n34_copyable_vector.cres`, `n35_copyable_func.cres`, `n36_copyable_open_parameter.cres`, `n41_copyable_as_type.cres`, `n42_import_copyable_in_class.cres`, `n43_import_copyable_in_mixin.cres`, `n45_copy_of_parameter_without_copyable.cres` |
| R-7.30 where | Laufzeit `l16_where_clause.cres` | `n37_where_unsatisfied_at_call.cres`, `n38_where_on_virtual_method.cres`, `n39_where_on_override.cres`, `n40_where_unknown_parameter.cres`, `n44_where_method_from_method_without_where.cres` |
