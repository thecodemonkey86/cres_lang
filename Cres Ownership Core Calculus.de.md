# Cres Ownership-Kernkalkül (Kapitel 5)

[English](Cres%20Ownership%20Core%20Calculus.md)

Dieses Dokument ist Kapitel 5 der Sprachspezifikation; alle Kapitel zeigt das „Cres Spezifikationsgerüst“. Es beschreibt Ownership und Borrowing als kleine Kernsprache **FCres** mit Typregeln, Auswertungsregeln und einem Sicherheitssatz, nach dem Vorbild von Featherweight Java.

Die Oberflächensprache wird in Abschnitt 7 auf FCres abgebildet. Die Regeln dort sind normativ für den Compiler; FCres selbst ist ein Hilfsmittel für Spezifikation und Beweis, keine Sprache, die jemand schreibt.

Abschnitt 2 enthält Festlegungen, die beim Ausarbeiten über die bisherigen Designentscheidungen hinaus nötig wurden. Sie sind am 18.11.2026 entschieden worden (siehe „Cres Designentscheidungen“, Abschnitt 17).

## 1. Idee in drei Sätzen

1. **Eigentumsbaum.** Jedes Objekt hat genau einen Besitzer: eine lokale Variable, ein Feld eines anderen Objekts oder – bei `shared` – einen Referenzzähler. Freigegeben wird ein Objekt genau dann, wenn sein Besitzer es aufgibt.
2. **Lexikalische Borrows.** Borrows stehen nie in Feldern. Eine Methode kann einen Borrow zurückgeben, aber nur einen, der von `this` ausgeht (V-4); an der Aufrufstelle gilt er als Loan auf den Empfänger. Jeder Borrow lebt damit genau so lange wie ein Aufruf, eine Anweisung oder ein Block. Der Compiler verwaltet deshalb eine einfache Menge aktiver „Loans“ statt Lifetimes und verbietet für deren Dauer alle Zugriffe, die den Besitzweg ändern könnten.
3. **Dynamische Sperre für `shared`.** Auf ein `shared`-Objekt können mehrere Variablen zeigen, die der Compiler nicht unterscheiden kann. Für sie gilt die Exklusivitätsregel deshalb zur Laufzeit: Das Objekt trägt einen Sperrzustand, ein Konflikt ist ein Programmfehler (`BorrowError`, R-9.2). Programme ohne `shared` haben keine Laufzeitprüfung (Satz 5.3).

## 2. Neue Festlegungen

V-1 bis V-11 sind entschieden; V-3 ist gegenüber dem ersten Vorschlag um `take` erweitert. V-12 ist beim Umsetzen in der ersten Implementierung entstanden und am 21.11.2026 angenommen worden; V-13 ist beim Vergleich mit dem Modell aufgefallen und am 21.11.2026 angenommen worden; V-14 ist mit dem Interpreter (Meilenstein M4) entstanden und am 22.11.2026 angenommen worden. V-15 ist in Meilenstein M5 entstanden und am 22.11.2026 angenommen worden.

| Nr. | Festlegung | Begründung |
|---|---|---|
| V-1 | `shared`-Objekte sind veränderbar. Die Exklusivität wird für sie zur Laufzeit geprüft (Sperrzustand pro Objekt); ein Verstoß wirft `BorrowError` – in **beiden** Modi, weil die Prüfung die Speichersicherheit trägt. | Ohne Prüfung könnte über einen zweiten `shared`-Alias ein Vektor wachsen, über den gerade iteriert wird. Alternative: `shared` nur lesend; dann lassen sich Graphen und Beobachter-Strukturen nicht verändern. |
| V-2 | Ein Pfad geht nie *durch* ein `shared`- oder `weak`-Feld hindurch. `this.next.name()` übersetzt der Compiler in eine lokale Kopie: `shared Node t = this.next; t.name();`. Das Schreibrecht richtet sich dabei weiter nach dem geschriebenen Pfad: Ist `this.next` dort nur lesbar (V-8, Tabelle in 3.1), dann ist es auch die Hilfsvariable `t` (präzisiert am 24.12.2026). Die Hilfsvariable lebt bis zum Ende der Anweisung, in der der Aufruf, das Argument oder der Operand steht, und endet mit ihren Zwischenwerten (V-7); für eine `ref`-Variable, eine lokale Slice und die Quelle einer Schleife lebt sie so lange wie diese. Ersetzt der Rest der Anweisung den Verweis im Feld, wird das alte Objekt also erst am Ende der Anweisung freigegeben (ergänzt am 24.12.2026). | Die Sperre braucht eine Variable, die das Objekt für die Dauer des Zugriffs am Leben hält. Entspricht der Regel aus Abschnitt 4 der Designentscheidungen, dass nullbare Felder vor dem Zugriff in eine lokale Variable geholt werden. |
| V-3 | Aus einem Feld kann nicht herausbewegt werden. Stattdessen gibt es zwei eingebaute Funktionen: `replace(mut x.f, neu)` setzt den neuen Wert ein und gibt den alten zurück; `take(mut x.f)` gibt es nur für nullbare Felder, es setzt das Feld auf `null` und gibt den alten Wert zurück. Seit M54 gilt dasselbe für Tupelelemente: Aus `t.i` wird nicht verschoben, `replace(mut t.i, neu)` und `take(mut t.i)` gehen (Kapitel 4, R-4.49). Allgemein nehmen `replace` und `take` jeden Ort, der `mut`-Argument sein darf und dessen Wert ersetzt werden darf: eine Variable, ein Feld, ein Element, ein Tupelelement, einen Borrow oder ein Ergebnis `ref mut T` mit kopierbarem Typ (R-5.26); nicht das Objekt hinter einem `mut`-Parameter, einer `ref mut`-Bindung, einer Schleifenvariable mit `mut` oder einem Ergebnis `ref mut T` (präzisiert am 17.12.2026, alle kopierbaren Typen seit dem 24.12.2026). Auf eine Variable wirken sie wie eine Zuweisung, auch auf ihre Verengung (Kapitel 6, R-6.11). | Ein Feld ohne Wert wäre ein Loch im Objekt. `take(mut x.f)` ist gleichbedeutend mit `replace(mut x.f, null)` und im Kalkül deshalb kein eigenes Konstrukt. |
| V-4 | ~~In Version 1 geben Methoden keine Borrows zurück.~~ **Geändert am 21.11.2026:** Eine Methode darf einen Borrow zurückgeben, der von `this` ausgeht (`ref V get(K k)`). An der Aufrufstelle gilt er als Loan auf den Empfänger, bis zum Ende der Anweisung oder, mit `ref` gebunden, bis zum Blockende (R-5.23, R-5.24). | Ohne Borrow-Rückgabe wären `map.get(k)`, `list.first()` und Iteratoren über `own`-Elemente unmöglich. Weil der Borrow nur von `this` ausgehen darf, reicht ein Loan auf den Empfänger; Lifetimes sind weiter nicht nötig. |
| V-5 | Ein Move darf in nur einem Zweig eines `if` stehen. Danach gilt die Variable als verschoben; ob sie freigegeben werden muss, entscheidet zur Laufzeit ein Drop-Flag. | Wie in Rust; vermeidet unnötige Fehlermeldungen. |
| V-6 | `weak` entsteht nur aus `shared` oder `weak` (V-13). Zugriff über `w.lock()`, das `shared T?` liefert; danach greift die Null-Prüfung aus Kapitel 6. | Kein neues Sprachmittel nötig. |
| V-7 | Freigabereihenfolge: lokale Variablen am Blockende in umgekehrter Deklarationsreihenfolge. Scheitert dabei ein Destruktor, geht die Freigabe des Übrigen in derselben Reihenfolge weiter (Kapitel 9, R-9.14; ergänzt am 24.12.2026). Bei einem Objekt zuerst der Destruktor, dann die Felder in umgekehrter Deklarationsreihenfolge, die Felder der Basisklasse zuletzt. Die Teile eines Tupels, die Daten einer Enum-Variante und die erfassten Werte eines `own`-Lambdas (in der Reihenfolge, in der sein Rumpf sie zuerst nennt) gehen rückwärts wie Felder, die Elemente eines Vektors und eines festen Arrays dagegen von vorn nach hinten, auch bei `clear()` und wenn der ganze Wert ersetzt wird; für die Sammlungen der Standardbibliothek steht die Reihenfolge in Kapitel 13 (ergänzt am 24.12.2026). Zwischenwerte einer Anweisung (Ergebnisse von Aufrufen und Ausdrücken, die an nichts gebunden werden) am Ende der Anweisung, der zuletzt entstandene zuerst; das gilt auch für die Bedingung von `if`, `while`, `for`, `do` und `?:` und nach `base(…)` (M54, entschieden am 14.12.2026), ebenso für den Anfangsteil einer `for`-Schleife, der vor der ersten Prüfung der Bedingung endet, und für ihre Fortschaltung in jedem Durchlauf (in einer Liste ist jeder Ausdruck eine eigene Anweisung; ergänzt am 24.12.2026). | Wie C++. |
| V-8 | Ein lesender Borrow schützt alles, was über `own`-Kanten erreichbar ist. Ein über ein `shared`-Feld erreichtes Objekt bleibt veränderbar (mit Laufzeitprüfung nach V-1), aber nur über andere Halter und über eine Kopie des Verweises (`shared Leaf x = this.leaf; x.bump();`). Der Pfad selbst ist nur lesbar: `this.leaf.bump();` ist in einer Methode ohne `mut` ein Fehler (R-5.10), ebenso der Weg über einen Parameter ohne `mut`, eine `ref`-Variable, eine Schleifenvariable ohne `mut` und ein Ergebnis `ref T` (F-10, präzisiert am 24.12.2026). | Wer ein `shared`-Feld lesen kann, kann sich ohnehin eine eigene `shared`-Kopie holen; ein tieferer Schutz wäre nicht durchsetzbar. `const` bleibt eine reine Oberflächenprüfung. |
| V-9 | Werte vom Typ `shared T` werden bei Zuweisung und Übergabe implizit kopiert (Zähler + 1). Aus `own` wird `shared` nur, wenn das Ziel ausdrücklich den Typ `shared` hat (Variable, Feld oder Parameter): `shared Foo s = f;` verschiebt `f`. Umgekehrt wird aus `shared` nie `own`; dafür gibt es `copy(s)` (Kapitel 7, R-7.11). Vor einem Tupel mit einem nicht kopierbaren Teil, einem Funktionstyp und einem Enum mit Daten entsteht dabei ein geteilter Wert (Kapitel 4, R-4.53); vor einem kopierbaren Typ ändert `shared` nichts (R-4.52). | Präzisiert „shared wird nie implizit abgeleitet“. |
| V-10 | Im Konstruktor müssen alle Felder ohne Standardwert gesetzt sein, bevor `this` anders als zum Setzen von Feldern verwendet wird; in einer Unterklasse muss außerdem der Basiskonstruktor gelaufen sein (R-7.6, seit dem 24.12.2026). | Sonst gäbe es halb initialisierte Objekte. |
| V-11 | Eine Exception, die einen Destruktor verlässt, beendet das Programm. | Wie C++; vermeidet doppelte Ausnahmen beim Unwinding. |
| V-12 | (angenommen am 21.11.2026) Klarstellung zu R-5.15 und R-5.16 für die Oberfläche: Ein Zweig, der nicht normal endet (Kapitel 6, Abschnitt 3.3: `return`, `throw`, `break`, `continue`, `fail`), trägt zum Zustand nach dem `if` nichts bei; ebenso bei `switch`, Schleifen und `try`. Nach `if (fehler) { verbrauche(a); return; } a.run();` ist `a` verfügbar. Ein `break` bringt seinen Zustand an das Ende der Schleife, ein `continue` an den Schleifenkopf. Liegt ein `finally`-Block dazwischen, zählt der Zustand nach diesem Block (Kapitel 9, R-9.17). | FCres hat kein `return` und kein `throw`, deshalb sagt R-5.15 dazu nichts. Die Regel ist dieselbe wie für die Verengung (R-6.8) und wie in Rust; zur Laufzeit gibt es auf dem fortgesetzten Weg keinen Move, also auch kein Drop-Flag-Problem. Ohne sie wäre jeder Move vor einem frühen Ausstieg ein Fehler. |
| V-13 | (angenommen am 21.11.2026) Ein `own`-Wert an einem `weak`-Ziel (Variable, Feld, Parameter), etwa `weak Foo w = new Foo();` oder `n.w = a;`, ist ein Fehler (R-4.41): `weak` entsteht nur aus `shared` oder `weak` (V-6). Das gilt auch für den eigenen Zweig einer Auswahl, deren anderer Zweig geteilt ist, etwa `weak Foo? w = c ? a : s;` (entschieden am 29.12.2026). Man schreibt `shared Foo s = a; weak Foo w = s;`. FCres `demote share e` entspricht an der Oberfläche diesem Umweg über eine `shared`-Variable. | Das Objekt wäre sonst sofort freigegeben und der `weak`-Verweis tot; so etwas ist fast immer ein Versehen. Beim Vergleich mit dem FCres-Modell aufgefallen. |
| V-14 | (angenommen am 22.11.2026) Klarstellung zu V-7 bei Vererbung: Zuerst laufen alle Destruktoren, von der Klasse des Objekts bis zur obersten Basisklasse; danach werden alle Felder in umgekehrter Deklarationsreihenfolge freigegeben, die Felder der Unterklasse zuerst, die der Basisklasse zuletzt. Wirft ein Konstruktor (R-9.13), laufen die Destruktoren des fertigen Basisanteils, danach werden alle schon gesetzten Felder ebenso freigegeben, auch die der Unterklassen, wenn ein Basiskonstruktor wirft (R-7.6). Während der Destruktoren ist das Objekt vollständig; virtuelle Aufrufe gehen an die Klasse des Objekts. | So verlangen es die Laufzeittests `l02_destructors.cres` (Kapitel 7) und `l03_constructor_throws.cres` (Kapitel 9); die andere Lesart (Destruktor und Felder je Klasse abwechselnd) widerspricht dem zweiten. |
| V-15 | (angenommen am 22.11.2026) Ein `own`-Objekt einer Klasse ohne Destruktor lässt sich in seine Felder zerlegen: `(K k, V v) = e;` (R-5.25). Das Objekt wird dabei verschoben und ohne Destruktor freigegeben; seine Felder gehen an die neuen Variablen über. V-3 bleibt: Aus einem Feld wird weiter nie einzeln verschoben. Damit lässt sich etwa `V? Map.remove(K key)` in Cres schreiben. Präzisiert am 18.12.2026 (F-14): Hält die Variable ein Objekt einer Unterklasse, wird es bis zur statischen Klasse freigegeben wie bei `drop` (Destruktoren der Unterklassen, dann ihre Felder rückwärts); nur die Felder der statischen Klasse gehen an die Variablen. | Moves aus einzelnen Feldern (wie Rust) hätten halb verschobene Objekte, Drop-Flags je Feld und erweiterte Invarianten verlangt; das Zerlegen braucht nur eine neue Anweisung, `Γ` und die Invarianten bleiben unverändert. Ein Destruktor sähe ein Objekt ohne Felder, deshalb gilt die Regel nur für Klassen ohne Destruktor. |

## 3. Die Kernsprache FCres

### 3.1 Syntax

```
Programm     P ::= K₁ … Kₙ
Klasse       K ::= class C : D { F₁ … Fₙ  M₁ … Mₖ  destructor() { s̄ } }
Feld         F ::= S f;
Methode      M ::= S m(T₁ x₁, …, Tₙ xₙ) μ { s̄ return e; }
               |  brw(κ, C') m(T₁ x₁, …, Tₙ xₙ) μ { s̄ return &κ q; }    liefert einen Borrow (R-5.23)
Modus        μ ::= ro | mut

Speichertyp  S ::= int | own C | shared C | weak C
Parametertyp T ::= S | ref C | mut C
Borrow-Art   κ ::= ro | mut

Ort          p ::= x | p.f
Ausdruck     e ::= n                     Zahl (steht für alle primitiven Werte und string)
               |  copy p                 Wert kopieren (nur int, shared, weak)
               |  move x                 Besitz übergeben
               |  new C(e₁, …, eₙ)       Objekt erzeugen, ein Wert pro Feld
               |  share e                own C  →  shared C
               |  demote e               shared C  →  weak C
               |  replace(p.f, e)        Feld neu setzen, alter Wert ist das Ergebnis
               |  p.m(b₁, …, bₙ)         Methodenaufruf
Argument     b ::= e | &κ p
Anweisung    s ::= S x = e;              Deklaration
               |  x = e;  |  p.f = e;    Zuweisung, alter Wert wird freigegeben
               |  e;                     Ergebnis wird freigegeben
               |  if (p) { s̄ } else { s̄ }
               |  while (p) { s̄ }
               |  borrow x = &κ p { s̄ }              Borrow mit Block
               |  upgrade x = p { s̄ } else { s̄ }     weak → shared, falls lebendig
               |  borrow x = p.m(b̄) { s̄ }            Borrow-Rückgabe binden (R-5.24)
               |  (S₁ x₁, …, Sₙ xₙ) = move y;          own-Objekt zerlegen (R-5.25)
```

Entsprechung zur Oberfläche: `ref C` ist ein Parameter `Foo`, `mut C` ein Parameter `mut Foo`, `own C` eine lokale Variable `Foo` oder ein Parameter `own Foo`; `μ = mut` ist eine Methode mit `mut` hinter der Parameterliste. Felder haben nur Speichertypen; dass Borrows nicht in Feldern stehen, ist damit schon syntaktisch erzwungen.

Annahmen: Alle Variablennamen eines Methodenrumpfs sind verschieden (sonst umbenennen). `D` ist die Basisklasse, `Object` hat keine Felder und Methoden. `felder(C)` und `methode(m, C)` liefern wie in Featherweight Java die geerbten und eigenen Felder bzw. die Signatur. Die Klassentabelle ist wohlgeformt (F-15): Die Klassennamen sind verschieden, jede Basisklasse ist bekannt, die Vererbung hat keinen Zyklus, die Namen in `felder(C)` sind verschieden (ein geerbtes Feld wird nicht erneut deklariert), die Methodennamen einer Klasse sind verschieden, und jede Klasse in einem Feld- oder Parametertyp ist bekannt. Verstöße meldet R-5.22.

**Zugriffspfade der Oberfläche (M59).** Ein Ort `p` des Kalküls ist eine Variable mit Feldern. Die Oberfläche schreibt Orte länger: Ein **Zugriffspfad** besteht aus einer **Wurzel** und **Schritten** von der Wurzel zum Ort; eine Klammer ist kein Schritt (V-14.6). Der Ort des Kalküls, auf dem eine Leihe liegt, ist der längste Anfang aus Variable, Feldern, Tupelelementen und Elementen (alle Elemente eines Behälters sind ein Ort `p[]`); `as` und ein Bereich beenden ihn. Was ein Schritt vom Schreibrecht des Orts darunter behält, ob eine Leihe durch ihn auf den Ort darunter geht und was die Laufzeit an ihm sperrt (V-1, V-2), steht in den beiden Tabellen. R-4.49, R-5.7, R-5.9, R-5.17, R-5.24, R-8.18 und R-8.19 verweisen hierher, wo sie Formen von Orten nennen.

| Wurzel | Schreibrecht | Leihe | Regeln |
|---|---|---|---|
| Variable, `this`, Feld von `this` ohne `this` | nach der Art der Variable (eigene, `const`, Borrow mit `ro` oder `mut`, Schleifenvariable) und dem Modus der Methode | auf dem Ort des Kalküls | R-5.9, R-5.13, R-5.17, R-8.18 |
| statische Konstante (`K::C`, im Rumpf `C`) | keines | lesend binden ohne Leihe, auch ein Element mit Index | R-8.18, R-5.17/j (F-8) |
| Ergebnis `ref T` oder `ref mut T` einer Methode | nach `κ`: unter `ref T` nichts außer dem Objekt hinter einem Verweis, für den `T` steht (F-33), unter `ref mut T` alles außer dem Aufruf selbst als Ziel | auf dem Empfänger bis zum Ende der Anweisung, gebunden bis zum Blockende | R-5.24 |
| Ergebnis vom Typ `shared T`, das ein geteiltes Objekt hält (R-4.52) | alles wie unter einer `shared`-Variable, außer dem Aufruf selbst als Ziel | keine: ein Ort darunter wird lesend gebunden und hält den Verweis bis zum Blockende (R-5.24/m, R-5.17/g, F-16), mit `ref mut` nicht | R-5.24, V-2 |
| anderer Zwischenwert (Literal, Wertergebnis) | die Felder eines Objekts darin; ein Pfad nur aus Elementen ist kein Ziel und kein `mut`-Argument | keine: kein Ort zum Binden | R-8.19/u, R-8.19/v, R-5.24/m |
| Auswahl `b ? x : y`, `x ?? y` | das beider Seiten; ein Tupelelement darunter ist nur ein Ziel, wenn jede Seite geteilt ist (F-44) | auf beiden Seiten, überall, wo ein Ort geliehen würde (4.2): Argument, Empfänger, Operand eines Vergleichs, aufgerufener Funktionswert, Gegenstand eines `switch`, Quelle einer Schleife oder Kette; als Anfang eines Pfads lesend, solange ein Index, eine Grenze oder bei einem Ziel die rechte Seite läuft. Zur Laufzeit gesperrt ist nur die Quelle, aus der der Wert kommt (F-28). Einen Ort darunter bindet `ref` nur, wenn jede Seite geteilt oder `null` ist (F-35) | R-8.4, R-5.9, R-5.10, R-5.17, R-8.19, R-8.24 |

| Schritt | Form | Schreibrecht | Leihe | Sperre |
|---|---|---|---|---|
| Feld | `p.f` | wie `p` | auf `p.f`, damit auf jedem Präfix | Ist `p` vom Typ `shared T`, das Objekt von `p` |
| Tupelelement | `p.i` | wie `p`; unter einer `const`-Variable, die nicht selbst einen geteilten Wert hält (R-8.18), und unter einem Zwischenwert kein Ziel (Teil des Werts) | auf `p.$i` | wie Feld |
| Element | `p[e]` | wie `p`; der Index läuft vor der rechten Seite, der Ort wird danach bestimmt (R-8.4) | auf `p[]` | wie Feld |
| Bereich | `p[a..b]` | wie `p` (Schleife und `mut`-Argument, R-8.19) | auf dem Ort, an dem der Pfad beginnt, lesend bis zum Ende der Anweisung, gebunden bis zum Blockende | die `shared`-Wurzel des Orts darunter (Sperren für Bereiche) |
| sicherer Zugriff | `p?.f`, `p?.i`, auch mit `[e]` und `[a..b]` dahinter (R-6.16) | nur Lesen und lesendes Binden: kein Ziel, kein `mut`-Argument, kein `ref mut`, kein `replace` oder `take` | gebunden auf dem Ort, an dem der Pfad beginnt, bis zum Blockende | wie Feld |
| Umwandlung | `(p as C)` | wie `p`; `as` liefert einen Borrow oder `null` und keinen Platz, an dem ein `C?` steht: selbst kein Ziel und nichts für `replace` und `take` | `ref` bindet den Ort unter dem `as`; ein Pfad dahinter leiht den Ort, an dem er beginnt | keine eigene |

Eine Abfrage auf dieser Form entscheidet in den Prüfern (`AccessPath` in `crescc` und `cresc`) und in beiden Laufzeiten von `crescc` (`PlaceRt`), wo vorher je Form eigene Funktionen den Syntaxbaum hinabliefen.

### 3.2 Hilfsbegriffe

**Umgebung.** `Γ` ordnet jeder Variablen einen Typ und einen Zustand zu: `Γ(x) = (τ, z)` mit `τ` ein Speicher- oder Parametertyp und `z ∈ {●, ○}` (verfügbar, verschoben). Für Ortsprüfungen gilt nur `●`.

**Wurzel und Präfix.** `wurzel(p)` ist die Variable am Anfang von `p`. `p ⊑ q` heißt: `p` ist Präfix von `q` (`x.a ⊑ x.a.b`).

**Objektorte.** `obj(p) = C` gilt, wenn `Γ ⊢ p : τ` und
- `τ ∈ {own C, ref C, mut C}`, oder
- `τ = shared C` und `p` ist eine Variable (V-2).

Nur über Objektorte darf man weiter in Felder gehen oder einen Borrow nehmen.

**Ortstypisierung** `Γ ⊢ p : τ`:

```
(O-Var)   Γ(x) = (τ, ●)                ⟹   Γ ⊢ x : τ
(O-Feld)  obj(p) = C    S f ∈ felder(C)  ⟹   Γ ⊢ p.f : S
```

**Schreibrecht.** `schreibbar(p)` gilt, wenn `Γ(wurzel(p))` nicht den Typ `ref C` hat.

**Loans.** `L` ist eine Menge von Paaren `(κ, p)`: In diesem Rahmen besteht gerade ein Borrow der Art `κ` auf den Ort `p`.

**Überlappung.** `p ⋈ q` gilt, wenn `wurzel(p) = wurzel(q)` und
- `p ⊑ q` oder `q ⊑ p`, oder
- die gemeinsame Wurzel hat den Typ `shared C` (ein `shared`-Objekt wird als Ganzes gesperrt, siehe 4.3). Vor einem kopierbaren Typ ändert `shared` nichts (R-4.52): `shared (i64, i64) t` hat die Orte und Leihen von `(i64, i64) t`.

**Erlaubter Zugriff.** `erlaubt_L(κ, p)` gilt, wenn für alle `(κ', q) ∈ L` gilt: `¬(p ⋈ q)` oder `κ = κ' = ro`.

Lesen ist ein Zugriff der Art `ro`; Schreiben, Move und `&mut` sind Zugriffe der Art `mut`.

**Vereinigung von Zuständen.** `Γ₁ ⊔ Γ₂` ist punktweise `● ⊔ ● = ●`, sonst `○`. `Γ₁ ⊒ Γ₂` heißt: Jede in `Γ₂` verfügbare Variable ist auch in `Γ₁` verfügbar. `Γ|V` schränkt auf die Variablen `V` ein.

## 4. Statische Semantik

Urteile:

- `Γ; L ⊢ e : S ⊣ Γ'` – Ausdruck `e` hat Typ `S`; danach gilt `Γ'` (Moves sind eingetragen).
- `Γ; L ⊢ b : T ⊣ Γ'; L'` – Argument `b` passt zu Parametertyp `T`; `L'` enthält zusätzlich den Loan für die Dauer des Aufrufs.
- `Γ; L ⊢ s̄ ⊣ Γ'` – Anweisungsfolge.

Jede Regel trägt die Nummer, unter der sie in der Spezifikation und der Testsuite geführt wird.

### 4.1 Ausdrücke

```
R-5.1 (T-Zahl)
    ─────────────────────────
    Γ; L ⊢ n : int ⊣ Γ

R-5.2 (T-Kopie)
    Γ ⊢ p : S    S ∈ {int, shared C, weak C}    erlaubt_L(ro, p)
    ─────────────────────────────────────────────────────────────
    Γ; L ⊢ copy p : S ⊣ Γ

R-5.3 (T-Move)
    Γ(x) = (S, ●)    S ∈ {own C, shared C}    erlaubt_L(mut, x)
    ─────────────────────────────────────────────────────────────
    Γ; L ⊢ move x : S ⊣ Γ[x ↦ (S, ○)]

R-5.4 (T-Neu)
    felder(C) = S₁ f₁ … Sₙ fₙ    Γ₀ = Γ    Γᵢ₋₁; L ⊢ eᵢ : Sᵢ ⊣ Γᵢ  (i = 1…n)
    ──────────────────────────────────────────────────────────────────────────
    Γ; L ⊢ new C(e₁, …, eₙ) : own C ⊣ Γₙ

R-5.5 (T-Share)
    Γ; L ⊢ e : own C ⊣ Γ'
    ──────────────────────────────
    Γ; L ⊢ share e : shared C ⊣ Γ'

R-5.6 (T-Demote)
    Γ; L ⊢ e : shared C ⊣ Γ'
    ──────────────────────────────
    Γ; L ⊢ demote e : weak C ⊣ Γ'

R-5.7 (T-Ersetzen)
    Γ; L ⊢ e : S ⊣ Γ'    Γ' ⊢ p.f : S    schreibbar(p.f)    erlaubt_L(mut, p.f)
    ───────────────────────────────────────────────────────────────────────────
    Γ; L ⊢ replace(p.f, e) : S ⊣ Γ'
```

Bei R-5.3 kann nur eine Variable mit Speichertyp verschoben werden. Parameter vom Typ `ref C` oder `mut C` und `this` haben keinen Speichertyp und sind damit ausgeschlossen. Aus Feldern wird nie verschoben (V-3).

Bei R-5.7 werden wie bei einer Zuweisung zuerst die Aufrufe und Indizes des Orts geprüft, dann `e` und danach der Ort selbst (Kapitel 8, R-8.4; präzisiert am 24.12.2026); `replace(x.f, f(move x))` ist deshalb ein Fehler.

### 4.2 Aufrufe und Argumente

```
R-5.8 (T-Arg-Wert)
    Γ; L ⊢ e : S ⊣ Γ'
    ─────────────────────────
    Γ; L ⊢ e : S ⊣ Γ'; L

R-5.9 (T-Arg-Borrow)
    obj(p) = C    erlaubt_L(κ, p)    κ = mut ⟹ schreibbar(p)
    ──────────────────────────────────────────────────────────
    Γ; L ⊢ &κ p : brw(κ, C) ⊣ Γ; L ∪ {(κ, p)}
          mit brw(ro, C) = ref C,  brw(mut, C) = mut C

R-5.10 (T-Aufruf)
    obj(p) = C    methode(m, C) = S m(T₁, …, Tₙ) μ
    erlaubt_L(μ, p)    μ = mut ⟹ schreibbar(p)
    Γ₀ = Γ    L₀ = L ∪ {(μ, p)}
    Γᵢ₋₁; Lᵢ₋₁ ⊢ bᵢ : Tᵢ ⊣ Γᵢ; Lᵢ   (i = 1…n)
    ───────────────────────────────────────────────
    Γ; L ⊢ p.m(b₁, …, bₙ) : S ⊣ Γₙ
```

Der Empfänger und die Argumente werden von links nach rechts geprüft; jeder Borrow bleibt bis zum Ende des Aufrufs in der Loan-Menge. Damit ist ausgeschlossen:

- `p.m(&mut p.f)` bei einer `mut`-Methode `m` (Empfänger und Argument überlappen),
- `f(&mut a, &a)` und `f(&mut a, &mut a)`,
- `f(move a, &a)` (nach dem Move ist `a` nicht mehr verfügbar) und `f(&a, move a)` (Move während eines Loans).

Erlaubt ist `swap(&mut p.links, &mut p.rechts)`, weil sich die Orte nicht überlappen.

**Was ein Aufruf leiht (präzisiert am 23.12.2026).** R-5.9 und R-5.10 gelten an jeder Stelle, an der die Oberflächensprache Code des Programms aufruft:

- Geliehen wird jeder Ort, von dem der Wert kommen kann: bei `b ? x : y` und `x ?? y` beide Seiten, bei einem Pfad hinter `(x as C)` der Ort `x`. `f(b ? a : c, mut a)` ist deshalb ein Fehler wie `f(a, mut a)`. Das gilt für ein Argument, einen Empfänger, die Quelle einer Schleife oder Kette (R-5.17, R-13.110) und den Gegenstand eines `switch` mit Borrow-Bindung (R-8.24).
- `a == b`, `a != b` und die Ordnungsvergleiche rufen für Objekte `equals` und `compareTo` (R-4.24, R-13.7): `a` ist dabei geliehen wie ein Empfänger, `b` wie ein Argument. `it == change()` ist ein Fehler, wenn `change` das Feld `it` ersetzen darf. Dasselbe gilt für ein Tupel, das nicht kopierbar ist, und für die beiden Argumente von `same`. Ein kopierbarer linker Operand steht dagegen fest, sobald er ausgewertet ist (R-5.26, R-8.2).
- Ein Funktionswert ist während seines Aufrufs geliehen wie ein Empfänger, schon solange die Argumente ausgewertet werden (R-10.17): `f(eat(f))` ist ein Fehler, wenn `eat` sein Argument als `own` nimmt.
- Ein normales Lambda leiht, was es erfasst, bis zum Ende des Aufrufs (R-10.7), also auch während der Argumente nach ihm, und zwar für jeden Typ: `f(() => { n = 9; return n; }, n)` ist auch mit `i64 n` ein Fehler. Ein kopierbarer Wert, der vor dem Lambda steht, ist schon kopiert.
- Ein Argument mit primitivem Typ oder `string`, auch nullbar (`i64?`, `string?`), ist eine Kopie und leiht nichts.
- Von den eingebauten Funktionen ändern nur `replace` und `take` ein Argument am Ort: Ihr erstes verlangt `mut` wie das Argument zu einem `mut`-Parameter. An jedem anderen Argument von `replace`, `print`, `fail`, `assert` und `same` ist `mut` ein Fehler (präzisiert am 24.12.2026).
- Welchen Typ der Ort eines `mut`-Arguments haben muss, steht in Abschnitt 7 („Der Typ am Ort“).

### 4.3 Anweisungen

```
R-5.11 (T-Dekl)
    x ∉ dom(Γ)    Γ; L ⊢ e : S ⊣ Γ'
    ─────────────────────────────────────────
    Γ; L ⊢ S x = e; ⊣ Γ', x ↦ (S, ●)

R-5.12 (T-Zuw-Var)
    Γ(x) = (S, z)    Γ; L ⊢ e : S ⊣ Γ'    erlaubt_L(mut, x)
    ─────────────────────────────────────────────────────────
    Γ; L ⊢ x = e; ⊣ Γ'[x ↦ (S, ●)]

R-5.13 (T-Zuw-Feld)
    Γ; L ⊢ replace(p.f, e) : S ⊣ Γ'
    ─────────────────────────────────
    Γ; L ⊢ p.f = e; ⊣ Γ'

R-5.14 (T-Ausdr)
    Γ; L ⊢ e : S ⊣ Γ'
    ─────────────────────
    Γ; L ⊢ e; ⊣ Γ'

R-5.15 (T-If)
    Γ ⊢ p : int    erlaubt_L(ro, p)    Γ; L ⊢ s̄₁ ⊣ Γ₁    Γ; L ⊢ s̄₂ ⊣ Γ₂
    ──────────────────────────────────────────────────────────────────────
    Γ; L ⊢ if (p) { s̄₁ } else { s̄₂ } ⊣ (Γ₁ ⊔ Γ₂)|dom(Γ)

R-5.16 (T-While)
    Γ ⊢ p : int    erlaubt_L(ro, p)    Γ; L ⊢ s̄ ⊣ Γ₁    Γ₁|dom(Γ) ⊒ Γ
    ────────────────────────────────────────────────────────────────────
    Γ; L ⊢ while (p) { s̄ } ⊣ Γ

R-5.17 (T-Borrow)
    obj(p) = C    erlaubt_L(κ, p)    κ = mut ⟹ schreibbar(p)
    Γ, x ↦ (brw(κ, C), ●);  L ∪ {(κ, p)} ⊢ s̄ ⊣ Γ'
    ──────────────────────────────────────────────────────────
    Γ; L ⊢ borrow x = &κ p { s̄ } ⊣ Γ'|dom(Γ)

R-5.18 (T-Upgrade)
    Γ ⊢ p : weak C    erlaubt_L(ro, p)
    Γ, x ↦ (shared C, ●); L ⊢ s̄₁ ⊣ Γ₁    Γ; L ⊢ s̄₂ ⊣ Γ₂
    ──────────────────────────────────────────────────────
    Γ; L ⊢ upgrade x = p { s̄₁ } else { s̄₂ } ⊣ (Γ₁|dom(Γ)) ⊔ Γ₂

R-5.19 (T-Folge)
    Γ; L ⊢ s ⊣ Γ''    Γ''; L ⊢ s̄ ⊣ Γ'
    ─────────────────────────────────────          Γ; L ⊢ ε ⊣ Γ
    Γ; L ⊢ s s̄ ⊣ Γ'
```

Anmerkungen:

- R-5.12 erlaubt die Zuweisung an eine verschobene Variable; sie ist danach wieder verfügbar. `x = f(move x)` ist zulässig.
- Nach R-5.15 gilt eine Variable als verschoben, wenn sie in mindestens einem Zweig verschoben wurde (V-5).
- R-5.16 verlangt, dass am Ende des Schleifenrumpfs alles wieder verfügbar ist, was vorher verfügbar war. Ein Move in der Schleife ist nur zulässig, wenn die Variable im selben Durchlauf neu belegt wird.
- In R-5.17 ist während des Blocks jeder Zugriff auf `p` verboten, der dem Loan widerspricht: bei `&mut` jeder Zugriff, bei `&ro` jedes Schreiben und jeder Move – auch auf Präfixe von `p`.
- Ist die Wurzel von `p` eine `shared`-Variable, die ein geteiltes Objekt hält (nach R-4.52 nicht vor einem kopierbaren Typ), überlappen nach 3.2 alle Orte mit dieser Wurzel. Was zur Laufzeit ein Sperrkonflikt wäre, ist damit innerhalb einer Methode schon ein Compilerfehler.

### 4.4 Methoden und Klassen

```
R-5.20 (T-Methode)
    Γ₀ = this ↦ (brw(μ, C), ●), x₁ ↦ (T₁, ●), …, xₙ ↦ (Tₙ, ●)
    Γ₀; ∅ ⊢ s̄ ⊣ Γ₁    Γ₁; ∅ ⊢ e : S ⊣ Γ₂
    ──────────────────────────────────────────────────────────
    S m(T₁ x₁, …, Tₙ xₙ) μ { s̄ return e; }  ok in C

R-5.21 (T-Destruktor)
    this ↦ (mut C, ●); ∅ ⊢ s̄ ⊣ Γ'
    ────────────────────────────────
    destructor() { s̄ }  ok in C

R-5.22 (T-Überschreiben)
    methode(m, D) = S m(T̄) μ  ⟹  die Methode m in C hat genau die Signatur S m(T̄) μ
    ────────────────────────────────────────────────────────────────────────────────
    class C : D { … }  ok

R-5.23 (T-Borrow-Methode); `return &mut q` (im Quelltext `return mut q;`) steht nur in einer Methode mit Ergebnis `brw(mut, C')`, sonst ist es ein Fehler (M54, entschieden am 14.12.2026)
    Γ₀ wie in R-5.20    Γ₀; ∅ ⊢ s̄ ⊣ Γ₁
    wurzel(q) = this    Γ₁ ⊢ obj(q) = C''    C'' <: C'    κ = mut ⟹ μ = mut
    ─────────────────────────────────────────────────────────────────────────
    brw(κ, C') m(T₁ x₁, …, Tₙ xₙ) μ { s̄ return &κ q; }  ok in C

R-5.25 (T-Zerlegen)
    Γ(y) = (own C, ●)    erlaubt_L(mut, y)    keine Klasse in C und ihren Basisklassen hat einen Destruktor
    felder(C) = S'₁ f₁ … S'ₙ fₙ    S'ᵢ <: Sᵢ    x₁ … xₙ ∉ dom(Γ), paarweise verschieden
    ──────────────────────────────────────────────────────────────────────────────────────
    Γ; L ⊢ (S₁ x₁, …, Sₙ xₙ) = move y; ⊣ Γ[y ↦ (own C, ○)], x₁ ↦ (S₁, ●), …, xₙ ↦ (Sₙ, ●)

R-5.24 (T-Borrow-Aufruf)
    p.m(b̄) erfüllt die Voraussetzungen von R-5.10 mit Ergebnis brw(κ, C') ⊣ Γ'
    x ∉ dom(Γ')    Γ', x ↦ (brw(κ, C'), ●);  L ∪ {(μ, p)} ⊢ s̄ ⊣ Γ''
    ───────────────────────────────────────────────────────────────────
    Γ; L ⊢ borrow x = p.m(b̄) { s̄ } ⊣ Γ''|dom(Γ')
```

R-5.10 gilt nur für Methoden mit Speichertyp als Rückgabe; eine Borrow-Methode kann nur über R-5.24 aufgerufen werden. Der zurückgegebene Borrow darf nur von `this` ausgehen (R-5.23). Deshalb genügt an der Aufrufstelle ein Loan auf den Empfänger `p`, und zwar mit dem Modus `μ` der Methode (bei `κ = mut` ist `μ = mut`). Solange er besteht, verbietet `erlaubt_L` jede Änderung an `p` und an allem, was über `own`-Kanten von `p` erreichbar ist; damit bleibt auch das zurückgegebene Objekt am Leben (Lemma 5.4). Einen Borrow auf einen Parameter zurückzugeben, ist verboten: Den Parameter schützt an der Aufrufstelle kein Loan, der über den Aufruf hinaus gilt (Gegenbeispiel `n20_borrow_from_parameter.fr`).

**Woher ein zurückgegebener Borrow kommt (V-13.6, präzisiert am 23.12.2026).** Im Kalkül steht hinter `return &κ` ein Ort mit der Wurzel `this`. In der Oberfläche darf dort jeder Ausdruck stehen, dessen Borrow von `this` ausgeht:

- ein Ort ab `this`, auch unter einem Ergebnis `ref T`, dessen Empfänger von `this` ausgeht: `return items[i];`, `return at(i);`, `return map.get(k);`, `return row.at(i).name;`;
- eine Variable, die einen solchen Borrow hält, oder ein Ort unter ihr: eine `ref`-Variable, die Variable einer Schleife, ein Teil ihrer Zerlegung, die Daten einer Variante in einem `case`, solange der Zweig die Bindung nicht setzt (sonst ist sie ein eigener Wert des Zweigs, Kapitel 8, R-8.24), und ein Element einer lokalen Slice. In einer Schleife über eine Kette ist es das Element, solange es ein Borrow auf die Quelle ist (R-13.111), also vor dem ersten `map` und nicht dort, wo die Kette Grundwerte und `string` kopiert (nach einer sammelnden Stufe, R-13.118, und als Teil aus `zip`);
- eine Auswahl `b ? x : y` oder `x ?? y`, wenn beide Seiten von `this` ausgehen;
- bei einem Ergebnis `ref T?` auch `null`, etwa für „nicht gefunden“.

Eine statische Methode hat kein `this` und kann deshalb keinen Borrow zurückgeben, auch nicht `null`.

Nicht von `this` geht ein Borrow aus, der auf einen Parameter, eine eigene Variable, einen Zwischenwert, eine Kopie oder eine statische Konstante zeigt. Ein Zwischenwert ist auch ein Bereich, der im Ausdruck selbst entsteht (`return items[1..3][0];`), wie bei `ref` (R-5.17). Auch hinter einem `shared`-Verweis endet der Weg (V-2): Das Objekt dort hat weitere Halter, und der Loan auf den Empfänger hält es nicht am Leben. Ist `box` ein `shared`-Feld, sind deshalb `return box.item;`, `return box.get();`, ein Element aus einer Schleife über `box.items` und auch `return box;` Fehler. Wer das Objekt weitergeben will, gibt eine Kopie des Verweises zurück (`shared Box`). In einer generischen Klasse ist ein Element vom Typ `T` ein Teil der Klasse, auch wenn `T` für einen `shared`-Verweis steht; das Ergebnis ist dann ein Borrow auf den Platz des Verweises.

`return mut e;` verlangt für `e`, was ein `mut`-Argument verlangt (R-5.9, R-8.19): einen veränderbaren Ort, also auch eine Variable aus `ref mut` oder `for (mut …)`, aber keine Auswahl, kein `null` und nichts, was nur lesend geliehen ist, auch keine Bindung eines `case`. Hält die Variable einen Ort mit kopierbarem Typ, ist das Ergebnis dieser Ort und keine Kopie.

Die Begründung ist dieselbe wie im Kalkül: Der Ort, auf den das Ergebnis zeigt, ist von `this` aus über `own`-Kanten erreichbar, also schützt ihn der Loan auf den Empfänger (Lemma 5.4).

**Schreibrecht eines Ergebnisses (präzisiert am 15.12.2026).** Im Kalkül hat ein Borrow-Ergebnis den Modus `κ` und wird über eine gebundene Variable benutzt (`borrow r = p.m(b̄) { … }`). In der Oberfläche darf es auch ungebunden als Wurzel eines Pfads stehen (`k.get().bump()`), und dann entscheidet derselbe Modus:

- Unter einem Ergebnis `ref T` (`κ = ro`) ist nichts schreibbar: keine `mut`-Methode (R-5.10), kein Feld und kein Element als Ziel (R-5.13), kein `mut`-Argument (R-5.9), kein `replace` oder `take` (R-5.7), kein `ref mut` und kein `for (mut …)` (R-5.17). Das gilt auch durch Felder, Elemente, `?.`, `(…)`, `as` und für jeden Zweig von `b ? x : y` und `x ?? y`. Ein `shared`-Verweis auf dem Pfad beginnt einen eigenen Ort, wie bei Variablen (V-2): Eine Kopie des Verweises (`shared Leaf x = s.peek().leaf;`) ist schreibbar (V-8). Direkt über das Ergebnis bleibt aber auch das Objekt hinter einem `shared`-Feld nur lesbar (`s.peek().leaf.bump();` ist ein Fehler), ebenso über eine `ref`-Variable (`r.leaf.bump();`; entschieden am 17.12.2026). Steht `T` selbst für `shared C` (`Holder<shared Box> h`), liefert `h.get()` den Verweis: Sein Platz bleibt nur lesbar (`replace(mut h.get(), b)` und ein Argument `mut h.get()` zu einem Parameter `mut shared Box` sind Fehler), das Objekt dahinter ist aber ein eigener Ort wie hinter einer `shared`-Variablen: `h.get().bump();`, `h.get().n = 5;`, `f(mut h.get())` zu einem Parameter `mut Box` und `ref mut Box b = mut h.get();` sind erlaubt (F-33, entschieden am 27.12.2026).
- Unter einem Ergebnis `ref mut T` (`κ = mut`) und unter einem Ergebnis vom Typ `shared T` ist alles schreibbar, was es unter einer Variablen dieser Art wäre; nur der Aufruf selbst ist kein Zuweisungsziel (R-8.19). Den Wert eines Ergebnisses `ref mut T` ersetzen `replace(mut k.at(), e)` und `take(mut k.at())`, wenn `T` kopierbar ist (V-3); für einen Vektor, ein Objekt oder einen Funktionswert ist das ein Fehler (R-8.19; entschieden am 23.12.2026). Ein Tupelelement darunter ist ein Ziel wie ein Feld (`m.at(1).0 = 5;`; entschieden am 17.12.2026).
- `ref` bindet ein Ergebnis `ref T` oder `ref mut T`, `ref mut` nur ein Ergebnis `ref mut T` oder das Objekt hinter einem Ergebnis `ref T`, bei dem `T` für `shared C` steht (präzisiert am 17.12.2026 und am 27.12.2026, F-33), jeweils auch jeden Ort darunter aus Feldern, Elementen und Tupelelementen (`ref mut i64 a = mut m.at(1).0;`, `ref mut i64 b = mut m.at(1).id;`, `ref i64 c = k.items()[0];`), auch hinter einem weiteren solchen Ergebnis (`r.top().get().ns[1]`). Das ist dasselbe wie das Ergebnis zu binden und dann den Ort darunter (Tabelle in Abschnitt 7); ein `?.` auf dem Pfad macht ihn wie bei Variablen zu keinem Ort für `ref mut`; `ref` bindet ihn lesend, und die Variable ist dann ein Borrow oder `null` (Kapitel 8, R-8.16). Die Leihe gilt dem Empfänger `p` bis zum Blockende; ist `p` ein `shared`-Objekt, wird seine Sperre ebenso lange gehalten (V-1), ab der Bindung und nicht schon für den Aufruf. Geht der Borrow von einem Zwischenwert aus (`ref B x = k.other().get();`), ist die Bindung ein Fehler: Der Zwischenwert ist am Ende der Anweisung freigegeben (V-7). Dasselbe gilt für einen Ort unter einem Zwischenwert (`ref i64 w = Box::make().ns[0];`), außer ein Wert vom Typ `shared T` liegt auf dem Pfad, etwa ein Ergebnis vom Typ `shared T` (`ref i64 w = s.both().id;`) oder ein `shared`-Feld: Dann bindet `ref` lesend, mit und ohne `?.` oder `as` (F-16, entschieden am 20.12.2026), und die Laufzeit hält den letzten `shared`-Verweis bis zum Blockende und sperrt das Objekt dahinter wie unter einer `shared`-Variablen (R-5.17/g). `ref mut` bindet dort nicht (`ref mut i64 w = mut s.both().id;`): Das Ergebnis ist ein Wert, kein Borrow, und wird dafür zuerst an eine Variable gebunden (`shared Box b = s.both();`). Eine Auswahl ist nur dann ein Wert vom Typ `shared T` in diesem Sinn, wenn jeder Zweig geteilt oder `null` ist. Ist ein Zweig es nicht, hat sie zwar den Typ `shared T` (R-8.9), aber das Objekt dieses Zweigs hält kein Verweis: Mit eigenem `a` und geteiltem `s` ist `ref string[] r = (c ? a : s).items;` ein Fehler, ebenso `(c ? new Box() : s).items` und `(n ?? a).items` mit `shared Box? n` (F-35, entschieden am 28.12.2026). Liegt unter der Auswahl ein geteilter Wert auf dem Pfad (`(c ? a : s).k.items` mit einem `shared`-Feld `k`), hält die Bindung diesen. Steht ein `shared`-Verweis auf dem Pfad unter dem Ergebnis oder ist das Ergebnis selbst einer, sperrt die Bindung zusätzlich das Objekt dahinter bis zum Blockende und hält es am Leben, wie unter einer Variablen (Abschnitt „Sperren für Pfade durch `shared`-Verweise“).
- Ein Bereich als `mut`-Argument (`f(mut v[0..2])`) leiht `v` veränderbar, solange der Aufruf läuft, und verlangt ein schreibbares `v` (R-5.9, R-8.19).
- Die Argumente eines direkt aufgerufenen Lambdas (`((mut T a) => …)(mut x)`) folgen denselben Regeln wie die einer Methode (R-10.17).

**Lokale Slices (präzisiert am 15.12.2026).** Eine lokale Variable vom Typ `Slice<T>` oder `Slice<T>?` ist die lesende Leihe `borrow s = &ro v` (Abschnitt 7), auch mit `var`, `const`, als Bereich einer anderen Slice und als Parameter `own Slice<T>`. Daraus folgt:

- Über sie ist nichts schreibbar, wie über eine `ref`-Variable: kein Element und kein Feld darunter als Ziel (R-5.13), keine `mut`-Methode (R-5.10), kein `mut`-Argument, auch nicht die Slice selbst oder ein Bereich von ihr (R-5.9), kein `replace` oder `take` (R-5.7), kein `ref mut` und kein `for (mut …)` (R-5.17). Das gilt wie bei einem lesenden Parameter auch für `shared`-Elemente; eine Kopie des Verweises (`shared T x = s[i];`) oder die Schleifenvariable ist ein eigener Ort.
- Sie wird nur bei ihrer Deklaration gesetzt. Eine spätere Zuweisung ist ein Fehler, auch die erste nach `Slice<T> s;` (R-8.19, R-5.17): Die Leihe gehört zum Block der Deklaration, eine neue Quelle wäre nicht geliehen.
- Geschrieben wird über die Quelle selbst, sobald der Block der Slice endet, direkt über einen Bereich (`v[0..2][0] = e;`) oder über einen Parameter `mut Slice<T>` (`f(mut v[0..2])`). Eine schreibbare lokale Slice gibt es nicht.
- Auch eine nullbare lokale Slice leiht ihre Quelle bis zum Blockende (R-5.17). Andere Werte halten keine Slice: kein Tupel, kein Vektor, kein Feld, kein Typargument und kein Rückgabewert (Kapitel 4, R-4.51).
- Die Quelle eines gebundenen Bereichs (`Slice<T> s = e[a..b];`) lebt wie die einer `ref`-Variable bis zum Blockende: Sie beginnt an einer Variable, an `this`, an einer statischen Konstante oder an einem Ergebnis `ref T`, das sich binden lässt (R-5.24). Ein Bereich eines Zwischenwerts (`make()[0..1]`, `new Row().cells[0..1]`) ist ein Fehler (R-5.17); als Argument oder als Quelle einer Schleife bleibt er erlaubt, denn dort lebt der Zwischenwert lang genug. Ein ganzer Vektor, der für `s` umgewandelt wird (`Slice<T> s = make();`), gehört `s` und lebt so lange wie `s`.
- Bei `(b ? v : w)[a..b]` und `(v ?? w)[a..b]` sind beide möglichen Quellen geliehen, auch für die Dauer eines Aufrufs.
- Ein `own`-Lambda erfasst keine lokale Slice (Kapitel 10, R-10.9).

**Sperren für Bereiche (präzisiert am 15.12.2026).** Ein Bereich über einen Ort mit `shared`-Wurzel (`k.bs[a..b]` mit `shared K k`) sperrt das Objekt wie der Ort ohne Bereich (V-1, 5.2 `sperre`), mit derselben Meldung von `BorrowError`:

- Eine lokale Slice sperrt lesend bis zum Ende ihres Blocks, ein Argument für die Dauer des Aufrufs (Methode, Konstruktor, `base(…)`, Funktionswert), die Quelle einer Schleife oder Kette, bis sie endet, und der Empfänger einer Methode für deren Aufruf. `f(mut k.bs[a..b])` und `for (mut T x : mut k.bs[a..b])` sperren schreibend. Die Sperre endet auch bei `break`, `continue`, `return` und einer Ausnahme.
- Die Wurzel ist die des Pfads unter dem Bereich, auch bei einem Bereich eines Bereichs. Hinter einem Ergebnis `ref T` ist es die des Empfängers (R-5.24). Bei `(b ? v : w)[a..b]`, `b ? v[a..b] : w[a..b]` und `(v ?? w)[a..b]` ist nur die Quelle gesperrt, aus der der Wert kommt; statisch sind beide geliehen (geändert am 24.12.2026, F-28).
- Die Sperre beginnt, sobald der Wert feststeht, für ein Argument, einen Empfänger, die Quelle einer Schleife und eine Bindung gleichermaßen, mit und ohne Bereich (geändert am 23.12.2026). Argumente werden von links nach rechts ausgewertet (R-8.2), und jedes sperrt für sich: `f(k.next(), k.bs)` und `f(mut k.bs[0..k.count()])` laufen, `f(k.bs, k.next())` wirft `BorrowError`, wenn `next` das Objekt ändert.
- Was im Index und in den Grenzen eines Orts steht, prüft die Sperren wie jeder andere Ausdruck, auch in einem Argument und in der Quelle einer Schleife: Wer dort schreibt (`++`, `replace`, `take`, ein `mut`-Argument, eine `mut`-Methode), verlangt ein freies Objekt; wer dort liest, verlangt eines, das niemand schreibend gesperrt hat. Das Objekt des Orts selbst ist solange frei (unten).
- Auch eine eingebaute Methode, die einen Vektor ändert (`push`, `insert`, `pop`, `remove`, `clear`, `sort`, `sortBy`, `append`, `addAll`, `reserve`, `swap`), verlangt nach dem Auswerten ihrer Argumente ein freies Objekt an der `shared`-Wurzel ihres Empfängers.
- Ein Bereich ohne `shared`-Wurzel sperrt und prüft nichts; das entscheidet der Compiler.

**Sperren für Pfade durch `shared`-Verweise (entschieden am 16.12.2026).** Ein Pfad darf durch `shared`-Felder, -Elemente und -Ergebnisse gehen (`h.k.bs`, `ks[0].bs`, `make().bs`, `w.lock()?.bs`). Nach V-2 hält der Compiler dann den letzten `shared`-Verweis auf dem Pfad in einer eigenen Variable, und diese ist die Wurzel der Leihe:

- Gesperrt ist das Objekt, in dem der geliehene Ort liegt, in derselben Art und ebenso lange wie bei einer `shared`-Variable als Wurzel: eine `ref`-Variable und eine lokale Slice bis zum Blockende, ein Argument und ein Empfänger für den Aufruf, die Quelle einer Schleife bis zu deren Ende. So lange bleibt es auch am Leben, selbst wenn sein Feld oder Element einen anderen Verweis bekommt, bei einem Argument und einem Empfänger bis zum Ende der Anweisung (V-2; präzisiert am 24.12.2026). Eine `shared`-Variable am Anfang des Pfads ist wie bisher gesperrt; sind beide dasselbe Objekt, wird es einmal gesperrt.
- Ein Feld von `this` mit `shared`-Typ zählt als solcher Verweis, ebenso eine Auswahl unter `shared`-Verweisen: `(b ? k : j).bs` sperrt nur das gewählte Objekt. Bei `b ? h.k.bs : g.k.bs` und `x ?? y` ist das Objekt auf dem Pfad des ausgewerteten Zweigs gesperrt, auch wenn der Zweig an einer `shared`-Variable beginnt; ein Zweig, der nicht läuft, hält und sperrt nichts, ebenso die linke Seite von `x ?? y`, wenn sie `null` ist (geändert am 24.12.2026, F-28).
- Wer an einen Ort hinter einem solchen Verweis schreibt (Zuweisung, auch als Ziel `(a, b)`, `++`, `replace`, `take`, eine eingebaute Methode, die einen Vektor ändert), verlangt ein freies Objekt. Einen Wert über einen Pfad zu lesen, ohne etwas zu leihen (`i64 n = h.k.n;`), prüft die Sperre nicht, anders als das Lesen über eine `shared`-Variable.
- Die Sperren gelten auch für ganze Vektoren ohne Bereich: für ein Ergebnis `ref T` (`f(k.get())`), für `b ? x : y` und `x ?? y`, für Argumente eines Konstruktors und eines Funktionswerts und für die Quelle einer Schleife.
- Indizes und Grenzen laufen, bevor der Ort bestimmt wird (Kapitel 8, R-8.4). Das Objekt davor ist solange frei; `p.toks[p.advance()]` läuft mit eigenem und mit geteiltem `p` gleich, und `k.bs[k.clear1()]` endet mit `IndexError`, wenn `clear1` den Vektor leert. Gesperrt ist danach das Objekt, aus dem der Wert kommt, auch wenn der Index die Variable am Anfang des Pfads auf ein anderes gesetzt hat. Dasselbe gilt für jeden weiteren Pfad im Index oder in den Grenzen, etwa für `k.ix` in `f(h.vs[k.ix[g(k)..2][0]])`. Nur ein Anfang, der schon feststeht, bleibt währenddessen lesend gesperrt: ein Ergebnis `ref T` oder `ref mut T` und eine Auswahl (geändert am 24.12.2026, F-30).
- Ein Vektor als Empfänger einer eingebauten Methode ist lesend gesperrt, solange ein Argument etwas aufruft oder die Methode eine Lambda oder einen Vergleich der Elemente aufruft (`partitionPoint`, `contains`, `indexOf`, `lastIndexOf`). `sort` und `sortBy` sperren ihn während der Vergleiche schreibend. Ruft die Methode Code des Programms auf, ist auch ihr Argument bis zu ihrem Ende gesperrt (`w.contains(h.p)`, `v.sortBy(h.f)`). Eingebaute Methoden, die beides nicht tun, sperren weder ihren Empfänger noch einen ganzen Vektor oder ein ganzes Array als Argument. Ein Bereich als Argument sperrt sein Objekt auch bei ihnen, bis sie enden, ebenso ein Bereich weiter vorn im Pfad des Arguments: Solange das Objekt schreibend gesperrt ist, läuft `string::join(",", h.k.parts)`, aber `string::join(",", h.k.parts[0..2])` und `string::join(",", h.k.rows[0..1][0].cells)` werfen `BorrowError` (präzisiert am 29.12.2026, F-46). Eingebaut heißen hier die Methoden der Vektoren, Arrays, Bereiche und Grundtypen und die von `string`; die einer Klasse der Standardbibliothek (`File::writeBytes`, `Set.addAll`) sperren ihre Argumente wie Methoden des Programms.
- Dasselbe gilt für alles, was nach 4.2 wie ein Aufruf leiht (präzisiert am 23.12.2026): für den linken Operanden eines Vergleichs von Objekten, solange der rechte ausgewertet wird, und für beide, solange `equals` oder `compareTo` läuft; für das erste Argument von `same`, solange das zweite ausgewertet wird; für die Quelle von `copy(h.p)`, solange ein Kopierkonstruktor läuft; und für einen Funktionswert (`h.f(x)`), bis sein Aufruf endet. Ein laufendes Lambda, das sich selbst über einen anderen Verweis ersetzt oder entfernt, wirft deshalb `BorrowError`.
- In `for (T x : xs)` über Elemente vom Typ `shared T` leiht die Variable `x` das Element, wie `ref T x = xs[i];`: Sein Objekt ist für den Durchlauf gesperrt, bei `for (mut T x : mut xs)` schreibend. `for (shared T x : xs)` hält einen eigenen Verweis und sperrt wie jede `shared`-Variable nur, solange etwas aus `x` geliehen ist. Dasselbe gilt für die Teile einer Zerlegung: `D x` leiht das Objekt hinter einem Element vom Typ `shared D`, `shared D x` (auch über `var`) hält einen eigenen Verweis, in einer Schleife wie in einer Kette (Kapitel 8, R-8.23; ergänzt am 24.12.2026).
- Ob ein Verweis `shared` ist, entscheidet der statische Typ. Hinter einem Typparameter (`T` mit dem Typargument `shared K`) wird nichts gesperrt, außer für `equals`, `compareTo` und `hash` (nächster Punkt). Das gilt für einen Pfad wie für eine Variable, einen Parameter oder ein `ref` vom Typ `T` (verdeutlicht am 2.1.2027).
- `equals`, `compareTo` und `hash` sperren ihr Objekt auch dort, wo der statische Typ den Verweis nicht zeigt (festgelegt am 24.12.2026): Ruft eine eingebaute Methode (`sort`, `contains`, `indexOf`, `lastIndexOf`), eine Sammlung, eine Kette, der Vergleich zweier Tupel oder generischer Code über eine Schranke (`xs[i].compareTo(x)`, `xs[i] == x` mit `T : Comparable<T>`) eine davon an einem Verweis `shared K` auf, ist das Objekt für die Dauer des Aufrufs lesend gesperrt, ebenso das Argument. Ein geteiltes Tupel (Kapitel 4, R-4.53) ist gesperrt, solange seine Elemente verglichen oder gehasht werden. Ein schon gesperrtes Objekt behält seine Sperre. Wer in `compareTo` sein eigenes Objekt über einen anderen Verweis ändert, bekommt also in jedem Fall `BorrowError`, und kein Vergleich liest ein Feld, das er selbst freigegeben hat.

**Sperren für `mut`-Argumente mit Grundtyp (entschieden am 16.12.2026).** Ein `mut`-Argument mit primitivem Typ oder `string` leiht seinen Ort wie jedes andere `mut`-Argument. Liegt der Ort in einem `shared`-Objekt, ist dieses für die Dauer des Aufrufs schreibend gesperrt, ob eine Methode, ein Konstruktor, `base(…)` oder ein Funktionswert aufgerufen wird:

- `f(mut k.ns[0], j)` wirft `BorrowError`, sobald `f` das Objekt über `j` liest oder ändert, und ebenso `f(mut k.ns[0], mut j.ns[1])`, wenn `j` und `k` dasselbe Objekt sind. So steht der Ort noch, wenn der Endwert zurückgeschrieben wird.
- `inc(mut k.count)` und jeder andere Aufruf, der das Objekt nicht anfasst, bleibt erlaubt. Nach dem Aufruf ist das Objekt frei, auch nach einer Exception.
- Dasselbe gilt für jeden anderen kopierbaren Wert (R-5.26, ergänzt am 24.12.2026), auch für einen Verweis: `mut shared P` sperrt nicht das Objekt hinter dem Verweis, aber das Objekt, in dem der Verweis steht. `f(mut k.part)` wirft `BorrowError`, sobald `f` den Verweis über einen anderen Halter von `k` ersetzt; sonst gäbe `f` das Objekt frei, das es gerade benutzt.

**Ziele von Zuweisungen (entschieden am 16.12.2026, geändert am 24.12.2026, F-29).** Das Ziel einer Zuweisung leiht und sperrt nichts, während die rechte Seite läuft: Sein Ort wird erst danach bestimmt (Kapitel 8, R-8.4), und dann muss das Objekt frei sein. Beginnt das Ziel an einem Ergebnis `ref mut T` oder an einer Auswahl `b ? x : y` oder `x ?? y`, ist das Objekt dort bis dahin lesend gesperrt. Ersetzt die rechte Seite einen `shared`-Verweis auf dem Pfad (`k.inner.ns[0] = swap(k);`), geht der Wert in das neue Objekt; das alte wird frei, sobald sein letzter Verweis verschwindet.

**Geteilte Werte und besitzende Ziele (präzisiert am 16.12.2026).** Nach V-9 wird aus `shared` nie `own`. Das gilt für jeden Ausdruck vom Typ `shared T` oder `shared T?`, nicht nur für eine Variable (R-5.3):

- für ein Aufrufergebnis (auch `m.get(k)`, `w.lock()`, `pop()`, `take`, das Ergebnis eines Funktionswerts und einer Kette), ein Feld, ein Element, ein Tupelelement und das Ergebnis von `as` auf einen `shared`-Wert;
- an jeder Stelle, die den Wert besitzt: Deklaration mit `K`, `own K` oder `K?`, Zuweisung, Feld, Element, Literal eines Vektors oder Tupels, Daten einer Enum-Variante, Parameter `own K`, `replace`, `return` und das Ergebnis eines Lambdas.

Erlaubt bleiben ein Ziel vom Typ `shared K` oder `weak K`, `var` (die Variable ist dann `shared K`), `copy(e)` und die Leihe an einen Parameter `K` oder `mut K` für die Dauer des Aufrufs. Eine Variable vom Typ `K`, die in Wahrheit einen `shared`-Verweis hielte, wäre kein alleiniger Besitzer (I-1), und weil der statische Typ entscheidet, ob gesperrt wird, sperrte eine Leihe aus ihr nichts.

Bei `c ? a : b` und `a ?? b` zählt jede Seite für sich: `K x = c ? new K() : make();` ist ein Fehler am geteilten Zweig, und aus `h.o` in `shared K x = c ? h.o : k;` wird nicht verschoben (V-3). Der Typ des Ganzen ist geteilt, sobald eine Seite es ist (R-8.9).

**Geliehene Werte und geteilte Ziele (ergänzt am 24.12.2026).** Auch umgekehrt gilt: Aus einem geliehenen Wert wird nie ein geteilter. Ein Ziel vom Typ `shared T` übernimmt ein eigenes Objekt, indem es verschoben wird (V-9), und aus einem Element wird nicht verschoben (R-5.3). Ist `K` nicht kopierbar, sind über Elemente vom Typ `K` darum neben `shared K x = ks[0];` auch `for (shared K x : ks)`, ein Teil `shared K x` einer Zerlegung (R-8.23) und ein Parameter `(shared K x) => …` eines Lambdas in einer Kette (R-13.110) Fehler. Sonst hätte das Element zwei Besitzer (I-1), `x` und die Sammlung oder die Kette.

**Downcast und besitzende Ziele (präzisiert am 16.12.2026).** `e as C` leiht das Objekt, wenn `e` nicht `shared` ist; Besitz übergibt `as` nie (Kapitel 4, R-4.23). An jeder der oben genannten Stellen, die ihren Wert besitzt, ist ein solcher Ausdruck ein Fehler, auch bei einem Ziel vom Typ `shared C?`. Sonst hätte das Objekt zwei Besitzer (I-1), und der eine könnte es freigeben oder ändern, während der andere es noch liest. Eine Auswahl mit einem eigenen Zweig zählt hier nicht als `shared`, auch wenn ein anderer Zweig geteilt ist: `shared C? x = (b ? a : s) as C;` mit eigenem `a` ist ein Fehler. Das Objekt von `a` zählt kein Verweis, und `x` läse es noch, nachdem `a` es freigegeben hat. Ohne `as` übergibt jeder Zweig seinen Wert (`shared D t = b ? a : s;` verschiebt `a`); `shared C? x = t as C;` ist danach erlaubt (entschieden am 28.12.2026, F-43).

Untertypen: Aus `C <: D` folgt `own C <: own D`, `shared C <: shared D`, `weak C <: weak D`, `ref C <: ref D` und `mut C <: mut D`. Das letzte ist sicher, weil man über einen `mut`-Borrow auf ein Objekt nur Felder setzen, aber nie das ganze Objekt ersetzen kann. Ein kopierbarer Wert lässt sich über den Borrow ersetzen; für ihn gibt es hier deshalb keinen Untertyp (Abschnitt 7, „Der Typ am Ort“).

## 5. Dynamische Semantik

### 5.1 Laufzeitzustand

```
Wert       v ::= n | own ℓ | sh ℓ | wk ℓ | ref ℓ | ⊥
Heap       H : ℓ ↦ ⟨C, F, k⟩  oder  †
                F : Feldname ↦ Wert
                k = –                bei Objekten mit eindeutigem Besitzer
                k = ⟨rc, β⟩          bei shared-Objekten; rc ∈ ℕ, β ∈ {frei, lesend(n), schreibend}
Rahmen     E : Variable ↦ Wert
```

`†` markiert ein freigegebenes Objekt. Adressen werden im Modell nicht wiederverwendet; eine echte Implementierung hält dafür einen Kontrollblock, solange `weak`-Verweise bestehen. `⊥` ist der Wert einer verschobenen Variablen und dient zugleich als Drop-Flag.

Ein **Fehlerzustand** ist erreicht, wenn eine Auswertung auf eine Adresse `ℓ` mit `H(ℓ) = †` zugreift, eine solche Adresse freigibt oder einen Ort mit Wert `⊥` liest. Das Kalkül hat dafür keine Regel; die Auswertung bleibt stecken.

`⚡` ist das Ergebnis eines Sperrkonflikts (Exception `BorrowError`). In FCres gibt es kein `catch`; `⚡` bricht die Auswertung ab und ist ein sicheres Ergebnis.

### 5.2 Orte

`ziel(p)` liefert die Adresse des Objekts an einem Objektort:

- `ziel(x) = ℓ`, wenn `E(x) ∈ {own ℓ, sh ℓ, ref ℓ}` und `H(ℓ) ≠ †`.
- `ziel(p.f) = ℓ'`, wenn `H(ziel(p)).F(f) = own ℓ'` und `H(ℓ') ≠ †`.

`wert(x) = E(x)`, `wert(p.f) = H(ziel(p)).F(f)`.

**Prüfung über shared-Wurzeln.** Ist `E(wurzel(p)) = sh ℓ₀`, prüft jeder Zugriff der Art `κ` auf `p` den Sperrzustand `β` von `ℓ₀`: `ro` verlangt `β ≠ schreibend`, `mut` verlangt `β = frei`. Andernfalls ist das Ergebnis `⚡`. Bei Wurzeln anderer Art findet keine Prüfung statt.

**Sperren.** `sperre(p, κ)`: Ist `E(wurzel(p)) = sh ℓ₀`, wird nach der Prüfung `β` von `frei` oder `lesend(n)` auf `lesend(n+1)` (bei `ro`) bzw. von `frei` auf `schreibend` (bei `mut`) gesetzt. `freigabe(p, κ)` macht das rückgängig. Bei anderen Wurzeln tun beide nichts.

### 5.3 Freigabe

`drop(v)`:

| Wert | Wirkung |
|---|---|
| `n`, `ref ℓ`, `wk ℓ`, `⊥` | nichts |
| `own ℓ` | Destruktor von `ℓ` mit `this = ref ℓ` ausführen, dann `drop` auf alle Felder in umgekehrter Reihenfolge, dann `H(ℓ) := †` |
| `sh ℓ` | `rc` um 1 verringern; wird `rc = 0`: wie bei `own ℓ` |

Solange der Destruktor eines `shared`-Objekts läuft, ist `rc = 0`; `upgrade` schlägt dann fehl.

### 5.4 Auswertung

Big-Step-Urteile `H, E ⊢ e ⇓ v ⊣ H', E'` und `H, E ⊢ s̄ ⇓ H', E'`; jede Regel kann stattdessen `⚡` liefern, das unverändert weitergereicht wird.

| Regel | Konstrukt | Auswertung |
|---|---|---|
| E-Zahl | `n` | Ergebnis `n` |
| E-Kopie | `copy p` | bei `p = q.f` Lesezugriff auf `p` prüfen (`copy x` liest nur die Variable, nicht das Objekt, und prüft nichts); `v = wert(p)`; bei `v = sh ℓ` wird `rc` um 1 erhöht |
| E-Move | `move x` | `v = E(x)`; `E(x) := ⊥` |
| E-Neu | `new C(ē)` | Argumente von links nach rechts zu `v̄`; neue Adresse `ℓ`; `H(ℓ) := ⟨C, f̄ ↦ v̄, –⟩`; Ergebnis `own ℓ` |
| E-Share | `share e` | `e ⇓ own ℓ`; `k(ℓ) := ⟨1, frei⟩`; Ergebnis `sh ℓ` |
| E-Demote | `demote e` | `e ⇓ sh ℓ`; Ergebnis `wk ℓ`; danach `drop(sh ℓ)` |
| E-Ersetzen | `replace(p.f, e)` | Aufrufe und Indizes in `p` auswerten (R-8.4; präzisiert am 24.12.2026); `e ⇓ v`; Schreibzugriff auf `p.f` prüfen; `v_alt = wert(p.f)`; Feld auf `v` setzen; Ergebnis `v_alt` |
| E-Aufruf | `p.m(b̄)` | `sperre(p, μ)`; `ℓ = ziel(p)`; Argumente von links nach rechts: Ausdrücke zu Werten, `&κ q` zu `ref ziel(q)` nach `sperre(q, κ)`; Methode nach der Klasse von `H(ℓ)` wählen; neuer Rahmen `this ↦ ref ℓ, xᵢ ↦ vᵢ`; Rumpf ausführen, `return`-Ausdruck zu `v`; alle Variablen des Rahmens in umgekehrter Reihenfolge `drop`; alle Sperren des Aufrufs in umgekehrter Reihenfolge freigeben; Ergebnis `v` |
| E-Dekl | `S x = e;` | `e ⇓ v`; `E(x) := v` |
| E-Zuw-Var | `x = e;` | `e ⇓ v`; `v_alt = E(x)`; `E(x) := v`; `drop(v_alt)` |
| E-Zuw-Feld | `p.f = e;` | `replace(p.f, e) ⇓ v_alt`; `drop(v_alt)` |
| E-Ausdr | `e;` | `e ⇓ v`; `drop(v)` |
| E-Zerlegen | `(S̄ x̄) = move y;` | `E(y) = own ℓ`, `H(ℓ) = ⟨D, f̄ ↦ v̄, –⟩` mit `D <: C` (C die statische Klasse von `y`, n Felder); ist `D ≠ C`, laufen erst die Destruktoren von `D` aufwärts mit `this ↦ ref ℓ` (C und seine Basisklassen haben keinen), dann `drop` der Felder hinter den ersten n in umgekehrter Reihenfolge (F-14, „Freigabe bis C“); `E(xᵢ) := vᵢ` für die ersten n Felder; `E(y) := ⊥`; `H(ℓ) := †` |
| E-If, E-While | | wie üblich; Bedingung `≠ 0` |
| E-Borrow | `borrow x = &κ p { s̄ }` | `sperre(p, κ)`; `E(x) := ref ziel(p)`; Block ausführen; `freigabe(p, κ)` |
| E-Borrow-Aufruf | `borrow x = p.m(b̄) { s̄ }` | wie E-Aufruf, aber die Sperre `sperre(p, μ)` des Empfängers bleibt bis zum Ende des Blocks bestehen; der Rumpf endet mit `return &κ q`, das zu `ref ziel(q)` ausgewertet wird; `E(x) := ref ℓ'`; Block ausführen; dann `freigabe(p, μ)` |
| E-Upgrade | `upgrade x = p { s̄₁ } else { s̄₂ }` | `wert(p) = wk ℓ`; ist `H(ℓ) ≠ †` und `rc(ℓ) > 0`: `rc` um 1 erhöhen, `E(x) := sh ℓ`, Block `s̄₁`, danach `drop(E(x))`; sonst Block `s̄₂` |
| E-Block | jeder Block | am Ende alle im Block deklarierten Variablen und die Sperren seiner Bindungen gemeinsam in umgekehrter Reihenfolge der Deklaration: `drop` (bei `⊥` nichts) bzw. Sperre freigeben (präzisiert am 24.12.2026) |

Bei Zuweisungen wird erst der neue Wert eingesetzt und dann der alte freigegeben. Ein Destruktor, der dabei läuft, sieht deshalb nie ein Objekt mit einem gerade freigegebenen Feld.

## 6. Sicherheit

### 6.1 Sätze

**Satz 5.1 (Speichersicherheit).** Ist ein FCres-Programm wohlgetypt, dann erreicht seine Auswertung keinen Fehlerzustand. Sie liefert ein Ergebnis, endet mit `⚡` oder läuft unendlich.

Folgerungen: Kein Objekt wird nach der Freigabe benutzt (kein Use-after-free), keines wird doppelt freigegeben (kein Double-free), und der Destruktor jedes Objekts läuft höchstens einmal.

**Satz 5.2 (Iteratoren).** Solange ein Borrow auf ein Objekt besteht, wird kein über `own`-Kanten von ihm erreichbares Objekt freigegeben. Für Vektoren (Abschnitt 7) heißt das: Während einer Iteration oder solange ein Slice besteht, wächst oder schrumpft der Vektor nicht.

**Satz 5.3 (Keine Laufzeitprüfung ohne shared).** Enthält ein wohlgetyptes Programm keine Typen `shared C` und `weak C`, kommt `⚡` nicht vor.

Satz 5.3 folgt direkt daraus, dass nur Zugriffe über `shared`-Wurzeln geprüft werden.

Nicht Teil der Garantie ist, dass jedes Objekt freigegeben wird: Zyklen aus `shared`-Verweisen oder aus Handles von `cres.sync` (R-12.11, R-16.4) werden nie freigegeben (Leck, aber kein Fehler).

### 6.2 Beweisskizze

Der Beweis zeigt, dass folgende Invarianten bei jedem Schritt erhalten bleiben. Er ist hier nur skizziert; maschinell geprüft ist er in Lean 4 (Stand am Ende dieses Abschnitts). Das ausführbare Modell (Abschnitt 10) prüft I-1, I-2, I-4 und I-5 nach jeder Anweisung.

- **I-1 Eindeutiger Besitz.** Für jedes lebende Objekt `ℓ` mit `k = –` gibt es genau einen Wert `own ℓ`, und zwar entweder in einem Rahmen oder in einem Feld eines lebenden Objekts. Für jedes lebende `shared`-Objekt gibt es keinen Wert `own ℓ`, und `rc(ℓ)` ist die Zahl der Werte `sh ℓ` in Rahmen, Zwischenwerten und lebenden Feldern. Nicht mit gezählt werden die Felder eines Objekts, dessen Freigabe gerade läuft (siehe unten). Der Beweis braucht für `rc(ℓ)` nur die untere Schranke, denn ein zu hoher Zähler ist ein Leck und kein Fehler; das Modell prüft die Gleichheit.
- **I-2 Lebende Besitzer.** Jeder Wert `own ℓ` oder `sh ℓ` in einem Rahmen oder in einem lebenden Feld verweist auf ein lebendes Objekt.
- **I-3 Übereinstimmung von Γ und E.** Gilt statisch `Γ(x) = (τ, ●)`, so ist `E(x) ≠ ⊥`.
- **I-4 Gerechtfertigte Borrows.** Jeder Wert `ref ℓ` in einem Rahmen geht auf einen aktiven Loan `(κ, p)` in einem tieferen Rahmen zurück, mit `ziel(p) = ℓ` zum Zeitpunkt des Borrows.
- **I-5 Gesperrte Objekte leben.** Ist `β(ℓ) ≠ frei`, so hält eine `shared`-Variable unter einem Loan eines Rahmens das Objekt: Die Sperre gehört zu diesem Loan (Borrow-Block, Argument oder Empfänger eines Aufrufs), und solange er besteht, kann die Variable weder überschrieben noch verschoben werden. Also ist `rc(ℓ) ≥ 1`.

Kern des Beweises ist:

**Lemma 5.4 (Pfadstabilität).** Solange in einem Rahmen ein Loan `(κ, p)` aktiv ist, ändert sich keine Besitzkante auf dem Weg von `wurzel(p)` zu `ziel(p)` und keine Besitzkante unterhalb von `ziel(p)` – außer über den Borrow selbst, wenn `κ = mut`.

Begründung nach Art der Wurzel von `p`:

- *Lokale `own`-Variable:* Nach I-1 erreicht kein anderer Rahmen die Objekte auf dem Weg, außer über Borrows, die derselbe Rahmen ausgegeben hat. Alle diese Borrows sind wegen `erlaubt_L` mit dem Loan verträglich, und im Rahmen selbst verbietet `erlaubt_L` jedes Schreiben, jeden Move und jeden widersprechenden Borrow.
- *Borrow-Variable (`this`, Parameter, Borrow-Block):* wie oben, und für den Weg bis `ziel(wurzel(p))` gilt das Lemma per Induktion für den Loan im aufrufenden Rahmen.
- *`shared`-Variable:* Andere Rahmen können das Objekt über eigene `shared`-Verweise erreichen. Jeder Zugriff über eine `shared`-Wurzel prüft aber den Sperrzustand (5.2), und der Loan hält eine passende Sperre. Ein `mut`-Loan schließt jeden fremden Zugriff aus, ein `ro`-Loan jedes fremde Schreiben. Wegen I-5 kann der Zähler während des Loans nicht auf 0 fallen.

Destruktoren sind dabei gewöhnliche Aufrufe: Ein Destruktor erhält nur `this` und erreicht sein eigenes Objekt auf keinem anderen Weg, weil der Besitzer es schon aufgegeben hat (I-1) bzw. `rc = 0` ist und `upgrade` fehlschlägt.

**Objekte in Freigabe.** `drop` liest die Felder eines Objekts und gibt sie frei, während die Zelle noch lebt und die Werte noch hält. Eine Zählung über alle lebenden Felder zählte diese Werte doppelt, und nach der Kaskade verwiesen sie auf `†`. In einer Auswertung mit großen Schritten gilt I-1 deshalb nur, wenn die Felder eines Objekts in Freigabe nicht zählen, wie die Zwischenwerte: Mit Beginn der Freigabe gehen ihre Werte `sh ℓ` in den äußeren Anteil über (in Lean die Menge `Z` der Objekte in Freigabe). Weil der Zähler eines solchen Objekts 0 ist, ändert es niemand von außen; I-2 gilt für seine Felder nicht mehr.

Für R-5.25 bleibt I-1 erhalten: Die Werte der Felder gehen aus dem freigegebenen Objekt in den Rahmen über, jeder Besitzwert steht danach wieder genau einmal; `y` ist `⊥` (I-3), und weil die Klasse keinen Destruktor hat, sieht kein Code das leere Objekt. Hält `y` ein Objekt einer Unterklasse `D` von `C`, laufen deren Destruktoren am vollständigen Objekt, und ihre übrigen Felder werden freigegeben, bevor die Felder von `C` übergehen (F-14); ohne diesen Schritt gingen die Besitzwerte in den Feldern von `D` verloren (I-1 verletzt), und ein Destruktor von `D` liefe nie. Aufgefallen ist das beim Beweis in Lean (M56); Modell, crescc und cresc verloren die Felder bis dahin. Ein Borrow auf `y` oder einen Ort darunter kann nicht bestehen, weil `erlaubt_L(mut, y)` verlangt ist (I-4).

Aus Lemma 5.4, I-2 und I-4 folgt, dass `ziel(p)` für jeden geprüften Ort definiert ist. Aus I-3 folgt, dass nie `⊥` gelesen wird. Weil `drop(own ℓ)` nur aufgerufen wird, wenn der einzige Wert `own ℓ` gerade aus Rahmen oder Feld entfernt wurde (I-1), wird nichts doppelt freigegeben. Das ergibt Satz 5.1; Satz 5.2 ist Lemma 5.4 für den Loan der Iteration bzw. des Slices.

**Stand des Beweises in Lean 4 (M56 und M57, 18.12.2026).** `fr-model/lean/` enthält FCres als Lean-Definitionen (Syntax, Typregeln, Prüfer, Auswertung mit Brennstoff), allein aus diesem Kapitel geschrieben, und die Beweise unter `FCres/Proof/`. Bewiesen sind ohne `sorry`, mit keinen Axiomen außer `propext`, `Quot.sound` und `Classical.choice` (`python check_proofs.py`):

- `check_sound`: Was der Prüfer in Lean annimmt, ist nach den Typregeln wohlgetypt.
- Für jedes wohlgetypte Programm (Stufe C, M57): Satz 5.1 (`no_stuck`, `safety_shared`: die Auswertung erreicht keinen Fehlerzustand; `⚡` ist ein sicherer Ausgang), der Erhalt von I-1 bis I-4 mit Zähler und Sperren je Anweisung (`frame_preserved`; `FrameOk` fasst die Invarianten für einen Rahmen mit seinen Loans zusammen, `FrameC` die Bedingungen an die Bereiche, `HeapC` die globale Invariante mit Zählern und Sperren), Lemma 5.4 (`path_stability`, auch für Loans über `shared`-Wurzeln: das Ziel jedes Loans bleibt, unter einem `ro`-Loan ändert sich kein Objekt außer an Zähler und Sperrzustand), Satz 5.2 (`borrow_alive`) und I-5 (`lock_held`: Ist ein `shared`-Objekt gesperrt, so ist sein Zähler positiv, und die Sperre hält eine `shared`-Variable unter einem Loan des Rahmens oder ein wartender Rahmen).
- Ohne `share` (`NoShare`) zusätzlich Satz 5.3 (`no_bErr`) und `run_ok_or_oof`: Die Auswertung liefert ein Ergebnis oder braucht mehr Brennstoff. `checked_safe` verbindet die Sätze mit `check_sound`.

Der Beweis läuft per Induktion über den Brennstoff gleichzeitig für alle Auswertungsfunktionen (Ausdrücke, Argumente, Aufrufe, Anweisungen, Blöcke, Freigaben, Destruktoren). Neben der Invariante eines Rahmens steht eine globale (`HeapOk`): Jedes lebende `shared`-Objekt ist die Wurzel eines eigenen Baums über `own`-Kanten, seines Bereichs; die Bereiche sind untereinander und von den Bäumen der Rahmen und Zwischenwerte getrennt. `rc(ℓ)` ist mindestens die Zahl der Werte `sh ℓ` in lebenden Feldern, im eigenen Rahmen, in den Zwischenwerten und im äußeren Anteil, der die Werte und Sperren der wartenden Rahmen zusammenfasst und während einer Auswertung gleich bleibt. `β(ℓ)` stimmt genau mit den gehaltenen Sperren überein: denen, die aus den Loans des eigenen Rahmens über `shared`-Wurzeln folgen, und denen der wartenden Rahmen. Darum stellt das Aufheben der eigenen Sperren am Blockende den alten Zustand her und bleibt nie stecken. `sh ℓ` und `wk ℓ` haben keinen Fußabdruck; dass ihr Ziel lebt bzw. belegt ist, folgt aus der Zählung. Ein Aufruf hinterlässt im Rahmen des Aufrufers Löcher: die Objekte hinter `mut`-Argumenten und die Bereiche, die der Aufrufer nicht gesperrt hat; der Aufgerufene darf sie ändern, solange `HeapOk` gilt. Alles andere, insbesondere alles unter einem `ro`-Loan, bleibt Zelle für Zelle gleich, bis auf Zähler und Sperrzustand. I-1 ist dabei in der stärkeren Form bewiesen, die der Beweis braucht (Befund der Probe): Die `own`-Kanten bilden disjunkte Bäume, deren Wurzeln in Rahmen und Zwischenwerten liegen (etwa das erste Argument von `new C(e₁, e₂)`, während `e₂` ausgewertet wird); damit sind Zyklen aus `own`-Kanten ausgeschlossen, die „genau ein Wert `own ℓ`“ allein nicht ausschließt. Dass jedes lebende Objekt einen Besitzer hat, braucht die Sicherheit nicht; ein Baum ohne Besitzer ist ein Leck, kein Fehler. Der Beweis hat zwei Lücken der Spezifikation gefunden: F-14 (Zerlegen eines Objekts einer Unterklasse) und F-15 (wohlgeformte Klassentabelle, Abschnitt 3.1). Stufe C fand keine weitere; präzisiert sind I-1 (Objekte in Freigabe, untere Schranke für `rc`) und I-5 (die Variable steht unter einem Loan).

## 7. Abbildung der Oberflächensprache

| Oberfläche | FCres | Regeln |
|---|---|---|
| Lokale Variable `Foo x = e;` | `own C x = e;` | R-5.11 |
| Verwendung von `x` (Typ `own`) als Wert, Feldwert oder `own`-Argument | `move x` | R-5.3 |
| Verwendung von `x` als Argument für Parameter `Foo` | `&ro x` | R-5.9 |
| Argument `mut x` für Parameter `mut Foo` | `&mut x` | R-5.9 |
| Parameter `Foo` / `mut Foo` / `own Foo` / `shared Foo` | `ref C` / `mut C` / `own C` / `shared C` | R-5.20 |
| Methode mit `mut` nach der Parameterliste | `μ = mut` | R-5.10, R-5.20 |
| `shared Foo s = f;` mit `f` vom Typ `own` | `shared C s = share move f;` | R-5.5, V-9 |
| `shared Foo t = s;` mit `s` vom Typ `shared` | `shared C t = copy s;` | R-5.2 |
| `weak Foo w = s;` | `weak C w = demote copy s;` | R-5.6 |
| `shared Foo? p = w.lock(); if (p != null) { … }` | `upgrade p = w { … } else { }` | R-5.18, V-6 |
| `this.next.name()` mit `shared`-Feld `next` | `shared C t = copy this.next; t.name();` (Hilfsvariable des Compilers, schreibbar nur, wenn der Pfad es ist) | V-2 |
| `this.payload = p;` | `this.payload = move p;` | R-5.13 |
| `Foo alt = replace(mut this.payload, neu);` | `own C alt = replace(this.payload, …);` | R-5.7, V-3 |
| `Foo? alt = take(mut this.cache);` (nur bei nullbarem Feld) | wie `replace(this.cache, null)` | R-5.7, V-3 |
| `copy(a)` | Aufruf der Kopiermethode mit `&ro a`; Ergebnis `own C` | R-5.10 |
| `(K k, V v) = e;` mit `e` vom Typ einer Klasse | `(own K k, own V v) = move y;` mit `y` der lokalen Variablen bzw. einer Hilfsvariablen für einen temporären Wert; Felder in Deklarationsreihenfolge, geerbte zuerst; jedes Feld muss an der Stelle sichtbar sein (R-7.2) | R-5.25 |
| `new Foo(args)` mit Konstruktor | Konstruktor als Methode, die mit `new C(…)` endet; Felder vorher vollständig gesetzt | V-10 |
| `for (Foo f : list) { … }` | `borrow l = &ro list { … borrow f = &ro l[i] { … } … }` | R-5.17 |
| `for (mut Foo f : mut list) { … }` | wie oben mit `&mut` | R-5.17 |
| `Slice<T> s = v[1..3];` (lokal) | `borrow s = &ro v { Rest des Blocks }` | R-5.17 |
| `ref Foo f = p;` | `borrow f = &ro p { Rest des Blocks }` | R-5.17 |
| `ref mut Foo g = mut p;` | `borrow g = &mut p { Rest des Blocks }` | R-5.17 |
| `switch (p) { case V(b): S … }` mit einer Bindung `b`, die ein Borrow ist | für diesen Zweig `borrow g = &ro p { S }`; `b` ist ein Ort unter `g` (Kapitel 8, R-8.24; F-24) | R-5.17 |
| Methode `ref V get(K k)` / `ref mut V at(K k) mut` | `brw(ro, V) get(…) ro` / `brw(mut, V) at(…) mut`; Rumpf endet mit `return this…;` bzw. `return mut this…;`; was sonst von `this` ausgeht, steht in 4.4 | R-5.23 |
| `ref V v = map.get(k);` | `borrow v = map.get(k) { Rest des Blocks }` | R-5.24 |
| `ref mut i64 b = mut s.get().id;` | `borrow t = s.get() { borrow b = &mut t.id { Rest des Blocks } }` | R-5.24, R-5.17 |
| `print(map.get(k).name);` (Ergebnis nicht gebunden) | `borrow tmp = map.get(k) { print(tmp.name); }`: Der Loan gilt bis zum Ende der Anweisung | R-5.24 |
| Parameter `mut Slice<T> s` | `mut` auf den Vektor | R-5.9 |
| Normales Lambda als Argument | jede erfasste Variable wird für die Dauer des Aufrufs ausgeliehen, lesend oder veränderbar je nach Rumpf | R-5.9, R-5.10 |
| `own`-Lambda | `new Closure(…)` mit einem Feld pro Erfassung: primitive Werte und `shared` kopiert, `own` verschoben | R-5.4 |
| `shared (Box, i64) s = t;`, `shared Func<…> f = own …;`, `shared Shape e = …;` (geteilter Wert, Kapitel 4, R-4.53) | `shared Cell s = share new Cell(move t);` mit einer Klasse `Cell` mit einem Feld `v` für den Wert; `s.i`, der Aufruf, `switch` und das Zerlegen lesen `s.v`, `s.i = e;` schreibt `s.v.i` | R-5.5, V-9 |

**Vektoren und Indizes.** Ein Vektor besitzt seine Elemente wie ein Objekt seine Felder. `a[i]` ist ein Ort mit unbekanntem Index: `a[i]` und `a[j]` gelten immer als überlappend, `swap(mut a[i], mut a[j])` ist deshalb ein Fehler. Grenzverletzungen sind ein Programmfehler (`IndexError`, R-9.2). Herausnehmen geht nur über `mut`-Methoden wie `pop()` und `remove(i)`, die `own T` liefern.

**Exceptions.** Beim Unwinding enden in der abgebrochenen Anweisung zuerst die Sperren ihrer Aufrufe, dann ihre fertigen Werte, die noch keinem Besitzer übergeben sind, der zuletzt entstandene zuerst (Kapitel 9, R-9.11; ergänzt am 24.12.2026); danach enden die Variablen und Sperren jedes verlassenen Blocks wie am normalen Blockende. Drop-Flags (`⊥`) verhindern doppelte Freigaben. Verlässt eine Exception einen Destruktor, endet das Programm (V-11).

**Threads.** An einen anderen Thread geht nur ein `own`-Wert, dessen Besitzbaum keine `shared`- oder `weak`-Felder enthält, weil der Referenzzähler nicht atomar ist. Strings sind davon ausgenommen und brauchen einen atomaren Zähler. Der Inhalt eines `Parcel` zählt nicht zum Besitzbaum (R-13.94). Kapitel 16 fasst das als übertragbare Typen (R-16.7); Threads eines Bereichs dürfen übertragbare Werte zusätzlich lesend leihen (R-16.12). Den Zustand einer Sperre (R-16.38 bis R-16.45) besitzt die Sperre; ein Thread leiht ihn nur für die Dauer eines Lambda-Aufrufs, während er die Sperre hält. Das ist ein gewöhnlicher Borrow-Parameter eines Lambdas, das Kalkül braucht dafür keine neue Regel.

**Primitive Borrows und andere kopierbare Werte.** Parameter wie `mut i32 n` und von Lambdas veränderbar erfasste primitive Variablen funktionieren wie Borrows auf Objektorte; das Kalkül lässt sie zur Vereinfachung weg. Für die Sicherheit ändert sich nichts. Jede Zuweisung an einen solchen Parameter wirkt am Ort des Aufrufers, auch wenn der Aufruf mit einer Exception endet (R-8.19); für den Ort gelten dieselben Regeln für überlappende Borrows wie für Objektorte (R-5.10), und ein `shared`-Objekt, in dem er liegt, ist für den Aufruf schreibend gesperrt (Abschnitt „Sperren für `mut`-Argumente mit Grundtyp“). In generischem Code entscheidet das Typargument (ergänzt am 24.12.2026): Steht `T` für einen Grundtyp oder `string`, gilt das alles auch für einen Parameter `mut T x`, gleich ob sein Argument eine Variable, ein Feld, ein Element, ein Teil eines Tupels oder selbst ein solcher Parameter ist. Vor einem kopierbaren Typ ändert `shared` auch hier nichts (R-4.52): Ein Parameter `mut shared X` verhält sich mit einem kopierbaren `X` wie `mut X`, und gesperrt wird das Objekt, in dem der Ort liegt. Seit M40 gilt dasselbe für jeden veränderbaren Borrow auf einen primitiven Wert oder einen `string`: eine Schleifenvariable in `for (mut T x : mut c)`, eine Variable `ref mut T x = mut ort;` und das Ergebnis einer Methode `ref mut T` (`return mut items[i];`, `return mut this.count;`). Ein solches Ergebnis ist der Ort, keine Kopie; es kann gebunden, als `mut`-Argument übergeben (`f(mut c.at(k))`) oder das Element von `for (mut …)` über `MutIterable` sein (`atMut`). Der Ort lebt so lange wie der Loan auf den Empfänger (R-5.23, R-5.24); in dieser Zeit kann der Empfänger weder wachsen noch schrumpfen (Satz 5.2), der Ort bleibt also gültig. Ein Ergebnis `ref T` bleibt eine Kopie. Ein Aufruf ist kein Zuweisungsziel (R-8.19).

Dasselbe gilt für jeden kopierbaren Typ (R-5.26; entschieden am 23.12.2026), also auch für `i32?`, ein Enum ohne Daten, `shared T`, `weak T` und Tupel daraus: Ein `mut`-Borrow auf einen solchen Wert ist der Ort, an dem er steht, und Zuweisung, `replace` und `take` ersetzen ihn dort. Das gilt für einen `mut`-Parameter, eine Variable `ref mut`, eine Schleifenvariable mit `mut`, ein Ergebnis `ref mut T` und den Zustand einer Sperre (Kapitel 16, R-16.40). `mut shared P` ist damit der Ort des Verweises und nicht das Objekt: Nach `void set(mut shared P x) { x = new P(); }` und `set(mut a);` hält `a` ein neues Objekt, und das alte ist dafür nicht gesperrt. Wer das Objekt ändern will, verlangt `mut P`; dann ist es für den Borrow gesperrt (V-1). Werte jedes anderen Typs (Objekte, Vektoren, Arrays, Funktionswerte, Enums mit Daten, Tupel mit solchen Teilen) ändert man über den Borrow, aber man ersetzt sie nicht (R-5.12, R-8.19). Für einen Typ-Parameter `T` entscheidet die Schranke `Copyable`: Ohne sie lässt sich ein Wert vom Typ `T` über `mut T` nicht ersetzen.

**Der Typ am Ort (ergänzt am 24.12.2026).** Was man über einen `mut`-Borrow einsetzt, hat den Typ des Borrows und steht danach am Ort. Für einen kopierbaren Typ muss der Ort deshalb genau den verlangten Typ haben, auch in `?` und in der Besitzform; das gilt für ein `mut`-Argument (R-5.9), `ref mut` (R-5.17), den Elementtyp bei `for (mut T x : mut c)` (Kapitel 8, R-8.23) und `return mut e;` (R-5.23).

- `mut i64` nimmt keine Variable vom Typ `i32`: Über den Borrow käme ein zu großer Wert hinein. `mut i64?` nimmt keine vom Typ `i64`, `mut shared P?` keine vom Typ `shared P`, und `mut weak P` keine vom Typ `shared P`. Vor einem kopierbaren Typ ändert `shared` nichts (Kapitel 4, R-4.52): `mut shared i64` und `mut i64` sind derselbe Typ.
- Ein Objekt lässt sich nicht ersetzen. Dort darf der verlangte Typ weiter sein: `mut Base` für einen Ort vom Typ `Sub`, `mut P?` für `P`, und `mut P` leiht das Objekt hinter einem Verweis `shared P`.
- `mut T?` mit einem Typ-Parameter `T` verlangt einen Ort vom Typ `T?`, auch ohne die Schranke `Copyable`: Hinter der Schnittstelle kann `T` für einen kopierbaren Typ stehen.
- Eine verengte Variable passt mit ihrem engen und mit ihrem vereinbarten Typ. Mit dem vereinbarten endet ihre Verengung, denn der gerufene Code kann `null` einsetzen (Kapitel 6, R-6.11).

**Strings** verhalten sich im Kalkül wie `int`: unveränderlich, kopierbar, ohne Borrows.

**R-5.26 (Kopierbare Typen).** Ein Typ ist *kopierbar*, wenn Zuweisen, Übergeben und Lesen aus einem Feld oder Element eine unabhängige Kopie liefern und der ursprüngliche Wert verfügbar bleibt. Kopierbar sind die primitiven Typen, `string`, Enums ohne Daten, `shared T` und `weak T` (die Kopie erhöht den Zähler, V-9) sowie `T?` und Tupel, deren Bestandteile kopierbar sind. Ein Typ-Parameter ist kopierbar, wenn er die Schranke `Copyable` trägt (R-7.29), aus seiner Deklaration oder aus einer `where`-Klausel der Methode (R-7.30); seine Werte werden dann wie die des tatsächlichen Typarguments kopiert. Nicht kopierbar sind besessene Klassen- und Mixin-Typen, Enums mit Daten, `T[]`, `T[N]`, `Func<…>` und jeder Typ-Parameter ohne `Copyable`; ihre Werte werden verschoben (R-5.3) oder ausdrücklich mit `copy` kopiert. Die Regel benennt die Menge, deren Werte schon bisher nicht verschoben werden, und ändert kein Programm. Ob ein Wert kopiert oder verschoben wird, entscheidet sein Typ, nicht der Wert (M63): Ein Tupel `(shared Box, i64)` wird elementweise kopiert, der Zähler jedes geteilten Teils steigt um eins, und beide Tupel teilen das Objekt, als Variable, Parameter, Feld, Element und bei der Erfassung in einem `own`-Lambda. `copy(t)` tut dasselbe: Auch bei `copy` behalten `shared`- und `weak`-Teile ihr Ziel (Kapitel 7, R-7.11; geändert am 24.12.2026). Vor einem kopierbaren Typ ändert `shared` nichts (Kapitel 4, R-4.52); ein geteilter Wert (R-4.53) entsteht nur, wo der Wert sonst verschoben würde. Bibliotheksmethoden, die Elemente kopieren (`addAll`, `Map.keys`, `Map.values`, `Set.toVector`, `Set.addAll`), sind mit `where … : Copyable` deklariert (R-13.100, R-13.105).

## 8. Grenzen und mögliche Erweiterungen

- **Borrows zurückgeben (V-4).** Umgesetzt in R-5.23 und R-5.24, aber nur für Borrows, die von `this` ausgehen. Borrows auf Parameter zurückzugeben (wie `ref mut T max(mut T a, mut T b)`) würde Lifetimes oder eine Regel verlangen, welche Argumente der Loan an der Aufrufstelle umfasst; das ist nicht Teil von Version 1.
- **Lebensdauer benannter Borrows.** Ein `ref`-Borrow und ein lokaler Slice gelten bis zum Blockende, nicht nur bis zur letzten Verwendung. `ref Foo f = list[0]; f.run(); list.push(x);` ist deshalb ein Fehler; man setzt einen eigenen Block. Eine Regel „bis zur letzten Verwendung“ (wie Rusts Non-Lexical Lifetimes) wäre bequemer, verlangt aber eine Datenflussanalyse und eine Erweiterung des Kalküls.
- **Feinere Sperren.** Ein `shared`-Objekt wird als Ganzes gesperrt; zwei Borrows auf verschiedene Felder desselben `shared`-Objekts sind deshalb ein Fehler, sobald mindestens einer von ihnen veränderbar ist. Zwei lesende Borrows vertragen sich wie überall (R-5.10).
- **Rückrufe auf shared-Objekte.** Ruft eine `mut`-Methode eines `shared`-Objekts über einen zweiten Verweis eine Methode desselben Objekts auf, wirft das `BorrowError`. Das ist die bekannte Schwäche dieses Ansatzes (wie `RefCell` in Rust) und der Preis für V-1.
- **Lecks durch Zyklen** werden nicht verhindert; `weak` ist das Mittel dagegen.

## 9. Konformitätstests

Die Testprogramme liegen in `conformance/ch05_ownership/`. Programme in `accepted/` müssen übersetzt werden, Programme in `rejected/` müssen mit genau dem im Kopfkommentar genannten Fehler abgelehnt werden, und Programme in `runtime/` laufen und müssen die im Kopfkommentar genannte Ausgabe liefern. Geprüft werden sie mit `crescc test` und als Gegenprobe `cresc test`.

| Regel | Akzeptiert | Abgelehnt |
|---|---|---|
| R-5.3 Move | `a01_moves.cres` | `n01_use_after_move.cres`, `n10_borrow_in_field.cres` |
| R-5.3 Statische Konstanten (R-7.3, R-8.18) | Laufzeit `l166_static_const_copied_and_borrowed.cres` | `n372_static_const_moved_to_variable.cres` bis `n377_static_const_part_moved.cres` |
| R-5.7 / R-5.13 Feld setzen, `replace`, `take` | `a02_fields.cres` | `n08_move_out_of_field.cres`, `n09_return_field.cres`, `n16_take_non_nullable_field.cres` |
| R-5.9 / R-5.10 Argumente | `a03_borrows.cres` | `n05_duplicate_mut_borrow.cres`, `n06_move_and_borrow_in_call.cres`, `n07_overlapping_receiver.cres` |
| R-5.9 `mut` an eingebauten Funktionen | `a02_fields.cres` | `n378_take_without_mut.cres`, `n379_replace_without_mut.cres`, `n380_mut_on_built_in_argument.cres` |
| Kopierbare Werte über `mut` ersetzen (R-5.9, R-5.17, R-5.24, R-5.26, R-8.19) | Laufzeit `l168_mut_replaces_copyable_values.cres`, `l169_mut_shared_replaces_the_reference.cres`, `l170_mut_result_survives_destructor.cres`, `l171_mut_object_behind_type_parameter.cres`, `l172_mut_shared_type_parameter.cres`, `l174_mut_place_of_shared_not_locked.cres`, `l167_mut_shared_argument_locks_container.cres`, `l175_mut_shared_argument_locked_in_generic_code.cres`, `l176_mut_shared_argument_locked_for_lambda.cres`, `l199_generic_mut_argument_locks_shared_type_argument.cres` bis `l203_generic_mut_element_argument_locks_shared_object.cres`; Kapitel 8: `l141_replace_through_method_results.cres`, `l142_for_mut_replaces_copyable_elements.cres`; Kapitel 16: `l65_lock_state_copyable_values.cres` | Kapitel 8: `n385_replace_vector_in_method_result.cres` bis `n390_replace_downcast_result.cres` |
| Der Typ am Ort (R-5.9, R-5.17, R-5.23, R-8.23) | `a17_mut_object_of_subtype.cres`; Kapitel 6: Laufzeit `l08_mut_narrowed_variable.cres` | `n381_mut_argument_wider_type.cres` bis `n388_mut_argument_nullable_type_parameter.cres`, `n417_static_constant_to_mut_of_other_type.cres`, `n418_tuple_element_of_static_to_mut_of_other_type.cres`, `n419_vector_element_of_static_to_mut_of_other_type.cres`; Kapitel 6: `n55_mut_nullable_argument_ends_narrowing.cres`, `n56_ref_mut_nullable_ends_narrowing.cres`; Kapitel 8: `n384_for_mut_wider_element.cres` |
| R-5.15 If | `a01_moves.cres` | `n02_conditional_move.cres` |
| R-5.16 While | `a01_moves.cres` | `n03_move_in_loop.cres`, `n423_move_before_break_through_finally.cres` |
| R-5.17 Borrow-Block (for, Slice) | `a03_borrows.cres` | `n04_vector_grows_in_loop.cres`, `n11_vector_grows_with_slice.cres` |
| Was ein Aufruf leiht: Auswahl, `as`, Vergleiche, `same` (4.2) | Laufzeit `l146_copyable_left_operand_keeps_value.cres`, `l147_nullable_primitive_argument_is_copied.cres`, `l148_choice_loans_end_and_spare_others.cres` | `n319_choice_argument_lends_both_sides.cres` bis `n338_tuple_literal_left_of_comparison_moves.cres` |
| Schreibrecht | `a03_borrows.cres`, `a12_shared_field_under_ref_result.cres`; Laufzeit `l180_shared_field_written_through_copy.cres` | `n12_write_through_read_only_borrow.cres`, `n196_shared_field_under_ref_result_written.cres`, `n197_shared_field_under_ref_variable_written.cres`, `n394_shared_element_written_through_ref.cres` bis `n397_shared_field_written_through_loop_variable.cres`, `n412_field_behind_as_of_shared_parameter.cres`, `n413_element_behind_as_of_shared_parameter.cres`, `n414_safe_access_below_as_borrowed_mut.cres`, `n416_choice_reports_its_first_side.cres`, `n422_element_of_range_above_safe_access_assigned.cres` |
| Überlappung bei shared-Wurzeln | `a04_shared_weak.cres` | `n13_duplicate_shared_root.cres` |
| Freigabereihenfolge (V-7) | Laufzeit `l181_release_order_of_parts.cres`; nach einem gescheiterten Destruktor `l185_variable_released_when_temporary_fails.cres`, `l186_parts_released_when_temporary_fails.cres`, `l188_field_value_released_when_temporary_fails.cres`, `l189_lambda_result_released_when_temporary_fails.cres` | – |
| Zwischenwerte und festgehaltene Verweise bis zum Ende der Anweisung (V-2, R-4.23, 24.12.2026) | Laufzeit `l184_as_keeps_temporary.cres`, `l187_receiver_held_until_statement_ends.cres`, `l191_reference_held_in_heads.cres` | – |
| `shared`-Verweis als Argument eingebauter Methoden (R-5.26, R-13.16, 24.12.2026) | Laufzeit `l183_shared_argument_of_builtin.cres`; Kapitel 13: `l299_shared_key_released.cres`, `l300_shared_key_missing_at.cres` | – |
| R-5.5 / R-5.6 / R-5.18 shared, weak | `a04_shared_weak.cres` | `n14_shared_as_own.cres` |
| Lambdas | `a05_lambdas.cres` | `n15_move_out_of_non_own_lambda.cres` |
| V-13 `own` an `weak` | `a04_shared_weak.cres` | `n21_own_to_weak.cres` |
| R-5.25 Zerlegen | `a07_destructure.cres`, Laufzeit `l01_destructure.cres`, `l85_destructure_subclass_object.cres` | `n22_destructure_with_destructor.cres`, `n23_destructure_wrong_field_count.cres`, `n24_destructure_borrowed_value.cres`, `n25_destructure_private_fields.cres`, `n26_used_after_destructuring.cres` |
| R-5.26 Kopierbare Typen | Kapitel 13, Laufzeit `l108_map_keys_values.cres`, `l112_copies_in_generic_body.cres`; Kapitel 7, Laufzeit `l15_copyable_type_parameter.cres`; Laufzeit `l118_copyable_tuple_with_shared_part.cres` | Kapitel 13: `n26_keys_of_owned_keys.cres`, `n30_values_of_enum_with_data.cres`, `n31_keys_of_type_parameter.cres` |
| R-5.26 Tupel mit geteiltem Teil, gelesen über einen Namen für einen Ort (24.12.2026) | Laufzeit `l182_tuple_copied_from_place_name.cres` | – |
| `ref`-Deklaration (R-5.17) | `a06_ref.cres`, `a18_ref_binding_through_as_on_static_constant.cres`; Laufzeit `l179_ref_to_vector_of_shared.cres` | `n392_ref_shared_elements_of_owned_vector.cres`, `n393_vector_of_shared_grown_while_bound.cres`, `n17_ref_lives_to_end_of_block.cres`, `n18_ref_to_temporary.cres`, `n19_mutate_read_only_ref.cres`, `n20_ref_mut_and_direct_access.cres`, `n420_ref_behind_range_of_static_constant.cres`, `n424_as_on_nullable_static_constant.cres` |
| `own` hinter `ref` (R-5.17, R-8.16, 24.12.2026) | – | `n398_own_after_ref.cres` |
| `ref mut` auf ein Tupel mit besitzendem Element (R-5.17, R-4.49, 24.12.2026) | Laufzeit `l177_ref_mut_to_tuple_with_owner.cres` | – |
| Schreibrecht eines Ergebnisses (R-5.9, R-5.10, R-5.13, R-5.17, R-5.24) | `a11_bind_under_result.cres`, `a14_ref_binding_through_safe_access_and_downcast.cres`, Laufzeit `l09_write_through_results.cres`, `l10_borrow_of_shared_result.cres`, `l66_bind_under_result.cres`, `l67_bind_under_shared_result_locked.cres`, `l68_bind_element_under_shared_result_locked.cres`, `l69_bind_through_shared_field_of_result.cres`, `l70_bind_under_shared_result_released.cres`, `l110_ref_through_safe_access_of_shared_result.cres`, `l216_mut_method_on_shared_ref_result.cres`, `l217_borrow_from_mut_method_on_shared_ref_result.cres`, `l222_shared_ref_result_lent_mutably.cres`, `l223_shared_ref_result_bound_mut_locked.cres`, `l220_write_through_shared_element_result.cres` | `n128_field_of_ref_result_bound_mut.cres`, `n129_receiver_read_while_field_bound.cres`, `n421_receiver_changed_while_shared_result_bound_mut.cres`, `n130_vector_grown_while_element_bound.cres`, `n131_field_of_shared_value_result_bound.cres`, `n132_element_of_temporary_bound.cres`, `n133_two_elements_of_result_bound_mut.cres`, `n258_ref_through_safe_access_receiver_changed.cres`, `n259_ref_through_downcast_place_changed.cres`, `n260_ref_through_safe_access_of_temporary.cres`, `n261_ref_binding_of_range_under_result.cres`, `n410_choice_mut_method_lends_receiver.cres`, `n411_borrow_from_mut_method_on_shared_ref_result_moved.cres`, `n36_mut_method_on_ref_result.cres`, `n37_vector_cleared_through_ref_result.cres`, `n38_ref_mut_of_ref_result.cres`, `n39_field_assigned_through_ref_result.cres`, `n40_element_assigned_through_ref_result.cres`, `n41_mut_argument_of_ref_result.cres`, `n42_mut_loop_over_ref_result.cres`, `n43_mut_method_on_first.cres`, `n44_mut_method_on_either_borrow.cres`, `n45_ref_to_value_behind_borrow.cres`, `n46_ref_from_temporary_receiver.cres`, `n47_mut_slice_argument_overlaps_borrow.cres`, `n48_mut_slice_of_readonly_parameter.cres`, `n49_slice_element_assigned_while_borrowed.cres`, `n50_direct_lambda_readonly_argument.cres`, `n415_ref_shared_result_to_mut_shared_argument.cres` |
| Ergebnis `ref T` gespeichert (R-5.24, R-5.26) | Laufzeit `l178_borrowed_result_copied_when_stored.cres` | – |
| Empfänger gelesen, solange das Ergebnis `ref T` einer `mut`-Methode lebt (R-5.24; 1.1.2027) | – | `n486_read_while_mut_method_result_lives.cres` |
| Herkunft eines zurückgegebenen Borrows (R-5.23, V-13.6) | Laufzeit `l158_returned_borrow_of_variable.cres` bis `l164_borrow_from_collection_loop.cres`, `l173_return_ref_of_case_binding.cres` | `n339_returned_loop_element_of_parameter.cres` bis `n363_returned_copy_of_ref_variable.cres`, `n389_return_mut_of_case_binding.cres`, `n390_return_ref_of_changed_case_binding.cres`, `n391_return_ref_of_changed_text_binding.cres`, `n401_return_ref_of_binding_set_in_loop.cres`; Kapitel 9: `n14` bis `n16` |
| Lokale Slices (R-5.7, R-5.9, R-5.10, R-5.13, R-5.17, R-8.19) | Laufzeit `l11_local_slice_reads.cres` | `n51_local_slice_element_assigned.cres`, `n52_local_slice_element_increment.cres`, `n53_local_slice_field_assigned.cres`, `n54_local_slice_mut_method.cres`, `n55_local_slice_element_mut_argument.cres`, `n56_local_slice_mut_argument.cres`, `n57_local_slice_element_ref_mut.cres`, `n58_local_slice_mut_loop.cres`, `n59_slice_of_local_slice_assigned.cres`, `n60_nullable_local_slice_assigned.cres`, `n61_local_slice_element_replaced.cres`, `n62_local_slice_tuple_element_assigned.cres`, `n63_local_slice_reassigned.cres`, `n64_local_slice_set_after_declaration.cres`, `n65_local_slice_in_tuple_target.cres`, `n66_own_slice_parameter_assigned.cres`, `n67_local_slice_written_in_lambda.cres`, `n68_const_slice_element_assigned.cres` |
| Lokale Slices: Quelle und Dauer der Leihe (R-5.17, R-5.24, R-10.9) | `a08_slice_positions.cres`; Laufzeit `l12_slice_parameters_and_locals.cres` | `n87_nullable_local_slice_borrows.cres`, `n88_slice_of_temporary.cres`, `n89_slice_of_temporary_field.cres`, `n90_slice_of_conditional_temporary.cres`, `n91_conditional_slice_borrows.cres`, `n92_slice_captured_by_own_lambda.cres`, `n93_slice_of_conditional_argument.cres` |
| Sperren für Bereiche über `shared`-Objekte (R-4.51, R-5.17, R-5.24, V-1) | Laufzeit `l13_shared_range_local.cres`, `l14_shared_range_argument.cres`, `l15_shared_range_loop.cres`, `l16_shared_range_chain.cres`, `l17_shared_range_mut_argument.cres`, `l18_shared_range_path_builtin.cres`, `l19_shared_range_ref_result.cres`, `l20_shared_range_conditional.cres`, `l21_shared_range_constructor.cres`, `l22_shared_range_lambda.cres`, `l23_shared_range_nullable_source.cres`, `l24_shared_range_receiver.cres`, `l25_shared_lock_nested_call.cres`, `l26_shared_range_bound_call.cres`, `l27_shared_range_release.cres`; wann die Sperre beginnt und was Index und Grenzen dürfen: `l150_argument_locked_when_evaluated.cres` bis `l157_argument_locks_object_of_its_value.cres`, `l224_range_given_to_builtin_locks_object.cres` | – |
| Sperren für Pfade durch `shared`-Verweise, ganze Vektoren und Indizes (R-5.17, V-1, V-2) | Laufzeit `l28_shared_path_borrow.cres`, `l29_shared_path_argument.cres`, `l190_shared_field_argument_locked.cres`, `l30_shared_path_loop.cres`, `l31_shared_path_element.cres`, `l32_shared_path_result.cres`, `l33_shared_path_safe_access.cres`, `l34_shared_path_weak.cres`, `l35_shared_path_changed.cres`, `l36_shared_path_assigned.cres`, `l37_shared_path_receiver.cres`, `l38_shared_path_mut_argument.cres`, `l39_shared_path_map.cres`, `l40_shared_path_conditional.cres`, `l41_shared_ref_result_argument.cres`, `l42_shared_conditional_argument.cres`, `l43_shared_constructor_argument.cres`, `l44_shared_lambda_argument.cres`, `l45_shared_builtin_receiver.cres`, `l46_shared_builtin_sort.cres`, `l47_shared_builtin_push_argument.cres`, `l48_shared_index_changes_object.cres`, `l49_shared_index_target_changes_object.cres`, `l50_shared_loop_element.cres`, `l51_shared_loop_element_root.cres`, `l52_shared_path_release.cres`, `l53_shared_increment_locked.cres`, `l54_shared_tuple_target_locked.cres`; Vergleiche, `same`, `copy`, Funktionswerte, Argumente eingebauter Methoden, verschachtelte Wurzeln und Auswahl: `l119_comparison_replaces_left_operand.cres` bis `l145_operand_locks_end_with_operation.cres`, `l221_builtin_without_callback_locks_nothing.cres`, `l225_receiver_locked_while_argument_constructs.cres`, `l226_receiver_locked_while_argument_copies.cres`, `l230_ref_result_of_shared_field_locked_while_index_runs.cres` | – |
| Eine Auswahl sperrt nur die Quelle ihres Werts (M65) (R-5.17, R-8.4, V-1, V-2) | Laufzeit `l205_choice_leaves_other_side_free.cres`, `l206_choice_argument_locks_its_source.cres` bis `l210_result_locked_during_bound.cres`, `l214_chosen_object_replaced_during_steps.cres`, `l215_null_side_leaves_object_free.cres`, `l227_object_of_default_kept_during_call.cres`, `l228_null_side_of_default_locks_nothing.cres`, `l229_second_arm_locked_while_index_runs.cres`, `l231_null_side_in_index_keeps_start.cres`, `l232_own_shared_result_free_during_index.cres` | `n400_choice_borrows_both_sides.cres` |
| Auswahl mit einem eigenen und einem geteilten Zweig: Jede Seite zählt für sich (R-5.9, R-5.10, R-5.17, R-8.9, V-1, V-2) | Laufzeit `l240_choice_of_own_and_shared_as_argument.cres` bis `l245_choice_of_own_and_shared_leaves_other_side_free.cres`; gesperrt: `l246_choice_of_own_and_shared_shared_side_locked.cres` bis `l248_choice_of_own_and_shared_mut_receiver_locked.cres`, hinter `as` `l253_choice_of_own_and_shared_behind_as_locked.cres`; als Funktion einer Kettenstufe: `l249_choice_of_own_and_shared_as_chain_function.cres`, `l250_choice_of_own_and_shared_chain_function_locked.cres`; jeder Zweig hält den Verweis auf seinem Pfad: `l251_choice_side_holds_its_reference.cres`; mit `shared string` in einem Zweig: `l252_shared_string_is_a_value.cres`; behalten vom Parameter eines Funktionswerts: `l260_choice_as_argument_of_function_value.cres`, als erstes Element eines Literals: `l261_choice_as_first_element_of_literal.cres` | – |
| `ref` auf einen Ort unter einer Auswahl: nur, wenn jeder Zweig geteilt oder `null` ist (R-5.17, R-5.24, R-8.9; F-35) | Laufzeit `l254_ref_below_choice_of_shared_sides.cres` | `n440_ref_below_choice_of_own_and_shared.cres` bis `n444_ref_below_nested_choice_with_own_side.cres`, mit `?.` und `as` `n445_ref_through_safe_access_below_choice_with_own_side.cres`, `n446_ref_through_downcast_below_choice_with_own_side.cres`, `n447_ref_below_choice_with_narrowed_own_side.cres`, `n448_ref_element_of_choice_of_own_and_shared_tuple.cres` |
| Sperren für `equals`, `compareTo` und `hash` hinter einem Typparameter (R-7.26, V-1, V-2, 24.12.2026) | Kapitel 13: Laufzeit `l278_sort_locks_compared_objects.cres`, `l279_put_locks_hashed_key.cres`, `l280_sorted_set_locks_compared_objects.cres`, `l281_locks_end_with_comparison.cres`; Kapitel 7: Laufzeit `l56_comparison_of_elements_locks_objects.cres`; Kapitel 4: Laufzeit `l66_shared_tuple_locked_while_comparing.cres`; Kapitel 5: Laufzeit `l265_type_parameter_locks_nothing.cres` (sonst ist nichts gesperrt), `l266_comparison_of_type_parameter_locks.cres` | – |
| `mut`-Argumente mit Grundtyp, Ziele von Zuweisungen (R-5.3, R-5.10, R-8.4, R-8.19, V-1) | Laufzeit `l59_mut_primitive_argument_locked.cres`, `l60_mut_string_argument_read_locked.cres`, `l61_mut_primitive_argument_constructor.cres`, `l62_mut_primitive_argument_lambda.cres`, `l63_mut_primitive_argument_released.cres`, `l58_shared_target_cleared_by_value.cres`, `l64_target_result_locked.cres`, `l65_target_choice_locked.cres`, `l235_place_behind_computed_start_lent_to_call.cres`; Kapitel 8: `l36` bis `l39`, `l215` | `n126_compound_target_moved.cres`, `n127_base_moved_by_index.cres`; Kapitel 8: `n71`, `n72` |
| Geteilte Werte und besitzende Ziele (R-5.3, V-9) | `a09_shared_results.cres`; Laufzeit `l55_shared_branches.cres`, `l56_shared_downcast_locked.cres` | `n94_shared_result_to_variable.cres`, `n95_shared_result_to_own_variable.cres`, `n96_shared_map_value_to_nullable.cres`, `n97_shared_result_assigned.cres`, `n98_shared_field_to_variable.cres`, `n99_shared_element_to_variable.cres`, `n100_shared_result_to_field.cres`, `n101_shared_result_own_argument.cres`, `n102_shared_result_returned.cres`, `n103_shared_result_in_tuple.cres`, `n104_shared_result_in_vector.cres`, `n105_shared_result_pushed.cres`, `n106_shared_result_in_enum_data.cres`, `n107_shared_result_replaced.cres`, `n108_shared_branch_to_variable.cres`, `n109_shared_before_fallback.cres`, `n110_shared_lambda_result.cres`, `n111_shared_downcast_to_variable.cres`, `n112_locked_weak_to_variable.cres`, `n113_own_field_in_shared_conditional.cres`, `n114_taken_shared_field_to_variable.cres`, `n115_shared_chain_result_to_variable.cres` |
| Downcast und besitzende Ziele (R-5.3, R-4.23) | `a10_downcast_borrows.cres`; Laufzeit `l57_downcast_keeps_owner.cres` | `n116_downcast_to_variable.cres`, `n117_downcast_to_var.cres`, `n118_downcast_to_shared_variable.cres`, `n119_downcast_assigned.cres`, `n120_downcast_own_argument.cres`, `n121_downcast_returned.cres`, `n122_downcast_in_branch.cres`, `n123_downcast_from_lambda.cres`, `n124_downcast_of_call_result.cres`, `n125_downcast_element_in_vector.cres` |
| Downcast einer Auswahl mit einem eigenen Zweig: nur geliehen (R-4.23, R-5.3, R-8.9; F-43) | Laufzeit `l256_downcast_of_choice_of_own_and_shared.cres` | `n450_downcast_of_choice_with_own_side.cres` bis `n462_downcast_of_choice_with_own_side_before_fallback.cres` |
| Tupelelement unter einer Auswahl als Ziel: nur, wenn jeder Zweig geteilt ist (R-5.7, R-5.9, R-8.4, R-8.19; F-44) | Laufzeit `l257_tuple_element_below_choice_of_shared_tuples.cres`; gesperrt: `l258_tuple_element_below_choice_locked_during_value.cres`, `l259_tuple_element_below_choice_borrowed.cres` | `n463_element_of_choice_of_own_and_shared_tuple_assigned.cres` bis `n471_element_of_choice_with_own_result_assigned.cres` |
| Auswahl mit einem eigenen Zweig an einem `weak`-Ziel: ein Fehler (R-4.41, R-8.9, V-6, V-13; F-45) | Laufzeit `l262_weak_from_choice_of_shared_sides.cres` | `n472_weak_from_choice_with_own_side.cres` bis `n485_weak_from_coalesce_with_nullable_own_side.cres` |

## 10. Ausführbares Modell

Im Verzeichnis `fr-model/` liegt ein Typprüfer und Interpreter für FCres (Python, ohne weitere Pakete). Er setzt die Regeln aus Abschnitt 3 bis 5 möglichst wörtlich um; die Fehlermeldungen nennen die Regelnummer. Für Testprogramme kommen `print(e);` und die int-Operatoren `+`, `-`, `<` hinzu. Bedienung und Grenzen beschreibt `fr-model/README.md`; `fr-model/test-report.txt` ist der Bericht eines frühen Laufs (22.11.2026).

### 10.1 Handgeschriebene Programme

- 14 Programme, die angenommen werden und ein festgelegtes Ergebnis liefern müssen: Moves mit Drop-Flags, `replace`, disjunkte Borrows, `shared`/`weak`/`upgrade`, Freigabereihenfolge nach V-7, Sperrkonflikt und lesende Mehrfachsperre nach V-1, `upgrade` im Destruktor, Zyklus als Leck, Borrow-Rückgabe (R-5.23, R-5.24), Zerlegen (R-5.25), auch eines Objekts einer Unterklasse (F-14), und die Kopie eines Verweises auf ein gesperrtes Objekt (E-Kopie).
- 29 Programme, die mit einer bestimmten Regel in einer bestimmten Zeile abgelehnt werden müssen.
- 11 davon sind **nachweislich unsicher**: Führt man sie ohne Typprüfung aus, laufen 10 in einen Fehlerzustand und eines endet mit `BorrowError`. Damit ist für die Move-Regel, die `if`-Vereinigung, die Schleifenregel, die Loan-Prüfung bei Aufrufen und Borrow-Blöcken, das Schreibrecht und die Borrow-Rückgabe (nur von `this`, Loan auf den Empfänger) belegt, dass sie echte Fehler verhindern.

### 10.2 Zufallstests

`fr-model/fuzz.py` erzeugt Programme mit fester Klassentabelle und zufälligen Methodenrümpfen, Destruktoren und Hauptprogrammen, prüft sie und führt sie mit Invariantenprüfung aus. Seit dem 21.11.2026 enthält die Klassentabelle Borrow-Methoden, und der Generator erzeugt `borrow x = p.m(…) { … }`.

Lauf vom 24.12.2026, 2000 Programme (Startwerte 0 bis 1999):

| | Anzahl |
|---|---|
| angenommen | 650 |
| davon normal beendet | 406 |
| davon mit `BorrowError` (zulässig, V-1) | 88 |
| davon Schrittbudget erschöpft (zulässig) | 156 |
| **davon Fehlerzustand oder verletzte Invariante** | **0** |
| abgelehnt | 1350, davon 159 bei Ausführung tatsächlich im Fehlerzustand |

Abgedeckt waren unter anderem 171 024 Freigaben, 11 949 Sperren über `shared`-Wurzeln, 9 654 Borrow-Aufrufe und 138 erfolgreiche bzw. 4 180 fehlgeschlagene `upgrade`s. Gegen Satz 5.1 und 5.3 und gegen „ohne `shared` kein Leck“ gab es keinen Verstoß.

### 10.3 Gegenproben

Für jede Gegenprobe wird eine Regel des Typprüfers abgeschaltet und der Zufallstest mit 600 Programmen wiederholt (Läufe vom 24.12.2026):

| Abgeschaltet | Verstöße | Bewertung |
|---|---|---|
| Loan-Prüfung (`erlaubt_L`) | 3 (I-4: Borrow auf freigegebenes Objekt) | Regel nötig, vom Zufallstest erreicht |
| Zustand ○ nach Move | 19 (Lesen von ⊥) | Regel nötig, vom Zufallstest erreicht |
| Schreibrecht | 1 (I-4) | Regel nötig, vom Zufallstest erreicht; zusätzlich `n19_write_through_alias.fr` |
| Loan auf den Empfänger in R-5.24 | 1 (I-4) | Regel nötig, vom Zufallstest erreicht; zusätzlich `n21_receiver_modified.fr` |
| Vereinigung in R-5.15 | 0 | Zufallstest erreicht das Muster nicht; Beleg durch `n02_conditional_move.fr` |
| Schleifenbedingung in R-5.16 | 1 (Lesen von ⊥) | Regel nötig, vom Zufallstest erreicht; zusätzlich `n03_move_in_loop.fr` |
| Überlappung ganzer `shared`-Wurzeln | 0 | Die Regel ist nicht sicherheitsrelevant, die Laufzeitsperre fängt alle Fälle ab (siehe 4.3); `n11_duplicate_shared_root.fr` endet ohne sie mit `BorrowError`. In Lean bewiesen (M57): Satz 5.1 gilt auch für die Relation ohne diese Regel |

Umgekehrt werden die Laufzeitprüfungen gebraucht, auch das ist in Lean bewiesen (M57): Ohne die Prüfung der Sperre bleibt das wohlgetypte Programm `a06_shared_conflict.fr` stecken, weil eine Sperre zweimal gesetzt wird und ihr Aufheben nicht mehr passt. Ohne `rc > 0` bei `upgrade` bleibt `a14_upgrade_in_destructor_keeps.fr` stecken: Der Destruktor holt sein eigenes Objekt zurück und legt einen Verweis darauf ab, der nach der Freigabe auf `†` zeigt.

Dass Borrows nur von `this` ausgehen dürfen (R-5.23), lässt sich mit dem Zufallstest nicht abschalten, weil die Klassentabelle wohlgetypt sein muss; den Beleg liefert `n20_borrow_from_parameter.fr`.

### 10.4 Befunde

- Beim Bau des Modells war am Kalkül nichts zu korrigieren. Typprüfer und Interpreter ließen sich aus den Regeln ohne zusätzliche Festlegungen bauen; das gilt auch für die Erweiterung um Borrow-Rückgaben. Zwei Lücken fand erst der Beweis in Lean (F-14 und F-15, Abschnitt 6.2).
- Die Annahme aus 4.3, dass die statische Überlappung ganzer `shared`-Wurzeln nur Laufzeitkonflikte vorwegnimmt und die Sicherheit nicht trägt, ist bestätigt.
- Lücke der Tests: Für die Vereinigung in R-5.15 hängt der Beleg in 10.3 an einem handgeschriebenen Programm; der Zufallsgenerator erzeugt das nötige Muster zu selten. Der Vergleich mit dem Compiler (10.5) erreicht sie.
- Die Oberflächenregel V-13.6 (Borrow-Rückgabe über `ref`-Variablen und Schleifenelemente, die von `this` ausgehen) ist im Modell nicht abgebildet, weil FCres `return` nur am Ende eines Methodenrumpfs kennt. Ihre Fälle prüft `cres-compiler/combos.py --returns` gegen ein eigenes Modell (Herkunft, Weg, Typ und Art des Ergebnisses, 5.589 Fälle).
- Zufallstests finden Fehler, beweisen aber keine Korrektheit. Satz 5.1 ist in Lean bewiesen, seit M57 auch für Programme mit `shared` (Abschnitt 6.2).

### 10.5 Vergleich mit dem Compiler

`fr-model/compare.py` übersetzt FCres-Programme nach der Tabelle in Abschnitt 7 rückwärts in Cres (`fcres/to_cres.py`) und prüft, ob `crescc` sie genauso annimmt oder ablehnt wie das Modell. `move x` für eine int-, weak- oder shared-Variable ist an der Oberfläche eine Kopie (V-9); verglichen wird dann die Normalform mit `copy x`. Ohne Entsprechung an der Oberfläche bleiben Pfade durch `shared`-Felder (V-2, dort erlaubt), Zuweisungen an Parameter ohne `own` (R-8.19) und ungebundene Borrow-Rückgaben als Anweisung; diese Programme zählen gesondert.

Stand 24.12.2026: Alle 41 übersetzbaren handgeschriebenen Programme (14 angenommen, 27 abgelehnt) und alle 4488 übersetzbaren von 5000 Zufallsprogrammen (1592 angenommen, 2896 abgelehnt) werden gleich beurteilt; es gibt keine Abweichung. Zur Gegenprobe wird je eine Regel im Modell abgeschaltet (wie in 10.3); für jede der sieben Abschwächungen findet der Vergleich mit 300 Zufallsprogrammen und den Testprogrammen Abweichungen. Der erste Lauf (21.11.2026, noch gegen `cresc`) steht in `fr-model/comparison-report.txt`.

Der erste Vergleich hat in `cresc` sechs Lücken gefunden, die behoben sind: das fehlende `mut` am Argument für einen `mut`-Parameter (R-5.9), das Ersetzen des Objekts hinter einem `mut`-Parameter (R-8.19, Abschnitt 4.4), der fehlende Move eines `own`-Werts an einen `shared`- oder `weak`-Parameter (V-9), die Borrow-Rückgabe auf ein `shared`-Feld (R-5.23, V-2), der Move einer Borrow-Rückgabe (R-5.24) und die Reihenfolge in `x.f = g(x)` (R-5.7). Nach V-13 übersetzt der Vergleich `demote share e` über eine Hilfsmethode, die den Wert erst in eine `shared`-Variable legt.

Mit `--run` laufen Programme, die beide annehmen, auch im Modell und mit `crescc run --interp --check-invariants` (Prüfmodus für I-1, I-2, I-4 und I-5). Stand 24.12.2026: Alle 14 handgeschriebenen und 487 von 488 vergleichbaren Programmen aus 2000 Zufallsprogrammen liefern dieselbe Ausgabe einschließlich der Destruktoren bzw. dasselbe Ende mit `BorrowError`; keine Invariante ist verletzt. Der eine Unterschied (`seed1070`) ist erklärt: Das Modell räumt nach einem Programmfehler nicht auf, R-9.14 verlangt es, und dabei läuft ein Destruktor des Programms in eine Endlosschleife. Nachtrag 10.12.2026: Ein weiterer Unterschied (`seed118`) lag am Modell. Es prüfte bei `copy x` einer `shared`-Variable den Sperrzustand des Objekts, obwohl dabei nur der Zähler steigt und das Objekt nicht gelesen wird; die Implementierungen prüfen dort nicht. E-Kopie prüft seither nur Pfade durch das Objekt (`copy x.f`).

### 10.6 Dritter Vergleich: FCres in Lean 4

`fr-model/lean/` enthält FCres ein zweites Mal, als Lean-4-Definitionen, die allein aus diesem Kapitel geschrieben sind, nicht aus `checker.py`, `interp.py` oder den Compilern (M56). Das Programm `fcres-lean` urteilt (`check`) und rechnet (`run`, mit Treibstoff und ohne Typprüfung); `fr-model/compare_lean.py` vergleicht es mit dem Modell und mit `--cres` auch das Urteil mit `crescc` und `cresc`. Was über diese Definitionen bewiesen ist, steht in Abschnitt 6.2.

Stand 18.12.2026 (M57): Alle 14 angenommenen und 29 abgelehnten handgeschriebenen Programme werden gleich beurteilt, auch mit derselben Regel und Zeile, und liefern ungeprüft dieselbe Ausgabe einschließlich der Destruktoren; die 11 unsicheren bleiben in Lean stecken, eines endet mit `BorrowError`. Von 10.000 Zufallsprogrammen (3.203 angenommen, 6.797 abgelehnt) werden alle gleich beurteilt; 7.579 laufen vergleichbar und mit gleichem Ergebnis, bei den übrigen erschöpft das Modell sein Schrittbudget. Mit `--cres 300` beurteilen Lean, `crescc` und `cresc` alle 314 übersetzbaren Programme gleich (106 angenommen, 208 abgelehnt). Die Gegenproben aus 10.3 sind in Lean bewiesen (`lean/mutants.py --build`): Für jede der sieben Regeln nimmt der geschwächte Prüfer ein Programm an, das nach der geschwächten Relation wohlgetypt ist und stecken bleibt. Seit M57 kommen drei dazu: Satz 5.1 gilt für die Relation ohne die Überlappung ganzer `shared`-Wurzeln, und ohne die Prüfung der Sperre bzw. ohne `rc > 0` bei `upgrade` bleibt je ein wohlgetyptes Programm stecken.

Abweichungen, die der Vergleich während des Aufbaus fand, sind behoben. Der Beweis fand zwei Lücken im Kalkül (F-14 und F-15, Abschnitt 6.2); nach F-14 sind Modell, `crescc` und `cresc` geändert (Test `l85`).

## 11. Übertragbarkeit in Lean 4

Ob ein Wert in einen anderen Thread gehen darf, legt Kapitel 16 fest (R-16.7, R-16.8). FCres kennt keine Typ-Parameter; die Regel steht deshalb in einer eigenen Bibliothek neben FCres, `fr-model/lean/Transfer/` (M71): als Relation, als Prüfung, die antwortet, und mit den Beweisen, dass beides zusammenpasst. Über die Auswertung sagt sie nichts. „Ein übertragbarer Wert erlaubt keinen Wettlauf“ ist hier kein Satz, denn FCres hat nur einen Thread.

### 11.1 Typen und Klassentabelle

```
t ::= X | X? | c⟨t₁, …, tₙ⟩ | c⟨t₁, …, tₙ⟩?
c ::= prim | cls | vec | arr n | tup | shared | weak | func | alien
```

`prim` ist ein Grundtyp, `cls` eine Klasse, ein Mixin oder ein Enum. `?` ist ein Merker am Typ. Zweimal `?` gibt es deshalb nicht, und `U?? = U?` (R-6.20) gilt von selbst. Ein Typ ohne Typ-Parameter heißt geschlossen. Eine Deklaration nennt ihre Typ-Parameter mit deren Einschränkungen, die Typen über ihr (Basisklasse und Mixins) und die Typen ihrer Felder, bei einem Enum die seiner Daten. `alien` ist eine Klasse, die nicht zum Programm gehört: Sie erfüllt jede Einschränkung, die eine Klasse erfüllen kann, und ist nicht übertragbar.

### 11.2 Die Relation

`S ⊢ t → S' ⊢ s` heißt: Ein Wert vom geschlossenen Typ `t` kann einen vom Typ `s` halten. In `S` stehen Typen, die nach Annahme übertragbar sind.

| Regel | Von `t` führt ein Schritt zu `s`, wenn |
|---|---|
| Teil | `t` ein Vektor, Array, Tupel oder `shared` ist und `s` eines seiner Argumente; `S' = S` |
| Feld | `s` der Typ eines Felds von `t` oder einer Basisklasse ist, mit eingesetzten Typargumenten; `S' = S` |
| Darunter | es eine Klasse `d`, einen Typ `h` über ihr und eine erlaubte Belegung `σ` ihrer Typ-Parameter gibt, sodass `h` mit `σ` der Typ `t` ist (ohne sein `?`) und `s` der Typ eines Felds von `d` mit `σ`; `S'` enthält zusätzlich `σ(V)` für jeden Typ-Parameter `V : Transferable`, den `h` offen lässt |

Verboten sind `weak`, ein Funktionswert, ein fremder Typ und `shared` vor einem nicht kopierbaren Typ. Ein Typ ist **übertragbar**, wenn von ihm kein Weg zu einem verbotenen Typ führt, der nur über Typen geht, die nicht in `S` stehen und nicht Teil eines solchen sind. Das ist der größte Fixpunkt aus R-16.7, als Nichterreichbarkeit geschrieben; `greatest` und `transferable_iff` beweisen, dass es einer ist und der größte.

Erlaubt ist eine Belegung, wenn jeder Typ die Einschränkungen seines Typ-Parameters erfüllt. Nennt eine Einschränkung einen anderen Typ-Parameter, den `h` offen lässt, genügt es, dass sie erfüllt sein kann (R-16.7/g, §24z), und `Transferable` schließt nichts aus (F-55).

An drei Stellen lehnt R-16.7 mehr ab als die Relation:

- Bei endlos wachsenden Typargumenten zählt nur der obere Teil eines Typs, und der Rest muss übertragbar sein, auch wenn kein Feld ihn benutzt (R-16.7/k).
- Bei einem offenen `T : Transferable` zählt auch eine Klasse, die `T` auf einen nicht übertragbaren Typ festlegt (R-16.7/o, F-56).
- Ein offener Typ-Parameter ohne `Transferable` gilt immer als nicht übertragbar (R-16.7/g), in der Relation nur, wenn seine Einschränkungen einen solchen Typ zulassen. Einen Unterschied macht das allein für `Copyable` neben `Equatable` oder `Comparable` eines anderen Typs; es hängt an F-164.

Die Sätze sagen darüber nichts. Dass die Prüfung auch dort ablehnt, zeigen Beispiele in Lean und der Vergleich (11.6).

### 11.3 Die Prüfung

`check` rechnet mit Platzhaltern. Einer steht für einen Typ-Parameter der prüfenden Methode, für einen, den der Typ über einer Klasse offen lässt, oder für den Rest eines Typs, der tiefer ist als eine Grenze. Er passt zu jedem Kopf, den seine Einschränkungen zulassen. Die Prüfung sammelt alle Typen, die ein Wert halten kann, jeden einmal, und lehnt ab, sobald ein verbotener darunter ist; was das Kürzen weglässt, prüft sie mit allen Teilen für sich. Das ist nicht das Verfahren von `cresc` oder `crescc`; verglichen werden die Urteile.

### 11.4 Sätze

Alle Sätze gelten ohne `sorry` und mit keinen Axiomen außer `propext`, `Quot.sound` und `Classical.choice`.

| Satz | Aussage |
|---|---|
| `match_sound` | Jede Belegung, die die Prüfung für einen geschlossenen Typ findet, macht den Kopf zu diesem Typ. Legt der Kopf alle Typ-Parameter fest, erfüllt sie auch deren Einschränkungen. |
| `match_complete` | Jede Belegung, die das tut, ist ein Sonderfall einer gefundenen. |
| `transfer_sound` | Nimmt die Prüfung einen Typ an, ist er mit jeder erlaubten Belegung seiner Typ-Parameter übertragbar. Das gilt für jedes Programm, auch in generischem Code und für wachsende Typen. |
| `transfer_complete` | Einen übertragbaren geschlossenen Typ nimmt sie mit genügend großen Grenzen an, wenn von ihm aus nur endlich viele Typen erreichbar sind und jede Klasse unter einem davon durch ihn festgelegt ist. |
| `transferable_bound_paradox` | Schlösse auch die Schranke `Transferable` Klassen aus, hätte das Programm aus F-55 kein Urteil: Weder „übertragbar“ noch „nicht übertragbar“ erfüllte die Regel. |

Für `U?` gegen `X?` gibt es danach genau zwei Belegungen, `U = X` und `U = X?`; dass eine davon fehlte, war CRES-065. Die zweite Voraussetzung von `transfer_complete` schließt Klassen aus, die einen Typ-Parameter offen lassen (R-16.7/g). Für sie beweist ein eigenes Verfahren viele Ablehnungen einzeln (`refute_sound`). `judge` fasst das zusammen: Sein Ja ist immer bewiesen, sein Nein mit `refuted` ebenfalls, und erfüllt der Typ die Voraussetzungen, ist jedes Urteil genau (`judge_accepted`, `judge_refuted`, `judge_exact`). Zu jedem Satz steht in `Examples.lean` ein Programm, das seine Voraussetzungen erfüllt.

### 11.5 Gegenproben

Jede schwächt die Prüfung an einer Stelle. Lean beweist, dass der Satz für die geschwächte Fassung nicht gilt (`lean/mutants.py --build`).

| Geschwächt | Satz, der dann falsch ist | Programm |
|---|---|---|
| nur eine Belegung für `U?` | `transfer_sound` | `n47_nullable_argument_base` (CRES-065) |
| ohne die Einschränkungen der Typ-Parameter | `transfer_complete` | `a14_transferable_excluded_by_bound` (CRES-052) |
| ein gekürzter Rest passt zu keinem Kopf statt zu jedem | `transfer_sound` | nach `n43_growing_type_with_shared_part` |
| `Base<shared i32>` zählt als `Base<i32>` | `transfer_complete` | `n39_derived_from_base_with_shared_number` |

### 11.6 Vergleich

`transfer-lean` liest die Programme aus `fr-model/transfer` und urteilt neben dem Modell, `cresc` und `crescc` (`fr-model/compare_lean.py COUNT --transfer`).

Stand 2.1.2027: Im Vergleich über 10.200 Programme mit 54.545 Urteilen weicht keiner vom anderen ab. Für 13.265 der 16.547 geschlossenen, nicht wachsenden Typen ist das Urteil in Lean bewiesen genau, bei 4 lehnen Lean und die Prüfer nur näherungsweise ab (§24z). Auf den 27.342 geprüften Typen der Entscheidungstabelle (Aussagenkatalog 2.2) sind Lean und Modell sich einig. Zur Probe des Vergleichs hat er die vier geschwächten Prüfungen aus 11.5 beurteilt und bei jeder Abweichungen gemeldet.

Ein Leser, der nur die Kapitel kannte, hat die Relation zweimal gegen R-16.7 gelesen, ohne Prüfung und Beweise. Nach dem ersten Mal ist sie an zwei Stellen strenger geworden: Ein fremder Typ erfüllt auch `Equatable<i32>`, und die Einschränkung eines anderen Typ-Parameters legt einen offenen nicht fest. Beides hatte auch das Modell nicht; die Prüfer und die Prüfung in Lean lehnten dort schon ab. Aus zwei weiteren Punkten wurden die Fragen F-164 und F-165.
