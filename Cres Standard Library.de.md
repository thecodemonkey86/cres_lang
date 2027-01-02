# Cres Standardbibliothek (Kapitel 13)

[English](Cres%20Standard%20Library.md)

Dieses Dokument ist Kapitel 13 der Sprachspezifikation; alle Kapitel zeigt das „Cres Spezifikationsgerüst“. Es legt die Standardbibliothek fest, die Pakete unter `cres`, die mit dem Compiler ausgeliefert werden. Die Abschnitte 2 bis 7 enthalten den **ersten Schnitt**: genau das, was ein Compiler für Cres braucht, der in Cres geschrieben ist. Ab Abschnitt 10 folgt der Ausbau, ein Abschnitt je Paket oder Thema. `cres.regex` (Abschnitt 21) und `cres.http` (Abschnitt 27) gehören seit dem 8.12.2026 nicht mehr dazu; es sind jetzt die externen Bibliotheken `creslib.regex` und `creslib.http`.

Normativ sind alle Abschnitte außer 8 und 9 (präzisiert am 24.12.2026). Jede normative Regel hat eine Nummer `R-13.n`; die Regeln stehen nach Themen geordnet, nicht nach Nummern. Die Konformitätstests liegen in `conformance/ch13_standard_library/`.

Grundsätze, die beim Schreiben zusätzlich festgelegt werden mussten, stehen in Abschnitt 0 (V-13.1 bis V-13.12); sie sind alle angenommen. Danach geht es mit V-13.37 weiter, die Nummern dazwischen sind nicht vergeben; diese Festlegungen zum Ausbau stehen in den „Cres Designentscheidungen“.

## 0. Ergänzende Festlegungen (angenommen am 21.11.2026)

| Nr. | Festlegung |
|---|---|
| V-13.1 | Die Standardbibliothek besteht aus mehreren Paketen unter dem Besitzer `cres`: `cres.core`, `cres.text`, `cres.fmt`, `cres.collections`, `cres.io` und `cres.env` im ersten Schnitt, dazu im Ausbau `cres.encoding`, `cres.hash`, `cres.iter`, `cres.json`, `cres.math`, `cres.native`, `cres.net`, `cres.process`, `cres.random`, `cres.sync`, `cres.time` und `cres.tls` (Liste ergänzt am 24.12.2026). Sie werden mit dem Compiler ausgeliefert und brauchen keinen Eintrag in `cres.yaml`. Die Typen von `cres.core` sind überall ohne `using` sichtbar; die anderen werden mit `using` eingebunden. |
| V-13.2 | Iteration ist deterministisch: `Map` und `Set` liefern ihre Einträge in Einfügereihenfolge, `Dir::list` liefert sortierte Namen. Damit baut ein Compiler bei gleicher Eingabe immer gleiche Ausgabe. |
| V-13.3 | Es gibt keine Funktion zum sofortigen Beenden (`exit`). Den Exit-Code liefert `main`; so laufen alle Destruktoren. Ausgenommen ist `Native::exit` in Projekten mit `native: true` (R-13.95). |
| V-13.4 | `print(text)` schreibt `text` und einen Zeilenumbruch auf die Standardausgabe. |
| V-13.5 | Lesender Zugriff auf einen fehlenden Schlüssel liefert `null` (`ref V? get(K key)`); veränderbarer Zugriff mit `at` verlangt einen vorhandenen Schlüssel und löst sonst einen Programmfehler aus (wie ein Index außerhalb der Grenzen). |
| V-13.6 | Eine Borrow-Methode darf jeden Borrow zurückgeben, der von `this` ausgeht: auch über eine `ref`-Variable, ein Schleifenelement (z. B. aus einer Schleife über `this.entries`), einen weiteren Borrow-Aufruf oder eine Auswahl, und bei einem Ergebnis `ref T?` auch `null`. Das erweitert R-5.23 in der Oberflächensprache; die Sicherheitsbegründung ist dieselbe. Einzelheiten stehen in Kapitel 5, Abschnitt 4.4 (präzisiert am 23.12.2026). |
| V-13.7 | Für Typen mit `Comparable` sind `<`, `<=`, `>`, `>=` erlaubt und rufen `compareTo` auf (Erweiterung von Kapitel 4, R-4.17, analog zu `==` und `Equatable`). |
| V-13.8 | `File::exists(path)` sagt, ob unter `path` eine gewöhnliche Datei liegt; `Path::absolute(p)` liefert den absoluten Pfad mit `/` als Trenner, `.` und `..` rein textuell aufgelöst (Verweise im Dateisystem werden nicht verfolgt). Beides braucht ein Compiler, der Projekte lädt. |
| V-13.9 | (angenommen am 23.11.2026) Ausbau-Grundsätze: Neue Pakete unter `cres` ergänzen die Bibliothek, ohne den ersten Schnitt (Abschnitte 2 bis 7) zu ändern; für ihre Version gilt R-13.2. Beim Portieren aus anderen Sprachen gelten die Übersetzungsregeln in Abschnitt 9: kein `Optional`/`Result` (das leisten `T?`, `try…` und Exceptions), Leihen vor Verbrauchen, Determinismus, und gleiches Verhalten in beiden Modi – die Bibliothek verlässt sich nicht auf das Überlaufverhalten des Releasemodus (R-4.14, R-12.5). Neue Pakete werden, wo möglich, in Cres selbst geschrieben und dienen damit als Lasttest für den Compiler in Cres (M6). |
| V-13.10 | (angenommen am 23.11.2026) Vektor-Algorithmen, die in Cres schreibbar sind, kommen als statische generische Methoden einer Hilfsklasse (`Vectors`, Abschnitt 11), nicht als eingebaute Methoden auf `T[]`. Eingebaute Methoden muss jede Umsetzung einzeln nachziehen; die Hilfsklasse behandeln alle gleich. Eingebaute Methoden auf `T[]` bleiben, was Cres nicht effizient ausdrücken kann (wie `sort`). Algorithmen, die einen Vektor umordnen, nutzen seit V-13.73 die eingebaute Methode `swap` (R-13.99); in der ersten Fassung gingen sie über `remove`/`insert` und waren dadurch quadratisch. |
| V-13.11 | (angenommen am 23.11.2026) `cres.math` (Abschnitt 12) liefert `f64`-Funktionen. Runden (`floor`, `ceil`, `trunc`, `round`) und `clamp` sind reiner Cres-Quelltext; `sqrt` ist eingebaut, weil IEEE 754 korrekt gerundetes Wurzelziehen verlangt und das in Cres nicht effizient ausdrückbar ist (Muster `fail("eingebaut")` wie bei `Fmt`). Auch die transzendenten Funktionen (`pow`, `exp`, `log`, `sin`, `cos` und weitere; R-13.37, R-13.41) sind eingebaut; sie sind plattformabhängig und nicht bitgleich. |
| V-13.12 | Eine `IOException` trägt den betroffenen Pfad in `path`; ihr Text (`message`) nennt den Pfad und beschreibt den Fehler. Der genaue Wortlaut der Beschreibung, insbesondere der Teil, der vom Betriebssystem kommt, ist nicht festgelegt und kann sich zwischen Implementierungen und Systemen unterscheiden. Programme und Tests werten ihn nicht aus. (angenommen am 23.11.2026) |

## 1. Grundsätze

**R-13.1 (Aufbau).** Die Standardbibliothek besteht aus den Paketen des ersten Schnitts (Abschnitte 2 bis 7) und denen des Ausbaus (ab Abschnitt 10; Liste in V-13.1). Sie stehen unter dem reservierten Besitzer `cres` (Designentscheidungen, Abschnitt 13b); niemand sonst kann unter `cres` veröffentlichen. Eine Klasse der Bibliothek, die nur statische Member hat (etwa `Env`, `Dir`, `Process` oder `Math`), ist eine Sammlung von Funktionen: Objekte davon gibt es nicht, `new` und Ableiten sind Fehler (ergänzt am 24.12.2026).

**R-13.2 (Version).** Die Pakete unter `cres` gehören zum Compiler: Sie werden mit ihm ausgeliefert und tragen seine Version. Solange diese mit 0 beginnt, dürfen sich ihre Schnittstellen ohne neue Hauptversion ändern. Zur Schnittstelle gehört, was diese Spezifikation nennt, hier oder in einem anderen Kapitel (`Exception.describe` in Kapitel 9, `cres.sync` in Kapitel 16); ein `public`-Member im Quelltext der Bibliothek, das sie nicht nennt, kann jederzeit entfallen (präzisiert am 24.12.2026 und am 1.1.2027; die erste Fassung nannte als Ende dieser Zeit die Selbstübersetzung, die seit dem 23.11.2026 erreicht ist).

**R-13.3 (Methoden an eingebauten Typen).** Primitive Typen und `string` haben eingebaute Methoden und statische Member; sie sind in den Abschnitten 3 und 29 aufgeführt und werden am Wert bzw. mit `::` am Typ aufgerufen: `n.toString()`, `i32::parse(s)`, `i64::MAX`.

**R-13.4 (Fehler).** Ungültige Eingaben, die ein Programm erwarten muss (Text, der keine Zahl ist; Datei fehlt), melden die Bibliotheken mit Exceptions. Wo es eine bequeme Alternative gibt, liefert eine `try…`-Variante stattdessen `null`. Verstöße gegen Vorbedingungen (Index, fehlender Schlüssel bei `at`) sind Programmfehler (Kapitel 9). Das ist der Grundsatz; nennt die Regel einer Methode etwas anderes, gilt sie: `IpAddress::parse` liefert `null` (R-13.71), `Fmt::fixed` und `N::parse` mit einer Basis werfen bei einem unerlaubten Zahlenwert eine `ArgumentException` (R-13.15, R-13.101; präzisiert am 1.1.2027).

## 2. cres.core

Ohne `using` überall sichtbar (V-13.1).

### 2.1 Exceptions

**R-13.5.** `Exception` ist in Kapitel 9 (R-9.4) beschrieben. Dazu kommen:

```
export class FormatException : Exception { … }     // ungültiger Text beim Parsen
export class IOException : Exception {             // Fehler bei Dateien und Verzeichnissen
public:
    string path;
}
export class ArgumentException : Exception { … }   // ungültiges Argument, das kein Programmfehler ist
```

### 2.2 Mixins der Sprache

**R-13.6 (Equatable).**

```
export mixin Equatable<T> {
    nodiscard bool equals(T other);
}
```

`a == b` und `a != b` rufen `equals` auf (Kapitel 4, R-4.24). Generischer Code mit `T : Equatable<T>` und die Bibliothek (`contains`, `indexOf`, `Set`, `Map` und die Vergleiche von Vektoren und Tupeln) rufen die Fassung, die `Equatable<T>` für ihr `T` erfüllt, auch wenn die Klasse `Equatable` noch mit anderen Typargumenten importiert (R-7.22); für `Comparable` und `Hashable` gilt dasselbe. Primitive Typen, `string`, Enums ohne Daten und Tupel, deren Elemente `Equatable` erfüllen (Kapitel 4, R-4.50), erfüllen `Equatable` von selbst.

**R-13.7 (Comparable).**

```
export mixin Comparable<T> {
    import Equatable<T>;
    nodiscard i32 compareTo(T other);          // < 0, 0, > 0
    bool less(T other) { return compareTo(other) < 0; }
}
```

Für Typen mit `Comparable` sind `<`, `<=`, `>`, `>=` erlaubt und rufen `compareTo` auf (V-13.7); der rechte Operand ist dabei das Argument von `compareTo`, und beide sind geliehen, wie bei `==` (R-4.24). Zahltypen, `char`, `string`, `byte` und Tupel, deren Elemente `Comparable` erfüllen (lexikographisch, Kapitel 4, R-4.50), erfüllen `Comparable` von selbst. Für `f32` und `f64` folgt `compareTo` (und `less`) einer Ordnung für alle Werte: NaN hinter allen Zahlen, zwei NaN gleich, `-0.0` gleich `0.0`; die Operatoren `<`, `<=`, `>`, `>=` behalten den IEEE-Vergleich (falsch mit NaN). Die sortierenden Stufen einer Kette (R-13.118) nutzen `compareTo`.

**R-13.8 (Hashable).**

```
export mixin Hashable {
    nodiscard i64 hash();
}
```

Gleiche Objekte (`equals`) müssen gleiche Hashwerte haben. Alle NaN haben denselben Hashwert, ebenso `-0.0` und `0.0`, denn als Schlüssel sind sie gleich (R-13.17; ergänzt am 24.12.2026). Primitive Typen, `string`, Enums ohne Daten und Tupel, deren Elemente `Hashable` erfüllen (Kapitel 4, R-4.50), erfüllen `Hashable` von selbst. Hashwerte sind innerhalb eines Programmlaufs stabil; ob sie zwischen Läufen gleich sind, bleibt offen.

Ein Typ, der `Equatable`, `Comparable` oder `Hashable` **von selbst** erfüllt, genügt der Schranke eines Typ-Parameters; im generischen Rumpf lassen sich `equals`, `compareTo`, `less` und `hash` an einem solchen Wert aufrufen. Außerhalb davon hat ein Wert dieses Typs die Methoden nicht: `s.hash()` mit einem `string` und `n.compareTo(7)` mit einem `i64` sind Fehler (R-7.1). Werte primitiver Typen und von `string` werden aber in den Mixin-Typ umgewandelt (R-4.22), Tupel und Enums ohne Daten nicht. Wer in einem eigenen `hash()` den Hashwert eines Textfelds `name` braucht, schreibt also `Hashable h = name; return h.hash();` (präzisiert am 24.12.2026).

`cres.core` deklariert außerdem `Copyable`, die eingebaute Schranke für kopierbare Typen (R-5.26, R-7.29). Sie hat keine Methoden; erfüllt wird sie nicht durch `import`, sondern durch die Form des Typs.

### 2.3 Iteration

**R-13.9 (Iterable).** Klassen werden mit einem **Cursor-Protokoll** iterierbar. Der Cursor ist ein gewöhnlicher Wert (z. B. ein `i64`-Index oder ein Tupel aus Indizes), kein Borrow; einen Borrow auf ein Element liefert erst `at`, und er geht von `this` aus (R-5.23), nicht vom Cursor: Ein `shared`-Knoten als Cursor kann nur einen Platz in `this` nennen, sein eigenes Element nicht liefern (präzisiert am 1.1.2027). Eine iterierbare Klasse ist auch Quelle einer Kette (`c.seq()`, R-13.109); eine Klasse mit `SortedIterable<T, C, K>` bietet zusätzlich `seek(K key)`, den Cursor des ersten Elements, dessen Schlüssel nicht kleiner als `key` ist, und ist Quelle von `c.seqFrom(k)` (R-13.122).

```
export mixin Iterable<T, C> {
    nodiscard C begin();
    nodiscard bool done(C cursor);
    nodiscard C next(C cursor);
    ref T at(C cursor);
}

export mixin MutIterable<T, C> {
    import Iterable<T, C>;
    ref mut T atMut(C cursor) mut;
}
```

Das Mixin implementiert die folgenden Methoden in Cursor-Reihenfolge. Der Callback leiht das jeweilige Element lesend.

| Methode | Verhalten | Leere Sammlung |
|---|---|---|
| `any(Func<T, bool> predicate)` | Beendet die Suche beim ersten Treffer. | `false` |
| `all(Func<T, bool> predicate)` | Beendet die Prüfung beim ersten Gegenbeispiel. | `true` |
| `fold<A>(own A acc, Func<own A, T, A> step)` | Übergibt den Akkumulator und das Element an `step`. Der Rückgabewert wird zum nächsten Akkumulator. Nach dem letzten Element gibt `fold` den Akkumulator zurück. | Startwert |
| `U[] mapNotNull<U>(Func<T, U?> transform)` | Ruft `transform` einmal je Element auf und sammelt alle Ergebnisse außer `null` in einem neuen Vektor. Reihenfolge und Duplikate bleiben erhalten. | Leerer Vektor |
| `Map<K, i64> countBy<K : Hashable & Equatable<K>>(Func<T, K> keySelector)` | Ruft `keySelector` genau einmal je Element in Cursor-Reihenfolge auf. Die neue Map enthält für jeden verschiedenen Schlüssel die Anzahl seiner Vorkommen; gleich sind Schlüssel wie in jeder `Map` (R-13.17), alle NaN sind also ein Schlüssel (berichtigt am 30.12.2026). Beim Iterieren erscheinen die Schlüssel in der Reihenfolge ihres ersten Auftretens. | Leere Map |

**R-13.10 (for-each über Iterable).** `for (T x : c) S` mit `c` vom Typ `Iterable<T, C>` bedeutet

```
{
    ref Coll k = c;                                   // c bleibt für die ganze Schleife geliehen
    for (C cur = k.begin(); !k.done(cur); cur = k.next(cur)) {
        ref T x = k.at(cur);
        S
    }
}
```

`c` kann auch den Typ einer Klasse haben, die `Iterable<T, C>` importiert, oder den eines Typ-Parameters mit dieser Schranke (`S : Iterable<T, C>`, R-7.24; ergänzt am 24.12.2026). Statt eines Behälters kann hier auch eine Kette (R-13.109) als `c` stehen (R-13.113). `c` darf auch ein Zwischenwert oder eine Auswahl sein (`for (string s : t.split(","))`, `for (i64 x : b ? v : w)`); anders als bei der Bindung `ref Coll k = c;` nach R-8.16 lebt der Zwischenwert dann bis zum Ende der Schleife und wird danach freigegeben (präzisiert am 1.1.2027). `for (mut T x : mut c) S` verlangt dagegen `MutIterable<T, C>`, leiht `c` veränderbar und bindet `ref mut T x = mut k.atMut(cur);`. `begin`, `done`, `next`, `at` und `atMut` sind dabei die Methoden, die `Iterable<T, C>` bzw. `MutIterable<T, C>` erfüllen, nicht gleichnamige Überladungen der Klasse (R-7.22). Mit einem kopierbaren Typ als `T` (R-5.26) ist `x` damit der Ort, den `atMut` liefert (Kapitel 5, „Primitive Borrows“): Jede Zuweisung an `x` wirkt am Element, auch in generischem Code (R-8.19, R-8.23). `break`, `continue` und `return` in `S` funktionieren wie in jeder Schleife. Während der Schleife kann `c` nicht verändert werden (Kapitel 5, Satz 5.2).

## 3. Eingebaute Methoden der primitiven Typen und von string

**R-13.11 (Zahlen).** Für jeden Ganzzahl- und Gleitkommatyp `N`:

| Member | Bedeutung |
|---|---|
| `N::MIN`, `N::MAX` | kleinster und größter Wert (bei Gleitkomma: der kleinste und der größte endliche Wert, `N::MIN` ist `-N::MAX`) |
| `n.toString()` | Dezimaldarstellung; bei Gleitkomma die kürzeste, die beim Einlesen genau `n` ergibt (unten) |
| `N::parse(string s)` | liest eine Zahl in der Schreibweise der Literale (Kapitel 2), ohne Trennzeichen `_`; wirft `FormatException`, wenn `s` keine gültige Zahl ist oder nicht in `N` passt |
| `N::tryParse(string s)` | wie `parse`, liefert aber `N?` (`null` statt Exception) |
| `n.abs()`, `a.min(b)`, `a.max(b)` | Betrag, Minimum, Maximum; für `i8`, `i16`, `i32` und `i64` passt der Betrag von `N::MIN` nicht in `N`, `abs` ist dort ein Überlauf (Kapitel 4, R-4.14). Bei den vorzeichenlosen Typen ist er 0, bei Gleitkomma `N::MAX` (präzisiert am 28.12.2026) |

`parse` liest den ganzen Text, ohne Leerzeichen: ein optionales `-` (kein `+`), dann bei Ganzzahltypen Dezimalziffern oder `0x` und Hexziffern; bei Gleitkommatypen zusätzlich ein Gleitkommaliteral (Ziffern, Punkt, Ziffern, optionaler Exponent) und die Texte `NaN`, `Infinity` und `-Infinity`, die `toString` erzeugt. Ein NUL-Zeichen gehört nie zu einer Zahl. Gleitkomma-Text wird exakt gerundet eingelesen (IEEE 754): zur nächsten darstellbaren Zahl, genau in der Mitte zwischen zweien zu der mit gerader Mantisse, direkt in `N` und mit jeder Ziffer, wie lang der Text auch ist (präzisiert am 24.12.2026); ein Wert, der in `N` nicht endlich ist (`f32::parse("1.0e39")`), passt nicht. Die Meldung der `FormatException` enthält den ganzen Text `s`.

Der Text einer Gleitkommazahl ist damit eindeutig bestimmt (präzisiert am 24.12.2026): Unter allen Dezimalzahlen, die `parse` in `N` zu `n` rundet, nimmt `toString` die mit den wenigsten Ziffern (ohne Nullen am Anfang und am Ende), von mehreren die nächste an `n` und von zwei gleich nahen die mit gerader letzter Ziffer: `128.100006103515625.toString()` ist `"128.10000610351562"`. Der Text hat keinen Exponenten, sondern alle Nullen, die er dann braucht (`1.0e23` ist `"100000000000000000000000"`), mindestens eine Ziffer vor dem Punkt und einen Punkt nur, wenn Ziffern folgen (`2.0` ist `"2"`). −0 ist `"-0"`, dazu kommen `"Infinity"`, `"-Infinity"` und `"NaN"`.

`byte` ist kein Zahltyp (Kapitel 4, R-4.5), hat aber ebenfalls `toString()`: die Dezimaldarstellung seines Werts von 0 bis 255 (ergänzt am 24.12.2026).

Bei Gleitkommatypen sind `a.min(b)` und `a.max(b)` NaN, sobald einer der beiden Werte NaN ist, gleich in welcher Reihenfolge. Sind beide Werte gleich, auch `0.0` und `-0.0`, ist das Ergebnis der Empfänger `a` (V-13.101). So rechnen auch `min()` und `max()` einer Kette (R-13.112).

Für jeden Ganzzahltyp `N` (`i8`, `i16`, `i32`, `i64` sowie `ui8`, `ui16`, `ui32`, `ui64`) gibt es zusätzlich die Instanzmethoden `N? tryAdd(N b)`, `N? trySub(N b)` und `N? tryMul(N b)`. Sie berechnen die mathematische Summe, Differenz bzw. das Produkt von Empfänger und Argument. Liegt das Ergebnis im geschlossenen Bereich von `N::MIN` bis `N::MAX`, liefern sie diesen Wert, andernfalls `null`. Das gilt in Debug und Release gleichermaßen, auch bei einer negativen Differenz für einen vorzeichenlosen Typ.

**R-13.12 (char).** `c.isLetter()`, `c.isDigit()`, `c.isWhitespace()`, `c.isUpper()`, `c.isLower()` nach den Eigenschaften `Alphabetic`, Nd (Dezimalziffern), `White_Space`, `Uppercase` und `Lowercase` von Unicode 16.0; `c.toUpper()`, `c.toLower()`; `c.toString()`. `toUpper` und `toLower` liefern wieder ein Zeichen, nach der einfachen Abbildung von Unicode 16.0. Sie gilt auch für ein Zeichen, dessen volle Abbildung aus mehreren besteht: `'\u{1F80}'.toUpper()` ist `'\u{1F88}'`. Nur ein Zeichen ohne einfache Abbildung bleibt, wie es ist (`'ß'.toUpper()` ist `'ß'`). Die volle Abbildung rechnen die Methoden von `string` (R-13.13): `"\u{1F80}".toUpper()` ist `"\u{1F08}\u{399}"`, `"ß".toUpper()` ist `"SS"` (geändert am 24.12.2026, präzisiert am 28.12.2026). Auch `bool` hat `b.toString()`: `"true"` oder `"false"` (M44).

**R-13.13 (string).** Neben `length`, `s[i]`, `byteLength` und `byteAt` (Kapitel 4, R-4.19):

| Methode | Ergebnis |
|---|---|
| `substring(i64 start, i64 end)` | Zeichen von `start` bis vor `end` |
| `indexOf(string part)`, `indexOf(string part, i64 start)` | `i64?`, Position des ersten Vorkommens oder `null`; mit `start` wird ab dieser Stelle gesucht, das Ergebnis zählt weiter vom Anfang. `start` außerhalb von `0..length` ist ein `IndexError` |
| `startsWith`, `endsWith`, `contains` | `bool` |
| `split(string sep)` | `string[]` |
| `trim()` | `string` ohne den Leerraum am Anfang und am Ende. Leerraum ist jedes Zeichen, für das `isWhitespace()` wahr ist (R-13.12), auch das geschützte Leerzeichen U+00A0, aber nicht U+200B ohne Breite (entschieden am 28.12.2026, F-41) |
| `toUpper()`, `toLower()` | `string`; `toUpper` und `toLower` nach der vollen Abbildung von Unicode, die Länge kann sich also ändern: `"straße".toUpper()` ist `"STRASSE"`, und ein `Σ` am Wortende wird zu `ς` |
| `replace(string old, string new)` | `string`, alle Vorkommen ersetzt, von links nach rechts und ohne Überlappung |
| `bytes()` | `byte[]`, UTF-8-Bytes als Kopie |
| `string::fromUtf8(Slice<byte> b)` | `string`; wirft `FormatException` bei ungültigem UTF-8 |
| `string::join(string sep, Slice<string> parts)` | `string` |
| `toString()` | `string`, der String selbst (M44) |

Der leere Text kommt an jeder Stelle vor, vor jedem Zeichen und am Ende (ergänzt am 24.12.2026): `contains("")`, `startsWith("")` und `endsWith("")` sind wahr, `indexOf("")` ist 0 und mit `start` diese Stelle, und `"abc".replace("", "-")` ist `"-a-b-c-"`. Strings sind `Equatable`, `Comparable` und `Hashable`.

## 4. cres.text

**R-13.148 (StringView).** `new StringView(text)` erzeugt eine unveränderliche Sicht auf einen String. Die Sicht hält den gemeinsamen Quelltext am Leben, auch wenn die ursprüngliche Variable neu belegt wird oder ihren Gültigkeitsbereich verlässt. `length()`, `charAt(i)`, `indexOf(part)` und `slice(start, end)` zählen wie `string` Unicode-Skalarwerte. Das Ende eines Bereichs ist exklusiv. Ungültige Bereiche und Indizes führen zu einem `IndexError`.

`slice`, `trim()`, `trimEnd()` und `split(sep)` liefern Sichten auf denselben Speicher. `trim()` und `trimEnd()` lassen denselben Leerraum weg wie bei `string` (R-13.13). Beim Aufteilen bleiben leere Teile erhalten. Der leere Trenner trifft vor jedem Zeichen und am Ende: `"äb".split("")` ergibt `["", "ä", "b", ""]` und `"".split("")` ergibt `["", ""]`; dasselbe gilt für `split` auf `string`. `startsWith` und `endsWith` prüfen direkt den Ausschnitt. `toString()` liefert seinen Inhalt als eigenständigen String.

`splitOnce(sep)` liefert ein nullbares Paar `(StringView, StringView)?`. Die Sichten umfassen den Text vor und nach dem ersten Treffer. Weitere Trennzeichen bleiben im rechten Teil. Bei fehlendem Treffer ist das Ergebnis `null`; ein Treffer am Ende liefert eine leere rechte Sicht. Der leere Trenner trifft am Anfang.

**R-13.14 (StringBuilder).** Baut einen String schrittweise auf:

```
export class StringBuilder {
public:
    constructor();
    nodiscard i64 length();                       // Anzahl Zeichen bisher
    void append(string s) mut;
    void appendChar(char c) mut;
    void appendLine(string s) mut;                // s und ein LF, auf jedem System
    void clear() mut;
    nodiscard string toString();
}
```

Eine Klasse kann von `StringBuilder` ableiten, ebenso von `Map` und `Set` (R-13.17, R-13.18). Ihre Objekte legt die Laufzeit an; eine solche Klasse hat deshalb, auch mittelbar abgeleitet, keine eigenen Felder. Konstanten, Methoden, Konstruktoren und Importe sind erlaubt.

## 5. cres.fmt

**R-13.15.** Hilfen für Textausgabe, soweit sie über `toString()` hinausgehen:

| Funktion | Ergebnis |
|---|---|
| `Fmt::padLeft(string s, i64 width)`, `Fmt::padRight(…)` | links bzw. rechts mit Leerzeichen auf `width` Zeichen aufgefüllt; ein Text, der schon so lang ist, bleibt unverändert, auch bei negativem `width` |
| `Fmt::hex(i64 n)`, `Fmt::hex(ui32 n)`, `Fmt::hex(ui64 n)` | hexadezimal mit Kleinbuchstaben, ohne Präfix und ohne führende Nullen, negative Werte im Zweierkomplement mit 64 Bit. Werte der Typen `ui8`, `ui16` und `ui32` nehmen die Fassung für `ui32` (R-7.17; ergänzt am 24.12.2026). Bei einem Literal entscheidet sein Wert (R-4.7; präzisiert am 28.12.2026): von 0 bis 2147483647 die Fassung für `ui32`, darüber bis 9223372036854775807 und bei negativen die für `i64`, noch darüber die für `ui64`. `Fmt::hex(255)` ist `"ff"` |
| `Fmt::fixed(f64 x, i32 digits)` | Gleitkomma mit genau `digits` Nachkommastellen, ohne Obergrenze; mit 0 ohne Punkt. Gerundet wird der genaue Wert von `x`, eine Mitte zur geraden Ziffer: `Fmt::fixed(0.125, 2)` ist `"0.12"`. Das Vorzeichen bleibt auch vor null (`"-0.00"`); unendliche Werte und NaN schreibt es wie `toString`. Ein negatives `digits` wirft eine `ArgumentException` (präzisiert am 24.12.2026) |
| `Fmt::padZero(string digits, i64 width)` | links mit Nullen auf `width` Zeichen aufgefüllt, hinter einem führenden `-` oder `+`; ein Text, der danach nicht mit einer Ziffer beginnt (`NaN`, `Infinity`), wird mit Leerzeichen aufgefüllt (M44) |
| `Fmt::forceSign(string digits)` | `+` vor einem Text, der nicht mit `-` beginnt; `NaN` bleibt unverändert (M44) |

## 6. cres.collections

Vektoren (`T[]`) sind eingebaut. Ihre Methoden und die Sammlungen `Map` und `Set` stehen hier.

**R-13.16 (Vektoren).** Für `T[] v`:

| Methode | Bedeutung |
|---|---|
| `push(own T x) mut`, `insert(i64 i, own T x) mut` | anfügen, einfügen |
| `pop() mut`, `remove(i64 i) mut` | `own T`, entfernt das letzte bzw. das `i`-te Element |
| `clear() mut` | alle Elemente freigeben |
| `ref T? first()`, `ref T? last()` | Borrow auf das erste bzw. letzte Element, `null` bei leerem Vektor |
| `contains(T x)`, `indexOf(T x)`, `indexOf(T x, i64 start)` | verlangen `T : Equatable<T>` (auch `shared P` mit `P`, R-4.42); `indexOf` liefert `i64?`, mit `start` wird ab dieser Stelle gesucht (`start` außerhalb von `0..length`: `IndexError`) |
| `sort() mut` | aufsteigend nach `compareTo` (R-13.7, auch für NaN), stabil; verlangt `T : Comparable<T>` |
| `sortBy(Func<T, T, i32> cmp) mut` | stabil nach `cmp` |
| `partitionPoint(Func<T, bool> pred)` | `i64`, die Zahl der Elemente am Anfang, für die `pred` wahr ist; auch an `Slice<T>` (ergänzt am 24.12.2026). Verlangt, dass alle Elemente, für die `pred` wahr ist, vor den anderen stehen, und ruft `pred` nur für logarithmisch viele auf; sonst ist das Ergebnis irgendeine Zahl von 0 bis `length` |

`pop` und `remove` auf einem leeren Vektor bzw. mit ungültigem Index sind Programmfehler, ebenso `insert` mit einem Index außerhalb von `0..length`; der übergebene Wert wird dabei freigegeben.

Ein Parameter `T x` einer eingebauten Methode ist bei `T = shared P` ein eigener Verweis wie bei einer Methode des Programms (R-5.26) und endet mit dem Aufruf. Das gilt auch für die Schlüssel von `Map` und `Set` (`contains`, `get`, `at`, `remove`; ergänzt am 24.12.2026).

Ruft eine Methode Code des Programms auf (`equals`, `compareTo` oder ihr Funktionsargument), sind der Vektor und das Argument geliehen, bis sie endet, wie bei jedem Aufruf (Kapitel 5, 4.2 und Sperren für Pfade). Sind die Elemente Verweise `shared K`, sind während `equals`, `compareTo` und `hash` auch die beteiligten Objekte lesend gesperrt; das gilt für alle Sammlungen und Ketten (ergänzt am 24.12.2026).

`sort` und `sortBy` mischen von unten nach oben: zuerst Läufe der Länge 1, dann 2, 4 usw., jeweils von links nach rechts. Jeder Vergleich vergleicht das nächste Element des linken Laufs (Empfänger von `compareTo`, erstes Argument von `cmp`) mit dem nächsten Element des rechten Laufs; das rechte Element wird nur genommen, wenn das Ergebnis größer als null ist. Beide Compiler rufen `compareTo` und `cmp` deshalb mit denselben Argumenten in derselben Reihenfolge auf, und Sortieren braucht Zeit proportional zu `n log n`. Wirft ein Vergleich eine Ausnahme, behält der Vektor seine bisherige Reihenfolge.

**R-13.17 (Map).**

```
export class Map<K : Hashable & Equatable<K>, V> {
    import Iterable<Entry<K, V>, i64>;
public:
    constructor();
    nodiscard i64 length();
    nodiscard bool contains(K key);
    ref V? get(K key);                        // null, wenn key fehlt (V-13.5)
    ref mut V at(K key) mut;                  // Programmfehler (IndexError), wenn key fehlt
    void put(own K key, own V value) mut;     // ersetzt einen vorhandenen Wert (der alte wird freigegeben)
    V? remove(K key) mut;                     // entfernt und liefert den Wert
    void clear() mut;
}

export class Entry<K, V> {
public:
    K key;
    V value;
    constructor(own K key, own V value);
}
```

Einträge werden in Einfügereihenfolge durchlaufen (V-13.2); `put` mit einem vorhandenen Schlüssel behält die Position. Endet die Lebenszeit der Map, werden die Einträge von hinten nach vorn freigegeben, bei `clear()` von vorn nach hinten; in jedem Eintrag geht der Wert vor dem Schlüssel, ebenso bei den Argumenten von `put`, wenn `hash` oder `equals` eine Ausnahme wirft (ergänzt am 24.12.2026). Eine Klasse, die von `Map` ableitet, hat keine eigenen Felder (R-13.14). Wirft ihr Konstruktor, gehören die schon eingefügten Einträge zum fertigen Basisanteil (R-9.13): Sie werden wie am Ende der Lebenszeit freigegeben, nach den Destruktoren der Basisklassen, die schon fertig waren (präzisiert am 31.12.2026).

Kosten bei n Einträgen (ergänzt am 24.12.2026): `get`, `at(key)`, `contains` und `put` brauchen im Mittel konstante Zeit. `remove` sucht ebenso schnell und verschiebt danach im Mittel höchstens O(√n) Einträge im Speicher, gleich an welcher Stelle der Eintrag steht. `remove` ruft `hash` nur für den übergebenen Schlüssel auf und `equals` nur für Schlüssel mit demselben Hashwert, in der Reihenfolge der Einträge.

Dasselbe gilt für die übrigen Methoden mit einem Schlüssel (`contains`, `get`, `at(key)`, `put`, `getOrPut`): `hash` läuft je Aufruf einmal, für den übergebenen Schlüssel, danach `equals`, und beides geschieht vor jeder Änderung. Wirft eines davon oder die Factory von `getOrPut` eine Ausnahme, bleibt die Map, wie sie war, und ein schon übergebenes eigenes Argument wird freigegeben. Ändert sich der Hashwert eines Schlüssels, während er in der Map liegt, oder ist `equals` keine Gleichheit, ist das kein Programmfehler: Jede Operation endet, und jeder Eintrag wird genau einmal freigegeben; nur welche Schlüssel gefunden werden, ist dann unbestimmt (ergänzt am 24.12.2026).

Gleich sind zwei Schlüssel, wenn `equals` es sagt. Nur für `f32` und `f64`, auch als Element eines Tupels, gilt die Ordnung von `compareTo` (R-13.7) statt des IEEE-Vergleichs: Alle NaN sind ein Schlüssel, ebenso `-0.0` und `0.0`. So findet `get` jeden Schlüssel wieder, den `put` abgelegt hat, und `Map` hält dieselben Schlüssel wie `SortedMap`. Eine Klasse mit einem Gleitkommafeld entscheidet in ihrem `equals` selbst. `==` und `equals` zweier Gleitkommazahlen sowie `contains` und `indexOf` eines Vektors behalten den IEEE-Vergleich (ergänzt am 24.12.2026).

`Maps::from<K : Hashable & Equatable<K>, V>(own (K, V)[] entries)` (Klasse `Maps` in `cres.collections`, M45) liefert eine neue Map mit den Paaren von `entries` in ihrer Reihenfolge, nach der Regel von `put`: Ein späteres Paar mit gleichem Schlüssel ersetzt den Wert, der Schlüssel behält die Position seines ersten Auftretens. Die Typargumente folgen aus dem Argument. Die Endoperation `toMap` einer Kette verwendet sie (R-13.112).

`Map` hat zwei Methoden `at`: die eigene `at(K key) mut` und, aus `Iterable` (R-13.9), `at(i64 cursor)`. Welche ein Aufruf meint, entscheidet die Auflösung nach R-7.17 am Typ des Arguments, nicht daran, ob der Empfänger veränderlich ist: Bei `Map<string, V>` liefert `m.at(c)` mit einem Cursor `c` auch auf einer veränderlichen Map den Eintrag. Ist `K` selbst `i64`, meint `m.at(x)` den Schlüssel (R-7.17: `at(i64 cursor)` erfüllt die Anforderung von `Iterable` und tritt zurück) und verlangt eine veränderliche Map; die Einträge durchläuft man dann mit `for`. Ist `K` ein Zahltyp, der sich in `i64` umwandeln lässt (`i8` bis `i32`, `ui8` bis `ui32`), meint `m.at(5)` ebenfalls den Schlüssel, denn `K` ist der speziellere Typ. Ist `K` `ui64`, `f32` oder `f64`, passt ein Literal zu beiden, und `m.at(5)` ist mehrdeutig (R-7.17); eine Variable vom Typ `K` oder `cast<ui64>(5)` ist es nicht (präzisiert am 1.1.2027).

`at(K key)` ist eine `mut`-Methode und leiht die Map veränderbar, bis die Anweisung endet (R-5.23). Zwei Zugriffe in einer Anweisung wie `m.at("a") + m.at("b")` sind deshalb ein Fehler (R-5.24); zum Lesen gibt es `get`, dessen Ergebnis nullbar ist: `(m.get("a") ?? 0) + (m.get("b") ?? 0)` (präzisiert am 24.12.2026). Ein Parameter `K key` ist bei `K = shared P` ein eigener Verweis, der mit dem Aufruf endet (R-13.16).

**R-13.18 (Set).** `Set<T : Hashable & Equatable<T>>` mit `add(own T x) mut`, `contains(T x)`, `remove(T x) mut`, `clear() mut`, `length()`; iterierbar in Einfügereihenfolge und freigegeben wie `Map` (R-13.17), am Lebensende von hinten nach vorn, mit `clear()` von vorn nach hinten. Enthält die Menge schon ein gleiches Element, bleibt bei `add` das vorhandene an seinem Platz, und das neue wird sofort freigegeben. `Sets::from<T : Hashable & Equatable<T>>(own T[] items)` (Klasse `Sets` in `cres.collections`) liefert eine neue Menge mit den Elementen von `items` in ihrer Reihenfolge, nach derselben Regel; das Typargument folgt aus dem Argument. Die Endoperation `toSet` einer Kette verwendet sie (R-13.112). Eine Klasse, die von `Set` ableitet, hat keine eigenen Felder (R-13.14).

`Set<T>` implementiert `Equatable<Set<T>>`. Zwei Mengen sind genau dann gleich, wenn sie dieselben Elemente enthalten, unabhängig von der Einfügereihenfolge.

| Operation | Elemente und Iterationsreihenfolge der neuen Menge |
|---|---|
| `a.intersect(b)` | Alle Elemente aus `a`, die auch in `b` enthalten sind, in der Reihenfolge von `a`. |
| `a.unite(b)` | Alle Elemente aus `a`, gefolgt von den zusätzlichen Elementen aus `b` in deren Reihenfolge. |
| `a.subtract(b)` | Alle Elemente aus `a`, die in `b` fehlen, in der Reihenfolge von `a`. |

Beide Operanden bleiben erhalten. Die Mitgliedschaft lässt sich in jeder Menge unabhängig ändern. Bei gleichen Elementen aus beiden Operanden behält das Ergebnis den Eintrag aus `a`. Die Elemente werden kopiert, darum verlangen diese drei Methoden `T : Copyable` (R-7.30, `where`), wie bei `SortedSet` (R-13.121; ergänzt am 24.12.2026): Eine Menge eigener Objekte, auch in Tupeln, besitzt ihre Elemente allein; eine zweite Menge kann sie nicht mitbenutzen. Ein geteiltes Objekt (`Set<shared K>`, R-4.42, oder in einem Tupel `Set<(shared K, i64)>`) lebt, bis sein letzter Eintrag entfernt ist.

Die Kosten sind die von `Map` (R-13.17): `contains` und `add` brauchen im Mittel konstante Zeit, `remove` verschiebt dazu im Mittel höchstens O(√n) Elemente im Speicher; gehasht wird nur das übergebene Element (ergänzt am 24.12.2026). Auch die Zusagen zu Ausnahmen und zur Gleichheit gelten wie dort: Eine Menge hält höchstens ein NaN, und wirft `hash` oder `equals`, bleibt sie, wie sie war.

## 7. cres.io und cres.env

In `cres.io` liegen `File`, `SaveFile`, `Dir`, `DirEntry`, `FileType`, `Path` und `Console`, dazu `TextReader` (R-13.31) und die Ströme aus Abschnitt 33; in `cres.env` liegen `Env`, `Os`, `CommandLineParser`, `CommandLineResult` und `ElapsedTimer`.

**R-13.19 (Dateien).**

```
export class File {
public:
    static own File open(string path);         // wirft IOException
    nodiscard string readAllText();            // UTF-8; wirft FormatException bei ungültigem UTF-8
    nodiscard byte[] readAllBytes();
    static void writeText(string path, string text);
    static void writeBytes(string path, Slice<byte> data);
    static bool exists(string path);           // gewöhnliche Datei vorhanden? (V-13.8)
    destructor();                              // schließt die Datei
}
```

`writeText` und `writeBytes` legen die Datei an oder ersetzen ihren ganzen Inhalt. Scheitert das Schreiben mittendrin, ist der Inhalt danach nicht festgelegt, auch der alte kann verloren sein; wer das nicht will, nimmt `SaveFile`. `writeText` schreibt genau die Bytes von `text` in UTF-8, und `readAllText` liefert den ganzen Inhalt unverändert: Auf keinem System übersetzt die Bibliothek Zeilenenden, und eine BOM am Anfang ist das Zeichen U+FEFF wie bei `File::openTextReader` (R-13.146). Jeder Aufruf von `readAllText` und `readAllBytes` liest die Datei von ihrem Anfang bis zu ihrem Ende im Augenblick des Lesens, auch nach einem früheren Aufruf und nach einer `FormatException`.

```
export class SaveFile {
    import ByteWriter;                         // R-13.135
public:
    static own SaveFile open(string path);
    void writeText(string text) mut;
    void writeBytes(Slice<byte> data) mut;
    void commit() mut;
    void cancel() mut;
    destructor();                              // wie cancel()
}
```

`SaveFile::open(string path)` eröffnet einen Schreibvorgang in einer eigenen temporären Datei im Zielverzeichnis. `writeText(string text)` hängt UTF-8-Text an, `writeBytes(Slice<byte> data)` hängt Bytes an. Erst `commit()` macht den vollständigen Inhalt durch atomares Umbenennen am Zielpfad sichtbar. Auch eine zuvor fehlende Zieldatei entsteht erst dabei, mit den Rechten, die `File::writeText` ihr gäbe; eine vorhandene behält unter Linux und macOS ihre Rechte (ergänzt am 24.12.2026).

`cancel()` und der Destruktor verwerfen einen offenen Schreibvorgang. Das gilt auch beim Verlassen eines Blocks durch eine Exception. Ein Schreib- oder Commitfehler beendet den Vorgang mit einer `IOException`; eine vorhandene Zieldatei behält dann ihren Inhalt. Weitere Schreib- oder Commitversuche auf einem beendeten Vorgang werfen ebenfalls eine `IOException`. Ihr `path` ist immer der Pfad, der an `SaveFile::open` ging, nie der der temporären Datei. `cancel()` kann mehrfach aufgerufen werden.

Ein `File` entsteht nur mit `File::open`; `new` und Ableiten sind Fehler. Dasselbe gilt für `SaveFile` und `SaveFile::open`. Auch `copy` ist bei beiden ein Fehler, und beide sind übertragbar (R-16.7). Fehlt die Datei, ist `path` keine gewöhnliche Datei oder lässt sie sich nicht zum Lesen öffnen, wirft schon `File::open`. Scheitert Lesen oder Schreiben, ist das eine `IOException` mit dem Pfad, auch mitten in der Datei und auch dann, wenn es sich erst beim Schließen zeigt: Keine Methode liefert den Anfang einer Datei, als wäre er die ganze, und eine Methode von `File`, die schreibt, kehrt nur zurück, wenn das System alles angenommen hat. Ein `FileWriter` sammelt dagegen: Einen Fehler meldet spätestens `flush()`, bei der Freigabe geht er verloren (R-13.133, R-13.139). Eine Datei, die das Programm offen hat, auch über einen `TextReader`, `FileReader` oder `FileWriter`, lässt sich auf jedem System löschen, umbenennen und ersetzen; wer sie offen hat, liest und schreibt in ihr weiter (ergänzt am 24.12.2026). Der Name ist nach dem Löschen und Umbenennen sofort wieder frei, auch solange die Datei offen ist. Unter Windows gilt das auf einem Dateisystem wie NTFS, das den Namen sofort löst; hält ein anderes Programm die Datei fest, gilt, was R-13.96 über Namen sagt, die noch gelöscht werden.

**R-13.20 (Verzeichnisse und Pfade).** `Dir::list(string path)` liefert die Namen der Einträge sortiert (V-13.2), auf jedem System aufsteigend nach `compareTo` von `string`, also nach Skalarwerten: `B` vor `a`. `Dir::exists(path)` sagt, ob unter `path` ein Verzeichnis liegt. `Dir::create(path)` legt es mit allen fehlenden Eltern an; ein vorhandenes Verzeichnis ist kein Fehler, liegt aber dort oder auf dem Weg dorthin etwas anderes, ist es eine `IOException`. Entfernt jemand anderes währenddessen `path` oder ein Verzeichnis darüber, versucht es `create` erneut, höchstens 40-mal, und wartet jeweils 25 ms, solange Windows den Namen noch löscht (R-13.96); gelingt es auch dann nicht, ist es ebenfalls eine `IOException`. Ein Verzeichnis, das es vorher nicht geben darf, legt `Dir::createNew` an (R-13.96). `Path::join(a, b)`, `Path::fileName(p)`, `Path::extension(p)`, `Path::parent(p)`, `Path::absolute(p)` (V-13.8). Pfade verwenden `/` als Trenner; die Bibliothek wandelt auf Windows um.

Ein Pfad bezeichnet genau das, was sein Text nennt, oder nichts: Die Bibliothek kürzt ihn nicht und deutet ihn nicht um. Welche Namen dieselbe Datei meinen, sagt das System; Windows etwa übergeht Punkte und Leerzeichen am Ende eines Namens und hält `NUL` für ein Gerät. Mit einem Trenner am Ende nennt ein Pfad nur ein Verzeichnis: `a/` ist nicht die Datei `a`. Neben `/` trennt beim Zugriff nur unter Windows auch `\`; sonst gehört das Zeichen zum Namen. Ein Pfad darf beliebig lang sein, auch unter Windows, wo sonst eine Grenze von 260 Zeichen gilt. Nichts liegt unter einem leeren Pfad, unter einem Pfad mit einem NUL-Zeichen und unter Windows unter einem Pfad mit einem Doppelpunkt an anderer Stelle als hinter dem Laufwerk (er trennte dort einen Nebenstrom der Datei ab): `exists` liefert dann `false`, jeder andere Zugriff auf Datei oder Verzeichnis wirft eine `IOException` mit diesem Pfad. Nur `Dir::create("")` tut nichts, denn `""` ist der Elternpfad eines Namens ohne Trenner. Die Funktionen von `Path` arbeiten nur mit dem Text, nehmen jeden an und lesen `\` auf jedem System als Trenner; `Path::absolute("")` ist das Arbeitsverzeichnis (ergänzt am 24.12.2026).

Die statischen Methoden `join`, `fileName`, `extension` und `parent` arbeiten auf jedem System gleich und vereinfachen den Text nicht (ergänzt am 24.12.2026):

| Methode | Ergebnis |
|---|---|
| `Path::join(a, b)` | `a`, `/` und `b`; das `/` entfällt, wenn `a` leer ist oder schon mit einem Trenner endet. `b` wird immer angehängt, auch ein absolutes: `join("a", "/b")` ist `"a//b"`. Ist nur `b` leer, endet das Ergebnis mit `/`: `join("a", "")` ist `"a/"`, `join("", "")` dagegen `""` (präzisiert am 28.12.2026) |
| `Path::fileName(p)` | der Teil hinter dem letzten Trenner, also `""`, wenn `p` mit einem Trenner endet |
| `Path::extension(p)` | der Teil von `fileName(p)` hinter seinem letzten Punkt: `"gz"` für `a.tar.gz`. Es ist `""`, wenn es keinen Punkt gibt, wenn er am Ende steht oder wenn der einzige am Anfang steht (`.bashrc`) |
| `Path::parent(p)` | der Teil vor dem letzten Trenner: `"a"` für `a/b` und `"a/b"` für `a/b/`; `""`, wenn `p` keinen Trenner hat. Eine Wurzel behält ihren Trenner und ist ihr eigener Elternpfad: `/a` ergibt `/`, `C:/Windows` ergibt `C:/`, `//server/share/a` ergibt `//server/share/`, und `//server/share` ergibt sich selbst. Fehlt der zweite Teil, ist es keine Freigabe: `//server` ergibt `/` |

`Dir::entries(string path)` liefert die unmittelbaren Einträge als `DirEntry[]` in derselben Namensreihenfolge wie `Dir::list`. Jeder Eintrag enthält `name`, den Pfad `path` mit dem übergebenen Verzeichnis als Basis und den Dateityp `kind` (`FileType::File`, `Directory`, `Symlink` oder `Other`). Symbolische Links haben unabhängig vom Ziel den Typ `Symlink`. Ein leeres Verzeichnis ergibt einen leeren Vektor. Ein Lesefehler löst eine `IOException` aus. Ein Name, der kein Text ist (unter Linux beliebige Bytes, unter Windows ein einzelnes Surrogat), enthält U+FFFD, wo er keiner ist; unter dem so gelieferten Namen lässt sich die Datei nicht öffnen. Wie viele Ersatzzeichen entstehen, ist nicht festgelegt. Für das Arbeitsverzeichnis in `Path::absolute` gilt dasselbe (ergänzt am 24.12.2026).

`new Path(text)` erzeugt einen unveränderlichen Pfad. `toString()` liefert seine normalisierte Schreibweise mit `/`. Die Normalisierung akzeptiert auch Rückstriche, entfernt überzählige Trenner und `.` und löst `..` rein textuell auf. Führende `..` bleiben bei relativen Pfaden erhalten. Ein leerer Pfad und `new Path()` stehen für `.`. Wurzeln folgen den Regeln der Plattform, unter Windows einschließlich Laufwerken und UNC-Freigaben. Eine Freigabe ist mit beiden Teilen eine Wurzel, über die `..` nicht hinausführt: `new Path("//server/share/../x")` und `Path::absolute` mit demselben Text ergeben dort `//server/share/x`, die Freigabe allein ergibt `//server/share/` (ergänzt am 24.12.2026).

`Path? relativeTo(Path baseDir)` liefert für einen Pfad unterhalb von `baseDir` die verbleibenden Pfadkomponenten und für denselben Pfad `.`. Liegt der Pfad außerhalb der Basis oder sind die Wurzeln verschieden, ist das Ergebnis `null`. Verglichen werden die Komponenten der normalisierten Pfade; lässt sich der Rest so nicht nennen, ist es ebenfalls `null` (`a` zu `..`, `../a` zu `.`). Der Vergleich braucht keinen Dateizugriff; er unterscheidet Groß- und Kleinschreibung auf jedem System, nur nicht beim Buchstaben eines Laufwerks unter Windows. So ergibt `new Path("app/src/main.cres").relativeTo(new Path("app"))` den Pfad `src/main.cres`.

**R-13.21 (Konsole).** `print(text)` schreibt `text` und ein LF auf die Standardausgabe, auf jedem System (V-13.4, V-13.89). `Console::write(text)` schreibt ohne LF, `Console::error(text)` mit einem LF auf die Fehlerausgabe. `Console::readLine()` liefert `string?` (`null` am Ende der Eingabe); die Zeile endet an LF oder am Ende der Eingabe, ein CR unmittelbar vor dem LF gehört nicht zur Zeile, jedes andere CR bleibt erhalten, auch eines direkt vor dem Ende der Eingabe (wie bei `TextReader`); auch eine BOM am Anfang der Eingabe bleibt als U+FEFF stehen. `Console::read(count)` (ergänzt in M20) liest genau `count` Bytes, weniger nur am Ende der Eingabe, und liefert sie als Text in UTF-8, ungültige Bytes ersetzt durch U+FFFD wie in `cres.process`; am Ende der Eingabe liefert es `""`. Ein negatives `count` wirft `ArgumentException`. `readLine` und `read` teilen einen Puffer; ein Programm kann also einen Kopf zeilenweise und danach einen Rumpf bekannter Länge lesen, wie es das Language Server Protocol verlangt. Bevor das Programm auf Eingabe wartet, mit `readLine`, `read` oder einem `ConsoleReader` (R-13.136), auch unter einer Hülle, ist die bis dahin mit `print` und `Console::write` geschriebene Ausgabe sichtbar, und `Console::write` macht seinen Text sofort sichtbar, auch während ein anderer Thread auf Eingabe wartet; ein Programm darf jede Zeile beantworten, bevor die Eingabe endet. Ist einer der drei Ströme unter Windows eine Konsole, kommen alle Zeichen unabhängig von ihrer Codeseite an, bei der Ausgabe wie bei der Eingabe; umgeleitet in eine Datei oder Pipe sind es Bytes in UTF-8 (ergänzt am 24.12.2026).

Lässt sich die Standardausgabe nicht schreiben, etwa weil der Datenträger voll ist, ist das bei `print` und `Console::write` ein Programmfehler `OutputError` (R-9.2, ergänzt am 24.12.2026). Eine Implementierung darf die Ausgabe von `print` sammeln; der Fehler tritt dann bei einem späteren Aufruf auf, spätestens am Ende des Programms (R-12.9). Die Reihenfolge bleibt dabei (R-12.4): Bevor etwas auf die Fehlerausgabe geht, ist ausgeschrieben, was vorher auf die Standardausgabe ging. Der Fehler tritt einmal auf: Was das Programm danach beim Aufräumen ausgibt, geht verloren, ebenso, was sich beim Aufräumen nach einem anderen Programmfehler nicht schreiben lässt. Liest niemand mehr, was das Programm schreibt (geschlossene Pipe), endet es ebenso mit Exit-Code 2, aber ohne Meldung. Ein Fehler bei `Console::error` hat keine Folgen, denn es bleibt kein Ort, ihn zu melden; ein `ConsoleWriter` meldet jeden Fehler als `IOException` (R-13.136). Wird ein Programm ohne einen der drei Ströme gestartet, ist das kein Fehler: Was es dorthin schreibt, geht verloren, und die Eingabe ist zu Ende.

**R-13.22 (Umgebung).** `Env::get(string name)` liefert `string?`. `Env::os()` liefert `Os::Windows`, `Os::Linux` oder `Os::MacOS`. Es gibt kein `exit` (V-13.3). Zu dieser Regel gehören auch die Klasse für Kommandozeilen und die Stoppuhr in den folgenden Absätzen.

```
export class CommandLineParser {
public:
    constructor(string command, string description);
    void addPositional(string name) mut;
    void addFlag(string option, string help) mut;
    string helpText();
    CommandLineResult parse(Slice<string> args);
}

export class CommandLineResult {
public:
    bool helpRequested;
    string? error;
    string[] positional;
    bool isSet(string flag);
}

export class ElapsedTimer {
public:
    constructor();
    void start() mut;
    nodiscard i64 elapsed();
    nodiscard i64 restart() mut;
}
```

Ein `CommandLineResult` liefert `parse`, ein `DirEntry` (R-13.20) `Dir::entries`; ein Konstruktor gehört nicht zu ihrer Schnittstelle (R-13.2).

**Kommandozeilen in cres.env.** `new CommandLineParser(befehl, beschreibung)` deklariert einen Befehl. `addPositional(name)` ergänzt ein Pflichtargument, `addFlag("--name", hilfetext)` einen Schalter ohne Wert. Der Name eines Schalters beginnt mit `-` und hat danach noch mindestens ein Zeichen. Ein anderer Name, `--`, `-h`, `--help` und ein schon deklarierter werfen eine `ArgumentException` (ergänzt am 24.12.2026). `helpText()` erzeugt die Hilfe aus diesen Angaben.

`parse(Slice<string> args)` erwartet die Argumente nach dem Befehlsnamen und liefert ein neues `CommandLineResult`. Bei Erfolg enthält `positional` die Werte in Aufrufreihenfolge, `isSet("--name")` prüft einen Schalter; für einen nicht deklarierten wirft es eine `ArgumentException`. Ein Wort, das mit `-` beginnt und länger ist als ein Zeichen, ist ein Schalter, auch `-5`; `-` allein ist ein Positionsargument. Nach `--` gelten alle weiteren Wörter als Positionsargumente. Steht davor irgendwo `-h` oder `--help`, ist `helpRequested` gesetzt und `error` `null`, auch wenn andere Argumente falsch sind (ergänzt am 24.12.2026). Bei einem Argumentfehler enthält `error` die Meldung. Ausgabe und Exit-Code bestimmt das aufrufende Programm.

`new ElapsedTimer()` aus `cres.env` startet eine monotone Stoppuhr. `elapsed()` liefert die verstrichene Zeit in ganzen Millisekunden als `i64`. `start()` setzt den Startpunkt neu. `restart()` liefert die Dauer des abgeschlossenen Intervalls und verwendet denselben Messpunkt als Beginn des nächsten. Änderungen an Datum, Uhrzeit oder Zeitzone beeinflussen die Messung nicht. Intervalle unter einer Millisekunde ergeben `0`.

## 8. Was ein Compiler in Cres davon braucht (nicht normativ)

| Aufgabe im Compiler | Bibliothek |
|---|---|
| Quelldateien finden und lesen | `Dir::list`, `File::open`, `readAllText` |
| Lexer | `string`-Zugriffe, `char.isLetter()` usw., `i64::parse`, `f64::parse` |
| Symbol- und Typtabellen | `Map`, `Set`, `Hashable` |
| Fehlermeldungen | `StringBuilder`, `toString()`, `Console::error` |
| Ausgabe des erzeugten C-Codes | `SaveFile`, `Fmt` |
| `cres.yaml` lesen | ein kleiner eigener Parser für die benötigte YAML-Teilmenge im Compiler, nicht in der Standardbibliothek |

## 9. Ausbau über den ersten Schnitt hinaus (Überblick, nicht normativ)

Über den ersten Schnitt hinaus wächst die Bibliothek in Paketen unter `cres` (V-13.9). Dieser Abschnitt nennt die Regeln für das Portieren und gibt einen Überblick über die Pakete. Die normativen Festlegungen zum Ausbau stehen in den Abschnitten ab 10.

**Übersetzungsregeln beim Portieren aus anderen Sprachen.** Nicht die API wird kopiert, sondern das Konzept an Cres angepasst:

| Konzept der Vorbilder | Cres-Entsprechung |
|---|---|
| `Option`/`Maybe`/`Optional` (Rust, Swift, Java) | nicht portieren: `T?` mit Flussanalyse (Kapitel 6) |
| `Result<T, E>` (Rust) | nicht portieren: Exceptions für erwartbare Fehler, `try…`-Varianten liefern `null` (R-13.4) |
| `into_iter` vs. `iter` (Rust) | Methoden leihen (`ref`); verbrauchende Varianten nehmen `own` – die Ownership-Prüfung erzwingt die Korrektheit |
| Lazy Iteratoren / LINQ / Kotlin Sequences | Ketten (Abschnitt 30): `c.seq()` mit Stufen und einer Endoperation wird beim Übersetzen zu einer Schleife über das Cursor-Protokoll; Adapterobjekte gibt es nicht (R-13.109) |
| RAII / `use` / `defer` (C++, Kotlin, Go) | Destruktoren; Muster ist `SaveFile` (R-13.19) |
| GC-abhängige APIs (Finalizer-Queues, zyklische `WeakRef`s) | nicht portieren: kein Garbage Collector |
| Determinismus | durchziehen (V-13.2): Einfügereihenfolge, stabile Sortierung, seedbarer Zufall |

**Pakete.** Die Phase nennt, wann ein Paket geplant war: A neben M6 und in Cres schreibbar, B nach der Selbstübersetzung, C mit der Thread-Bibliothek (Kapitel 16). Alle drei Phasen sind umgesetzt; was noch offen ist, steht in der Zeile.

| Phase | Paket | Inhalt | Vorbilder |
|---|---|---|---|
| A | `cres.collections` (Ausbau) | `Vectors` (Abschnitt 11), `Deque` und `Map.getOrPut` (Abschnitt 15), sortierte Sammlungen (Abschnitt 32); Sichten (`chunked`, `windowed`, `zip`) in `cres.iter` (Abschnitt 23, umgesetzt in M13) | Rust `Vec`, Go `slices`, C++ `<algorithm>`, Kotlin, Python |
| A | `cres.math` | `sqrt`, `floor`/`ceil`/`trunc`/`round`, `clamp`, `PI`/`E` und die transzendenten Funktionen (Abschnitt 12; transzendente Funktionen plattformabhängig) | Rust `f64`, Java `Math` |
| A | `cres.random` | seedbarer Zufall, `shuffle` (Abschnitt 10) | Rust `rand`, Go `math/rand` |
| A | `cres.text` (Ausbau) | `Text`: `lines`, `removePrefix`/`removeSuffix`, `repeat`, `splitLimit`, `isBlank`, `substringBefore`/`substringAfter`, `capitalize`, `toUpperCase`/`toLowerCase` (Abschnitt 13) | Kotlin, Python, Java, C# |
| A | `cres.io` (Ausbau) | Datei-Operationen und gepuffertes Lesen mit `TextReader` (Abschnitt 14); Änderungszeit `File::modified` (Abschnitt 20, umgesetzt in M13); Byteströme (Abschnitt 33) | Java `BufferedReader`, Go `os` |
| B | `cres.iter` | `map`, `filter`, `take`, `flatMap`, `chain` über `Slice<shared T>` und Sichten (Abschnitt 23, umgesetzt in M13); verzögert rechnen Ketten (Abschnitt 30) | Rust Iterator, Kotlin Sequence, C++20 ranges |
| B | `cres.regex` | lineare Zeit, kein katastrophales Backtracking (Abschnitt 21, umgesetzt in M13; seit 8.12.2026 die externe Bibliothek `creslib.regex`) | RE2 (Go) |
| B | `cres.json` | typisierter Baum, `parse` und `stringify`, Parsefehler mit Zeile und Spalte (Abschnitt 16); offen: ein Pull-Parser | Go `encoding/json`, Rust `serde_json` |
| B | `cres.time` | `Duration`, monotone `Instant`, `SystemTime`, `DateTime` in UTC und lokaler Zeit (Abschnitt 20, umgesetzt in M13) | Rust `std::time`, Java `java.time` |
| B | `cres.encoding` | Base64, Hex, UTF-16 (Abschnitt 22, umgesetzt in M13) | Go, Rust |
| B | `cres.hash` | SHA-256 für die Prüfsummen in `cres.lock` (Abschnitt 18, M9); offen: weitere Verfahren | Rust `sha2`, Go `crypto/sha256` |
| C | `cres.sync` | `Thread`, `Task`, `Scope`, `ThreadPool`, Kanäle; Werte wandern per `own` durch den Kanal; Sperren und atomare Werte (Abschnitt 19, M11, M12 und M25) | Go, Rust |
| A | `cres.process` | synchrones `Process::run` mit Ein- und Ausgabe als Text (Abschnitt 17, gebraucht für `crescc build` und `crescc test`, M8) | Go `os/exec`, Rust `std::process` |
| C | `cres.process` (Ausbau), `cres.net`, `cres.tls` | nebenläufige Subprozesse mit Strömen (Abschnitt 24, M14); TCP, UDP und Namensauflösung (Abschnitt 25, M15); TLS (Abschnitt 26, M18). HTTP/1.1 (M18) liegt seit 8.12.2026 in der externen Bibliothek `creslib.http` (Abschnitt 27) | Go `os/exec`, Go `net`, Rust `std::net`, Rust `reqwest` |

Bewusst nicht portiert werden `Optional`/`Result`-Typen, Reflection, Expression Trees und `exit` (V-13.3). Transzendente Funktionen in `cres.math` sind plattformübergreifend nicht bitgleich; das Determinismusversprechen (V-13.2) gilt für sie nur innerhalb einer Plattform.

## 10. cres.random

Seedbarer Pseudozufall, deterministisch und in beiden Modi gleich (V-13.9). Eingebunden mit `using cres.random.Random;`. Der Algorithmus ist festgelegt, damit jede Implementierung dieselbe Folge liefert; damit lässt sich auch das FCres-Fuzzing reproduzierbar nach Cres portieren.

**R-13.23 (Random).**

```
export class Random {
public:
    constructor(ui64 seed);
    nodiscard ui64 nextUi64() mut;
    nodiscard i64 nextInt(i64 bound) mut;
    nodiscard f64 nextFloat() mut;
    nodiscard bool nextBool() mut;
    void shuffle<T>(mut T[] v) mut;
}
```

Der Zustand sind vier `ui64`-Wörter `s0` bis `s3`. Alle Arithmetik in diesem Paket rechnet modulo 2⁶⁴; die Bibliothek vermeidet Überlauf (R-4.14), damit Debug- und Releasemodus dasselbe Verhalten zeigen (R-12.5). Schieben ist logisch; herausgeschobene Bits entfallen (R-4.16). `rotl(x, k)` ist `(x << k) | (x >> (64 - k))`.

**Seeding (SplitMix64).** Aus `seed` entstehen die vier Zustandswörter `s0` bis `s3`, in dieser Reihenfolge. Ein Zähler beginnt mit `c = seed`; dann je Wort:

```
c = (c + 0x9E3779B97F4A7C15) mod 2⁶⁴
z = ((c ^ (c >> 30)) * 0xBF58476D1CE4E5B9) mod 2⁶⁴
z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) mod 2⁶⁴
sᵢ = z ^ (z >> 31)
```

`seed = 0` ist erlaubt. Der Zustand ist nie ganz null: Ein Wort ist nur beim Zählerstand 0 null, und die vier Zählerstände sind verschieden. Zur Probe: `new Random(0)` liefert mit `nextUi64()` zuerst 11091344671253066420 und dann 13793997310169335082 (berichtigt am 1.1.2027: Die Formeln benutzten `z` auch für den Zähler).

**Schritt (`xoshiro256**`).** `nextUi64()` liefert

```
result = (rotl((s1 * 5) mod 2⁶⁴, 7) * 9) mod 2⁶⁴
t = (s1 << 17) mod 2⁶⁴
s2 ^= s0;  s3 ^= s1;  s1 ^= s2;  s0 ^= s3;  s2 ^= t
s3 = rotl(s3, 45)
```

und gibt `result` zurück. Gleicher Seed heißt gleiche Folge, auf jeder Plattform und in beiden Modi.

**R-13.24 (Zahlen ziehen).**

| Methode | Verhalten |
|---|---|
| `nextUi64()` | der nächste 64-Bit-Wert nach R-13.23 |
| `nextInt(bound)` | gleichverteilt in `0` bis `bound − 1`, ohne Modulo-Bias. `bound ≤ 0` ist ein Programmfehler (`FailError`). Mit `b = cast<ui64>(bound)` und `threshold = ((ui64::MAX % b) + 1) % b` wird `x = nextUi64()` gezogen, bis `x ≥ threshold`; das Ergebnis ist `cast<i64>(x % b)`. Erwartet höchstens zwei Züge. |
| `nextFloat()` | `cast<f64>(nextUi64() >> 11) / 2⁵³`, gleichverteilt in `[0, 1)` mit 53 Bit Auflösung |
| `nextBool()` | `(nextUi64() >> 63) == 1`, das oberste Bit der gezogenen Zahl |

**R-13.25 (Mischen).** `shuffle<T>(mut T[] v)` mischt einen Vektor mit Fisher-Yates von hinten nach vorn: für `i` von `v.length − 1` bis `1` wird `j = nextInt(i + 1)` gezogen und die Plätze `i` und `j` werden getauscht. Ein leerer Vektor bleibt unverändert. Das Ergebnis ist eine Permutation; bei gleichem Seed dieselbe Reihenfolge.

Getauscht wird mit der eingebauten Methode `swap` (R-13.99, V-13.73); kein Element verlässt dabei den Vektor (berichtigt am 24.12.2026, die erste Fassung ging über `remove` und `insert`). `shuffle` funktioniert damit für jeden Elementtyp, auch für `own`-Objekte, und braucht Zeit proportional zur Länge. Feste Arrays nimmt die Methode nicht: Ihr Parameter `mut T[]` verlangt einen Vektor.

## 11. cres.collections: Vektor-Algorithmen (Ausbau)

Statische generische Methoden der Klasse `Vectors`, eingebunden mit `using cres.collections.Vectors;`. Reiner Cres-Quelltext (V-13.9, V-13.10); die Methoden ergänzen die eingebauten Vektor-Methoden (R-13.16). Sie stehen als Hilfsklasse statt als eingebaute Methoden auf `T[]`, damit alle Umsetzungen sie gleich behandeln (V-13.10).

**R-13.26 (Vectors, Suchen und Vergleichen).**

```
export class Vectors {
public:
    static i64? binarySearch<T : Comparable<T>>(Slice<T> s, T x);
    static i64 lowerBound<T : Comparable<T>>(Slice<T> s, T x);
    static i64 upperBound<T : Comparable<T>>(Slice<T> s, T x);
    static i64? findIndex<T>(Slice<T> s, Func<T, bool> predicate);
    static i64? findLastIndex<T>(Slice<T> s, Func<T, bool> predicate);
    static bool equals<T : Equatable<T>>(Slice<T> a, Slice<T> b);
    static i32 compare<T : Comparable<T>>(T a, T b);
    static i64[] sortOrder<K : Comparable<K>>(Slice<K> keys, bool descending);
    static i64[] sortOrderWith(i64 n, Func<i64, i64, i32> cmp, bool descending);
    static void permute<T>(mut T[] v, Slice<i64> order);
    static void reverse<T>(mut T[] v);
    static void retain<T>(mut T[] v, Func<T, bool> keep);
    static void dedup<T : Equatable<T>>(mut T[] v);
}
```

| Methode | Verhalten |
|---|---|
| `binarySearch(s, x)` | binäre Suche im **aufsteigend sortierten** Slice `s` (Comparable); liefert die Position eines Treffers oder `null`. Leerer Slice: `null`. Bei mehreren gleichen Treffern wird eine Position geliefert. |
| `lowerBound(s, x)` | Erster Index im aufsteigend sortierten Slice mit `s[i].compareTo(x) >= 0`, andernfalls `s.length`. |
| `upperBound(s, x)` | Erster Index im aufsteigend sortierten Slice mit `s[i].compareTo(x) > 0`, andernfalls `s.length`. |
| `findIndex(s, predicate)` | Durchsucht den Slice in aufsteigender Indexreihenfolge und liefert den kleinsten passenden Index oder `null`. |
| `findLastIndex(s, predicate)` | Durchsucht den Slice in absteigender Indexreihenfolge und liefert den größten passenden Index oder `null`. |
| `equals(a, b)` | elementweiser Vergleich zweier Slices (Equatable); `true` bei gleicher Länge und gleichen Elementen in gleicher Reihenfolge. Füllt die Lücke, dass Arrays kein `==` haben (V-4.8). |
| `compare(a, b)` | `a.compareTo(b)`; erlaubt einem Lambda, Werte eines Typparameters oder eines Grundtyps nach R-13.7 zu vergleichen (M46). |
| `sortOrder(keys, descending)`, `sortOrderWith(n, cmp, descending)` | die Stellen 0 … n − 1 in der Reihenfolge eines stabilen Sortierens (R-13.16) nach `keys` bzw. `cmp` auf Stellen, **von hinten**: die letzte Stelle steht vorn, damit `pop()` sie der Reihe nach liefert. Auch absteigend ist es stabil (gleiche Schlüssel behalten die Reihenfolge ihrer Stellen). Die sortierenden Stufen nutzen sie (R-13.118). |
| `permute(v, order)` | ordnet `v` an Ort und Stelle um, so dass danach `v[i]` das frühere `v[order[i]]` ist; ist `order` keine Permutation von 0 … `v.length` − 1, ist das ein Programmfehler (`FailError`), bevor sich etwas ändert (präzisiert am 24.12.2026). |

Beide Grenzen sind relativ zum Slice und erfordern logarithmisch viele Vergleiche. Bei einem leeren Slice liefern beide `0`. Alle mit `x` gleich vergleichenden Elemente liegen im halboffenen Bereich `[lowerBound(s, x), upperBound(s, x))`. Fehlt `x`, liefern beide dieselbe Einfügeposition.

`findIndex` und `findLastIndex` zählen Indizes ab dem Anfang des übergebenen Slice. Beide rufen das Prädikat genau einmal je besuchtem Element auf und beenden die Suche sofort, sobald es `true` liefert. Bei einem leeren Slice liefern beide `null`, ohne das Prädikat aufzurufen.

**R-13.27 (Veränderbare Algorithmen).** `reverse`, `retain` und `dedup` verändern einen Vektor an Ort und Stelle:

| Methode | Verhalten |
|---|---|
| `reverse(v)` | kehrt die Reihenfolge um; ein leerer Vektor und einer mit einem Element bleiben unverändert |
| `retain(v, keep)` | behält nur die Elemente, für die `keep` wahr ist; die anderen werden freigegeben. Die Reihenfolge der behaltenen bleibt erhalten. |
| `dedup(v)` | entfernt **aufeinanderfolgende** Duplikate (Equatable); nicht aufeinanderfolgende gleiche Elemente bleiben erhalten |

Aus Elementen wird nicht herausbewegt (V-3). `reverse` tauscht sie deshalb paarweise mit der eingebauten Methode `swap` (R-13.99, V-13.73; berichtigt am 24.12.2026). `retain` und `dedup` laufen einmal über den Vektor: `keep` bzw. `equals` sieht jedes Element als Sicht, ein verworfenes Element wird sofort freigegeben, noch vor dem nächsten Aufruf, und am Ende rücken die behaltenen zusammen. Dafür hat `Vectors` zwei eingebaute, private Hilfen, weil sich ein Vektor mit leeren Plätzen in der Sprache nicht ausdrücken lässt. Die Elemente werden verschoben; die Methoden funktionieren für jeden Elementtyp, auch für `own`-Objekte, und brauchen Zeit proportional zur Länge. Wirft `keep` in `retain` eine Ausnahme, enthält der Vektor danach die bis dahin behaltenen Elemente, dann das aktuelle Element und alle noch nicht besuchten, in ihrer bisherigen Reihenfolge; die schon verworfenen Elemente sind freigegeben. Dasselbe gilt, wenn `equals` in `dedup` eine Ausnahme wirft. Ein Slice darf seine Länge nicht ändern (Satz 5.2), deshalb nehmen `retain` und `dedup` `mut T[]` und nicht `mut Slice<T>`; `reverse` und `permute` ebenso, weil sie mit `swap` tauschen, das nur der Vektor hat. Abschnitte und feste Arrays lassen sich so nicht verändern.

Die Constraints der Signaturen von `Vectors` werden am Aufruf geprüft (R-7.26): `compare`, `binarySearch`, `lowerBound`, `upperBound` und `sortOrder` verlangen `Comparable`, `equals`, `dedup` und `count` (R-13.38) verlangen `Equatable`.

**R-13.38 (Zählen).** `Vectors::count<T : Equatable<T>>(Slice<T> s, T x)` liefert die Anzahl der Vorkommen von `x` in `s`; ein leerer Slice ergibt `0`. Voraussetzung: `T : Equatable<T>` (R-7.26).

**R-13.39 (Prädikate).** `Vectors::any<T>(Slice<T> s, Func<T, bool> predicate)`, `Vectors::all<T>(…)` und `Vectors::none<T>(…)` prüfen einen Slice auf ein Prädikat; `any` endet beim ersten Element, für das es wahr ist, `all` beim ersten, für das es falsch ist, und `none` wie `any`. Für einen leeren Slice: `any` → `false`, `all` → `true`, `none` → `true`.

## 12. cres.math

Gleitkomma-Hilfen für `f64`, eingebunden mit `using cres.math.Math;`. Die Rundungs- und Begrenzungsfunktionen sind reiner Cres-Quelltext, `sqrt` und die transzendenten Funktionen sind eingebaut (V-13.11). Alle Funktionen verhalten sich in beiden Modi gleich (V-13.9), nur der Überlauf von `powInt` und `gcd` folgt R-4.14 (R-13.101; präzisiert am 1.1.2027). `abs`, `min` und `max` gibt es bereits als Methoden der Zahltypen (R-13.11) und werden hier nicht wiederholt.

**R-13.28 (Math, Konstanten und Runden).**

```
export class Math {
public:
    static const f64 PI;
    static const f64 E;
    static f64 sqrt(f64 x);
    static f64 floor(f64 x);
    static f64 ceil(f64 x);
    static f64 trunc(f64 x);
    static f64 round(f64 x);
    static f64 clamp(f64 x, f64 lo, f64 hi);
}
```

`PI` und `E` sind die `f64`-Werte, die π und e am nächsten kommen.

| Funktion | Verhalten |
|---|---|
| `sqrt(x)` | korrekt gerundete Quadratwurzel (IEEE 754). `x < 0`: NaN. `sqrt(±0) = ±0`, `sqrt(+∞) = +∞`, `sqrt(NaN) = NaN`. |
| `floor(x)` | größte ganze Zahl ≤ x |
| `ceil(x)` | kleinste ganze Zahl ≥ x |
| `trunc(x)` | ganzzahliger Anteil Richtung null |
| `round(x)` | nächstliegende ganze Zahl; bei genau .5 von null weg (2.5 → 3, −2.5 → −3) |

Die Rundungsfunktionen `floor`, `ceil`, `trunc` und `round` liefern exakte ganzzahlige Werte. Für diese vier gilt: NaN bleibt NaN, ±∞ bleibt ±∞, und ±0 bleibt ±0 (das Vorzeichen von null bleibt erhalten). Ein negativer Wert, der zu null gerundet wird, ergibt −0 (`Math::ceil(-0.5)`), ein positiver 0, wie in IEEE 754 (präzisiert am 24.12.2026).

**R-13.29 (clamp).** `clamp(x, lo, hi)` begrenzt x auf das Intervall `[lo, hi]`: kleiner als lo → lo, größer als hi → hi, sonst x. `lo <= hi` wird verlangt; sonst ist der Aufruf ein Programmfehler (`FailError`), also auch, wenn `lo` oder `hi` NaN ist (präzisiert am 28.12.2026). Ist nur x NaN, ist das Ergebnis NaN.

**R-13.37 (Transzendente Funktionen).** `Math::pow(f64 x, f64 y)`, `Math::exp(f64 x)`, `Math::log(f64 x)` (natürlicher Logarithmus), `Math::sin(f64 x)`, `Math::cos(f64 x)` und `Math::tan(f64 x)` (`x` in Radiant) sind eingebaut; die Ergebnisse sind plattformabhängig und nicht bitgleich, innerhalb einer Plattform deterministisch; beide Modi rechnen gleich.

**R-13.41 (Math-Ergänzungen).**

```
export class Math {
public:
    static f64 log10(f64 x);
    static f64 hypot(f64 x, f64 y);
    static f64 atan2(f64 y, f64 x);
    static f64 sinh(f64 x);
    static f64 cosh(f64 x);
    static f64 tanh(f64 x);
    static f64 toDegrees(f64 x);
    static f64 toRadians(f64 x);
}
```

| Methode | Verhalten |
|---|---|
| `log10(x)` | Logarithmus zur Basis 10 |
| `hypot(x, y)` | Länge der Hypotenuse, die Wurzel aus `x² + y²` |
| `atan2(y, x)` | Winkel des Punkts (`x`, `y`) zur x-Achse in Radiant, zwischen −π und π: der Arkustangens von `y / x` im richtigen Quadranten |
| `sinh(x)`, `cosh(x)`, `tanh(x)` | Hyperbolische Funktionen |
| `toDegrees(x)` | rechnet Radiant in Grad um: `x * 180 / PI` |
| `toRadians(x)` | rechnet Grad in Radiant um: `x * PI / 180` |

`toDegrees` und `toRadians` sind reiner Cres-Quelltext (Beschreibung berichtigt am 24.12.2026). Die übrigen sind eingebaut und wie die Funktionen von R-13.37 plattformabhängig und nicht bitgleich.

## 13. cres.text: Text-Hilfen (Ausbau)

Statische Methoden der Klasse `Text` auf `string`, eingebunden mit `using cres.text.Text;`. Reiner Cres-Quelltext (V-13.9, V-13.10) nach dem Muster von `Fmt` (R-13.15); sie ergänzen die eingebauten String-Methoden (R-13.13), ohne den ersten Schnitt zu ändern.

**R-13.30 (Text).**

```
export class Text {
public:
    static string[] lines(string s);
    static string removePrefix(string s, string prefix);
    static string removeSuffix(string s, string suffix);
    static string repeat(string s, i64 n);
    static string[] splitLimit(string s, string sep, i64 limit);
}
```

| Methode | Verhalten |
|---|---|
| `lines(s)` | zerlegt s in Zeilen. Trenner ist `\n`; ein `\r` unmittelbar davor entfällt (CRLF). Leere Zeilen bleiben erhalten; ein abschließendes `\n` erzeugt keine zusätzliche leere Zeile. Für `""` ist das Ergebnis ein leerer Vektor. |
| `removePrefix(s, prefix)` | entfernt prefix vom Anfang, falls s damit beginnt; sonst bleibt s unverändert. Ein leerer prefix lässt s unverändert. |
| `removeSuffix(s, suffix)` | entfernt suffix vom Ende, falls s damit endet; sonst bleibt s unverändert. Ein leerer suffix lässt s unverändert. |
| `repeat(s, n)` | hängt s n-mal aneinander. `n >= 0` wird verlangt; `n < 0` ist ein Programmfehler (`FailError`). `n = 0` oder ein leerer s ergibt `""`. |
| `splitLimit(s, sep, limit)` | teilt s an sep in höchstens limit Teile; der letzte Teil enthält den ungeteilten Rest. `limit >= 1` und ein nicht leerer sep werden verlangt, sonst Programmfehler (`FailError`). `limit = 1` ergibt `[s]`; ist die Teilzahl kleiner als limit, werden alle Teile geliefert. Leere Teile bleiben erhalten. |

`lines` und `splitLimit` liefern neue Vektoren; die übrigen Methoden geben unveränderliche Strings zurück (Strings sind implizit geteilt, R-4.18).

**R-13.40 (Text-Hilfen).**

```
export class Text {
public:
    static bool isBlank(string s);
    static string substringBefore(string s, string delimiter);
    static string substringAfter(string s, string delimiter);
    static string capitalize(string s);
    static string toUpperCase(string s);
    static string toLowerCase(string s);
}
```

| Methode | Verhalten |
|---|---|
| `isBlank(s)` | liefert `true`, wenn s leer ist oder nur aus Leerraum wie bei `trim()` besteht (R-13.13); sonst `false`. |
| `substringBefore(s, delimiter)` | liefert den Teil von s vor dem ersten Vorkommen von delimiter; fehlt delimiter, bleibt s unverändert. |
| `substringAfter(s, delimiter)` | liefert den Teil von s nach dem ersten Vorkommen von delimiter; fehlt delimiter, ist der Teil leer. |
| `capitalize(s)` | liefert s mit erstem Buchstaben groß und dem Rest klein; bei leerem s bleibt s leer. |
| `toUpperCase(s)` | liefert s in Großbuchstaben. |
| `toLowerCase(s)` | liefert s in Kleinbuchstaben. |

`substringBefore` und `substringAfter` sind über `splitLimit` mit `limit = 2` realisiert; ein leerer delimiter ist deshalb wie dort ein Programmfehler (`FailError`). `isBlank` prüft über `trim`.

## 14. cres.io: Datei-Operationen (Ausbau)

Die Klasse `File` (R-13.19) erhält weitere statische Methoden für Datei-Operationen auf Pfaden. Sie sind eingebaut (`fail("eingebaut")`, Dateisystemzugriff wie bei `File`/`Dir`); als Cres-Klasse behandeln beide Compiler die Signaturen gleich (V-13.10). Fehler werfen `IOException` (R-13.4).

**R-13.31 (Datei-Operationen).** Zusätzlich zu R-13.19:

```
static void appendText(string path, string text);
static i64 copyFile(string from, string to);
static void moveFile(string from, string to);
static void delete(string path);
static i64 size(string path);
static own TextReader openTextReader(string path);
```

| Methode | Verhalten |
|---|---|
| `appendText(path, text)` | hängt text als UTF-8 an die Datei an; eine fehlende Datei wird angelegt. `IOException` bei Schreibfehler. |
| `copyFile(from, to)` | kopiert die Datei `from` nach `to` (ein vorhandenes `to` wird ersetzt), unter Linux und macOS mit ihren Rechten, unter Windows ohne ihre Attribute (ein Schreibschutz geht nicht auf die Kopie über), und liefert die Zahl der kopierten Bytes. `IOException` mit `from`, wenn es fehlt, keine gewöhnliche Datei ist oder sich nicht lesen lässt oder wenn beide Pfade dieselbe Datei nennen, auch über einen Link; die Datei bleibt dann unverändert. `IOException` mit `to`, wenn sich dorthin nicht schreiben lässt. Scheitert das Kopieren mittendrin, ist der Inhalt von `to` nicht festgelegt. |
| `moveFile(from, to)` | benennt `from` nach `to` um. Ein vorhandenes `to` wird dabei in einem Schritt ersetzt: Wer den Pfad `to` öffnet, findet immer die alte oder die neue Datei. `IOException` mit `from`, wenn es fehlt, mit `to`, wenn dessen Verzeichnis fehlt, und wenn das Umbenennen sonst scheitert; `to` behält dann seinen Inhalt. Das gilt auch, wenn die Pfade auf verschiedenen Laufwerken oder Dateisystemen liegen; dorthin verschiebt man eine Datei mit `copyFile` und `delete`. Ersetzt wird nur eine Datei durch eine Datei: Gibt es `to` schon und ist einer der beiden Pfade ein Verzeichnis, ist das eine `IOException` mit `to`, außer beide nennen dasselbe. Auf einen freien Platz lässt sich auch ein Verzeichnis verschieben (ergänzt am 24.12.2026). |
| `delete(path)` | entfernt die Datei oder den Verweis, auch einen auf ein Verzeichnis; sein Ziel bleibt unberührt. `IOException`, wenn nichts dort liegt oder ein Verzeichnis, auch ein leeres, und bei jedem Pfad mit einem Trenner am Ende, auch hinter einem Verweis; für Verzeichnisse gibt es `Dir::remove` (R-13.103, ergänzt am 24.12.2026). |
| `size(path)` | Größe der Datei in Bytes. `IOException`, wenn sie fehlt oder keine gewöhnliche Datei ist. |
| `openTextReader(path)` | Öffnet die Datei zum gepufferten Lesen von UTF-8. Jeder Aufruf liefert einen eigenen Reader am Dateianfang. Fehlt die Datei oder ist `path` ein Verzeichnis, wirft `openTextReader` eine `IOException` mit `path`, ein Fehler beim Lesen ebenso. |

`copy` ist ein Schlüsselwort (Kapitel 7), deshalb heißen die Methoden `copyFile` und `moveFile`. Pfade verwenden `/` als Trenner; die Bibliothek wandelt auf Windows um (R-13.20).

`cres.io.TextReader` hält die Datei bis zur Zerstörung des Readers geöffnet. Die Methode `nodiscard string? readLine() mut` liest die nächste Zeile. Wie bei `Text::lines` (R-13.30) trennt LF die Zeilen. Ein CR unmittelbar vor LF entfällt, jedes andere CR bleibt erhalten, auch am Dateiende. Eine Leerzeile ergibt `""`. Nach der letzten Zeile und bei einer leeren Datei liefert jeder weitere Aufruf `null`, solange die Datei nicht wächst; was danach angehängt wird, liefern die nächsten Aufrufe (R-13.140). Ein abschließendes LF erzeugt keine zusätzliche Zeile. Eine BOM am Anfang ist das Zeichen U+FEFF der ersten Zeile (R-13.146). Ungültiges UTF-8 wirft beim Lesen der betroffenen Zeile eine `FormatException`.

Die Änderungszeit einer Datei liefert `File::modified` (R-13.52, Abschnitt 20).

**R-13.96 (Verzeichnis exklusiv anlegen).** `cres.io.Dir` erhält `static bool createNew(string path)`: Es legt genau das Verzeichnis `path` an und liefert `true`. Gibt es unter `path` schon etwas (Verzeichnis, Datei oder Verweis), ändert es nichts und liefert `false`. Anders als `Dir::create` legt es keine fehlenden Verzeichnisse darüber an; fehlt eines oder scheitert das Anlegen aus einem anderen Grund, wirft `createNew` eine `IOException` mit dem Pfad. Prüfen und Anlegen sind ein Schritt: Rufen mehrere Threads oder Prozesse `createNew` zugleich mit demselben Pfad, erhält genau einer `true`. Damit lässt sich ein Arbeitsverzeichnis belegen, das kein anderer Lauf benutzt. Windows gibt einen Namen erst frei, wenn das Löschen dessen, was dort lag, abgeschlossen ist; bis dahin ist er weder belegt noch frei. In diesem Fall wartet `createNew` und versucht es erneut, höchstens 40-mal im Abstand von 25 ms, zusammen also etwa eine Sekunde. Hat inzwischen jemand anderes dort etwas angelegt, ist das Ergebnis `false`. Ist der Name auch beim letzten Versuch nicht frei, etwa weil ein anderes Programm das gelöschte Verzeichnis noch geöffnet hält, wirft `createNew` eine `IOException` mit dem Pfad. Wird das Verzeichnis über `path` gerade gelöscht, wartet `createNew` nicht: Es gilt als fehlend.

## 15. cres.collections: Deque und getOrPut (Ausbau)

**R-13.32 (Deque).** `Deque<T>` ist eine doppelseitige Warteschlange, eingebunden mit `using cres.collections.Deque;`. Reiner Cres-Quelltext (V-13.9), über zwei Vektoren gebaut und iterierbar.

```
export class Deque<T> {
    import Iterable<T, i64>;
public:
    constructor();
    nodiscard i64 length();
    nodiscard bool isEmpty();
    void pushBack(own T x) mut;
    void pushFront(own T x) mut;
    own T popBack() mut;
    own T popFront() mut;
    ref T? front();
    ref T? back();
    void clear() mut;
}
```

| Methode | Verhalten |
|---|---|
| `pushBack(x)` / `pushFront(x)` | hängt x hinten bzw. vorne an (übernimmt `own T`) |
| `popBack()` / `popFront()` | entfernt und liefert das hintere bzw. vordere Element (`own T`). Auf einer leeren Deque ein Programmfehler (`IndexError`). |
| `front()` / `back()` | Borrow auf das vordere bzw. hintere Element, `null` bei leerer Deque |
| `length()` / `isEmpty()` / `clear()` | Anzahl, Leeretest, alle Elemente freigeben |

Die Iteration (`Iterable<T, i64>`) läuft von vorn nach hinten: Was `pushFront` eingefügt hat, kommt vor den älteren Elementen (berichtigt am 24.12.2026). Die Elemente werden verschoben; `Deque` funktioniert für jeden Elementtyp, auch für `own`-Objekte. `pushFront`, `popFront`, `pushBack` und `popBack` brauchen im Mittel konstante Zeit (über viele Aufrufe gerechnet, M47): Der vordere Teil liegt umgekehrt in einem Vektor, der hintere in einem zweiten; ist der Teil leer, aus dem ein Element genommen wird, wandert die Hälfte des anderen hinüber. Der Zugriff über den Cursor ist ein Index von vorn; ein ungültiger Cursor ist ein Programmfehler (`IndexError`), dessen Meldung die Stelle in einem der beiden Vektoren nennt, nicht den Cursor. `clear` und das Ende der Deque geben die Elemente von vorn nach hinten frei.

**R-13.33 (getOrPut).** `Map<K, V>` (R-13.17) erhält:

```
ref mut V getOrPut(own K key, Func<V> factory) mut;
```

Liefert einen Borrow auf den Wert zum Schlüssel. Fehlt der Schlüssel, wird `factory()` aufgerufen, der Wert eingesetzt und sein Borrow zurückgegeben; die Factory wird **nur** im fehlenden Fall aufgerufen. Der Rückgabewert ist ein veränderlicher Borrow (`ref mut V`). `getOrPut` ist eingebaut (`fail("eingebaut")`), damit es auch für `own`-Schlüssel funktioniert – eine reine Cres-Fassung müsste den Schlüssel nach `put` erneut verwenden, was bei verschobenen `own`-Schlüsseln nicht geht. Als Cres-Methode behandeln beide Compiler die Signatur gleich (V-13.10).

## 16. cres.json

**R-13.34 (JSON-Baum).** Ein `Json`-Knoten hat genau eine der sechs Arten aus `JsonKind`. Ein Array besitzt seine Elemente, ein Objekt seine Feldwerte. `append` und `addMember` übernehmen den Besitz des übergebenen Knotens. Die Feldnamen sind eindeutig. `addMember` wirft bei einem vorhandenen Schlüssel eine `ArgumentException` und lässt das Objekt unverändert. Ein `Json` ist übertragbar (R-16.7).

```cpp
export enum JsonKind { Null, Boolean, Number, String, Array, Object }

export class JsonParseException : FormatException {
public:
    i64 line;
    i64 column;
    constructor(string message, i64 line, i64 column);
}

export class Json {
public:
    nodiscard static Json parse(string text);
    nodiscard static string stringify(Json value);
    nodiscard static Json newNull();
    nodiscard static Json fromBoolean(bool boolean);
    nodiscard static Json fromNumber(string text);
    nodiscard static Json fromString(string text);
    nodiscard static Json newArray();
    nodiscard static Json newObject();
    nodiscard JsonKind kind();
    nodiscard bool asBoolean();
    nodiscard string asNumberText();
    nodiscard string asString();
    nodiscard i64 length();
    ref Json at(i64 index);
    ref Json? get(string key);
    nodiscard string keyAt(i64 index);
    void append(own Json value) mut;
    void addMember(string key, own Json value) mut;
}
```

`length()` zählt die Elemente eines Arrays oder die Felder eines Objekts. `at(index)` liefert einen Borrow auf ein Array-Element. `keyAt(index)` liefert den Feldnamen an der angegebenen Position in Einfügereihenfolge. Beide Indizes beginnen bei 0. `get(key)` liefert einen Borrow auf den Feldwert oder Cres-`null`, wenn der Schlüssel fehlt. Ein vorhandenes Feld mit JSON-`null` liefert einen Knoten der Art `JsonKind::Null`. Schlüssel werden nach den dekodierten String-Inhalten verglichen. Aufrufe für die falsche Knotenart sind Programmfehler (`FailError`). Ungültige Indizes führen zu einem `IndexError`.

Zahlen speichern ihren gültigen JSON-Zahlentext einschließlich Vorzeichen, Nachkommastellen und Exponent. `fromNumber(text)` prüft genau eine Zahl gemäß R-13.35 ohne umgebenden Leerraum und wirft sonst `JsonParseException`. `asNumberText()` liefert die ursprüngliche Schreibweise. Dadurch bleiben auch Zahlen außerhalb der eingebauten Cres-Zahlentypen exakt erhalten. Aufrufer können den Text bei Bedarf mit `tryParse` in einen passenden Cres-Zahlentyp umwandeln.

**R-13.35 (Einlesen).** `Json::parse` liest genau einen JSON-Wert aus einem Cres-`string`. An der Wurzel darf jede Knotenart stehen. Außerhalb von Strings gelten Leerzeichen, Tabulator, CR und LF als Leerraum. Literale heißen `null`, `true` und `false`. Arrays trennen Werte mit Kommas, Objekte trennen Felder mit Kommas und setzen einen Doppelpunkt zwischen den als String geschriebenen Schlüssel und seinen Wert. Beide Container dürfen leer sein. Ein abschließendes Komma, ein doppelter Schlüssel, ein Kommentar, eine BOM oder weiterer Text nach dem Wert sind Syntaxfehler.

```text
number = '-'? ('0' | [1-9][0-9]*) ('.' [0-9]+)? ([eE] [+-]? [0-9]+)?
```

Strings stehen in doppelten Anführungszeichen. Zulässige Escapes sind `\"`, `\\`, `\/`, `\b`, `\f`, `\n`, `\r`, `\t` und `\u` mit genau vier hexadezimalen Ziffern. Ein High Surrogate muss unmittelbar von einem als `\u` geschriebenen Low Surrogate gefolgt werden. Das Paar ergibt einen Unicode-Skalarwert. Einzelne Surrogates und unmaskierte Steuerzeichen von U+0000 bis U+001F sind Syntaxfehler.

Ein Syntaxfehler wirft `JsonParseException`. `line` und `column` beginnen bei 1 und bezeichnen die Fehlerstelle in Unicode-Skalarwerten. CR, LF und CRLF zählen jeweils als ein Zeilenumbruch. Bei unerwartetem Eingabeende zeigt die Position unmittelbar hinter das letzte Zeichen. Bei einem doppelten Schlüssel zeigt sie auf das öffnende Anführungszeichen des zweiten Schlüssels.

Es sind bis zu 128 gleichzeitig geöffnete Arrays und Objekte zulässig. Ein Container an der Wurzel zählt als einer. Skalare erhöhen die Schachtelungstiefe nicht. Beim 129. öffnenden Container wirft `parse` eine `JsonParseException` an dessen öffnender Klammer.

**R-13.36 (Schreiben).** `Json::stringify` gibt kompaktes JSON aus, ohne Leerraum zwischen den Teilen. Arrays folgen der Elementreihenfolge, Objekte der Einfügereihenfolge. Zahlen werden in ihrer gespeicherten Schreibweise ausgegeben. Strings und Schlüssel werden in Anführungszeichen gesetzt. Anführungszeichen erscheinen als `\"`, Rückstriche als `\\`. Steuerzeichen von U+0000 bis U+001F erscheinen als `\u00xx` mit kleingeschriebenen Hexziffern. Die übrigen Unicode-Skalarwerte erscheinen direkt. Wird die in R-13.35 festgelegte Schachtelungstiefe überschritten, wirft `stringify` eine `ArgumentException`.

## 17. cres.process: Prozesse (Ausbau)

Ein Compiler, der C erzeugt und einen C-Compiler aufruft, muss andere Programme starten und seine eigenen Dateien finden können (Implementierungsplan, M8). Dieser Abschnitt legt dafür eine **synchrone** Form fest: Der Aufrufer wartet, bis der Prozess endet. `run` sammelt die Ausgaben, `call` reicht die Konsole durch. Nebenläufige Prozesse mit Strömen legt Abschnitt 24 fest. Die Methoden sind eingebaut (`fail("eingebaut")`, wie `File` und `Dir`); als Cres-Klassen behandeln beide Compiler die Signaturen gleich (V-13.10).

**R-13.43 (Prozesse).** `cres.process` enthält:

```
export class ProcessResult {
public:
    i32 exitCode;
    string output;
    string errorOutput;
    constructor(i32 exitCode, string output, string errorOutput);
}

export class Process {
public:
    static own ProcessResult run(string program, string[] args, string input, string? workDir);
    static i32 call(string program, string[] args, string? workDir);
}
```

`run` startet `program` mit den Argumenten `args`, gibt ihm `input` als UTF-8 auf der Standardeingabe, wartet auf sein Ende und liefert Exit-Code, Standardausgabe (`output`) und Fehlerausgabe (`errorOutput`). Dabei gilt:

| Punkt | Festlegung |
|---|---|
| Programm | Ein Name ohne Pfadtrenner wird in den Verzeichnissen von `PATH` gesucht, und nur dort: auch unter Windows weder im Arbeitsverzeichnis noch neben dem laufenden Programm. Ein Pfad mit Trenner gilt relativ zum Arbeitsverzeichnis des Aufrufers, nicht zu `workDir`. Unter Windows darf `.exe` fehlen; steht im Namen ein Punkt, gilt zuerst der Name, wie er ist, sonst der mit `.exe` (ergänzt am 24.12.2026). |
| Argumente | Sie erreichen das Programm unverändert als einzelne Argumente; es ist keine Shell beteiligt. Unter Windows werden sie nach den Regeln der C-Laufzeit von Windows in die Kommandozeile geschrieben, in Anführungszeichen nur ein leeres Argument und eines mit Leerzeichen oder Tabulator. Eine Batchdatei (`.bat`, `.cmd`) startet Windows über `cmd.exe`: Ihre Argumente sind so maskiert, dass `cmd.exe` nichts davon ausführt oder ersetzt; jedes ist genau ein Parameter der Datei (`%1`, `%2` und so weiter). In Anführungszeichen sieht sie ein leeres Argument, eines mit `\` am Ende und jedes, das unter den Zeichen von ASCII andere als Buchstaben, Ziffern und `#$*+-./:?@\_` hat oder ein Steuerzeichen enthält; Anführungszeichen darin sind verdoppelt, ebenso Rückstriche unmittelbar vor einem Anführungszeichen und am Ende. Ein CR oder LF lässt sich ihr nicht übergeben und ist eine `IOException`, ebenso überall ein NUL-Zeichen im Programm oder in einem Argument (ergänzt am 24.12.2026). |
| Arbeitsverzeichnis | `workDir`, bei `null` das des Aufrufers. Die Umgebungsvariablen werden geerbt. |
| Geerbtes | Außer der Umgebung bekommt der Prozess nur seine drei Standardströme. Dateien und Verbindungen, die das Programm offen hat, erbt er nicht (ergänzt am 24.12.2026). |
| Exit-Code | der Exit-Code des Prozesses; endet er durch ein Signal (POSIX), `128` plus die Nummer des Signals. Unter Windows sind es seine 32 Bit, als `i32` gelesen: Ein Absturz mit 0xC0000005 ergibt -1073741819. |
| Ausgaben | Standard- und Fehlerausgabe werden vollständig gesammelt, auch wenn sie groß sind; der Aufruf verklemmt nicht. Bytes, die kein gültiges UTF-8 sind, werden durch U+FFFD ersetzt; wie viele Ersatzzeichen entstehen, ist nicht festgelegt. |
| Ende | `run` und `call` enden mit dem Prozess, den sie gestartet haben, nicht erst mit Prozessen, die er hinterlässt. Was diese danach ausgeben, gehört nicht zum Ergebnis. Beide sind Abbruchstellen (R-16.6): Bricht ein Programmfehler in einem anderen Thread den Aufrufer ab, beendet das auch den Prozess (ergänzt am 24.12.2026). |
| `call` | wie `run`, aber der Prozess erbt Standardeingabe, -ausgabe und Fehlerausgabe des Aufrufers; zurück kommt nur der Exit-Code. Was der Aufrufer vorher ausgegeben hat, steht vor der Ausgabe des Prozesses. Endet der Aufrufer, während er wartet (zum Beispiel weil ihn ein anderes Programm beendet), beendet das System unter Windows und Linux auch den gestarteten Prozess; dessen eigene Kindprozesse sind davon nicht betroffen, außer einem, auf den er seinerseits in `call` wartet. |
| Fehler | Lässt sich der Prozess nicht starten (Programm nicht gefunden; `workDir` fehlt, ist leer, hat ein NUL-Zeichen oder ist kein Verzeichnis; bei `run` auch: im Verzeichnis für temporäre Dateien lässt sich nichts anlegen oder `input` passt nicht hinein), wirft `run` eine `IOException` mit `program` als Pfad (V-13.12). Ein Exit-Code ungleich 0 ist kein Fehler von `run`. Liest der Prozess `input` nicht oder nur zum Teil, ist das auch keiner; der Rest geht verloren. |

**R-13.44 (Programmpfad).** `cres.env.Env` erhält `static string executablePath()`: den absoluten Pfad des laufenden Programms mit `/` als Trenner (R-13.20). Führt ein Interpreter das Programm aus (`cresi`, `cresc run`), ist das der Interpreter, sonst das übersetzte Programm selbst, in beiden Modi (R-12.5; berichtigt am 24.12.2026).

**R-13.45 (Verzeichnis entfernen).** `cres.io.Dir` erhält `static void removeAll(string path)`: Es entfernt das Verzeichnis `path` mit seinem ganzen Inhalt. Symbolische Links und Verzeichnisverweise im Baum werden selbst entfernt, ihr Ziel bleibt unberührt. Ist `path` kein Verzeichnis (fehlt, ist eine Datei oder ein Verweis, auch mit einem Trenner dahinter) oder lässt sich etwas nicht entfernen, wirft `removeAll` eine `IOException` mit `path` als Pfad, auch wenn ein Eintrag darin der Grund ist. Das Attribut „schreibgeschützt“ hindert es unter Windows nicht, weder an einem Eintrag noch an `path` selbst.

## 18. cres.hash: SHA-256 (Ausbau)

Die Prüfsummen der Sperrdatei (Kapitel 11, R-11.29) brauchen SHA-256 (Implementierungsplan, M9). Die Klasse ist in Cres geschrieben, nicht eingebaut: Die 32-Bit-Wörter liegen in `ui64` und werden nach jeder Operation auf 32 Bit maskiert, sodass nie ein Überlauf entsteht (R-4.14) und beide Modi gleich rechnen.

**R-13.46 (SHA-256).** `cres.hash` enthält:

```
export class Sha256 {
public:
    constructor();
    void update(Slice<byte> data) mut;
    void updateText(string text) mut;
    nodiscard string finishHex() mut;
    static string hex(Slice<byte> data);
    static string hexText(string text);
}
```

`update` hängt Bytes an die Eingabe an, `updateText` die UTF-8-Darstellung eines Strings; beide dürfen beliebig oft und gemischt aufgerufen werden. `finishHex` schließt ab und liefert die Prüfsumme nach FIPS 180-4 als 64 Hexziffern in Kleinbuchstaben. Ein weiterer Aufruf von `update`, `updateText` oder `finishHex` danach ist ein Programmfehler (`fail`). `hex` und `hexText` rechnen die Prüfsumme in einem Schritt.

## 19. cres.sync: Threads und Kanäle (Ausbau)

Das Paket `cres.sync` stellt `Thread`, `Task<T>`, `Scope`, `ThreadPool`, `Channel<T>`, `Sender<T>`, `Receiver<T>`, `Select`, `Mutex<T>`, `RwLock<T>`, `AtomicI64`, `AtomicBool` und die eingebaute Einschränkung `Transferable` bereit. Seine Schnittstelle und alle Regeln stehen in Kapitel 16 („Cres Threads“, R-16.1 bis R-16.45; Pools, begrenzte Bereiche und `Thread::cores()` in Abschnitt 6, Zeitgrenzen und `Select` in Abschnitt 7, Sperren und atomare Werte in Abschnitt 8); dieser Abschnitt führt es nur in der Standardbibliothek auf.

## 20. cres.time: Dauern, Uhren und Kalenderzeit (Ausbau)

`ElapsedTimer` (Abschnitt 7) misst ganze Millisekunden. `cres.time` ergänzt Dauern mit Auflösung in Nanosekunden, eine monotone Uhr, die Systemuhr und Datum mit Uhrzeit. Eingebaut (`fail("eingebaut")`) ist nur das Lesen der beiden Uhren und des Versatzes der lokalen Zeitzone; alles andere ist Cres-Quelltext (V-13.10). Uhren und lokale Zeitzone hängen von Rechner und Zeitpunkt ab: Ein Programm, dessen Ausgabe davon abhängt, hat mehrere erlaubte Verhalten (R-12.6). Werte von `Duration`, `Instant`, `SystemTime` und `DateTime` entstehen nur mit den genannten Methoden: `new` ist ein Fehler (R-7.5, mit Argumenten R-7.2), und die Schranke `new()` erfüllen sie nicht (R-7.25).

**R-13.47 (Dauer).** `cres.time.Duration` ist eine vorzeichenbehaftete Zeitspanne in Nanosekunden:

```
export class Duration {
    import Comparable<Duration>;
    import Hashable;
public:
    static own Duration ofNanos(i64 n);
    static own Duration ofMillis(i64 n);
    static own Duration ofSeconds(i64 n);
    static own Duration ofMinutes(i64 n);
    static own Duration ofHours(i64 n);
    nodiscard i64 nanos();
    nodiscard i64 millis();
    nodiscard i64 seconds();
    nodiscard own Duration plus(Duration other);
    nodiscard own Duration minus(Duration other);
    nodiscard own Duration times(i64 factor);
    nodiscard own Duration negated();
    nodiscard bool isNegative();
    nodiscard string toString();
}
```

`millis()` und `seconds()` schneiden zur Null hin ab. Ein Ergebnis außerhalb von `i64` Nanosekunden ist ein Überlauf (R-4.14, V-13.44). `toString()` schreibt `PT`, dann Stunden `H`, Minuten `M` und Sekunden `S` und lässt Teile weg, die null sind; die Sekunden tragen, wenn nötig, hinter einem Punkt einen Bruchteil mit höchstens neun Ziffern ohne Nullen am Ende, und davor stehen die ganzen Sekunden, auch `0` (`PT1H0.5S`). Eine Dauer von null ist `PT0S`, eine negative beginnt mit `-` (`-PT1M30S`, `-PT0.5S`); Stunden werden nicht in Tage umgerechnet. Gleichheit und Ordnung folgen der Zahl der Nanosekunden mit ihrem Vorzeichen: `Duration::ofMillis(1000)` und `Duration::ofSeconds(1)` sind gleich, und jede negative Dauer ist kleiner als `PT0S`.

**R-13.48 (Monotone Uhr).** `cres.time.Instant` ist ein Punkt der monotonen Uhr, die auch `ElapsedTimer` verwendet:

```
export class Instant {
    import Comparable<Instant>;
    import Hashable;
public:
    static own Instant now();
    nodiscard own Duration since(Instant earlier);
    nodiscard own Duration elapsed();
    nodiscard own Instant plus(Duration d);
}
```

Ein späteres `now()` ist nie kleiner als ein früheres, auch in einem anderen Thread, wenn die Aufrufe nach R-16.18 geordnet sind. Änderungen von Datum, Uhrzeit oder Zeitzone wirken nicht auf die Uhr. Ihr Ursprung ist nicht festgelegt; ein `Instant` lässt sich nicht in Kalenderzeit umrechnen. `since` liefert `this − earlier`, auch negativ, `elapsed()` liefert `now() − this`. Gleichheit und Ordnung folgen dem Stand der Uhr; ein späterer Punkt ist größer. Auch `Instant` zählt Nanosekunden in einem `i64`; ein Ergebnis von `plus`, `since` oder `elapsed()` außerhalb davon ist ein Überlauf (R-4.14, V-13.44).

**R-13.49 (Systemuhr).** `cres.time.SystemTime` ist ein Zeitpunkt in UTC, gezählt in Nanosekunden seit 1970-01-01T00:00:00Z ohne Schaltsekunden:

```
export class SystemTime {
    import Comparable<SystemTime>;
    import Hashable;
public:
    static own SystemTime now();
    static own SystemTime ofEpochNanos(i64 n);
    static own SystemTime ofEpochMillis(i64 n);
    static own SystemTime ofEpochSeconds(i64 n);
    static own SystemTime parse(string text);
    nodiscard i64 epochNanos();
    nodiscard i64 epochMillis();
    nodiscard i64 epochSeconds();
    nodiscard own SystemTime plus(Duration d);
    nodiscard own SystemTime minus(Duration d);
    nodiscard own Duration since(SystemTime earlier);
    nodiscard own DateTime toUtc();
    nodiscard own DateTime toLocal();
    nodiscard own DateTime atOffset(i32 offsetMinutes);
    nodiscard string toString();
}
```

Eine `SystemTime` liegt zwischen `1677-09-21T00:12:43.145224192Z` und `2262-04-11T23:47:16.854775807Z`. Ein Ergebnis von `ofEpochMillis`, `ofEpochSeconds`, `plus` oder `minus` außerhalb davon ist ein Überlauf (R-4.14, V-13.44), ebenso ein Abstand von `since` außerhalb von `i64` Nanosekunden. `plus` und `minus` verschieben um `d`, auch um eine negative Dauer; `since` liefert `this − earlier`, negativ, wenn `earlier` später liegt. Gleichheit und Ordnung folgen `epochNanos()`; ein späterer Zeitpunkt ist größer.

`now()` liest die Systemuhr; sie kann springen, wenn die Uhr gestellt wird, und ihre Auflösung hängt vom System ab. `epochMillis()` und `epochSeconds()` runden in Richtung minus unendlich, damit sie für Zeiten vor 1970 zu `toUtc()` passen. `toLocal()` verwendet den Versatz der lokalen Zeitzone zu diesem Zeitpunkt, zur Null hin auf ganze Minuten abgeschnitten; kann das System ihn nicht nennen, ist der Versatz 0. `atOffset` verwendet den angegebenen Versatz (−1439 bis 1439 Minuten, sonst `ArgumentException`). `toString()` ist `toUtc().toString()`, `parse(text)` ist `DateTime::parse(text).toSystemTime()`.

**R-13.50 (Datum und Uhrzeit).** `cres.time.DateTime` ist ein Datum mit Uhrzeit und Versatz zu UTC:

```
export class DateTime {
    import Equatable<DateTime>;
public:
    static own DateTime of(i32 year, i32 month, i32 day, i32 hour, i32 minute, i32 second, i32 nano, i32 offsetMinutes);
    static own DateTime parse(string text);
    nodiscard i32 year();
    nodiscard i32 month();
    nodiscard i32 day();
    nodiscard i32 hour();
    nodiscard i32 minute();
    nodiscard i32 second();
    nodiscard i32 nano();
    nodiscard i32 offsetMinutes();
    nodiscard i32 dayOfWeek();
    nodiscard i32 dayOfYear();
    nodiscard own SystemTime toSystemTime();
    nodiscard string toString();
}
```

`of` prüft jeden Teil: Monat 1 bis 12, ein Tag, den es in diesem Monat gibt (Schaltjahre nach der gregorianischen Regel), Stunde 0 bis 23, Minute und Sekunde 0 bis 59, Nanosekunde 0 bis 999.999.999, Versatz −1439 bis 1439; außerdem, dass der Zeitpunkt im Bereich von `SystemTime` liegt (V-13.44). Ein Verstoß ist eine `ArgumentException`. `dayOfWeek()` zählt von 1 (Montag) bis 7 (Sonntag), `dayOfYear()` ab 1; beide beziehen sich auf das Datum dieses Werts, nicht auf das in UTC. `toSystemTime()` zieht den Versatz ab. Zwei `DateTime`-Werte sind gleich, wenn alle Teile einschließlich des Versatzes gleich sind; derselbe Zeitpunkt mit verschiedenem Versatz ist nicht gleich (dafür vergleicht man `toSystemTime()`).

**R-13.51 (ISO 8601).** `DateTime.toString()` schreibt `YYYY-MM-DDThh:mm:ss`, dann einen Bruchteil `.f` mit höchstens neun Ziffern ohne Nullen am Ende, wenn `nano()` nicht 0 ist, dann `Z` für Versatz 0 und sonst `±hh:mm`. `DateTime::parse` nimmt genau diese Form an, mit `Z` oder `±hh:mm` (`hh` von `00` bis `23`, `mm` von `00` bis `59`; `+00:00` und `-00:00` bedeuten Versatz 0) und mit oder ohne Bruchteil; dieser hat eine bis neun Ziffern und darf, anders als in `toString()`, auf Nullen enden (`.500`, `.0`). Alles andere, auch eine fehlende Sekunde, ein kleines `t` oder `z`, ein Leerzeichen statt `T`, eine Ziffer, die nicht `0` bis `9` ist, ein Teil außerhalb der Bereiche von R-13.50 und ein Zeitpunkt außerhalb des Bereichs von `SystemTime` (R-13.49), ist eine `FormatException`.

**R-13.52 (Änderungszeit).** `cres.io.File` erhält `static own SystemTime modified(string path)`: die letzte Änderungszeit der Datei oder des Verzeichnisses `path`, so genau, wie das Dateisystem sie speichert. Liegt sie außerhalb des Bereichs von `SystemTime` (V-13.44), ist das Ergebnis der nächste Rand, also der früheste oder der späteste Zeitpunkt (ergänzt am 24.12.2026). Fehlt `path`, ist das eine `IOException` (R-13.31).

## 21. cres.regex: ausgelagert (früher reguläre Ausdrücke)

Bis zum 8.12.2026 legte dieser Abschnitt `cres.regex` fest, reguläre Ausdrücke in linearer Zeit (Meilenstein M13, Regeln R-13.53 bis R-13.57). Das Paket ist jetzt die externe Bibliothek `creslib.regex` (V-13.85); ihre README führt die Regeln als RE-1 bis RE-5. Die Regelnummern R-13.53 bis R-13.57 werden nicht wieder vergeben.

## 22. cres.encoding: Base64, Hex und UTF-16 (Ausbau)

Die Klassen von `cres.encoding` sind Cres-Quelltext (V-13.10). Die Decoder sind streng: Was der passende Encoder nicht erzeugen würde, wird abgelehnt. Ausgenommen sind nur große Hex-Ziffern (R-13.59) und die Auffüllung mit `=` bei `Base64::decodeUrl` (V-13.52; präzisiert am 30.12.2026).

**R-13.58 (Base64).** `cres.encoding` enthält:

```
export class EncodingException : FormatException {
public:
    i64 position;
    constructor(string message, i64 position);
}

export class Base64 {
public:
    static string encode(Slice<byte> data);
    static string encodeUrl(Slice<byte> data);
    static byte[] decode(string text);
    static byte[] decodeUrl(string text);
}
```

Die Kodierung folgt RFC 4648 (Abschnitte 4 und 5). `encode` schreibt das Standardalphabet mit Auffüllung (`=`), `encodeUrl` das URL-Alphabet ohne sie; `decode` verlangt die Auffüllung, `decodeUrl` nimmt Text mit und ohne sie an (V-13.52; aufgenommen am 1.1.2027).

**R-13.59 (Hex).** `Hex::encode(Slice<byte> data)` liefert je Byte zwei kleine Hex-Ziffern; `Hex::decode(string text)` nimmt große und kleine Ziffern an. Ein Zeichen, das keine Hex-Ziffer ist, ist eine `EncodingException` an seiner Position, bei mehreren am ersten. Sind alle Zeichen Ziffern und ist ihre Zahl ungerade, ist es eine an Position `text.length`: `"00g"` meldet 2, `"abc"` meldet 3 (F-52, präzisiert am 30.12.2026).

**R-13.60 (UTF-16).** `Utf16::encode(string text, bool bigEndian)` liefert die UTF-16-Code-Einheiten von `text` als Bytes in der angegebenen Reihenfolge; `Utf16::decode(Slice<byte> data, bool bigEndian)` liest sie zurück. `Utf16::units(string text)` liefert die Code-Einheiten als `ui16[]`, `Utf16::fromUnits(Slice<ui16> units)` liest sie. Eine ungerade Zahl von Bytes, ein hohes Surrogat ohne folgendes tiefes und ein einzelnes tiefes Surrogat sind eine `EncodingException`. Ihre Position zählt in den Einheiten der Eingabe, bei `fromUnits` also in `ui16` und bei `decode` in Bytes, und zeigt auf den Anfang des fehlerhaften Teils: `[0x41, 0xDC00]` meldet 1, dieselben Einheiten als Bytes melden 2 (F-53, präzisiert am 30.12.2026). Eine BOM schreibt `Utf16` nicht, und es entfernt auch keine: Beim Lesen ist sie das Zeichen U+FEFF (V-13.52; aufgenommen am 1.1.2027).

**R-13.143 (Zeichensätze).** `cres.encoding` enthält, als Cres-Quelltext:

```
export enum Charset { Utf8, Utf16Le, Utf16Be, Latin1, Windows1252, Ascii }

export class Charsets {
public:
    static string decode(Charset charset, Slice<byte> data);
    static byte[] encode(Charset charset, string text);
    static Charset? detect(Slice<byte> head);
    static byte[] bom(Charset charset);
}
```

| Zeichensatz | Bytes und Zeichen |
|---|---|
| `Utf8` | UTF-8 nach RFC 3629: überlange Formen, kodierte Surrogate und Werte über U+10FFFF sind ungültig |
| `Utf16Le`, `Utf16Be` | UTF-16 mit dem niedrigen bzw. dem hohen Byte jeder Einheit zuerst, wie `Utf16` (R-13.60) |
| `Latin1` | ISO 8859-1: Das Byte mit dem Wert `v` ist das Zeichen mit dem Codepunkt `v`; darstellbar sind U+0000 bis U+00FF |
| `Windows1252` | wie Latin-1, aber die Bytes 0x80 bis 0x9F nach der Tabelle von Windows-1252 (0x80 ist `€`); die fünf Bytes 0x81, 0x8D, 0x8F, 0x90 und 0x9D bedeuten nichts, und die Zeichen U+0080 bis U+009F sind nicht darstellbar (V-13.95) |
| `Ascii` | die Bytes 0x00 bis 0x7F |

`decode(charset, data)` liest `data` als Text, `encode(charset, text)` liefert die Bytes von `text`. Beide sind streng, und nichts wird ersetzt: Ein Byte oder eine Folge, die im Zeichensatz nichts bedeutet (auch eine ungerade Zahl von Bytes und ein einzelnes Surrogat in UTF-16), ist eine `EncodingException`, deren `position` die Stelle des ersten betroffenen Bytes in `data` ist (bei einer Folge ihr Anfang, auch wenn sie erst an einem späteren Byte scheitert); ein Zeichen, das der Zeichensatz nicht darstellt, ist eine `EncodingException`, deren `position` die Stelle des ersten solchen Zeichens in `text` ist. Für jeden Text, den `encode` annimmt, liefert `decode` ihn aus dessen Ergebnis zurück, und für alle Bytes, die `decode` annimmt, liefert `encode` sie aus dessen Ergebnis zurück. In UTF-8 und UTF-16 ist jeder Text darstellbar. Codepages des Systems und weitere Zeichensätze gibt es nicht (F-21).

**R-13.144 (BOM).** `Charsets::detect(head)` liefert den Zeichensatz, dessen BOM am Anfang von `head` steht: `Utf8` für `EF BB BF`, `Utf16Le` für `FF FE`, `Utf16Be` für `FE FF`; sonst `null`, auch wenn `head` zu kurz ist. `Charsets::bom(charset)` liefert diese Bytes, für `Latin1`, `Windows1252` und `Ascii` einen leeren Vektor. `decode` und `encode` behandeln eine BOM nicht: Die des eigenen Zeichensatzes (UTF-8, UTF-16) ist dort das Zeichen U+FEFF; in `Latin1` und `Windows1252` sind ihre Bytes gewöhnliche Bytes, in `Ascii` ungültige (präzisiert am 1.1.2027). UTF-32 erkennt `detect` nicht.

## 23. cres.iter: Hilfen und Sichten (Ausbau)

**R-13.42 (Iter: Hilfen mit sofortiger Auswertung).** Verzögerte Auswertung ohne Zwischenvektoren bieten Ketten (R-13.109).

```
export class Iter {
public:
    static shared U[] map<T, U>(Slice<shared T> source, Func<shared T, shared U> f);
    static shared T[] filter<T>(Slice<shared T> source, Func<shared T, bool> p);
    static shared T[] take<T>(Slice<shared T> source, i64 n);
    static shared U[] flatMap<T, U>(Slice<shared T> source, Func<shared T, shared U[]> f);
    static shared T[] chain<T>(Slice<shared T> source, Slice<shared T> second);
}
```

Die Elemente sind `shared T`: Ein Ergebnis teilt sie mit der Quelle (Zähler + 1, V-9), statt sie aus ihr zu verschieben (R-5.3). Mit `Slice<T>` und `T[]` wäre jedes `push(source[i])` ein Move aus einem Element und abgelehnt. Jede Methode liefert einen neuen Vektor; die Auswertung ist nicht verzögert. Vor einem kopierbaren Elementtyp ändert `shared` nichts (R-4.52): `Slice<shared T>` nimmt auch `i64[]` und `(i64, string)[]`. Funktionstypen und geschachtelte Vektoren, die sich nur darin unterscheiden, sind dagegen verschiedene Typen (R-4.43, R-10.14; präzisiert am 1.1.2027). Eine Lambda für `flatMap` liefert `shared U[]` (Vektoren unterscheiden die Form ihrer Elemente, R-4.31). Weitere Hilfen nennt R-13.104.

| Methode | Verhalten |
|---|---|
| `map(source, f)` | liefert zu jedem Quellelement das Ergebnis von `f`; Reihenfolge und Länge bleiben erhalten. |
| `filter(source, p)` | liefert die Quellelemente, für die `p` wahr ist, in ihrer Reihenfolge. |
| `take(source, n)` | liefert höchstens die ersten `n` Quellelemente: alle, wenn es weniger sind, keines bei negativem `n`. |
| `flatMap(source, f)` | hängt die Vektoren aneinander, die `f` zu den Quellelementen liefert. |
| `chain(source, second)` | die Elemente von `source`, danach die von `second`. |

Vorbilder: Rust `Iterator`, Kotlin Sequence, C++20 ranges.

**R-13.61 (Sichten).** `Iter` erhält:

```
static shared T[][] chunked<T>(Slice<shared T> source, i64 size);
static shared T[][] windowed<T>(Slice<shared T> source, i64 size, i64 step);
static (shared A, shared B)[] zip<A, B>(Slice<shared A> first, Slice<shared B> second);
```

| Methode | Ergebnis |
|---|---|
| `chunked(source, size)` | aufeinanderfolgende Stücke aus `size` Elementen; das letzte darf kürzer sein; eine leere Quelle ergibt kein Stück |
| `windowed(source, size, step)` | Fenster aus genau `size` Elementen, beginnend bei 0, `step`, `2·step`, …; eine Quelle kürzer als `size` ergibt kein Fenster |
| `zip(first, second)` | Paare der Elemente am selben Index, so viele, wie die kürzere Quelle hat |

Ein `size` oder `step` unter 1 ist ein Programmfehler (`fail`).

## 24. cres.process: nebenläufige Prozesse (Ausbau)

Abschnitt 17 legt eine synchrone Form fest. Dieser Abschnitt ergänzt Prozesse, die neben dem Aufrufer laufen und mit ihm über Ströme verbunden sind (Meilenstein M14). Eingebaut (`fail("eingebaut")`) sind Start, Lesen und Schreiben der Pipes, Warten und Beenden; das Zerlegen in Zeilen ist Cres-Quelltext (V-13.10). `Duration` ist `cres.time.Duration` (R-13.47).

**R-13.62 (Nebenläufige Prozesse).** `cres.process` erhält:

```
export class Process {
public:
    static own Child start(string program, string[] args, string? workDir);
    // und die Mitglieder aus R-13.43
}

export class Child {
public:
    own ProcessWriter? takeInput() mut;
    own ProcessReader? takeOutput() mut;
    own ProcessReader? takeErrorOutput() mut;
    i32 wait();
    nodiscard i32? waitWithin(Duration timeout);
    void kill();
}

export class ProcessWriter {
public:
    bool write(string text);
    bool writeLine(string line);
}

export class ProcessReader {
public:
    nodiscard string? readLine() mut;
    nodiscard string readAll() mut;
}
```

`Child`, `ProcessWriter` und `ProcessReader` lassen sich nicht mit `new` erzeugen oder ableiten, `copy` ist ein Fehler, und es gibt sie nur als `own`-Werte. Sie sind übertragbar (R-16.7) und innen synchronisiert wie die Enden eines Kanals.

**R-13.63 (Start).** `start` startet `program` wie `run` (R-13.43: Suche des Programms, Argumente ohne Shell, Arbeitsverzeichnis, geerbte Umgebung und sonst nur die drei Ströme, `IOException`, wenn der Start misslingt) und kehrt zurück, sobald der Prozess läuft. Seine Standardeingabe, -ausgabe und Fehlerausgabe sind Pipes zum Aufrufer.

**R-13.64 (Enden).** `takeInput`, `takeOutput` und `takeErrorOutput` liefern beim ersten Aufruf das jeweilige Ende als eigenen `own`-Wert, danach `null` (V-13.54). Ein herausgenommenes Ende bleibt gültig, auch wenn sein `Child` freigegeben ist. Ein Ende, das beim ersten `wait`, `waitWithin` oder bei der Freigabe des `Child` noch nicht herausgenommen ist, schließt die Laufzeit: Die Standardeingabe des Prozesses erreicht ihr Ende, eine Ausgabe wird von da an gelesen und verworfen; das `take…` liefert danach `null` (V-13.55).

**R-13.65 (Schreiben).** `write(text)` schreibt `text` als UTF-8 auf die Standardeingabe des Prozesses, `writeLine(line)` schreibt `line` und ein LF. Beide warten, bis alles geschrieben ist, puffern nicht und liefern `true`. Schreiben mehrere Threads, bleibt der Text jedes Aufrufs zusammen (ergänzt am 24.12.2026). Hat der Prozess seine Standardeingabe geschlossen oder geendet, liefern sie `false`, wie `send` (R-16.15); das Programm erhält dabei kein Signal (V-13.56). Die Freigabe des `ProcessWriter` schließt die Standardeingabe.

**R-13.66 (Lesen).** `readLine()` liest die nächste Zeile wie `TextReader.readLine()` (R-13.31: LF trennt die Zeilen, ein CR unmittelbar vor LF entfällt, ein abschließendes LF erzeugt keine weitere Zeile) und liefert `null`, wenn der Prozess die Ausgabe geschlossen hat und alles gelesen ist. `readAll()` liest alles noch Ungelesene bis zum Ende der Ausgabe; am Ende liefert es `""`. Beide warten, bis Daten kommen oder die Ausgabe endet. Bytes, die kein gültiges UTF-8 sind, werden wie bei `run` durch U+FFFD ersetzt (V-13.57). Ein Fehler beim Lesen wirft eine `IOException` mit `program` als Pfad. Die Freigabe eines `ProcessReader` schließt sein Ende; was der Prozess danach schreibt, regelt sein System.

**R-13.67 (Warten und Beenden).** `wait()` wartet, bis der Prozess geendet hat, und liefert seinen Exit-Code wie `run` (R-13.43); weitere Aufrufe liefern denselben Wert, auch wenn mehrere Threads zugleich warten. `waitWithin(timeout)` wartet höchstens `timeout` (R-16.32) und liefert den Exit-Code oder nach Ablauf `null`. `kill()` beendet den Prozess sofort, ohne dass er aufräumen kann; sein Exit-Code ist dann auf allen Systemen 137 (V-13.58). Hat der Prozess schon geendet, tut `kill()` nichts. Beendet wird nur dieser Prozess, nicht die Prozesse, die er gestartet hat.

**R-13.68 (Freigabe).** Die Freigabe eines `Child` schließt die nicht herausgenommenen Enden (R-13.64) und wartet wie `wait()`, bis der Prozess geendet hat, wie die Freigabe eines Thread-Handles (R-16.4); einen Prozess, der sein `Child` überdauert, gibt es nicht. Wer nicht warten will, ruft vorher `kill()`. Während der Abwicklung nach einem Programmfehler (R-16.6) ruft die Freigabe selbst `kill()`, bevor sie wartet (V-13.58). Endet das Programm, ohne dass ein `Child` freigegeben ist, beendet die Laufzeit vorher dessen Prozess und wartet nicht auf ihn: wenn ein Thread ohne Abwicklung stehen bleibt, etwa weil er an einem Ende liest, wenn das Programm sofort endet (R-9.14) und wenn das `Child` in einem Zyklus liegt (R-12.11; ergänzt am 24.12.2026, präzisiert am 1.1.2027).

**R-13.69 (Prozesse und Threads).** Das Warten in `wait()` und `waitWithin` sowie Lesen und Schreiben an den Enden zählen bei R-16.19 nicht als Warten (V-16.19). `wait()`, `waitWithin` und die Freigabe eines `Child` sind Abbruchstellen (R-16.6); ein Thread, der an einem Ende liest oder schreibt, wird wie beim Lesen von Eingabe abgebrochen, sobald der Aufruf zurückkehrt; das Ende des Programms hält er nicht auf (präzisiert am 24.12.2026). Was ein Prozess ausgibt, ist mit dem Programm nur über seine Ströme und `wait` geordnet; Programme, deren Ausgabe von der Verzahnung abhängt, haben mehrere erlaubte Verhalten (V-16.8).

## 25. cres.net: TCP, UDP und Namensauflösung (Ausbau)

Dieser Abschnitt legt Netzwerk über IPv4 und IPv6 fest (Meilenstein M15). Sockets blockieren; nebenläufige Verbindungen laufen in eigenen Threads (Kapitel 16), eine Auswahl über Sockets und neue Syntax gibt es nicht. Eingebaut (`fail("eingebaut")`) sind nur Sockets, die Namensauflösung sowie Lesen und Schreiben von Bytes mit Frist; Adressen, Zeilen, UTF-8 und die Klassen darüber sind Cres-Quelltext (V-13.10). `Duration` ist `cres.time.Duration` (R-13.47); `IOException` und `ArgumentException` sind die aus `cres.core`.

**R-13.70 (Schnittstelle).** `cres.net` enthält:

```
export class NetException : IOException { constructor(string message, string path); }
export class TimeoutException : NetException { constructor(string message, string path); }   // R-13.142

export class IpAddress {                     // Equatable<IpAddress>, Hashable
public:
    static own IpAddress? parse(string text);
    nodiscard bool isV4();
    nodiscard bool isLoopback();
    nodiscard string toString();
}

export class SocketAddress {                 // Equatable<SocketAddress>
public:
    static own SocketAddress of(own IpAddress address, i32 port);
    static own SocketAddress? parse(string text);
    ref IpAddress address();
    nodiscard i32 port();
    nodiscard string toString();
}

export class Dns {
public:
    static IpAddress[] resolve(string host);
}

export class TcpStream {
public:
    static own TcpStream connect(string host, i32 port);
    static own TcpStream? connectWithin(string host, i32 port, Duration timeout);
    own TcpReader? takeReader() mut;
    own TcpWriter? takeWriter() mut;
    nodiscard own SocketAddress localAddress();
    nodiscard own SocketAddress peerAddress();
    // die Member von TcpReader und TcpWriter, außerdem:
    void shutdownWrite() mut;
}

export class TcpReader {
public:
    nodiscard byte[] read(i64 max);
    nodiscard byte[]? readWithin(i64 max, Duration timeout);
    nodiscard string? readLine();
    nodiscard string? readLineWithin(Duration timeout);
    nodiscard string readAll();
    nodiscard bool atEnd();
    void setReadTimeout(Duration? timeout) mut;   // R-13.142
    nodiscard own Duration? readTimeout();
}

export class TcpWriter {
public:
    bool write(Slice<byte> data);
    bool writeText(string text);
    bool writeLine(string line);
}

export class TcpListener {
public:
    static own TcpListener bind(string host, i32 port);
    nodiscard own SocketAddress localAddress();
    own TcpStream accept();
    own TcpStream? acceptWithin(Duration timeout);
}

export class UdpSocket {
public:
    static const i64 MAX_DATAGRAM = 65507;
    static own UdpSocket bind(string host, i32 port);
    nodiscard own SocketAddress localAddress();
    void sendTo(SocketAddress target, Slice<byte> data);
    own Datagram receive();
    own Datagram? receiveWithin(Duration timeout);
}

export class Datagram {
public:
    byte[] data;
    SocketAddress sender;
    constructor(own byte[] data, own SocketAddress sender);
}
```

`TcpStream`, `TcpReader`, `TcpWriter`, `TcpListener` und `UdpSocket` lassen sich weder mit `new` erzeugen noch ableiten, `copy` ist ein Fehler, und es gibt sie nur als `own`-Werte. Sie sind übertragbar (R-16.7) und intern synchronisiert wie die Enden eines `Child` (R-13.62). Die Freigabe eines `TcpListener` oder `UdpSocket` schließt seinen Socket. `IpAddress` und `SocketAddress` entstehen nur über `parse`, `of`, `Dns::resolve` und die Methoden der Sockets; `new` ist ein Fehler.

**R-13.71 (Adressen).** `IpAddress::parse` nimmt IPv4 in Punktschreibweise an (vier Zahlen von 0 bis 255 ohne führende Nullen) und IPv6 in der Schreibweise von RFC 4291 (acht Gruppen aus einer bis vier Hex-Ziffern, höchstens ein `::`, wahlweise eine IPv4-Adresse in den letzten beiden Gruppen); alles andere, auch ein Zonenindex, liefert `null`. `toString()` liefert die kanonische Form: IPv4 wie gelesen, IPv6 nach RFC 5952 (Kleinbuchstaben, ohne führende Nullen, die längste Folge von mindestens zwei Nullgruppen als `::`, bei Gleichstand die erste, ohne eingebettete IPv4-Adresse) (V-13.59). `isV4()` ist wahr, wenn die Adresse zur Familie IPv4 gehört; `::ffff:1.2.3.4` gehört zu IPv6. `isLoopback()` ist wahr für `127.0.0.0/8` und `::1`. Zwei `IpAddress` sind gleich, wenn Familie und Bytes gleich sind, zwei `SocketAddress`, wenn Adresse und Port gleich sind. Einen leeren Rechnernamen, einen mit einem NUL-Zeichen und einen in eckigen Klammern (`[::1]` gehört nur in die Schreibweise mit Port) gibt es nicht; jede Methode, die einen Rechnernamen nimmt, wirft dafür eine `NetException` (R-13.78, ergänzt am 24.12.2026). `SocketAddress::of` verbindet eine Adresse mit einem Port von 0 bis 65535; ein Port außerhalb wirft hier und in jeder Funktion dieses Abschnitts, die einen Port nimmt, eine `ArgumentException`. `SocketAddress::parse` liest `1.2.3.4:80` und `[::1]:80`: eine Adresse, wie `IpAddress::parse` sie annimmt, IPv6 in eckigen Klammern und IPv4 ohne, dann `:` und einen Port von 0 bis 65535 aus Dezimalziffern ohne führende Null; alles andere liefert `null`. `toString()` schreibt diese Form. `Dns::resolve(host)` liefert die Adressen von `host` in der Reihenfolge des Systems ohne Doppelte; eine Adresse als Text liefert sich selbst. Ein Name ohne Adresse ist eine `NetException` mit `host` als Pfad.

**R-13.72 (Verbinden).** `TcpStream::connect(host, port)` löst `host` wie `Dns::resolve` auf und probiert die Adressen in dieser Reihenfolge, bis eine Verbindung steht; gelingt keine, wirft es eine `NetException` (R-13.78). `connectWithin` tut dasselbe, wartet aber insgesamt höchstens `timeout` und liefert `null`, wenn die Zeit beim Warten auf eine Adresse abgelaufen ist. `localAddress()` und `peerAddress()` liefern die Adressen beider Seiten der Verbindung, auch noch, nachdem die Gegenseite sie beendet oder abgebrochen hat (präzisiert am 24.12.2026) und wenn beide Enden herausgenommen und freigegeben sind.

**R-13.73 (Annehmen).** `TcpListener::bind(host, port)` bindet sich an die erste Adresse von `host`, an die das gelingt, und nimmt Verbindungen an; Port 0 wählt einen freien Port, den `localAddress()` nennt. Verbindungen warten in einer Warteschlange des Systems, bis `accept()` die nächste nimmt; `accept()` wartet, bis eine kommt, `acceptWithin(timeout)` liefert nach Ablauf `null`. Ein schon belegter Port ist eine `NetException`. Mit der Freigabe des `TcpListener` ist sein Port für ein neues `bind` frei, auch wenn es noch Verbindungen gibt, die er angenommen hat.

**R-13.74 (Enden).** `takeReader` und `takeWriter` liefern beim ersten Aufruf das Lese- bzw. Schreibende einer Verbindung als eigenen `own`-Wert, danach `null`, damit ein Thread lesen kann, während ein anderer schreibt (V-13.60). Solange ein `TcpStream` ein Ende behält, liest oder schreibt er selbst mit denselben Membern; nach `takeReader` sind seine lesenden Member, nach `takeWriter` seine schreibenden Member und `shutdownWrite` ein Programmfehler (`FailError`); zu den lesenden zählt auch `atEnd`, `flush()` tut dagegen immer nichts (R-13.137). Ein herausgenommenes Ende bleibt gültig, wenn sein `TcpStream` freigegeben ist. Die Freigabe eines `TcpWriter` oder eines `TcpStream`, der sein Schreibende noch hat, beendet die Schreibrichtung wie `shutdownWrite`; sind beide Enden freigegeben, ist die Verbindung geschlossen. Hat die Gegenseite noch etwas geschickt, das niemand gelesen hat, verwirft die Freigabe es: Sie beendet die Schreibrichtung, liest kurz mit, bis die Gegenseite ihr Ende meldet, bis 200 Millisekunden lang nichts mehr kommt oder längstens eine Sekunde lang, und schließt dann. Sonst bräche das System die Verbindung ab, und bei der Gegenseite ginge verloren, was sie noch nicht gelesen hat. Nach einem Programmfehler wartet die Freigabe nicht (ergänzt am 24.12.2026). Ein Ende ist nur über sein Objekt erreichbar: Die Standardbibliothek hat keinen Member, der eine Verbindung über eine Nummer anspricht, und aus einem Ende liest nur, wer es besitzt oder geliehen hat.

**R-13.75 (Schreiben).** `write(data)` sendet die Bytes von `data`, `writeText(text)` die UTF-8-Kodierung von `text`, `writeLine(line)` `line` und ein LF. Alle drei warten, bis alles dem System übergeben ist, puffern nicht und liefern `true`. Schreiben mehrere Threads, bleiben die Bytes jedes Aufrufs zusammen (ergänzt am 24.12.2026). Ist die Schreibrichtung beendet oder hat die Gegenseite die Verbindung geschlossen oder abgebrochen, liefern sie `false` statt einer Ausnahme; das Programm erhält kein Signal (V-13.61). Dass die Gegenseite geschlossen hat, erfährt das Programm erst vom System: Beim Lesen sieht es aus wie nach ihrem `shutdownWrite()`, und ein Schreiben kurz danach kann noch gelingen; seine Bytes gehen verloren. `shutdownWrite()` teilt der Gegenseite mit, dass nichts mehr folgt; sie liest dann bis zum Ende. Weiteres Schreiben mit `write`, `writeText` oder `writeLine` liefert `false`; `writeBytes` und `writeByte` werfen (R-13.137). Ist die Schreibrichtung schon beendet oder die Verbindung geschlossen oder abgebrochen, tut `shutdownWrite()` nichts (präzisiert am 1.1.2027).

**R-13.76 (Lesen).** `read(max)` wartet, bis mindestens ein Byte da ist, und liefert höchstens `max` Bytes; am Ende der Verbindung liefert es einen leeren Vektor. `max` unter 1 wirft eine `ArgumentException`. `readLine()` liest die nächste Zeile wie `TextReader.readLine()` (R-13.31) und liefert am Ende `null`; `readAll()` liest alles bis zum Ende. Zeilen und `readAll` werden als UTF-8 gelesen, ungültige Bytes durch U+FFFD ersetzt wie bei Prozessen (R-13.66). `readWithin` und `readLineWithin` warten höchstens `timeout` und liefern nach Ablauf `null`; eine bis dahin nicht vollständige Zeile bleibt im Leser. `atEnd()` wartet nicht: Es ist `true`, wenn ein Lesen das Ende der Verbindung schon gesehen hat und nichts Ungelesenes übrig ist (V-13.62). Eine von der Gegenseite abgebrochene Verbindung gilt als zu Ende. Bytes und Text dürfen abwechselnd gelesen werden; beide nehmen aus demselben Puffer.

**R-13.77 (UDP).** `UdpSocket::bind(host, port)` bindet sich an die erste Adresse von `host`, an die das gelingt; Port 0 wählt einen freien Port. `sendTo(target, data)` sendet `data` als ein Datagramm; mehr als `MAX_DATAGRAM` Bytes werfen eine `ArgumentException`, ein leeres Datagramm ist erlaubt. `receive()` wartet auf das nächste Datagramm und liefert es mit seinem Absender, `receiveWithin(timeout)` liefert nach Ablauf `null`. Dass ein gesendetes Datagramm niemanden erreicht hat, melden weder `sendTo` noch ein späteres `receive`. Ein Datagramm kommt ganz oder gar nicht an; Datagramme können verloren gehen, doppelt oder in anderer Reihenfolge ankommen, und Programme, deren Ausgabe davon abhängt, haben mehrere erlaubte Verhalten (V-16.8, V-13.63).

**R-13.78 (Fehler).** Scheitern Auflösung, Verbindung oder Bindung oder tritt ein unerwarteter Fehler des Systems auf, ist das eine `NetException`. Ihr `path` ist das Ziel: `host:port` beim Verbinden und Binden (`[host]:port`, wenn `host` ein `:` enthält), `host` allein nur bei `Dns::resolve`, `target.toString()` bei `sendTo`, `host:port` aus `bind` bei `accept` und `receive` (Port 0 bleibt 0) und die Adresse der Gegenseite bei einer angenommenen Verbindung; jeder spätere Fehler an einer Verbindung nennt dasselbe Ziel. Scheitert beim Verbinden oder Binden schon die Auflösung, bleibt es bei `host:port`, auch bei einem Rechnernamen, den es nicht gibt (`[::1]` mit Port 80 ergibt `[[::1]]:80`; präzisiert am 1.1.2027). Der Wortlaut von `message` ist nicht festgelegt (V-13.12). Schreiben auf eine geschlossene Verbindung mit `write`, `writeText` oder `writeLine` und Lesen einer abgebrochenen sind keine Fehler (R-13.75, R-13.76).

**R-13.79 (Netz und Threads).** Warten in `connect`, `accept`, beim Lesen, beim Schreiben und in `receive` zählt bei R-16.19 nicht als Warten, wie das Lesen von Eingabe (V-16.19). Jedes Warten außerhalb eines Destruktors oder `finally`-Blocks ist eine Abbruchstelle (R-16.6); innerhalb dauert es, bis es von selbst endet, und wer dort auf das Netz wartet, nimmt eine Zeitgrenze. Ein Thread, der auf das Netz wartet, wird kurz nach dem Scheitern eines anderen Threads abgebrochen. Eine Zeitgrenze misst die monotone Uhr wie bei Kanälen (R-16.32): null oder negativ prüft nur, was jetzt da ist. Lesen und Schreiben derselben Verbindung halten einander nicht auf. Lesen, Annehmen und Empfangen sind je Aufruf unteilbar, wie das Schreiben (R-13.75): Rufen mehrere Threads `read`, `readLine`, `readAll` oder ihre Formen mit Zeitgrenze an derselben Verbindung auf, kommt einer nach dem anderen an die Reihe, und eine Verbindung aus `accept` oder ein Datagramm mit seinem Absender bekommt genau einer; welcher zuerst an der Reihe ist, ist nicht festgelegt. Eine Hilfe aus `ByteReader` (R-13.129) ruft `readInto` mehrmals auf und ist nicht im Ganzen unteilbar. `readInto` und `shutdownWrite` sind `mut`-Methoden; mehrere Threads können sie an derselben Verbindung nicht zugleich rufen (R-16.12; präzisiert am 1.1.2027). Eine eigene Zeitgrenze umfasst das Warten auf die Reihe, die Lesegrenze (R-13.142) nicht. Die Auflösung eines Rechnernamens unterbricht der Abbruch nicht (R-16.6; ergänzt am 24.12.2026). Was ein anderes Programm sendet, ist mit diesem Programm nur über die Verbindung geordnet; Programme, deren Ausgabe vom zeitlichen Ablauf abhängt, haben mehrere erlaubte Verhalten (V-16.8).

**R-13.142 (Lesegrenze).** `setReadTimeout(timeout)` an `TcpStream` und `TcpReader` gibt dem Leseende der Verbindung eine Lesegrenze, `setReadTimeout(null)` hebt sie auf; `readTimeout()` liefert sie und `null`, wenn es keine gibt. Eine Verbindung entsteht ohne Lesegrenze. Die Grenze gilt für jedes Lesen ohne eigene Zeitangabe: `readInto` und damit alle Hilfen des Mixins `ByteReader` (R-13.129), `read`, `readLine` und `readAll`. Wartet ein solches Lesen länger als die Grenze auf Bytes der Gegenseite, wirft es eine `TimeoutException`, eine `NetException` mit dem Ziel der Verbindung als `path` (R-13.78). Die Grenze gilt je Warten, nicht für den ganzen Aufruf: `readAll`, `readFully` und `copyTo` dürfen insgesamt beliebig lange dauern, solange die Gegenseite vor Ablauf der Grenze weiter liefert. Nach der Ausnahme aus `readInto`, `read`, `readLine` oder `readAll` ist kein Byte verloren (für die Hilfen des Mixins gilt R-13.145), die Verbindung bleibt benutzbar, und das nächste Lesen setzt fort: Eine bis dahin unvollständige Zeile bleibt im Leser wie bei `readLineWithin` (R-13.76), und was `readAll` bis dahin gelesen hat, liefert das nächste Lesen mit. `readWithin` und `readLineWithin` behalten ihre eigene Zeit und liefern nach Ablauf `null`, auch wenn eine Lesegrenze gesetzt ist; `atEnd()` wartet nicht. Die Grenze gehört zum Leseende: `takeReader()` nimmt sie mit, und danach sind `setReadTimeout` und `readTimeout` am `TcpStream` ein Programmfehler wie seine lesenden Member (R-13.74). Über TLS (Abschnitt 26) gilt sie für die entschlüsselten Bytes: Läuft sie mitten in einem Datensatz ab, behält die Sitzung den angefangenen Datensatz und setzt beim nächsten Lesen fort; ob Bytes eines noch unvollständigen Datensatzes das Warten neu beginnen lassen, ist nicht festgelegt. Der Handshake hat weiter die Zeit von `connectWithin`. Eine Dauer von null oder darunter wirft eine `ArgumentException`. Das Warten bleibt eine Abbruchstelle und misst die monotone Uhr (R-13.79). Prozesse, Dateien und die Konsole haben keine Lesegrenze, und für das Schreiben gibt es keine (V-13.93).

## 26. cres.tls: verschlüsselte Verbindungen (Ausbau)

Dieser Abschnitt legt TLS über TCP fest (Meilenstein M18). Eine verschlüsselte Verbindung ist ein `TcpStream` aus `cres.net` (V-13.64): Lesen, Schreiben, die Enden, `shutdownWrite` und die Zeitgrenzen aus Abschnitt 25 bleiben gleich. Eingebaut sind nur Handshake, Prüfung sowie Ver- und Entschlüsseln; die Laufzeit nimmt unter Windows SChannel, unter Linux und macOS OpenSSL 3 (V-13.65). `crescc` lädt `libssl.so.3` erst, wenn ein Programm TLS benutzt, sodass das Bauen aus dem Startpunkt weiter nur einen C-Compiler braucht.

**R-13.80 (Schnittstelle).** `cres.tls` enthält:

```
export class TlsException : NetException { constructor(string message, string path); }

export class TlsConfig {
public:
    static own TlsConfig client();
    static own TlsConfig server(string certPem, string keyPem);
    void trust(string pem) mut;
    bool isServer();
}

export class Tls {
public:
    static own TcpStream connect(string host, i32 port, TlsConfig config);
    static own TcpStream? connectWithin(string host, i32 port, TlsConfig config, Duration timeout);
}

export class TlsListener {
public:
    static own TlsListener bind(string host, i32 port, TlsConfig config);
    nodiscard own SocketAddress localAddress();
    own TcpStream accept();
    own TcpStream? acceptWithin(Duration timeout);
}
```

`TlsListener` kann nicht mit `new` angelegt oder abgeleitet werden, `copy` ist ein Fehler, und es gibt ihn nur als `own`-Wert; er ist übertragbar und intern synchronisiert wie `TcpListener` (R-13.70). Seine Freigabe schließt seinen Socket. Ein `TlsConfig` entsteht nur mit `client` und `server`; `new` ist ein Fehler. Es ist übertragbar (R-16.7); mehrere Threads dürfen es zugleich leihen und damit verbinden.

**R-13.81 (Einstellungen).** `TlsConfig::client()` prüft gegen den Zertifikatsspeicher des Systems. `trust(pem)` nimmt weitere Zertifizierungsstellen als PEM-Text hinzu; die Prüfung gegen den Speicher des Systems gilt weiter, und abschalten lässt sich die Prüfung nicht (V-13.66). Vertrauenswürdig macht dabei nur ein Zertifikat, das sich selbst unterschreibt, auch das des Servers, wenn es das tut; eines, das eine andere Stelle unterschrieben hat, genügt nicht. Ein Block reicht von `-----BEGIN …-----` bis zum nächsten `-----END …-----`; fehlt das Ende, ist es kein Block. Text neben den Blöcken wird übergangen; ein Block, den das System nicht als Zertifikat lesen kann, wirft beim Verbinden eine `TlsException` (ergänzt am 24.12.2026). Jedes System liest einen Block nach RFC 7468, mit den Marken in eigenen Zeilen und ohne Einrückung; andere Schreibweisen liest nicht jedes. `TlsConfig::server(certPem, keyPem)` nimmt Zertifikatskette und privaten Schlüssel (PKCS #8, `-----BEGIN PRIVATE KEY-----`) als PEM-Text. Das eigene Zertifikat steht zuerst; die übrigen schickt der Server als Kette mit (präzisiert am 24.12.2026). Vom Schlüssel gilt der erste Block `PRIVATE KEY`. Text ohne Block `CERTIFICATE` (bei `server` und bei `trust`), ein Schlüssel ohne Block `PRIVATE KEY` und `trust` auf einer Server-Einstellung werfen eine `ArgumentException`. Den privaten Schlüssel gibt ein `TlsConfig` nicht wieder heraus (präzisiert am 24.12.2026).

**R-13.82 (Verbinden).** `Tls::connect(host, port, config)` verbindet wie `TcpStream::connect` (R-13.72) und führt den Handshake mit TLS 1.3 oder, wenn die Gegenseite oder das System nur das kann, mit TLS 1.2 (unter Windows gibt es TLS 1.3 ab Windows 11 und Windows Server 2022; präzisiert am 24.12.2026); `host` dient als Servername (SNI), außer es ist eine IP-Adresse, wie `IpAddress::parse` sie annimmt; `host` wird dafür und für den Vergleich mit dem Zertifikat nicht verändert, auch nicht ein Punkt am Ende. Eine neue Aushandlung in TLS 1.2 lehnen beide Rollen ab, und ein Server gibt keine Sitzungskarten aus (Festlegung vom 24.12.2026). Der Client prüft die Kette bis zu einer vertrauten Zertifizierungsstelle, die Gültigkeitsdauer, die Verwendung zur Serverauthentifizierung und dass das Zertifikat `host` nennt (einen DNS-Namen oder, für eine Adresse, einen IP-Eintrag). Scheitert eine dieser Prüfungen, wirft er eine `TlsException`; er prüft, bevor er den Handshake abschließt, sodass dieser auch beim Server scheitert (präzisiert am 24.12.2026). `connectWithin` wartet höchstens `timeout` auf Verbindung und Handshake zusammen und liefert nach Ablauf `null`. Eine Server-Einstellung wirft eine `ArgumentException`.

**R-13.83 (Lauschen).** `TlsListener::bind(host, port, config)` bindet wie `TcpListener::bind` (R-13.73) und verlangt eine Server-Einstellung (sonst `ArgumentException`); ein Schlüssel, der nicht zum Zertifikat gehört, oder ein Zertifikat oder Schlüssel, den das System nicht lesen kann, wirft eine `TlsException`. `accept()` und `acceptWithin(timeout)` nehmen die nächste Verbindung an und führen dort den Handshake (mit TLS 1.3 oder 1.2 wie in R-13.82; ein Client, der nur Älteres kann, scheitert); eine Verbindung, deren Handshake scheitert oder nicht binnen 10 Sekunden fertig wird, wird geschlossen und übergangen, und der Aufruf wartet auf die nächste. `acceptWithin` liefert `null`, wenn `timeout` abläuft, auch mitten in einem Handshake; der läuft beim nächsten Aufruf weiter, auch bei einem `timeout` von null oder darunter: Dann tut der Aufruf nur, was ohne Warten geht. Die 10 Sekunden beginnen, wenn ein Aufruf die Verbindung annimmt, und laufen auch, während niemand `accept` ruft; was bis zum nächsten Aufruf angekommen ist, zählt noch. Mehrere Handshakes laufen nebeneinander: Ein Client, der schweigt, hält die anderen nicht auf (ergänzt am 24.12.2026). Ein Client, der das Zertifikat erst nach dem Handshake verwirft, erscheint dem Server als Verbindung, die ohne Daten endet.

**R-13.84 (Die Verbindung).** Lesen und Schreiben ver- und entschlüsseln unsichtbar; alles aus R-13.74 bis R-13.76 und R-13.79 gilt. `shutdownWrite()` und die Freigabe des Schreibendes senden `close_notify` und beenden dann die Schreibrichtung der TCP-Verbindung; die Gegenseite liest bis zum Ende und kann noch antworten (geändert am 24.12.2026). Ein Client, der über TLS 1.3 verbunden ist und seit dem Handshake noch nichts gelesen hat, wartet bei der Freigabe so kurz wie in R-13.74: Ein Server kann nach dem Handshake noch eigene Nachrichten schicken (ergänzt am 24.12.2026). Das Ende der Verbindung ohne `close_notify` gilt wie in R-13.76 als ihr Ende, auch mitten in einem Datensatz; abgeschnittene Daten muss das Protokoll darüber selbst erkennen (HTTP über `Content-Length`).

**R-13.85 (Fehler).** Ein gescheiterter Handshake beim Verbinden (beim Annehmen gilt R-13.83), eine gescheiterte Prüfung und ein beschädigter Datensatz werfen eine `TlsException`; sie ist eine `NetException`, sodass Code, der Netzfehler behandelt, auch diese behandelt. Mit TLS 1.3 kann `connect` schon zurückgekehrt sein, wenn der Handshake beim Server scheitert; dann endet die Verbindung ohne Daten, oder das Lesen wirft die `TlsException`. Beschädigt ist ein Datensatz, der ganz angekommen ist und sich nicht entschlüsseln lässt. Fehlt die TLS-Bibliothek des Systems, werfen `Tls::connect`, `Tls::connectWithin` und `TlsListener::bind` ebenfalls eine `TlsException`. Was vor einem beschädigten Datensatz richtig angekommen ist, liefert das Lesen noch; erst danach wirft es (präzisiert am 24.12.2026). Ihr `path` ist das Ziel wie in R-13.78; der Wortlaut von `message` ist nicht festgelegt (V-13.12), nennt aber den Grund, etwa ein nicht vertrautes Zertifikat oder einen falschen Rechnernamen.

## 27. cres.http: ausgelagert (früher HTTP/1.1)

Bis zum 8.12.2026 legte dieser Abschnitt `cres.http` fest, einen Client und kleinen Server für HTTP/1.1 (Meilenstein M18, Regeln R-13.86 bis R-13.93). Das Paket ist jetzt die externe Bibliothek `creslib.http` (V-13.84); ihre README führt die Regeln als H-1 bis H-8. Die Regelnummern R-13.86 bis R-13.93 werden nicht wieder vergeben.

## 28. cres.native: an den Prüfungen vorbei (Ausbau)

`cres.native` gehört auf die C-Seite der Sicherheitsgrenze (R-15.18): Nur ein Projekt mit `native: true` kann es benutzen. Der Interpreter in `crescc` ist damit geschrieben. Ein übersetztes Programm kann es ganz benutzen. In einem Programm, das `cresi` oder `cresc` ausführt, lassen sich `Parcel`, `Dyn`, `NativeLibrary` und `Native::callDepth` benutzen; die übrigen Methoden von `Native` enden dort mit einem Programmfehler (`NativeError`).

**R-13.94 (Parcel).** Ein `Parcel<T>` trägt einen Wert beliebigen Typs über eine Threadgrenze:

```
export class Parcel<T> {
public:
    static own Parcel<T> wrap(own T value);
    own T open() mut;
}
```

Ein `Parcel<T>` ist übertragbar, was immer `T` ist (R-16.7 sieht auf die Felder der Klasse, und der Inhalt ist kein Feld). `wrap` übernimmt den Wert, `open` gibt ihn einmal heraus; ein leeres Parcel zu öffnen ist ein Programmfehler (`NativeError`), welchen Wert es auch enthielt (präzisiert am 24.12.2026). Wer ein Parcel benutzt, sorgt selbst dafür, dass nie zwei Threads zugleich seinen Inhalt benutzen: Die Zähler von `shared`-Objekten sind nicht atomar, schon das Kopieren oder Freigeben eines Verweises in zwei Threads zugleich ist deshalb undefiniert (R-15.16).

**R-13.95 (Native und Dyn).** `Native` bietet, was der Interpreter von der Laufzeit braucht:

```
export class Native {
public:
    static void callDepth(i64 depth);
    static own Dyn invoke(string name, string selfClass, i64 selfId, Dyn[] args);
    static own Dyn invokeStoppable(string name, string selfClass, i64 selfId, Dyn[] args);
    static void stopWaits();
    static void turnStart();
    static void turnTake();
    static void turnGive();
    static void turnWait(i64 key, i64 nanos);
    static void turnWake(i64 key);
    static void exit(i32 code);
    static own Dyn describe(Exception e);
    static i64 libOpen(string lib, string file, string[] dirs);
    static string lastError();
    static i64 libSymbol(i64 library, string name);
    static own Dyn callC(i64 address, string ret, Dyn[] args);
    static own Dyn callCb<S>(i64 address, string ret, Dyn[] args, mut S state, Func<mut S, i64, Dyn[], Dyn> handler);
}
```

`callDepth(n)` erlaubt dem Programm `n` verschachtelte Aufrufe statt der Grenze aus R-12.10 (nie weniger als diese Grenze); der Stapel des Betriebssystems begrenzt sie weiter. `invoke` ruft eine eingebaute Methode der Standardbibliothek über ihren vollen Namen auf, etwa `"cres.net.Sockets.resolve"`, für einen Empfänger, den seine Klasse und die Nummer in seinem ersten Feld beschreiben; ein Ergebnisobjekt kommt in Klassenname und Felder zerlegt zurück, ohne dass sein Destruktor gelaufen ist. `invokeStoppable` ruft ebenso auf; wartet die Methode auf einen Prozess oder das Netz, endet das Warten nach `stopWaits()`, und das Ergebnis hat `kind == Dyn::STOPPED`. `stopWaits` gilt auch für jedes spätere Warten in `invokeStoppable`, in jedem Thread, bis `turnStart` gerufen wird; ein gewöhnlicher Aufruf wie `child.wait()` wartet weiter (R-13.67). Mit der Reihe läuft von mehreren Threads immer nur einer: `turnStart` macht den aufrufenden Thread zum ersten, `turnTake` stellt ihn an und wartet, `turnGive` gibt die Reihe ab. `turnWait(key, nanos)` gibt sie ab und nimmt sie wieder, sobald ein anderer Thread `turnWake(key)` ruft oder `nanos` Nanosekunden vergangen sind (negativ: ohne Grenze). `exit(code)` beendet den Prozess sofort, ohne auf andere Threads zu warten oder aufzuräumen; geschrieben ist dann, was das Programm ausgegeben hat, und seine Kindprozesse enden (ergänzt am 24.12.2026). `describe` zerlegt eine Exception auf dieselbe Weise. `libOpen` lädt eine C-Bibliothek, zuerst aus den Ordnern `dirs`, dann über die Suche des Systems (R-15.4), und liefert 0, wenn das nicht gelingt (`lastError` hat die Meldung); `libSymbol` liefert die Adresse eines Symbols oder 0. `callC` ruft die C-Funktion an einer Adresse mit Ganzzahlen, `bool`, `byte`, `f32`, `f64`, Strings, Vektoren von `byte` und Zeigern auf und liefert einen Vektor aus dem Ergebnis und den Bytes jedes Vektor-Arguments nach dem Aufruf; die Signatur prüft niemand. `callC` übergibt höchstens 24 Argumente (R-15.29). `callCb` ruft wie `callC` auf und erlaubt der C-Funktion Rückrufe (R-15.24 bis R-15.28): Ein Argument mit `kind == Dyn::CALLBACK` wird in C zu Funktionszeiger und Kontext, mit `f != 0` auch zu `release`; `i` ist eine Nummer, die der Aufrufer vergibt, `s` die Signatur `"ERGEBNIS;PARAMETER,…"` aus den Namen der Grundtypen, `str`, `strn` (`string?`), `bytes` und `void`. Ruft C den Rückruf, läuft `handler` mit `state`, der Nummer und den Argumenten und liefert das Ergebnis; für `release` erhält er `-(Nummer + 1)` und keine Argumente. `handler` darf keine Exception werfen. Ein `Dyn` ist ein Wert ohne statischen Typ: `kind` (Konstanten `Dyn::NULL` bis `Dyn::STOPPED`), `i`, `f`, `s` und `items`. Es ist übertragbar, solange keine Unterklasse im Programm dagegen spricht (R-16.7).

**R-13.97 (NativeLibrary).** `NativeLibrary` in `cres.native` fragt nach einer optionalen C-Bibliothek des Programms (R-15.22):

```
export class NativeLibrary {
public:
    static bool isAvailable(string name);
    static string? problem(string name);
    static string? file(string name);
}
```

`name` ist der Name aus `extern("…")` einer Bibliothek, die in `nativeLibraries` mit `optional: true` steht. Jede der drei Methoden lädt die Bibliothek, wenn das Programm das noch nicht versucht hat. `isAvailable` liefert, ob sie geladen ist und jedes deklarierte Symbol gefunden wurde. `problem` liefert sonst die Meldung (die Bibliothek fehlt, oder welches Symbol fehlt) und `null`, wenn sie verfügbar ist. `file` liefert die geladene Datei und `null`, wenn sie nicht verfügbar ist. Beschreiben mehrere Projekte eine optionale Bibliothek dieses Namens (R-15.19), ist er verfügbar, wenn jede von ihnen es ist. `file` nennt dann die Datei der ersten, `problem` sonst die Meldung der ersten, die nicht verfügbar ist; dabei kommen die Abhängigkeiten eines Projekts vor ihm selbst (ergänzt am 25.12.2026). Ein Name, der keine optionale Bibliothek des Programms nennt, ist ein Programmfehler (`NativeError`), auch wenn ein Eintrag in `nativeLibraries` ihn nennt, aber keine `extern`-Deklaration. Wie alles in `cres.native` verlangt die Klasse `native: true` (R-15.18).

## 29. Grundfunktionen (Ausbau)

Dieser Abschnitt ergänzt die Typen der Abschnitte 3 bis 7, 11, 12 und 23 um Grundfunktionen (Meilenstein M36, V-13.68 bis V-13.79). Eingebaut ist, was sich in Cres nicht oder nicht mit der richtigen Laufzeit ausdrücken lässt; alles andere ist Cres-Quelltext in den genannten Klassen (V-13.68). Es kommen nur Methoden und Überladungen hinzu; bestehende Programme bleiben gültig, es sei denn, eine von `StringBuilder`, `Map` oder `Set` abgeleitete Klasse hat schon eine gleichnamige Methode mit denselben Parametern (R-7.13; präzisiert am 1.1.2027).

**R-13.98 (string, StringView, StringBuilder).** `string` erhält:

| Methode | Ergebnis | Bedeutung |
|---|---|---|
| `lastIndexOf(string part)` | `i64?` | Stelle des letzten Vorkommens von `part`, `null`, wenn es keines gibt; der leere Text wird bei `length` gefunden |
| `lastIndexOf(string part, i64 start)` | `i64?` | Das letzte Vorkommen, das bei oder vor `start` beginnt; `start` außerhalb von `0..length` ist ein `IndexError` |
| `trimStart()`, `trimEnd()` | `string` | Wie `trim()`, aber nur am Anfang bzw. nur am Ende |
| `isEmpty()` | `bool` | `length == 0` |
| `chars()` | `char[]` | Die Zeichen als neuer Vektor |
| `equalsIgnoreCase(string other)` | `bool` | Gleich nach `char.toLower()` jedes Zeichens (R-13.12) |
| `compareIgnoreCase(string other)` | `i32` | −1, 0 oder 1 nach den Zeichen nach `toLower()`; ein Anfangsstück ist kleiner |

Stellen zählen Zeichen wie überall in `string`. `equalsIgnoreCase` und `compareIgnoreCase` verwenden die einfache Abbildung je Zeichen, ohne Sprachregeln und ohne Normalisierung (V-13.70). `StringView` erhält `isEmpty()`, `contains(string part)`, `indexOf(string part, i64 start)`, `lastIndexOf(string part)` und `trimStart()`; Stellen zählen vom Anfang der Sicht, und `start` außerhalb von `0..length` ist ein `IndexError`. `StringBuilder` erhält `isEmpty()`, `appendInt(i64 n)` und `appendFloat(f64 x)` (der Text von `toString()`) sowie `truncate(i64 length) mut`, das die ersten `length` Zeichen behält; `length` außerhalb von `0..length()` ist ein `IndexError` (V-13.71).

**R-13.99 (Vektoren).** `T[]` erhält:

| Methode | Ergebnis | Bedeutung |
|---|---|---|
| `isEmpty()` | `bool` | `length == 0` |
| `lastIndexOf(T x)` | `i64?` | Stelle des letzten Elements, das gleich `x` ist; verlangt `Equatable` wie `indexOf` (R-13.16) |
| `append(own T[] other) mut` | `void` | Verschiebt alle Elemente von `other` in ihrer Reihenfolge ans Ende; geht für jeden Elementtyp |
| `reserve(i64 capacity) mut` | `void` | Schafft Platz für `capacity` Elemente; keine sichtbare Wirkung außer Laufzeit und Speicher. Mehr, als der Rechner hergibt, bleibt ohne Wirkung und ist kein Speichermangel (R-12.10; präzisiert am 24.12.2026). Ein negatives `capacity` wirft eine `ArgumentException` |
| `swap(i64 i, i64 j) mut` | `void` | Tauscht die Elemente an `i` und `j`; gleiche Stellen sind erlaubt, eine Stelle außerhalb des Vektors ist ein `IndexError` |

Ein Abschnitt eines Vektors wird mit der Bereichssyntax `v[a..b]` aus Kapitel 4 geschrieben; eine Methode `slice` gibt es nicht (V-13.72).

**R-13.100 (Elemente kopieren; Vectors).** `addAll(Slice<T> other) mut` an `T[]` hängt Kopien der Elemente von `other` an. Es verlangt einen kopierbaren Elementtyp (R-5.26), etwa Grundwerte, `string` und `shared`-Elemente. Ließen sich die Elemente nur verschieben (eine eigene Klasse, ein Vektor davon), ist der Aufruf ein Fehler nach R-7.26; für sie gibt es `append` (V-13.69). `addAll` verhält sich, als wäre es mit `where T : Copyable` deklariert (R-7.30); `Map.keys`, `Map.values`, `Set.toVector` und `Set.addAll` sind so deklariert (R-13.105). Die Bedingung ist damit keine Sonderliste der Bibliothek, sondern folgt aus R-7.26 (seit M38). `other` darf kein Abschnitt des Empfängers sein (R-5.10). `cres.collections.Vectors` erhält `minIndex` und `maxIndex` (`i64?`, verlangen `Comparable`, `null` für einen leeren Abschnitt, bei Gleichstand die kleinste Stelle), `sumInt(Slice<i64>)` (Überlauf nach R-4.14) und `sumFloat(Slice<f64>)` (Addition von links nach rechts; 0 für einen leeren Abschnitt). `Vectors::reverse` und `Random.shuffle` verwenden `swap`; ihre Ergebnisse bleiben gleich, und `shuffle` braucht Zeit proportional zur Länge (V-13.73, V-13.74).

**R-13.101 (Zahlen, char, Fmt, Math).** `f32` und `f64` erhalten `isNaN()`, `isInfinite()` und `isFinite()` sowie die Konstanten `NAN`, `INFINITY`, `NEGATIVE_INFINITY` und `EPSILON` (der Abstand von 1 zum nächstgrößeren Wert). Jeder Ganzzahltyp `N` erhält:

| Element | Ergebnis | Bedeutung |
|---|---|---|
| `N::parse(string s, i32 radix)` | `N` | Wie `parse(s)` zur Basis `radix`; Ziffern über 9 sind Buchstaben in beliebiger Schreibung, kein Präfix; wirft `FormatException` |
| `N::tryParse(string s, i32 radix)` | `N?` | Wie `parse`, `null` statt der Exception |
| `toString(i32 radix)` | `string` | Der Wert zur Basis `radix` mit Kleinbuchstaben, ein `-` vor negativen Werten, kein Präfix |
| `popCount()`, `leadingZeros()`, `trailingZeros()` | `i32` | Gesetzte Bits, Nullbits über dem höchsten und unter dem niedrigsten gesetzten Bit, in der Breite des Typs; für 0 liefern die beiden letzten die Breite |
| `sign()` | `N` | −1, 0 oder 1 |

`radix` liegt zwischen 2 und 36; jeder andere Wert wirft eine `ArgumentException` (V-13.76). `char` erhält `digitValue(i32 radix)` (`i32?`): der Wert des Zeichens als Ziffer zur Basis `radix`, `null`, wenn es keine ist. `Fmt::padLeft` und `Fmt::padRight` erhalten eine Überladung mit einem dritten Parameter `char fill`. `Math` erhält `powInt(i64 x, i64 exponent)` (Überlauf nach R-4.14; `powInt(0, 0)` ist 1; ein negativer Exponent ist ein `FailError`) und `gcd(i64 a, i64 b)` (V-13.77): Das Ergebnis ist nie negativ, wenn es in `i64` passt, und `gcd(0, 0)` ist 0. Nur 2⁶³ passt nicht, bei `gcd(i64::MIN, 0)`, `gcd(0, i64::MIN)` und `gcd(i64::MIN, i64::MIN)`. Das ist ein Überlauf wie bei `abs` (R-4.14): im Debugmodus ein `OverflowError`, im Releasemodus ist das Ergebnis −2⁶³ (präzisiert am 28.12.2026). Für `parse(s, radix)` gelten die Vorzeichenregeln von `parse(s)`.

**R-13.102 (Map und Set).** `Map` und `Set` erhalten `isEmpty()` (V-13.75).

**R-13.103 (Umgebung und Dateien).** `cres.env.Env` erhält:

| Methode | Ergebnis | Bedeutung |
|---|---|---|
| `currentDir()` | `string` | Das Arbeitsverzeichnis, absolut und mit `/` |
| `tempDir()` | `string` | Das Verzeichnis für temporäre Dateien, absolut: `TEMP` oder `TMP` unter Windows, sonst `TMPDIR`; ohne die Variable `C:/Windows/Temp` bzw. `/tmp` |
| `set(string name, string value)` | `void` | Setzt eine Variable des laufenden Prozesses |
| `unset(string name)` | `void` | Entfernt sie; eine fehlende Variable ist kein Fehler |
| `vars()` | `Map<string, string>` | Alle Variablen, nach Namen sortiert (V-13.2) |

`set` und `unset` wirken auf den laufenden Prozess und auf danach gestartete Kindprozesse. Ein leerer Name und ein Name mit `=` oder einem NUL-Zeichen werfen eine `ArgumentException`. Die Laufzeit führt `set`, `unset`, `get` und `vars` unter einer Sperre aus; C-Bibliotheken, die die Umgebung selbst lesen, bleiben außerhalb (V-13.78). Windows unterscheidet bei Namen von Variablen keine Groß- und Kleinschreibung: `get`, `set` und `unset` finden dort eine Variable in jeder Schreibweise, und eine vorhandene behält bei `set` ihre. Die `Map` aus `vars()` enthält diese Schreibweise und unterscheidet sie von anderen. Unter Linux und macOS sind es verschiedene Variablen (ergänzt am 24.12.2026). `File` erhält `static string readText(string path)` und `static byte[] readBytes(string path)`, die eine ganze Datei lesen wie `open` mit anschließendem `readAllText` bzw. `readAllBytes`. `Dir` erhält `static void remove(string path)`: Es entfernt genau ein leeres Verzeichnis; ein Verzeichnis mit Inhalt, eine Datei, ein Verweis, auch mit einem Trenner dahinter, und ein fehlender Pfad werfen eine `IOException`. `Path` erhält `stem(p)` (der Dateiname ohne seine Endung: `b.tar` für `a/b.tar.gz`) und `isAbsolute(p)`, das rein textuell und auf jedem System gleich arbeitet: `/x`, `//server/share` und `C:/x` (auch mit Rückstrichen) sind absolut, `x`, `./x`, `C:x` und der leere Pfad nicht.

**R-13.104 (Iter).** `Iter` bleibt bei `shared`-Elementen und sofortiger Auswertung (R-13.42). Eine Signatur über kopierbare Elemente (`Slice<T>` mit `T : Copyable`, R-7.29) wurde in M38 geprüft und verworfen: Bestehende Aufrufe leiteten andere Typen ab (`string[]` statt `shared string[]`, `Map<K, T[]>` statt `Map<K, shared T[]>`). `map` und `flatMap` erhalten einen zweiten Typparameter für das Ergebnis:

```cres
static shared U[] map<T, U>(Slice<shared T> source, Func<shared T, shared U> f)
static shared U[] flatMap<T, U>(Slice<shared T> source, Func<shared T, shared U[]> f)
```

Neu sind:

| Methode | Ergebnis | Bedeutung |
|---|---|---|
| `skip(source, n)` | `shared T[]` | Alles nach den ersten `n` Elementen; `n` unter 0 zählt als 0 |
| `takeWhile(source, p)`, `skipWhile(source, p)` | `shared T[]` | Die Elemente bis zum bzw. ab dem ersten, für das `p` `false` liefert |
| `sumInt(source, f)`, `sumFloat(source, f)` | `i64`, `f64` | Die Summe von `f` über die Elemente, von links nach rechts |
| `minBy(source, key)`, `maxBy(source, key)` | `shared T?` | Das Element mit dem kleinsten bzw. größten Schlüssel (`Comparable`); bei Gleichstand das erste, `null` für eine leere Quelle |
| `sortedBy(source, cmp)` | `shared T[]` | Ein neuer Vektor, nach `cmp` sortiert wie mit `sortBy` (R-13.16); die Quelle bleibt |
| `groupBy(source, key)` | `Map<K, shared T[]>` | Die Elemente nach Schlüssel; Schlüssel in der Reihenfolge ihres ersten Auftretens, Elemente in ihrer Reihenfolge |

(V-13.79)

**R-13.105 (Schlüssel, Werte und Elemente als Vektor).** `Map<K, V>` und `Set<T>` erhalten:

| Methode | Ergebnis | Bedeutung |
|---|---|---|
| `Map.keys()` | `K[]` | Kopien der Schlüssel als neuer Vektor, in der Reihenfolge des Einfügens (R-13.17) |
| `Map.values()` | `V[]` | Kopien der Werte in derselben Reihenfolge |
| `Set.toVector()` | `T[]` | Kopien der Elemente in der Reihenfolge des Einfügens |
| `Set.addAll(Slice<T> other) mut` | `void` | Nimmt Kopien der Elemente von `other` auf, die noch fehlen, in ihrer Reihenfolge |

Die Ergebnisse sind unabhängig von der Sammlung: Ändert man den Vektor, bleibt die Sammlung, wie sie ist. Die Methoden sind eingebaut und mit einer `where`-Klausel deklariert (R-7.30): `K[] keys() where K : Copyable`, `V[] values() where V : Copyable`, `T[] toVector() where T : Copyable` und `void addAll(Slice<T> other) mut where T : Copyable`. Für andere Typen ist der Aufruf ein Fehler nach R-7.26, ebenso in einem generischen Rumpf, dessen Typ-Parameter `Copyable` nicht trägt (R-7.29), weder von der Klasse noch aus einer eigenen `where`-Klausel. Eine generische Klasse kann dieselbe Bedingung für ihre eigenen Methoden stellen (V-13.80).

**R-13.106 (Abschnitte und feste Arrays).** `Slice<T>` und `T[N]` erhalten `isEmpty()` und `lastIndexOf(T x)` mit der Bedeutung aus R-13.99; `lastIndexOf` verlangt `Equatable` (R-13.16), und die Stelle zählt vom Anfang des Abschnitts (V-13.81).

**R-13.107 (Umgebung und Zeichensatz).** Namen und Werte von Umgebungsvariablen sind auf jedem System beliebiger Text ohne NUL-Zeichen; `Env::set`, `get`, `unset` und `vars` erhalten ihn unverändert, und ein danach gestarteter Kindprozess liest ihn. Unter Windows arbeitet `Env` dafür mit den Breitzeichenfunktionen des Systems. C-Bibliotheken, die `getenv` rufen, sehen dort weiterhin die Sicht in der ANSI-Codeseite; Zeichen außerhalb davon kommen bei ihnen nicht an (V-13.82). Unter Windows haben Name und Wert höchstens je 32.767 UTF-16-Einheiten; darüber wirft `set` eine `ArgumentException`. Eine Variable, die es so nicht geben kann (ein zu langer Name oder einer mit NUL-Zeichen), ist für `get` eine fehlende. Hat ein anderes Programm einen Wert gesetzt, der kein Text ist, enthält er U+FFFD, wo er keiner ist; eine Variable, deren Name keiner ist, fehlt in `vars()` (ergänzt am 24.12.2026).

**R-13.108 (Zahlen anhängen).** `StringBuilder.appendInt` und `appendFloat` sind eingebaut und hängen genau den Text von `toString()` an, ohne einen Zwischenstring anzulegen (V-13.83).

## 30. Ketten: verzögerte Iteration (Ausbau)

Eine Kette führt die Elemente einer Quelle einzeln durch eine Folge von Stufen und endet in einer Endoperation oder einer `for`-Schleife. Sie legt keinen Zwischenvektor und kein Iterator-Objekt an: Der Compiler verschmilzt die ganze Kette zu einer Schleife über die Quelle. Eine Kette ist deshalb kein Wert; sie besteht nur innerhalb des Ausdrucks oder der Schleife, die sie benutzt.

```
i64 total = orders.seq().filter((Order o) => o.open).map((Order o) => o.amount).sum();
string names = users.seq().take(3).map((User u) => u.name).join(", ");
for (i64 i : Seq::range(0, 100, 7).skip(1)) { print(i.toString()); }
```

**R-13.109 (Ketten).** Eine Kette beginnt mit `seq()` ohne Argumente auf einer Quelle, mit `seqFrom(k)` auf einer Quelle mit `SortedIterable` (R-13.122) oder mit `Seq::range(i64 from, i64 to)` oder `Seq::range(from, to, step)` (`Seq` aus `cres.core`, ausgeschrieben auch `cres.core.Seq::range`). Quelle ist alles, was `for` ohne `mut` durchlaufen kann (R-13.10): Vektoren, Abschnitte, feste Arrays, `Map` (Einträge), `Set`, `string` (Zeichen) und Klassen mit `Iterable<T, C>`. Das gilt vor jeder Stufe und auch für ein Feld, ein Element, einen Abschnitt oder ein Ergebnis `ref T` unter einem Zwischenwert oder einer Auswahl (`new Store().items.seq()`, `(b ? x : y).items.seq()`; präzisiert am 24.12.2026). Eine Kette ist kein Wert: Sie darf nur Empfänger einer Stufe (R-13.111) oder Endoperation (R-13.112), Quelle von `for` (R-13.113), Argument von `concat` oder `zip` und Rumpf des Lambdas von `flatMap` sein (R-13.114, R-13.117; präzisiert am 1.1.2027). Jede andere Verwendung eines Kettenanfangs ist ein Fehler, darunter Speichern, Übergeben, Zurückgeben, `var` und `?:`. Ob ein Aufruf eine Kette beginnt, entscheiden die Namensauflösung und der statische Typ, nicht die Form des Textes: `x.seq()` beginnt genau dann eine Kette, wenn der statische Typ von `x` keine eigene Methode `seq` ohne Parameter hat (deklariert oder geerbt, R-7.13; bei einem Typ-Parameter aus seinen Schranken) und kein Feld `seq` mit einem Funktionstyp ohne Parameter (ergänzt am 24.12.2026), `x.seqFrom(k)` genau dann, wenn er weder eine eigene Methode `seqFrom` mit einem Parameter noch ein Feld `seqFrom` mit einem Funktionstyp mit einem Parameter hat, und `Seq::range` genau dann, wenn `Seq` zu `cres.core.Seq` aufgelöst wird (R-11.8). Sonst ist der Aufruf ein gewöhnlicher Aufruf, was auch immer ihm folgt: Eine eigene Methode `seq()` oder `seqFrom(k)` einer Klasse, ein solches Feld und eine Klasse `Seq` des Programms (im selben Paket oder über `using`) beginnen keine Kette. Ein Glied einer Kette, das keine Stufe oder Endoperation ist, und eines mit einer falschen Zahl von Argumenten sind Fehler an diesem Glied.

Hinter `?.` (R-6.16) steht eine Kette nur mit ihrer Endoperation (ergänzt am 24.12.2026): `x?.items.seq().map(f).count()` hat nach R-6.17 den Typ `R?` ihres Ergebnisses `R`. Ist `x` `null`, entfällt der ganze Rest, auch die Quelle und die Argumente der Stufen. Ohne Endoperation ist sie ein Fehler, auch als Quelle von `for`, `flatMap`, `concat` und `zip`: Die Quelle könnte fehlen.

**R-13.110 (Auswertung).** Eine Kette wird verzögert und genau einmal ausgewertet: Jedes Element durchläuft alle Stufen bis zur nächsten sammelnden (R-13.118), bevor das nächste gelesen wird, eine Stufe ruft ihr Lambda nur für Elemente, die sie erreichen, und nach `take(n)` oder einer entschiedenen Endoperation (`any`, `first`, `find` …) wird kein weiteres Element gelesen. Zuerst wird die Quelle ausgewertet, genau einmal, auch wenn die Kette kein Element liest (`take(0)`, ein leerer Bereich). Danach folgen in der Reihenfolge des Textes die Argumente der Stufen und der Endoperation (Lambdas, `n`, `acc`, `sep`), jedes einmal. Die Quelle von `concat` oder `zip` steht mit den Argumenten ihrer eigenen Stufen an der Stelle dieser Stufe: `a.zip(b).concat(c.zip(d)).zip(e)` wertet `a`, `b`, `c`, `d`, `e` aus. Erst dann wird das erste Element gelesen, auch wenn die Kette sammelnde Stufen (R-13.118) enthält: In `v.seq().filter((i64 x) => { n++; return x > 1; }).sorted().take(n)` liest `take` den Wert, den `n` vor der Kette hatte (geändert am 26.12.2026). Mit `take(0)` wird die Quelle ausgewertet, aber keine der Methoden `begin`, `done` und `at` aus `Iterable` (R-13.9) aufgerufen; steht davor eine sammelnde Stufe, liest diese trotzdem alles, was sie erreicht (R-13.118). Die Quelle ist ab ihrer Auswertung bis zum Ende der Kette geliehen wie in R-13.10, ebenso die Quellen von `concat` und `zip` und ein Funktionswert, der als Argument einer Stufe steht (`map(f)`), bei einer Auswahl (`(b ? v : w).seq()`, `map(b ? f : g)`) beide Seiten; sie in einem Lambda oder im Schleifenrumpf zu ändern ist ein Fehler (Kapitel 5, Satz 5.2), ebenso in einem Argument rechts von ihr: `v.seq().take(grow(mut v))` (R-5.17; geändert am 26.12.2026). Ein Zwischenwert, unter dem die Quelle liegt, lebt bis zum Ende der Kette (präzisiert am 24.12.2026); bei der inneren Quelle von `flatMap` ist das die innere Kette, er endet also vor dem nächsten äußeren Element. Ein normales Lambda mit Ausdrucksrumpf wird in die Schleife eingesetzt, sein Parameter als `ref T p = element;` gebunden; andere Funktionswerte werden je Element einmal aufgerufen. Auch eingesetzt bleibt es ein normales Lambda: Es kann nichts verschieben, was es erfasst (R-10.7; präzisiert am 24.12.2026), ein `throw` darin gehört nicht zu einem `finally`-Block um die Kette (R-9.10), und eine Verengung, die sein Rumpf aufhebt, gilt weder hinter der Kette noch am Anfang des Rumpfs (R-6.13; präzisiert am 30.12.2026). `Seq::range(from, to, step)` liefert `from`, `from + step`, …, solange der Wert kleiner als `to` ist; bei `step <= 0` ist der Bereich leer; `step` ist ohne Angabe 1. Läge der nächste Wert jenseits von `i64`, endet der Bereich dort; der Schritt läuft nie über (R-4.14 gilt für ihn nicht). Die Quelle von `concat` (R-13.111) wird wie die Quelle der Kette genau einmal ausgewertet, vor dem ersten Element, auch wenn die Kette kein Element aus ihr liest. Der Rumpf des Lambdas von `flatMap` (die innere Quelle mit den Argumenten der inneren Stufen) wird je Element, das `flatMap` erreicht, einmal in derselben Reihenfolge ausgewertet, bevor das erste innere Element gelesen wird; ein `take`, `skip`, `skipWhile` oder `takeWhile` der inneren Kette beginnt für jedes äußere Element neu. Nach einem `take` hinter `flatMap` oder `concat` oder einer entschiedenen Endoperation wird weder ein weiteres inneres noch ein weiteres äußeres Element gelesen, und die Quelle von `concat` wird nicht mehr durchlaufen. Die Quelle von `zip` und die Argumente ihrer Stufen werden genau einmal ausgewertet, vor dem ersten Element, auch wenn die Kette kein Element liest; die Lambdas der rechten Seite werden nur für Elemente gerufen, die sie liest. Je Element, das `zip` erreicht, wird das nächste Element der rechten Seite gelesen und durch ihre Stufen geführt; endet die rechte Seite (auch nach ihrem `take` oder `takeWhile`), wird das schon gelesene Element der Kette verworfen und freigegeben, und keine Seite wird weiter gelesen.

**R-13.111 (Stufen).**

| Stufe | Bedeutung |
|---|---|
| `filter(Func<T, bool> p)` | behält die Elemente, für die `p` wahr ist |
| `map(Func<T, U> f)` | ersetzt jedes Element durch `f(element)`; ab dann ist das Element ein eigener Wert |
| `mapNotNull(Func<T, U?> f)` | wie `map`, lässt `null`-Ergebnisse weg; danach hat das Element den Typ `U`. `f` darf auch ein `U` liefern, das nie `null` ist |
| `take(i64 n)` | die ersten `n` Elemente; `n <= 0` liefert keines |
| `skip(i64 n)` | alle außer den ersten `n` Elementen; `n` unter 0 zählt als 0, wie bei `Iter::skip` (F-51, 30.12.2026) |
| `takeWhile(Func<T, bool> p)` | Elemente bis vor das erste, für das `p` falsch ist |
| `skipWhile(Func<T, bool> p)` | Elemente ab dem ersten, für das `p` falsch ist |
| `flatMap(f)` | ersetzt jedes Element durch die Elemente von `f(element)`, in ihrer Reihenfolge; der Rumpf von `f` ist eine Quelle oder eine Kette ohne Endoperation (R-13.114) |
| `concat(q)` | nach allen bisherigen Elementen die Elemente der Quelle oder Kette `q`; die Stufen nach `concat` gelten für beide Teile (R-13.114) |
| `enumerate()` | vor die Teile des Elements tritt ein Teil vom Typ `i64`: die Stelle des Elements unter denen, die `enumerate` erreichen, ab 0 (R-13.116); ein Element, das eine frühere Stufe verwirft, zählt nicht |
| `zip(q)` | an die Teile des Elements treten die Teile des nächsten Elements von `q`; die Kette endet, sobald eine Seite endet (R-13.110, R-13.117) |
| `unpack()` | ein Element mit einem Teil vom Tupeltyp `(T₁, …, Tₙ)` bekommt n Teile, die Elemente des Tupels; ein Element vom Typ `Entry<K, V>` (etwa aus einer `Map`, einer `SortedMap` oder einer Klasse mit `Iterable<Entry<K, V>, C>`) bekommt zwei Teile, Schlüssel und Wert (R-13.116, R-13.126) |
| `distinct()` | lässt ein Element weg, das einem früheren gleicht, wie in einem `Set` (R-13.18, also gleichen sich alle NaN); das Element hat einen Teil, erfüllt `Hashable & Equatable<T>` (R-7.26) und ist kopierbar (R-5.26), weil eine Kopie in einer Menge bleibt |
| `distinctBy(Func<T, K> key)` | lässt ein Element weg, dessen Schlüssel dem eines früheren gleicht; `key` wird je Element, das die Stufe erreicht, genau einmal gerufen, und sein Ergebnis bleibt in einer Menge; `K` erfüllt `Hashable & Equatable<K>`, das Element selbst muss es nicht |
| `sorted()`, `sortedDescending()` | die Elemente aufsteigend bzw. absteigend nach `compareTo` (R-13.7); stabil wie `sort` (R-13.16): gleiche Elemente behalten ihre Reihenfolge. Das Element hat einen Teil und erfüllt `Comparable<T>` (R-7.26); sammelnde Stufe (R-13.118) |
| `sortedBy(Func<T, K> key)`, `sortedByDescending(Func<T, K> key)` | die Elemente nach `key(element)` geordnet, stabil; `key` wird je Element genau einmal gerufen, in der Reihenfolge der Kette und bevor das erste Element die Stufe verlässt; `K` erfüllt `Comparable<K>`. Auch absteigend ist das Sortieren stabil: Elemente mit gleichen Schlüsseln behalten ihre Reihenfolge. Bei mehreren Teilen hat das Lambda einen Parameter je Teil (R-13.116); sammelnde Stufe |
| `thenBy(Func<T, K> key)`, `thenByDescending(Func<T, K> key)` | nur direkt nach `sortedBy`, `sortedByDescending` oder einem anderen `thenBy` oder `thenByDescending` (R-13.127): Elemente mit gleichen früheren Schlüsseln werden nach `key(element)` geordnet, aufsteigend bzw. absteigend, stabil; Teil der sammelnden Stufe davor (R-13.118); `key` wird je Element genau einmal gerufen, nach den früheren Schlüsseln desselben Elements; `K` erfüllt `Comparable<K>`; bei mehreren Teilen ein Parameter je Teil |
| `sortedWith(Func<T, T, i32> cmp)` | die Elemente nach `cmp` (< 0, 0, > 0) geordnet, stabil; ein Teil; sammelnde Stufe |
| `reversed()` | die Elemente in umgekehrter Reihenfolge; beliebig viele Teile; sammelnde Stufe |
| `chunked(i64 size)` | aufeinanderfolgende Stücke aus `size` Elementen als `Slice<T>`, das letzte womöglich kürzer; ein Teil; `size < 1` ist ein Programmfehler (`fail`, R-9.19) vor dem ersten Element; sammelnde Stufe (R-13.119) |
| `windowed(i64 size)`, `windowed(i64 size, i64 step)` | Fenster aus `size` aufeinanderfolgenden Elementen als `Slice<T>`, je `step` Elemente versetzt (vorgegeben 1); nur volle Fenster; `size < 1` oder `step < 1` ist ein Programmfehler vor dem ersten Element; sammelnde Stufe (R-13.119) |

Vor dem ersten `map` ist das Element ein lesender Borrow auf das Element der Quelle (bei `Seq::range` ein `i64`). Nach `flatMap` ist das Element das der inneren Kette: ein lesender Borrow auf das Element der inneren Quelle, nach einem `map` in der inneren Kette ein eigener Wert. Nach `concat` ist es ein eigener Wert, wenn beide Teile eigene Werte liefern, sonst ein lesender Borrow (auf das Element einer Quelle oder auf den eigenen Wert eines Teils, der am Ende des Durchlaufs freigegeben wird). Nach `enumerate` und `zip` hat das Element mehrere Teile (R-13.116): Der Teil aus `enumerate` ist ein eigener Wert, die Teile aus `zip` sind die des Elements von `q` nach denselben Regeln (vor einem `map` in `q` ein lesender Borrow, bei Grundtypen, `string`, den Zeichen eines `string` und `Seq::range` eine Kopie). Nach `unpack` ist jeder Teil ein lesender Borrow auf ein Element des Tupels bzw. auf Schlüssel oder Wert des Eintrags (R-13.126). `distinct` und `distinctBy` lassen das Element unverändert. Nach einer sammelnden Stufe (R-13.118) hat jeder Teil dieselbe Art wie davor, nur ist eine aus einem Borrow gemachte Kopie von da an ein eigener Wert; nach `chunked` und `windowed` ist das Element ein eigener `Slice<T>`. Erfüllt das Element oder ein Schlüssel eine Schranke der Tabelle nicht, ist das ein Fehler an der Stufe (präzisiert am 1.1.2027).

Die Funktionstypen dieser Tabelle und der von R-13.112 nennen den Typ des Elements. Ein Parameter, der das Element aufnimmt, darf stattdessen jeden Typ haben, in den es sich als Argument umwandeln lässt (R-4.6, R-4.22; ergänzt am 24.12.2026): einen breiteren Zahlentyp, `T?`, eine Basisklasse oder ein Mixin. Das gilt für Lambdas und andere Funktionswerte, auch für den Vergleich von `sortedWith` und den Schlüssel von `sortedBy`; der erste Parameter von `fold` darf ohne `own` stehen, und der Akkumulator hat seinen Typ. Denn eine Kette ruft die Funktion selbst mit dem Element auf, wie ein gewöhnlicher Aufruf, und reicht sie an keinen Parameter weiter, der nach R-10.14 genau seine Typen verlangt. Das Element selbst behält seinen Typ. Passt der Typ eines Parameters nicht, ist das ein Fehler am Argument.

**R-13.112 (Endoperationen).**

| Operation | Ergebnis |
|---|---|
| `count()` | `i64`, Anzahl der Elemente |
| `any(p)`, `all(p)`, `none(p)` | `bool`; `all` und `none` sind für eine leere Kette wahr |
| `forEach(Func<T, void> f)` | `void`; ruft `f` je Element |
| `fold(own A acc, Func<own A, T, A> step)` | `A`; `acc` je Element durch `step(acc, element)` ersetzt; der erste Parameter darf ohne `own` stehen (R-13.111) |
| `sum()` | Elementtyp (Zahlen); 0 bei leerer Kette; Überlauf nach R-4.14 |
| `min()`, `max()` | `T?` nach `<` und `>` (Zahlen und `string`); `null` bei leerer Kette; von gleichen Elementen das erste; bei Gleitkommaelementen NaN, sobald ein Element NaN ist, an welcher Stelle auch immer |
| `minBy(Func<T, K> key)`, `maxBy(Func<T, K> key)` | `T?`: das Element mit dem kleinsten bzw. größten `key(element)` nach `compareTo` (R-13.7), von Elementen mit gleichen Schlüsseln das erste; `null` bei leerer Kette; `key` je Element genau einmal; `K` erfüllt `Comparable<K>`. `minBy(k)` liefert dasselbe Element wie `sortedBy(k).first()` und `maxBy(k)` dasselbe wie `sortedByDescending(k).first()`, auch bei NaN-Schlüsseln (NaN hinter allen Zahlen). Bei n ≥ 2 Teilen hat `key` n Parameter, und das Ergebnis ist `(T₁, …, Tₙ)?` |
| `first()`, `last()`, `find(p)` | `T?`; `null`, wenn es keines gibt. Bei nullbarem Elementtyp bleibt das Ergebnis `T?` (R-4.39): ein gefundenes `null` und ein fehlendes Element liefern beide `null`; `count()` oder `any(p)` unterscheiden sie |
| `toVector()` | `T[]` in der Reihenfolge der Kette |
| `partition(Func<T, bool> p)` | `(T[], T[])`: zuerst die Elemente, für die `p` wahr ist, dann die anderen, jeweils in der Reihenfolge der Kette; `p` je Element einmal; ein Teil; das Element wird verschoben oder kopiert wie bei `toVector` |
| `toSet()` | `Set<T>` (R-13.18) mit den Elementen in der Reihenfolge der Kette; von gleichen Elementen bleibt das erste. Das Element erfüllt `Hashable & Equatable<T>` (R-7.26); `toSet` braucht kein `using cres.collections.Set;` |
| `join(string sep)` | `string` bei `string`-Elementen, getrennt durch `sep` |
| `toMap()`, `toMap(Func<T, K> key, Func<T, V> value)` | `Map<K, V>` (R-13.17): `toMap()` an einem Element mit zwei Teilen (Schlüssel, Wert), `toMap(key, value)` an einem Element mit einem Teil (beide Lambdas je Element einmal, `key` zuerst). Ein gleicher Schlüssel ersetzt den Wert wie `put`; die Schlüssel stehen in der Reihenfolge ihres ersten Auftretens. `K` erfüllt `Hashable & Equatable<K>`; `toMap` braucht kein `using cres.collections.Map;` |
| `toSortedSet()` | `SortedSet<T>` (R-13.121) wie `toSet`, über `SortedSets::from`: aufsteigend nach `compareTo`, von gleichen Elementen bleibt das erste. Das Element erfüllt `Comparable<T>`; braucht kein `using` (M47) |
| `toSortedMap()`, `toSortedMap(Func<T, K> key, Func<T, V> value)` | `SortedMap<K, V>` (R-13.120) wie `toMap`, über `SortedMaps::from`: aufsteigend nach `compareTo` der Schlüssel; ein gleicher Schlüssel ersetzt den Wert wie `put`, der Schlüssel des ersten bleibt. `K` erfüllt `Comparable<K>`; braucht kein `using` (M47) |
| `groupBy(Func<T, K> key)`, `groupBy(Func<T, K> key, Func<T, V> value)` | `Map<K, T[]>` bzw. `Map<K, V[]>`: die Elemente, mit `value` die Werte `value(element)`, in Gruppen nach `key`, die Schlüssel in der Reihenfolge ihres ersten Auftretens, eine Gruppe in der Reihenfolge der Kette; `key` je Element einmal, vor `value`. `groupBy(key)` verlangt einen Teil, und das Element wird verschoben oder kopiert wie bei `toVector`; mit `value` beliebig viele Teile, beide Lambdas mit einem Parameter je Teil. `K` erfüllt `Hashable & Equatable<K>` (R-7.26). Braucht kein `using` |
| `countBy(Func<T, K> key)` | `Map<K, i64>`: je Schlüssel die Zahl der Elemente, Schlüssel in der Reihenfolge ihres ersten Auftretens; jede Zahl von Teilen (R-13.116; berichtigt am 30.12.2026); das Element wird nicht kopiert. `K` erfüllt `Hashable & Equatable<K>` (R-7.26). Braucht kein `using` |

Operationen, die ein Element herausgeben (`min`, `max`, `minBy`, `maxBy`, `first`, `last`, `find`, `toVector`, `partition`, `groupBy(key)`, `toSet`, `toMap()`, `toSortedSet`, `toSortedMap()`), kopieren es, wenn es ein Borrow auf die Quelle ist (die Fassungen mit `key` und `value` lesen das Element nur und legen die Ergebnisse der Lambdas ab; präzisiert am 1.1.2027); das verlangt ein kopierbares Element (R-5.26), sonst ist das Verschieben aus dem Borrow ein Fehler (R-5.3). Ein Element, das nach R-13.111 ein eigener Wert ist, etwa nach `map`, wird verschoben. Hat das Element nicht den Typ, den `sum`, `min`, `max` oder `join` verlangt, ist das ein Fehler an der Endoperation. An einem Element mit n ≥ 2 Teilen (R-13.116) liefern `first`, `last`, `find`, `minBy` und `maxBy` ein Tupel `(T₁, …, Tₙ)?` und `toVector` ein `(T₁, …, Tₙ)[]`; jeder Teil wird dafür nach diesen Regeln kopiert oder verschoben.

**R-13.113 (for über eine Kette).** `for (T x : kette) S` führt `S` je Element der Kette aus. Ist das Element nach R-13.111 ein eigener Wert (etwa nach `map`, `mapNotNull` oder `chunked`), besitzt `x` es für einen Durchlauf; sonst bindet `x` als `ref T` auf das Element der Quelle (präzisiert am 1.1.2027). Nur lesbar ist `x` in beiden Fällen wie jede Schleifenvariable ohne `mut` (Kapitel 8, R-8.19); ein Element, das `x` besitzt, lässt sich in `S` verschieben (`all.push(x);`, präzisiert am 24.12.2026). `break`, `continue` und `return` in `S` wirken wie in jeder Schleife auf diese Schleife. `for (mut T x : …)` über eine Kette ist ein Fehler, denn sie leiht ihre Elemente nur lesend. Das gilt unverändert für Ketten mit `flatMap` und `concat`: `break` beendet die ganze Kette, `continue` geht zum nächsten Element, auch innerhalb der inneren Kette. Über ein Element mit n ≥ 2 Teilen (R-13.116) zerlegt `for ((T₁ x₁, …, Tₙ xₙ) : kette) S` das Element: `xᵢ` bindet den Teil i wie `x` oben, als `ref Tᵢ` auf einen Borrow, als Kopie bei einem Teil, den die Kette kopiert (R-13.111), oder als eigener Wert für einen Durchlauf; jedes `Tᵢ` darf `var` sein. Ist `Tᵢ` ein Typ `shared D`, hält `xᵢ` einen eigenen Verweis und sperrt nichts, ebenso ein Parameter dieses Typs im Lambda einer Stufe oder Endoperation (`unpack().forEach((i64 k, shared D x) => …)`; Kapitel 8, R-8.23; ergänzt am 24.12.2026). Die Zahl der Namen muss der Zahl der Teile entsprechen; hat das Element einen Teil von einem Tupeltyp oder vom Typ `Entry<K, V>`, zerlegt ihn die Schleife nach R-8.23 (präzisiert am 1.1.2027).

**R-13.114 (Argumente von `flatMap` und `concat`).** Das Argument von `flatMap` ist ein normales Lambda mit einem Parameter und einem Ausdruck als Rumpf (R-10.7); ein Lambda mit Blockrumpf, ein `own`-Lambda oder ein anderer Funktionswert ist ein Fehler. Der Rumpf des Lambdas und das Argument von `concat` sind eine Quelle (alles, was `for` ohne `mut` durchlaufen kann, R-13.10, auch ein Zwischenwert wie `s.split(",")`) oder eine Kette ohne Endoperation und ohne sammelnde Stufe (`(Order o) => o.lines.seq().filter(…)`, `(i64 n) => Seq::range(0, n)`; eine sammelnde Stufe darin ist ein Fehler an dieser Stufe, R-13.118). Ein Ausdruck mit Endoperation ist ein Wert und als Quelle erlaubt (`w.seq().sorted().toVector()`; präzisiert am 1.1.2027). Für einen Ausdruck, der keines von beiden ist, gilt derselbe Fehler wie für `for` über ihn (R-8.23). Beide Teile von `concat` haben denselben Elementtyp, ohne Umwandlung (wie bei Tupeln, R-4.34), und der linke gibt dem Argument keinen Elementtyp vor: Das Literal in `v.seq().concat([2, 3])` ist ein `i32[]` (R-4.32; präzisiert am 1.1.2027); sonst ist es ein Fehler an `concat`, auch wenn die Stufen danach mit beiden Typen gültig wären. Bei mehrteiligen Elementen (R-13.116) hat das Lambda von `flatMap` einen Parameter je Teil, und beide Teile von `concat` haben gleich viele Teile mit jeweils gleichem Typ; verschieden viele Teile sind ein Fehler an `concat`.

**R-13.116 (Mehrteilige Elemente).** Ein Element einer Kette hat einen oder mehrere Teile. Jeder Teil ist ein lesender Borrow oder ein eigener Wert; die Teile sind kein Tupel und kein Wert, sie werden einzeln gebunden und einzeln freigegeben. Der Name eines Teils ist nur lesbar wie ein Parameter ohne `mut`, auch bei einem eigenen Wert (Kapitel 8, R-8.19); verschieben lässt sich ein eigener Wert nur im Rumpf von `for` (R-13.113; präzisiert am 1.1.2027). Bei einem Element mit n Teilen hat ein Lambda von `filter`, `map`, `mapNotNull`, `takeWhile`, `skipWhile`, `flatMap`, `distinctBy`, `sortedBy`, `sortedByDescending`, `thenBy`, `thenByDescending`, `any`, `all`, `none`, `find`, `minBy`, `maxBy`, `groupBy(key, value)`, `countBy` und `forEach` genau n Parameter in der Reihenfolge der Teile, das Lambda von `fold` n + 1 (zuerst der Akkumulator); ein anderer Funktionswert wird mit n Argumenten gerufen. `take`, `skip`, `enumerate`, `zip`, `concat`, `reversed`, `sortedBy`, `sortedByDescending`, `thenBy`, `thenByDescending`, `count`, `first`, `last`, `minBy`, `maxBy`, `groupBy(key, value)`, `countBy` und `toVector` gehen bei jeder Zahl von Teilen. `sum`, `min`, `max`, `join`, `toSet`, `toSortedSet`, `distinct`, `sorted`, `sortedDescending`, `sortedWith`, `chunked`, `windowed`, `unpack`, `partition`, `groupBy(key)`, `toMap(key, value)` und `toSortedMap(key, value)` verlangen ein Element mit einem Teil, `toMap()` und `toSortedMap()` eines mit zwei Teilen. Nach `map` und `mapNotNull` hat das Element wieder einen Teil, nach `flatMap` so viele wie ein Element der inneren Quelle oder Kette (`flatMap((T x) => w.seq().enumerate())`: zwei; F-50, berichtigt am 30.12.2026), nach `unpack` so viele, wie das Tupel Elemente hat (zwei bei einem `Entry`). Fehler sind, jeweils an der Stufe oder Endoperation: ein Lambda mit einer anderen Zahl von Parametern an einem Element mit mehreren Teilen und eine Operation an einem Element mit der falschen Zahl von Teilen; an `for`: eine Zerlegung mit der falschen Zahl von Namen (R-13.113, R-8.23) und `for (T x : kette)` über ein Element mit mehreren Teilen (R-13.113).

**R-13.117 (Argument von `zip`).** Das Argument von `zip` ist eine Quelle (alles, was `for` ohne `mut` durchlaufen kann, R-13.10, auch ein Zwischenwert) oder eine Kette ohne Endoperation, deren Stufen nur `filter`, `map`, `mapNotNull`, `take`, `skip`, `takeWhile`, `skipWhile` und `enumerate` sind. Eine andere Stufe im Argument (`flatMap`, `concat`, `zip`, `unpack`, `distinct`, `distinctBy` und die sammelnden Stufen nach R-13.118) und ein Ausdruck, der sich nicht durchlaufen lässt, sind Fehler an `zip`. Ein Ausdruck mit Endoperation ist keine Kette, sondern ein Wert (etwa der Vektor aus `toVector()`) und als Quelle erlaubt, wenn er sich durchlaufen lässt. Die Quelle bleibt bis zum Ende der Kette geliehen; sie im Rumpf von `for` oder in einem Lambda zu ändern ist ein Fehler (Kapitel 5, Satz 5.2).

**R-13.118 (Sammelnde Stufen).** `sorted`, `sortedDescending`, `sortedBy`, `sortedByDescending`, `sortedWith`, `reversed`, `chunked` und `windowed` sind sammelnde Stufen: sie lesen jedes Element, das sie erreicht, bevor das erste sie verlässt. `thenBy` und `thenByDescending` direkt nach `sortedBy` oder `sortedByDescending` gehören zu dieser Stufe (R-13.127): Alle Schlüssel eines Elements werden in der Reihenfolge der Kette berechnet, bevor das nächste Element gelesen wird, und die Ordnung vergleicht die Schlüssel nacheinander, jeden in seiner Richtung; der erste Unterschied entscheidet, Elemente mit lauter gleichen Schlüsseln behalten ihre Reihenfolge. Die Kette zerfällt damit in Abschnitte; ein Abschnitt wird ganz gelesen (mit seinen Lambdas und bei `sortedBy` den Schlüsseln), bevor das erste Element des nächsten gelesen wird; Argumente gehören nicht dazu: Auch die der späteren Stufen laufen vor dem ersten Element der Kette (R-13.110; geändert am 26.12.2026). Eine sammelnde Stufe legt jeden Teil eines Elements ab: einen eigenen Wert durch Verschieben, eine Kopie (Grundwert, `string`, Zeichen eines `string`, Teil aus `enumerate` oder `Seq::range`) als Kopie und einen lesenden Borrow auf ein Element der Quelle der Kette oder der Quelle von `zip` als seine Stelle (Index oder Cursor), so dass er nach der Stufe wieder derselbe Borrow ist. Jeder andere Borrow (auf ein Element einer inneren Quelle von `flatMap`, nach `concat`) wird nach R-5.26 kopiert; lässt sich das Element nicht kopieren, ist das ein Fehler an der Stufe. Die Quelle bleibt bis zum Ende der Kette geliehen (R-13.110), auch hinter einer sammelnden Stufe. Elemente, die die späteren Stufen nicht mehr erreichen (nach `take`, `break` oder einer entschiedenen Endoperation), werden mit der Ablage freigegeben, jedes genau einmal; eine Ausnahme in `key` oder `cmp` gibt die abgelegten Elemente frei, und kein Element erreicht eine spätere Stufe. Eine sammelnde Stufe der Kette, die der Rumpf des Lambdas von `flatMap` oder das Argument von `concat` oder `zip` ist, ist ein Fehler (R-13.114, R-13.117).

**R-13.119 (`chunked` und `windowed`).** Die Stücke und Fenster sind Slices (`Slice<T>`, R-4.31) der gelesenen Elemente in ihrer Reihenfolge. Direkt nach `seq()` über einem Vektor, einem Ausschnitt oder einem festen Array sind sie Slices der Quelle; sonst Slices einer eigenen Ablage, die R-13.118 folgt (eigene Werte werden verschoben, andere Elemente kopiert; ein nicht kopierbares Element ist ein Fehler an der Stufe). `chunked(size)` ergibt ⌈n / size⌉ Stücke, `windowed(size, step)` ergibt ⌊(n − size) / step⌋ + 1 Fenster für n ≥ size und sonst keines. `size` und `step` werden wie jedes Argument einmal vor dem ersten Element ausgewertet (R-13.110); ein Wert unter 1 ist dort, gleich nach seiner Auswertung, ein Programmfehler, auch bei einer leeren Kette (geändert am 26.12.2026).

**R-13.126 (`unpack`).** `unpack()` verlangt ein Element mit einem Teil, dessen Typ ein Tupeltyp `(T₁, …, Tₙ)` mit 2 ≤ n ≤ 9 oder `Entry<K, V>` ist, nicht nullbar. Danach hat das Element die Teile `T₁, …, Tₙ` bzw. `K` und `V`. Jeder Teil ist ein lesender Borrow auf das Element des Tupels bzw. auf Schlüssel oder Wert des Eintrags, wie ein Borrow auf ein Feld (Kapitel 4, R-4.35); war der Teil vor `unpack` ein eigener Wert, bleibt das Tupel bzw. der Eintrag erhalten, bis das Element die Kette durchlaufen hat, und wird dann einmal freigegeben. Für die neuen Teile gelten die Regeln für Borrows: Eine Endoperation, die sie herausgibt, kopiert sie (R-13.112), eine sammelnde Stufe legt eine Kopie ab (R-13.118). Fehler an `unpack` sind ein Element mit mehreren Teilen, ein Teil eines anderen Typs (auch ein nullbares Tupel) und ein Tupel mit mehr als 9 Elementen.

**R-13.127 (`thenBy`).** `thenBy(key)` und `thenByDescending(key)` stehen nur direkt nach `sortedBy`, `sortedByDescending` oder einem anderen `thenBy` oder `thenByDescending`; dort erweitern sie die Ordnung dieser sammelnden Stufe um einen weiteren Schlüssel (R-13.111, R-13.118). An jeder anderen Stelle, am Anfang einer Kette, nach `sorted`, `sortedDescending`, `sortedWith`, `reversed` oder einer anderen Stufe, ist es ein Fehler an `thenBy`.

## 31. Formatangaben in Interpolationsliteralen (M44)

**R-13.115 (Formatangaben).** Ein Platzhalter eines Interpolationsliterals (Kapitel 8, R-8.29) kann nach einem `:` eine Formatangabe tragen. Sie besteht aus diesen Teilen in dieser Reihenfolge, jeder wahlweise, aber nicht alle weggelassen: `-`, `+`, `0`, eine Breite von 1 bis 999 ohne führende Null, `.` mit einer Stellenzahl aus einer bis drei Dezimalziffern, `x`.

| Angabe | Bedeutung | erlaubt für |
|---|---|---|
| Breite `w` | Text links mit Leerzeichen auf `w` Zeichen aufgefüllt (`Fmt::padLeft`); gezählt werden Zeichen, längerer Text bleibt ungekürzt | alle Typen nach R-8.29 |
| `-` | rechts statt links auffüllen (`Fmt::padRight`); nur zusammen mit einer Breite | alle Typen nach R-8.29 |
| `0` | links mit Nullen hinter einem Vorzeichen auffüllen (`Fmt::padZero`, `-0042`), `NaN` und die unendlichen Werte mit Leerzeichen; nur zusammen mit einer Breite, nicht zusammen mit `-` | Zahlen |
| `+` | `+` vor eine Zahl, deren Text nicht mit `-` beginnt, auch vor `0` (`Fmt::forceSign`); `NaN` bleibt ohne Vorzeichen; nicht zusammen mit `x` | Zahlen |
| `.n` | `n` Nachkommastellen, korrekt gerundet (`Fmt::fixed`); nicht zusammen mit `x` | Gleitkommatypen |
| `x` | hexadezimal mit Kleinbuchstaben und ohne Präfix; eine negative Zahl als `-` und Betrag (`toString(16)`, R-13.101) | Ganzzahltypen |

Zuerst entsteht der Text (`toString()`, `.n` oder `x`), dann wirkt `+`, zuletzt das Auffüllen: `{n:+05}` mit `42` ergibt `+0042`, `{x:-8.2}` mit `3.14159` ergibt `3.14    `. Eine `0` am Anfang ist also immer das Auffüllen mit Nullen, nie ein Teil der Breite: `{n:03}` ergibt mit `7` den Text `007`, `{n:00}` und `{n:003}` sind Fehler (entschieden am 28.12.2026, F-39). Jede andere Angabe ist ein Fehler, gemeldet an der Formatangabe: ein unbekanntes Zeichen, eine leere Angabe, eine andere Reihenfolge, eine Breite außerhalb von 1 bis 999 oder mit führender Null, eine zu lange Stellenzahl, eine ausgeschlossene Kombination und eine Angabe an einem Typ, für den sie nicht erlaubt ist. Breite und Stellen sind Literale; eine Breite aus einem Ausdruck gibt es nicht.

## 32. cres.collections: sortierte Sammlungen (M47)

`SortedMap`, `SortedSet` und `PriorityQueue` sind reiner Cres-Quelltext (V-13.9) in `cres.collections`, wie `Deque`: eine Umsetzung, die `cresc`, `crescc` und `cresi` gleich ausführen, so dass Reihenfolge, Aufrufe von `compareTo` und Freigaben in allen Implementierungen übereinstimmen. Sie ordnen nach `compareTo` (R-13.7): Zwei Schlüssel oder Elemente sind gleich, wenn `compareTo` 0 liefert, nicht nach `equals`. Für `f32` und `f64` gilt die Ordnung von `sort` (R-13.16): `-0.0` und `0.0` sind derselbe Schlüssel, alle NaN ein Schlüssel nach allen Zahlen.

**R-13.120 (`SortedMap`).** `SortedMap<K : Comparable<K>, V>`, eingebunden mit `using cres.collections.SortedMap;`, hält Einträge `Entry<K, V>` (die Klasse von `Map`, R-13.17) aufsteigend nach ihren Schlüsseln und ist iterierbar als `SortedIterable<Entry<K, V>, i64, K>` (R-13.122).

```
export class SortedMap<K : Comparable<K>, V> {
    import SortedIterable<Entry<K, V>, i64, K>;
public:
    constructor();
    nodiscard i64 length();
    nodiscard bool isEmpty();
    nodiscard bool contains(K key);
    ref V? get(K key);
    ref mut V at(K key) mut;
    void put(own K key, own V value) mut;
    ref mut V getOrPut(own K key, Func<V> factory) mut;
    V? remove(K key) mut;
    void clear() mut;
    ref Entry<K, V>? first();
    ref Entry<K, V>? last();
    ref Entry<K, V>? floor(K key);
    ref Entry<K, V>? ceiling(K key);
    ref Entry<K, V>? lower(K key);
    ref Entry<K, V>? higher(K key);
    Entry<K, V>? popFirst() mut;
    Entry<K, V>? popLast() mut;
}
```

| Methode | Verhalten |
|---|---|
| `get(k)`, `contains(k)` | Borrow auf den Wert des zu `k` gleichen Schlüssels, `null`, wenn es keinen gibt; ob es einen gibt |
| `at(k)` | veränderbarer Borrow auf den Wert; ein fehlender Schlüssel ist ein Programmfehler (`IndexError`) wie bei `Map` |
| `put(k, v)` | fügt den Eintrag ein; bei einem gleichen Schlüssel wird der Wert ersetzt (der alte freigegeben), der vorhandene Schlüssel bleibt, der neue wird freigegeben |
| `getOrPut(k, f)` | wie R-13.33: `f()` wird nur aufgerufen, wenn der Schlüssel fehlt |
| `remove(k)` | entfernt den Eintrag und liefert seinen Wert (der Schlüssel wird freigegeben), `null`, wenn es keinen gibt |
| `first()`, `last()` | Borrow auf den Eintrag mit dem kleinsten bzw. größten Schlüssel |
| `floor(k)`, `ceiling(k)` | der Eintrag mit dem größten Schlüssel ≤ `k`, mit dem kleinsten Schlüssel ≥ `k` |
| `lower(k)`, `higher(k)` | der Eintrag mit dem größten Schlüssel < `k`, mit dem kleinsten Schlüssel > `k` |
| `popFirst()`, `popLast()` | entfernt den ersten bzw. letzten Eintrag und liefert ihn (verschoben), `null` bei leerer Map |

Die Nachbarn, `first` und `last` liefern `null`, wenn es keinen solchen Eintrag gibt. `SortedMaps::from<K : Comparable<K>, V>(own (K, V)[] entries)` (Klasse `SortedMaps`) liefert eine neue Map mit den Paaren aus `entries` in ihrer Reihenfolge, nach den Regeln von `put`; Schlüssel und Werte werden verschoben. Das Ende der Map und `clear` geben die Einträge in der Reihenfolge der Schlüssel frei, je Eintrag zuerst den Wert, dann den Schlüssel (ergänzt am 24.12.2026). Wie `Map` (R-13.17) hat `SortedMap` ein eigenes `at(K key) mut` und `at(i64 cursor)` aus `Iterable`: Für `K = i64` meint `m.at(x)` den Schlüssel; das `at` des Cursors erreicht man über einen Typ-Parameter mit `SortedIterable` als Schranke oder über `for` und Ketten.

**R-13.121 (`SortedSet`).** `SortedSet<T : Comparable<T>>`, eingebunden mit `using cres.collections.SortedSet;`, hält Elemente aufsteigend und ist iterierbar als `SortedIterable<T, i64, T>` und `Equatable<SortedSet<T>>`: `add(own T x) mut` (ein gleiches Element bleibt, das neue wird sofort freigegeben, wie in R-13.18), `contains`, `remove(T x) mut`, `clear`, `length`, `isEmpty`, `first`, `last`, `floor`, `ceiling`, `lower`, `higher` (`ref T?`, wie in R-13.120) sowie `popFirst`, `popLast` (`T?`, verschoben). `SortedSets::from<T : Comparable<T>>(own T[] items)` (Klasse `SortedSets`) liefert eine neue Menge mit den Elementen aus `items` nach der Regel von `add`. Zwei Mengen sind gleich (`==`), wenn sie gleich viele gleiche Elemente enthalten. `a.intersect(b)`, `a.unite(b)` und `a.subtract(b)` liefern neue Mengen in sortierter Reihenfolge (Elemente in beiden; in einer von beiden; in `a` und nicht in `b`); von gleichen Elementen enthält das Ergebnis das aus `a`. Beide Operanden bleiben unverändert; die Elemente werden kopiert, darum verlangen diese drei Methoden `T : Copyable` (R-7.30, `where`), wie bei `Set` (R-13.18). Das Ende der Menge und `clear` geben die Elemente in sortierter Reihenfolge frei (ergänzt am 24.12.2026).

**R-13.122 (`SortedIterable` und `seqFrom`).** Das Mixin `SortedIterable<T, C, K>` in `cres.core` importiert `Iterable<T, C>` (R-13.9) und verlangt `nodiscard C seek(K key)`: den Cursor des ersten Elements, dessen Schlüssel nicht kleiner als `key` ist, einen Cursor mit `done`, wenn es keins gibt. `SortedMap` und `SortedSet` importieren es; eine Klasse des Programms darf es auch. Für eine Quelle `c` mit `SortedIterable<T, C, K>` beginnt `c.seqFrom(k)` eine Kette (R-13.109) wie `c.seq()`, aber beim Cursor `c.seek(k)` statt `c.begin()`. Alle Stufen, Endoperationen, `for` (R-13.113), die rechte Seite von `zip` (R-13.117) und die sammelnden Stufen (R-13.118) gelten unverändert. Bei `c.seqFrom(k)` wird zuerst `c` ausgewertet, dann `k`, und gleich danach läuft `seek(k)`, alles vor den Argumenten der Stufen und genau einmal, auch bei `take(0)` (R-13.110; geändert am 26.12.2026). Die Quelle bleibt bis zum Ende der Kette geliehen, schon während `k` läuft. Eine obere Grenze setzt `takeWhile`, das die Kette am ersten Element außerhalb beendet: `m.seqFrom(lo).takeWhile((Entry<K, V> e) => e.key < hi)` braucht die Zeit von `seek` und einen Schritt je geliefertem Element.

**R-13.123 (`PriorityQueue`).** `PriorityQueue<T : Comparable<T>>`, eingebunden mit `using cres.collections.PriorityQueue;`, ist ein binärer Heap. `constructor()` liefert das kleinste Element zuerst, `constructor(bool largestFirst)` mit `true` das größte. `push(own T x) mut`, `pop() mut` (`own T`; auf einer leeren Warteschlange ein Programmfehler `IndexError` wie bei `Deque.popFront`), `peek()` (`ref T?`), `length`, `isEmpty`, `clear`. Elemente gleichen Rangs kommen in keiner festgelegten Reihenfolge heraus, aber in allen Implementierungen in derselben, weil sie aus dem Quelltext der Bibliothek folgt. Die Warteschlange ist iterierbar als `Iterable<T, i64>` in der inneren Reihenfolge des Heaps, die nicht sortiert ist; wer die Elemente geordnet entnehmen will, ruft `pop`. In derselben inneren Reihenfolge geben das Ende der Warteschlange und `clear` die Elemente frei (ergänzt am 24.12.2026).

**R-13.124 (Zusagen rund um den Vergleich).** Wirft `compareTo` während `put`, `getOrPut`, `add`, `push`, `remove`, `pop`, einer Nachbarabfrage, `seek` oder `from` eine Ausnahme, bleibt die Sammlung, wie sie war, und ein schon übergebenes eigenes Argument wird freigegeben; `from` gibt die noch nicht eingefügten Elemente und die Teilsammlung frei. Die Vergleiche geschehen vor jeder Änderung. Ist `compareTo` keine Ordnung (etwa nicht transitiv oder mit wechselnden Antworten für dasselbe Paar; präzisiert am 24.12.2026), ist das kein Programmfehler: Jede Operation endet, und jedes Element wird genau einmal freigegeben; nur die Reihenfolge und welche Elemente gefunden werden, sind dann unbestimmt. `compareTo` kann die Sammlung nicht ändern, sie ist während der Operation geliehen (Kapitel 5, Satz 5.2). Erreicht es sie über einen `shared`-Verweis, gilt deren Sperre (V-1): Lesen ist während einer lesenden Operation erlaubt, jeder andere Zugriff ein `BorrowError` (präzisiert am 1.1.2027).

**R-13.125 (`seqFrom` ohne `SortedIterable`).** `x.seqFrom(k)` auf einer Quelle, deren statischer Typ weder `SortedIterable` noch eine eigene Methode `seqFrom` mit einem Parameter noch ein Feld `seqFrom` mit einem Funktionstyp mit einem Parameter hat (R-13.109; ein Vektor, eine `Map`, ein `Set`, ein `string`), ist ein Fehler an `seqFrom`.

Kosten bei n Einträgen bzw. Elementen, für die Sammlungen von R-13.120, R-13.121, R-13.123 und R-13.32: `SortedMap` und `SortedSet` halten Blöcke von höchstens 512 Einträgen, jeder ein sortierter Vektor, in einem Vektor von Blöcken; ein voller Block wird halbiert, ein Block unter 128 Einträgen mit einem Nachbarn verschmolzen, wenn beide in einen passen. `get`, `at`, `contains`, die Nachbarn und `seek` vergleichen O(log n)-mal; `put`, `getOrPut`, `add` und `remove` vergleichen O(log n)-mal und verschieben höchstens 512 Einträge in einem Block und, wenn ein Block geteilt oder verschmolzen wird, die Verweise von O(n / 256) Blöcken; ein Schritt des Cursors und `first` brauchen konstante Zeit, `last` und `popLast` ebenso. `PriorityQueue` vergleicht in `push` und `pop` O(log n)-mal. `Deque` braucht je Operation im Mittel konstante Zeit (R-13.32). Eine `for`-Schleife über eine dieser Klassen ruft `begin`, `done` und `next` direkt mit dem Cursor als Maschinenzahl (M48). Nativ gemessen mit 1 Million `i64`-Einträgen gegen einen Rot-Schwarz-Baum und einen binären Heap in C (M48): Ein Durchlauf über eine `SortedMap` dauert 0,9-mal so lang, `put`, `get` und `remove` 2,6- bis 3,2-mal, `push` und `pop` einer `PriorityQueue<i64>` 3,7-mal.

## 33. cres.io: Byteströme (M61)

Jede Quelle und jedes Ziel von Bytes hat dieselbe kleine Schnittstelle: die Mixins `ByteReader` und `ByteWriter` in `cres.io`, dazu `Seekable` für Ströme mit einer setzbaren Stelle. Code, der gegen sie geschrieben ist (kopieren, puffern, Zeilen lesen, eine Prüfsumme bilden, ein Protokoll sprechen), läuft mit Dateien, Strömen im Speicher, TCP- und TLS-Verbindungen, Prozessen und der Konsole. Die Mixins sind Typen (R-7.22): Ein Parameter `mut ByteReader r` nimmt jedes Objekt einer Klasse an, die `ByteReader` importiert, ein `own`-Wert geht ohne Kopie in ein Feld oder eine Variable `own ByteReader` über (R-4.22), und generischer Code schreibt `R : ByteReader` (R-7.23). Eingebaut sind nur die offenen Dateien, die Ströme der Konsole und das Schreiben und Lesen der Enden; alles andere ist Cres-Quelltext (V-13.9), den `cresc`, `crescc` und `cresi` gleich ausführen. Es gibt kein `close()`: Die Freigabe des Werts schließt, wie bei allen Enden (V-13.86).

```
export mixin ByteReader {
    nodiscard i64 readInto(mut Slice<byte> buf) mut;      // die Anforderung

    nodiscard byte? readByte() mut;
    nodiscard byte[] readBytes(i64 max) mut;
    i64 readFully(mut Slice<byte> buf) mut;
    nodiscard byte[] readToEnd() mut;
    i64 skip(i64 n) mut;
    i64 copyTo(mut ByteWriter out) mut;
}

export mixin ByteWriter {
    void writeBytes(Slice<byte> data) mut;                // die Anforderung

    void writeByte(byte b) mut;
    virtual void flush() mut { }
}

export mixin Seekable {
    nodiscard i64 position();
    void seek(i64 pos) mut;
    nodiscard i64 size();
}
```

**R-13.128 (`ByteReader`).** Eine Klasse, die `ByteReader` importiert, liefert `readInto(buf)`: Es wartet, bis mindestens ein Byte da ist oder der Strom endet, legt höchstens `buf.length` Bytes an den Anfang von `buf` und liefert ihre Zahl. Der Rest von `buf` bleibt, wie er ist. Das Ergebnis ist 0 genau dann, wenn der Strom zu Ende ist oder `buf` leer; bei leerem `buf` wartet `readInto` nicht. Ein Ergebnis unter `buf.length` heißt nicht, dass der Strom endet: Eine Verbindung, ein Prozess und die Konsole liefern, was gerade da ist. Nach dem Ende liefert jeder weitere Aufruf 0, solange das Ende bleibt, wo es ist: Eine Verbindung und ein Prozess enden einmal. Bei einem Strom mit Stelle (R-13.131) ist das Ende die Stelle `size()` im Augenblick des Lesens; setzt `seek` die Stelle zurück oder wächst die Datei (R-13.132), liefert `readInto` wieder Bytes. Ein Aufruf mit leerem `buf` sagt über das Ende nichts. Die Hüllen der Standardbibliothek merken sich das Ende deshalb nicht: Ein `BufferedReader` und ein `TextReader` fragen ihren Strom bei jedem Lesen, das mehr braucht, als sie halten. Ein Fehler des Systems ist eine `IOException`, im Netz eine `NetException` (R-13.78).

**R-13.129 (Was `ByteReader` mitbringt).** Die übrigen Methoden sind Cres-Quelltext über `readInto`:

| Methode | Wirkung |
|---|---|
| `readByte()` | das nächste Byte, `null` am Ende |
| `readBytes(max)` | ein Aufruf von `readInto` mit einem Puffer von höchstens `max` und höchstens 65.536 Bytes: ein Vektor mit den gelesenen Bytes, leer am Ende und bei `max` 0; ein negatives `max` wirft `ArgumentException` |
| `readFully(buf)` | ruft `readInto`, bis `buf` voll ist oder der Strom endet, und liefert die Zahl der Bytes; weniger als `buf.length` nur am Ende |
| `readToEnd()` | alle Bytes bis zum Ende in einem Vektor |
| `skip(n)` | liest und verwirft höchstens `n` Bytes und liefert ihre Zahl; weniger als `n` nur am Ende; `n` unter 1 überspringt nichts |
| `copyTo(out)` | schreibt alle Bytes bis zum Ende mit `out.writeBytes` nach `out`, in Stücken von höchstens 65.536 Bytes, und liefert ihre Zahl; `out.flush()` ruft es nicht |

**R-13.130 (`ByteWriter`).** Eine Klasse, die `ByteWriter` importiert, liefert `writeBytes(data)`: Es schreibt alle Bytes von `data` oder wirft. Kehrt es zurück, hat der Strom alle Bytes angenommen; ein gepufferter Strom hat sie dann womöglich noch nicht weitergegeben. Ein Fehler ist eine `IOException`, im Netz eine `NetException`. `writeByte(b)` schreibt ein Byte mit einem Aufruf von `writeBytes`. `flush()` übergibt, was der Strom selbst noch hält, an sein Ziel; es ist `virtual` und tut nichts, wenn die Klasse es nicht überschreibt (R-7.21). Beide Anforderungen verlangen `mut`: Über einen lesenden Borrow lassen sich `readInto`, `writeBytes` und die Hilfen nicht rufen. Die eigenen Methoden der Enden, die ohne `mut` deklariert sind, etwa `TcpReader.read` und `ProcessWriter.write` (R-13.62, R-13.70), gehen auch darüber.

**R-13.131 (`Seekable`).** `position()` ist die Stelle des nächsten Bytes, gezählt ab 0, `size()` die Länge des Stroms in Bytes. `seek(pos)` setzt die Stelle; `pos` unter 0 oder über `size()` wirft eine `ArgumentException`, `seek(size())` steht am Ende. `Seekable` importieren `FileReader` und `BytesReader`; Verbindungen, Prozesse und die Konsole haben keine Stelle.

**R-13.132 (`FileReader`).** `File::openReader(path)` öffnet die Datei `path` zum Lesen und liefert `own FileReader`, einen `ByteReader` und `Seekable`. Die Datei bleibt bis zur Freigabe offen. Jeder Aufruf von `readInto` ist ein Lesen beim System ohne Puffer dazwischen (V-13.87); wer viele kleine Stücke liest, legt einen `BufferedReader` darüber (R-13.138). `size()` fragt das System und folgt einer Datei, die wächst, und `readInto` ebenso: Am Ende liefert es 0, und hat danach jemand angehängt, liefert der nächste Aufruf die neuen Bytes, ohne `seek` (R-13.128). Wird die Datei kürzer, behält der `FileReader` seine Stelle: `readInto` liefert 0, bis die Datei darüber hinauswächst, und `seek` mit dieser Stelle wirft, solange sie über `size()` liegt. Fehlt die Datei oder ist `path` ein Verzeichnis, wirft `openReader` eine `IOException` mit `path` (R-13.4); ein Fehler beim Lesen ebenso. Ein `FileReader` lässt sich nicht mit `new` erzeugen, nicht ableiten und nicht kopieren, es gibt ihn nur als `own`-Wert, und er ist übertragbar (R-16.7).

**R-13.133 (`FileWriter`).** `File::openWriter(path)` legt die Datei `path` an oder ersetzt ihren Inhalt, `File::openAppender(path)` legt sie an oder hängt an; beide liefern `own FileWriter`, einen `ByteWriter`. `writeBytes` sammelt in einem Puffer der Laufzeit von 64 KiB; `flush()` übergibt ihn dem System, die Freigabe ebenso und schließt die Datei. Ein Fehler beim Öffnen oder Schreiben ist eine `IOException` mit `path`; ein Fehler bei der Freigabe geht verloren (R-13.139). Anders als bei `SaveFile` ist der Inhalt während des Schreibens für andere sichtbar, und ein Abbruch hinterlässt eine halbe Datei. Für `new`, Ableiten, Kopieren und Threads gilt dasselbe wie bei `FileReader`.

**R-13.134 (Ströme im Speicher).** `new BytesReader(own byte[] data)` liest die Bytes eines Vektors und ist `ByteReader` und `Seekable`. `new BytesWriter()` sammelt, was man schreibt: `size()` ist die Zahl der Bytes, die er hält, also der seit dem Anlegen oder dem letzten `take()` geschriebenen, `toBytes()` eine Kopie davon, `take() mut` gibt den Vektor heraus und lässt den Strom leer zurück. Beide sind reiner Cres-Quelltext.

**R-13.135 (`SaveFile`).** `SaveFile` (R-13.19) importiert `ByteWriter`; sein `writeBytes` erfüllt die Anforderung unverändert. `flush()` tut nichts: Sichtbar wird der Inhalt erst mit `commit()`.

**R-13.136 (Konsole).** `Console::input()` liefert `own ConsoleReader`, einen `ByteReader` über der Standardeingabe; `Console::output()` und `Console::errorOutput()` liefern `own ConsoleWriter`, einen `ByteWriter` über der Standard- bzw. Fehlerausgabe. Jeder Aufruf liefert ein neues Objekt auf denselben Strom; die Freigabe schließt nichts. `ConsoleReader` liest aus demselben Puffer wie `Console::readLine` und `Console::read` (R-13.21), sie dürfen abwechselnd benutzt werden. Was ein `ConsoleWriter` schreibt, steht in der Reihenfolge der Aufrufe zwischen dem, was `print`, `Console::write` und `Console::error` schreiben. Das gilt über beide Ausgaben hinweg: Gehen sie an dasselbe Ziel, steht dort alles in der Reihenfolge der Aufrufe (R-12.4). Sichtbar ist es spätestens nach `flush()`, am Programmende und bevor das Programm auf Eingabe wartet. Die Ströme der Konsole sind Bytes: Unter Windows übersetzt keine Implementierung Zeilenenden (V-13.89). Liest niemand mehr, was ein `ConsoleWriter` schreibt, ist das wie jeder Fehler beim Schreiben eine `IOException`; ihr Pfad ist `stdout` bzw. `stderr`. Ein Signal, das das Programm beendet, erhält es auf keinem System (V-13.56, ergänzt am 24.12.2026). `ConsoleReader` und `ConsoleWriter` lassen sich nicht mit `new` erzeugen, nicht ableiten und nicht kopieren und sind übertragbar.

**R-13.137 (Verbindungen und Prozesse).** `TcpStream` und `TcpReader` importieren `ByteReader`, `TcpStream` und `TcpWriter` `ByteWriter` (Abschnitt 25); eine TLS-Verbindung ist ein `TcpStream` (V-13.64) und hat damit beide. `ProcessReader` importiert `ByteReader`, `ProcessWriter` `ByteWriter` (Abschnitt 24). Keine vorhandene Signatur ändert sich.

- `readInto` liest aus demselben Puffer wie `read`, `readLine`, `readAll`, `readWithin` und `readLineWithin` der Klasse; Bytes und Text dürfen abwechselnd gelesen werden (R-13.76). Bytes kommen unverändert an, auch aus einem Prozess: Nur `readLine`, `readLineWithin` und `readAll` machen Text daraus und ersetzen dabei ungültiges UTF-8 durch U+FFFD (R-13.66, R-13.76).
- `writeBytes` wirft, wo `write` `false` liefert: auf eine Verbindung, deren Schreibrichtung beendet ist oder die die Gegenseite geschlossen oder abgebrochen hat, sobald das System es meldet (R-13.75), eine `NetException` mit dem Ziel der Verbindung als `path` (R-13.78), an einen Prozess, der seine Standardeingabe geschlossen oder geendet hat, eine `IOException` mit `program` als `path`. `write`, `writeText` und `writeLine` liefern weiter `false` (V-13.61, V-13.90).
- `flush()` tut nichts: Diese Klassen puffern nicht.
- Für ein herausgenommenes Ende gilt R-13.74: Nach `takeReader()` bzw. `takeWriter()` sind `readInto` bzw. `writeBytes` auf dem `TcpStream` ein Programmfehler.

**R-13.138 (Puffer).** `new BufferedReader(own ByteReader inner)` und `new BufferedWriter(own ByteWriter inner)` legen einen Puffer von 64 KiB vor einen Strom, mit einem zweiten Argument `i64 capacity` einen Puffer bis zu dieser Größe; `capacity` unter 1 wirft eine `ArgumentException`. `capacity` ist eine Obergrenze, kein Bedarf (präzisiert am 24.12.2026): Der Puffer beginnt mit höchstens 64 KiB und wächst nur mit den Bytes, die er aufnimmt. Der innere Strom gehört dem Puffer und wird mit ihm freigegeben.

- Ist `out` leer, liefert `BufferedReader.readInto(out)` 0, ohne den inneren Strom zu fragen (R-13.128). Sonst liefert es aus dem Puffer, solange dieser Bytes hält, ebenfalls ohne den inneren Strom zu fragen. Ist er leer, füllt ein Aufruf von `readInto` des inneren Stroms ihn; hat die letzte Füllung ihn ganz gebraucht, ist er dabei doppelt so groß, höchstens `capacity`. Ist `out` nicht kleiner als `capacity`, geht der Aufruf stattdessen am Puffer vorbei direkt in `out`.
- `BufferedWriter.writeBytes(data)` sammelt im Puffer, solange er mit `data` höchstens `capacity` Bytes enthält; auch eine Eingabe, die den leeren Puffer genau füllt, bleibt also darin, bis er das nächste Mal ausgeschrieben wird. Enthielte er mit `data` mehr als `capacity` Bytes, schreibt es zuerst aus, was im Puffer steht, in einem Stück an den inneren Strom. Danach geht `data`, wenn es nicht kleiner als `capacity` ist, ohne Umweg an den inneren Strom, sonst in den leeren Puffer (F-54, präzisiert am 30.12.2026). Die Reihenfolge der Bytes bleibt.
- `BufferedWriter.flush()` schreibt den Puffer aus und ruft `flush()` des inneren Stroms. Wirft der innere Strom beim Ausschreiben, ist der Puffer danach leer: Ein Teil ist womöglich schon geschrieben, ein zweiter Versuch schriebe ihn doppelt.

**R-13.139 (Freigabe gepufferter Schreiber).** Der Destruktor von `BufferedWriter` schreibt aus, was noch im Puffer liegt, ruft aber nicht `flush()` des inneren Stroms; der wird direkt danach freigegeben und tut dabei, was seine eigene Freigabe tut. Scheitert das Ausschreiben, gehen die Bytes ohne Ausnahme verloren (V-13.91): Eine Ausnahme aus einem Destruktor beendete das Programm (V-11). Dasselbe gilt für `TextWriter` und für den Puffer der Laufzeit in `FileWriter`. Wer Fehler sehen will, ruft vorher `flush()`.

**R-13.140 (`TextReader` über einem Strom).** `TextReader::of(own ByteReader inner)` liefert einen `TextReader` (R-13.31) über jedem Strom. `readLine()` liest wie bei einer Datei: LF trennt die Zeilen, ein CR unmittelbar vor LF entfällt, jedes andere CR bleibt, ein abschließendes LF erzeugt keine weitere Zeile, nach der letzten Zeile liefert jeder Aufruf `null`, solange nichts dazukommt, und ungültiges UTF-8 wirft beim Lesen der betroffenen Zeile eine `FormatException`; die Zeile ist danach verbraucht. Das Ende ist das des Stroms im Augenblick des Lesens (R-13.128): Über einer Datei, die wächst, liefert `readLine` nach `null` die neuen Zeilen, auch bei `File::openTextReader` (V-13.99). Eine letzte Zeile ohne LF, die schon geliefert ist, setzt es nicht fort; was dazukommt, ist die nächste Zeile. Der Leser hält Bytes, die er dem Strom schon entnommen hat; der Strom gehört ihm. Jeder `TextReader`, auch der von `File::openTextReader`, erhält `nodiscard string readAll() mut`: alles ab der nächsten ungelesenen Zeile bis zum Ende, unverändert (mit allen CR und LF), `""` am Ende; ungültiges UTF-8 wirft eine `FormatException`, und `readAll` hat dann nichts verbraucht: Der Leser steht wie vor dem Aufruf, ein weiteres `readAll` wirft wieder, solange nichts dazukommt, das eine am Ende abgebrochene Folge ergänzt, und `readLine` liefert die Zeilen einzeln, die davor und die danach (die betroffene wirft und ist verbraucht). Ein `TextReader` entsteht nur über `File::openTextReader`, `TextReader::of` und `TextReader::detect` (R-13.146).

**R-13.141 (`TextWriter`).** `TextWriter::of(own ByteWriter inner)` liefert einen `TextWriter`, der Text als UTF-8 in einen Puffer wie `BufferedWriter` schreibt: `write(text)`, `writeLine(line)` (`line` und ein LF, auf jedem System) und `flush()` wie in R-13.138. Ein `TextWriter` entsteht nur über `TextWriter::of`; `new` und Ableiten sind Fehler, ebenso bei `TextReader`. Für die Freigabe gilt R-13.139.

Kosten: Ein Aufruf über einen Mixin-Typ sucht die Fassung der tatsächlichen Klasse zur Laufzeit; generischer Code mit `R : ByteReader` wird je Typargument erzeugt und ruft sie direkt (R-7.26). Wer Byte für Byte liest oder schreibt, legt einen Puffer darüber; `copyTo` und `readToEnd` arbeiten in Stücken von 64 KiB.

Threads: Die Mixin-Typen `ByteReader`, `ByteWriter` und `Seekable` sind übertragbar, solange keine Klasse im Programm, die sie importiert, aus einem anderen Grund nicht übertragbar ist (R-16.7). Dieselbe Bedingung gilt für die Klassen, die einen Strom in einem Feld halten: für `BufferedReader` und `TextReader`, auch den von `File::openTextReader`, mit `ByteReader`, für `BufferedWriter` und `TextWriter` mit `ByteWriter`. Die übrigen Klassen dieses Abschnitts sind immer übertragbar. Eine eigene Klasse mit einem `shared`-Feld und `import ByteReader;` macht `ByteReader` im ganzen Programm nicht übertragbar; die Meldung nennt sie. Generischer Code mit `R : ByteReader & Transferable` ist davon nicht betroffen.

**R-13.145 (Hüllen und Ausnahmen).** Wirft `readInto` eines Stroms und liefert er danach weiter, wie es eine Verbindung mit Lesegrenze tut (R-13.142), setzen die Hüllen der Standardbibliothek fort: Nach einer Ausnahme aus `readInto` eines `BufferedReader` und aus `readLine` oder `readAll` eines `TextReader` über einem Strom (`TextReader::of` mit und ohne Zeichensatz, `TextReader::detect`) ist die Hülle in dem Zustand vor dem Aufruf, und ein weiteres Lesen liefert jedes Byte des Stroms genau einmal, in seiner Reihenfolge. Für die Hilfen des Mixins (R-13.129) gilt, auch an einem `BufferedReader`, was ihre Signatur zulässt (V-13.94): `readByte` und `readBytes` haben nichts gelesen; `copyTo` hat nach `out` geschrieben, was es gelesen hat, und ein zweiter Aufruf kopiert den Rest, nur die Zahl der Bytes des ersten Aufrufs geht verloren; bei `readFully` stehen die bis dahin gelesenen Bytes in `buf`, ihre Zahl geht verloren; was `readToEnd` und `skip` bis dahin gelesen haben, ist verbraucht. Wer nach einer Ausnahme fortsetzen will, liest mit `readInto`, auch dem eines `BufferedReader`, oder über einen `TextReader`.

**R-13.146 (Text in einem Zeichensatz lesen).** `TextReader::of(own ByteReader inner, Charset charset)` liefert einen `TextReader` über `inner`, der dessen Bytes in `charset` liest (R-13.143). `readLine()` und `readAll()` verhalten sich wie in R-13.140, mit zwei Unterschieden: Zeilen trennt LF in der Einheit des Zeichensatzes, in UTF-16 die zwei Bytes der Einheit U+000A an der Grenze einer Einheit, und ein CR in derselben Einheit unmittelbar davor entfällt; und ungültige Bytes werfen eine `EncodingException` statt der `FormatException`, auch in `Utf8`. Ihre `position` ist die Stelle des ersten betroffenen Bytes wie in R-13.143, gezählt ab dem Anfang des Stroms. Nach einem Fehler in `readLine` ist die betroffene Zeile verbraucht, und das nächste Lesen liefert die folgende; `readAll` hat nach einem Fehler nichts verbraucht (R-13.140). Eine ungerade Zahl von Bytes am Ende eines Stroms in UTF-16 ist ein solcher Fehler der letzten Zeile. Eine BOM am Anfang behandelt `of` nicht (R-13.144): Die des eigenen Zeichensatzes ist das Zeichen U+FEFF am Anfang der ersten Zeile, wie bei `TextReader::of(inner)` und `File::openTextReader`, die bleiben, wie sie sind (R-13.140); die Bytes jeder anderen bedeuten, was sie in diesem Zeichensatz bedeuten: In `Latin1` ergibt `EF BB BF` den Text `ï»¿`, in `Ascii` sind diese Bytes ungültig.

`TextReader::detect(own ByteReader inner)` bestimmt den Zeichensatz beim ersten Lesen aus den ersten Bytes des Stroms (R-13.144): Steht dort eine BOM von UTF-8 oder UTF-16, liest der `TextReader` in diesem Zeichensatz, und die BOM entfällt: Die erste Zeile beginnt hinter ihr, und ein Strom, der nur aus einer BOM besteht, ist leer; sonst liest er UTF-8 ab dem ersten Byte. In beiden Fällen gilt der vorige Absatz, auch die `EncodingException`; die BOM zählt bei `position` mit. Für die BOM liest der `TextReader` nur nach, solange die ersten Bytes noch der Anfang einer BOM sein können (`EF`, `EF BB`, `FE` oder `FF`): Eine erste Zeile, die schon da ist, kommt ohne weiteres Lesen, auch wenn sie kürzer ist als eine BOM. Ein Strom, der kürzer ist als eine BOM, ist UTF-8; solange er noch kein Byte geliefert hat, steht nichts fest.

**R-13.147 (Text in einem Zeichensatz schreiben).** `TextWriter::of(own ByteWriter inner, Charset charset)` liefert einen `TextWriter` (R-13.141), der Text in `charset` schreibt. `writeLine(line)` schreibt `line` und ein LF in der Einheit des Zeichensatzes. Der Schreiber schreibt keine BOM; wer eine will, schreibt `Charsets::bom(charset)` in den Strom, bevor er ihn übergibt. Lässt sich ein Zeichen nicht darstellen, wirft `write` eine `EncodingException` mit der Stelle des ersten solchen Zeichens im Text dieses Aufrufs und schreibt von diesem Text nichts; bei `writeLine` fehlt dann auch das LF. Was frühere Aufrufe geschrieben haben, bleibt im Puffer. `TextWriter::of(inner)` schreibt weiter UTF-8.

Nicht enthalten: Ereignisse und nicht blockierendes Lesen, eine Zeitgrenze im Mixin (die Lesegrenze gibt es an Verbindungen, R-13.142; `readWithin` bleibt an TCP), Kompression und Archive (die Bibliothek `creslib.compress`, V-13.92), Codepages des Systems und weitere Zeichensätze, wahlfreies Schreiben und Dateien zum Lesen und Schreiben zugleich.
