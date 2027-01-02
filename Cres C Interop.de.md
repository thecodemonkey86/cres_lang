# Cres C-Anbindung (Kapitel 15)

[English](Cres%20C%20Interop.md)

Dieses Dokument ist Kapitel 15 der Sprachspezifikation; alle Kapitel zeigt das „Cres Spezifikationsgerüst“. Es legt fest, wie ein Cres-Programm Funktionen einer C-Bibliothek aufruft: die Deklaration mit `extern`, welche Typen über die Grenze gehen und wie, Handles für Objekte, die C verwaltet, das Laden der Bibliothek und die Sicherheitsgrenze, die festlegt, welche Projekte C-Code mitbringen dürfen und welche Garantien dann noch gelten.

Alle Festlegungen sind entschieden (siehe „Cres Designentscheidungen“, Abschnitt 12, und die Meilensteine M10, M35 und M64 im Implementierungsplan). V-15.1 bis V-15.9 wurden am 27.11.2026 angenommen, V-15.10 bis V-15.20 (C-Quellen, die der Compiler mitbaut, optionale Bibliotheken und Rückrufe von C nach Cres) am 7.12.2026, V-15.21 bis V-15.29 (C++-Quellen und installierte Pakete) am 24.12.2026; die Regeln, die auf ihnen beruhen, nennen sie. Jede normative Regel trägt eine Nummer `R-15.n`. Die Regeln stehen nach ihrem Inhalt, nicht überall nach ihrer Nummer: R-15.29 in Abschnitt 2 und R-15.18 in Abschnitt 4. Die Nummer 23 ist nicht vergeben. Die Konformitätstests liegen in `conformance/ch15_c_interop/`.

## 0. Ergänzungen beim Ausformulieren (angenommen am 27.11.2026, V-15.10 bis V-15.20 am 7.12.2026, V-15.21 bis V-15.29 am 24.12.2026)

| Nr. | Festlegung |
|---|---|
| V-15.1 | Ein Handle-Typ wird als eigene Typdeklaration neben der `extern`-Klasse geschrieben: `extern("demo") handle Counter(demo_counter_free);`. `handle` ist nur direkt nach `extern(…)` ein Schlüsselwort und bleibt sonst ein gewöhnlicher Name. |
| V-15.2 | Der Name einer Methode in einer `extern`-Klasse ist zugleich der Name des C-Symbols; eine Umbenennung gibt es nicht. Methoden einer `extern`-Klasse lassen sich deshalb nicht überladen. |
| V-15.3 | Ein Parameter `byte[]` oder `mut byte[]` wird in C zu **zwei** Parametern: Zeiger auf das erste Element und Länge als `size_t`. |
| V-15.4 | Ein `string`, den C zurückgibt, gehört weiter C: Cres kopiert ihn sofort und gibt den Zeiger nie frei. Zeichenketten, die der Aufrufer freigeben muss, bildet man über Handles ab. |
| V-15.5 | Alle C-Bibliotheken eines Programms werden vor `main` geladen und alle Symbole aufgelöst. Fehlt etwas, läuft das Programm nicht: Der Releasemodus meldet es beim Bauen, der Debugmodus beim Start als Programmfehler (Exit-Code 2). Das wird ein neuer zulässiger Unterschied in R-12.5. |
| V-15.6 | Vor jedem C-Aufruf werden Standard- und Fehlerausgabe von Cres geleert, damit Ausgaben von Cres und C in der Reihenfolge erscheinen, in der sie entstehen (R-12.4). Dazu muss auch C seine Puffer leeren (R-15.11, ergänzt am 24.12.2026). |
| V-15.7 | Neuer Eintrag `nativePaths` in `cres.yaml`: Ordner relativ zum Projektverzeichnis, in denen C-Bibliotheken beim Bauen und beim Laden zuerst gesucht werden. |
| V-15.8 | Eine Bibliothek „bringt C-Code mit“, wenn sie `native: true` ist oder von einer Bibliothek abhängt, die C-Code mitbringt. Jede Kante zu einer solchen Bibliothek braucht `allowNative: true`. So entscheidet das Programm über seine direkten Abhängigkeiten über alles C darunter, und jede Bibliothek dazwischen hat ihre C-Abhängigkeiten selbst freigegeben. |
| V-15.9 | Neue Art von Programmfehler `NativeError` (R-9.2) für Fehler an der Grenze: ein Argument, das sich nicht nach C umwandeln lässt, ein Ergebnis, das sich nicht nach Cres umwandeln lässt, eine fehlende Bibliothek oder ein fehlendes Symbol beim Start. |
| V-15.10 | Neuer Eintrag `nativeLibraries` in `cres.yaml` eines Projekts mit `native: true`: eine Liste von Einträgen mit `name` (der Name aus `extern("…")`). Ein Eintrag mit `sources` (C-Dateien relativ zum Projektverzeichnis) nennt eine Bibliothek, die der Compiler baut; dazu `include` (Ordner), `defines` und `libs` (Systembibliotheken zum Binden), die letzten beiden auch je Plattform (`definesWindows`, `libsLinux`, `libsMacos` und so weiter). |
| V-15.11 | Der Compiler übersetzt die Quellen mit dem C-Compiler der Plattform als C17 mit Optimierung, in beiden Modi gleich. Ein gebautes Programm enthält sie direkt (keine eigene Datei neben dem Programm); mit `shared: true` am Eintrag entsteht stattdessen eine gemeinsam genutzte Bibliothek neben dem Programm (R-15.20). Exportiert werden genau die Symbole, die `extern`-Klassen und Handle-Typen nennen; der C-Code braucht dafür keine Markierung. Fehlt der C-Compiler oder scheitert er, ist das ein Fehler beim Bauen bzw. vor `main`, der die Bibliothek und die Meldung des C-Compilers nennt. |
| V-15.12 | Die Prüfsumme (R-11.29) einer Bibliothek mit `nativeLibraries` umfasst auch jede Datei aus `sources`, jede Datei in und unter einem Ordner, in dem eine Quelle liegt, und jede Datei in und unter den Ordnern aus `include`; im Projektverzeichnis selbst zählen nur C-Quellen und Kopfdateien (R-15.20, berichtigt am 24.12.2026). Eine Quelle oder ein `include`-Ordner außerhalb des Projektverzeichnisses ist ein Fehler. |
| V-15.13 | Ein Eintrag ohne `sources` beschreibt eine fertige Bibliothek: `files` (auch je Plattform) nennt Dateinamen, die statt des Namens aus R-15.4 der Reihe nach versucht werden (`libmariadb.so.3`, `libmysqlclient.so.21`); `optional: true` nimmt die Bibliothek von R-15.12 aus. |
| V-15.14 | Eine optionale Bibliothek wird beim ersten Aufruf einer ihrer Methoden oder bei der ersten Frage nach ihr geladen, einmal je Programm; dabei werden alle ihre deklarierten Symbole aufgelöst. `NativeLibrary::isAvailable(name)` in `cres.native` sagt, ob das gelang, `NativeLibrary::problem(name)` liefert sonst die Meldung, `NativeLibrary::file(name)` die geladene Datei. Der Name nennt eine optionale Bibliothek des Programms; ein anderer Name ist ein Programmfehler (`NativeError`). Ein Aufruf in eine Bibliothek, die nicht verfügbar ist, ist ein Programmfehler (`NativeError`). Im Releasemodus wird eine optionale Bibliothek nicht beim Bauen gebunden. |
| V-15.15 | `Func<P₁, …, Pₙ, R>` ist als Parameter einer `extern`-Methode erlaubt. `Pᵢ` sind Ganzzahl- und Gleitkommatypen, `bool`, `byte`, `string`, `string?` (kopiert wie in R-15.8) und `byte[]` (Zeiger und Länge, kopiert); `R` ist ein Ganzzahl- oder Gleitkommatyp, `bool`, `byte` oder `void`. Handles, Klassen und Funktionstypen sind in einem Rückruf Fehler. |
| V-15.16 | Ein geliehener Parameter `Func<…> f` wird in C zu zwei Parametern: dem Funktionszeiger `R (*)(void* ctx, P₁, …, Pₙ)` und dem Kontext `void* ctx`, den C als erstes Argument zurückgibt. C darf die Funktion nur aufrufen, bis der Aufruf der `extern`-Methode endet. |
| V-15.17 | Ein Parameter `own Func<…> f` verschiebt den Funktionswert nach C und wird zu drei Parametern: Funktionszeiger, Kontext und `void (*release)(void* ctx)`. C darf die Funktion aufrufen, bis es `release` genau einmal aufgerufen hat; damit gibt Cres den Funktionswert frei, wenn der Rückruf gerade läuft, erst nach seiner Rückkehr (R-15.26, ergänzt am 24.12.2026). |
| V-15.18 | C darf einen Rückruf und `release` nur auf dem Thread aufrufen, der den Rückruf übergeben hat, und nur, während dieser Thread in einem Aufruf einer `extern`-Methode oder der Freigabefunktion eines Handles steht (geändert am 23.12.2026; vorher genügte irgendein Thread in einem solchen Aufruf). Ein Rückruf von einem anderen Thread ist ein Programmfehler (`NativeError`). Im Rückruf gelten die Leihen des umgebenden Aufrufs weiter; der Rückruf darf selbst `extern`-Methoden aufrufen. |
| V-15.19 | Verlässt eine Exception einen Rückruf, ist das ein Programmfehler (`NativeError`, die Meldung nennt die Exception): Die Rahmen von C lassen sich nicht abwickeln. Der Rückruf liefert C den Wert 0, und das Programm endet, sobald der Aufruf der `extern`-Methode zurückkehrt. R-15.16 erlaubt C den Aufruf von Cres-Code nur noch über Rückrufe nach V-15.16 bis V-15.18. |
| V-15.20 | Eine `extern`-Methode hat höchstens 24 Parameter in C (ein `byte[]` zählt zwei, ein `Func` zwei oder drei); mehr ist ein Fehler an der Deklaration, in allen Implementierungen. |
| V-15.21 | Die Endung einer Quelle legt die Sprache fest: `.c` ist C17, `.cpp`, `.cc` und `.cxx` sind C++. Groß- und Kleinschreibung zählt nicht. Jede andere Endung ist ein Fehler. Eine Bibliothek darf beide Sprachen mischen. |
| V-15.22 | Neuer Schlüssel `cppStandard` an einem Eintrag mit C++-Quellen: `17`, `20` oder `latest`, ohne Angabe `17`. `latest` ist der neueste Standard, den der C++-Compiler anbietet; er wechselt mit dem Compiler. |
| V-15.23 | C++ wird mit Exceptions und vollständigem Abwickeln übersetzt, in beiden Modi gleich; `__cplusplus` nennt den gewählten Standard. Die C++-Standardbibliothek bindet der Compiler selbst; `libs` nennt sie nicht. |
| V-15.24 | Eine Funktion, die eine `extern`-Klasse oder ein Handle-Typ nennt, darf keine C++-Exception verlassen. Geschieht es bei einer Bibliothek mit C++-Quellen doch, ist das ein Programmfehler (`NativeError`), dessen Meldung die Funktion und den Text der Exception nennt; kein `catch` in Cres fängt ihn. |
| V-15.25 | Neuer Schlüssel `dynamicRuntime: true`, nur zusammen mit `shared: true`: Unter Windows entsteht die Bibliothek mit der dynamischen Laufzeit (`/MD`), damit sie gegen fertige Pakete binden kann. |
| V-15.26 | Ein Eintrag in `include`, `libPaths` und `binPaths` darf mit `${NAME}` beginnen: dem Wert der Umgebungsvariable `NAME`. Nur ein solcher Eintrag darf außerhalb des Projekts liegen. |
| V-15.27 | Neuer Schlüssel `libPaths`: Ordner, in denen der Binder die Bibliotheken aus `libs` zuerst sucht. `include`, `libPaths` und `binPaths` gibt es auch je Plattform. |
| V-15.28 | Neuer Schlüssel `binPaths`: Ordner mit DLLs, die eine Bibliothek unter Windows zur Laufzeit braucht. `run`, `test` und der Interpreter suchen dort vor `PATH`; `build` kopiert nichts. |
| V-15.29 | Ordner nach V-15.26 gehen nicht in die Prüfsumme (R-11.29) ein und werden nicht veröffentlicht; ihr Text in `cres.yaml` schon. Der Schlüssel des Bau-Caches umfasst ihre Werte und die Umgebungsvariablen, die C-Compiler, C++-Compiler und Binder selbst lesen. |

## 1. Deklaration

**R-15.1 (extern-Klasse).** Eine `extern`-Klasse deklariert Funktionen einer C-Bibliothek:

```
externClassDecl : 'export'? 'extern' '(' STRING ')' 'class' IDENT '{' externMember* '}' ;
externMember    : accessLabel | externMethod ;
externMethod    : 'static' returnType IDENT '(' paramList? ')' ';' ;
```

Die Zeichenkette in Klammern ist der Name der Bibliothek (R-15.4). Die Klasse steht wie jede Typdeklaration in einem Paket und wird wie eine Klasse mit statischen Methoden verwendet: `Zlib::crc32(0, data)`. `extern` ist ein reserviertes Wort.

**R-15.2 (Inhalt).** Eine `extern`-Klasse enthält nur statische Methoden ohne Rumpf. Felder, Konstruktoren, ein Destruktor, `copy`, Instanzmethoden, Methoden mit Rumpf, Konstanten, Basisklassen, Mixin-Importe und Typ-Parameter sind Fehler. Von einer `extern`-Klasse kann man keine Objekte erzeugen, nicht erben und sie nicht als Typ einer Variablen verwenden. Sichtbarkeits-Labels und `export` gelten wie bei anderen Klassen (R-7.2, Kapitel 11); Methoden vor dem ersten Label sind also `private`.

**R-15.3 (Symbolnamen).** Der Name einer Methode ist der Name des C-Symbols (V-15.2). Zwei Methoden gleichen Namens in einer `extern`-Klasse sind ein Fehler. Deklarieren zwei `extern`-Klassen eines Programms dasselbe Symbol derselben Bibliothek, müssen beide Deklarationen dieselbe Signatur haben; sonst ist das ein Fehler an der zweiten. Zwei gleiche Namen meinen dieselbe Bibliothek, wenn beide Klassen im selben Projekt stehen oder keines der beiden Projekte einen Eintrag für den Namen hat (R-15.19). Auch ein Handle-Typ deklariert ein Symbol, seine Freigabefunktion (R-15.5): Eine Methode dieses Namens muss `static void NAME(own H x)` mit einem Handle-Typ `H` lauten, sonst ist das ebenfalls ein Fehler an der zweiten Deklaration (ergänzt am 24.12.2026).

Ein Schlüsselwort von C17 wie `register` kann kein Symbol sein. Vorbehalten sind außerdem `main` und alle Namen, die mit `rt_`, `rn_` oder `cres_` beginnen: Sie gehören zum übersetzten Programm. Jeder dieser Namen ist ein Fehler an der Deklaration. Jeder andere Name einer C-Funktion ist erlaubt, auch wenn eine Implementierung ihn in ihrer eigenen Laufzeit benutzt (ergänzt am 24.12.2026).

**R-15.4 (Name der Bibliothek).** Der Name besteht aus Buchstaben, Ziffern, `_`, `-` und `.`, ist nicht leer und enthält keine Pfadtrenner. Er wird je Plattform zu einem Dateinamen: unter Linux `lib<name>.so`, unter macOS `lib<name>.dylib`, unter Windows `<name>.dll` (zum Binden `<name>.lib`). Gesucht wird zuerst in den Ordnern aus `nativePaths` (V-15.7) in ihrer Reihenfolge, dann an den Orten, die das System für Bibliotheken vorsieht. Ein Eintrag in `nativeLibraries` (R-15.19) ändert das für eine Bibliothek: Der Compiler baut sie selbst (R-15.20), oder sie trägt andere Dateinamen (R-15.21).

**R-15.5 (Handle-Typ).** Ein Handle-Typ steht für ein Objekt, das C verwaltet (V-15.1):

```
externHandleDecl : 'export'? 'extern' '(' STRING ')' 'handle' IDENT '(' IDENT ')' ';' ;
```

Der Name in Klammern ist eine C-Funktion derselben Bibliothek mit der Signatur `void f(void*)`, die das Objekt freigibt; für ihn gilt R-15.3. In C ist ein Handle ein undurchsichtiger Zeiger (`void*`). Ein Handle-Typ hat keine Member; Cres-Code kann ihn nur halten, leihen, übergeben und freigeben.

```
extern("demo") handle Counter(demo_counter_free);

extern("demo") class Demo {
public:
    static own Counter? demo_counter_new(i64 start);
    static i64 demo_counter_next(mut Counter c);
}
```

## 2. Typen über die Grenze

**R-15.6 (Erlaubte Typen).** Parameter und Rückgabetypen von Methoden einer `extern`-Klasse bilden sich so auf C ab:

| Cres | als Parameter | als Rückgabe |
|---|---|---|
| `i8`, `i16`, `i32`, `i64` | `int8_t` … `int64_t` | ebenso |
| `ui8`, `ui16`, `ui32`, `ui64` | `uint8_t` … `uint64_t` | ebenso |
| `f32`, `f64` | `float`, `double` | ebenso |
| `bool` | `bool` (C99) | ebenso |
| `byte` | `uint8_t` | ebenso |
| `string` | `const char*`, kopiert (R-15.7) | `const char*`, kopiert (R-15.8) |
| `string?` | – | wie `string`; `NULL` wird `null` |
| `byte[]` | `const uint8_t*`, `size_t` (R-15.9) | – |
| `mut byte[]` | `uint8_t*`, `size_t` (R-15.9) | – |
| Handle `H` (geliehen) | `void*` (R-15.10) | – |
| `mut H` | `void*` (R-15.10) | – |
| `own H` | `void*`, Besitz geht an C (R-15.10) | `void*`, Besitz geht an Cres |
| `own H?` | – | `void*`; `NULL` wird `null` |
| `Func<P₁, …, Pₙ, R>` | Funktionszeiger und Kontext (R-15.24, R-15.25) | – |
| `own Func<P₁, …, Pₙ, R>` | Funktionszeiger, Kontext und `release` (R-15.26) | – |
| `void` | – | `void` |

Andere Typen sind ein Fehler an der Deklaration, darunter `char`, Klassen, Enums, Tupel, Funktionstypen als Rückgabe, Arrays anderer Elementtypen, nullbare Grundwerte, `shared` und `weak`. `own` steht nur vor Handles und vor `Func`; vor jedem anderen Typ (`own string`) ist es ein Fehler, weil kein Besitz an C ginge (ergänzt am 24.12.2026).

Eine C-Funktion mit veränderlicher Zahl von Argumenten, etwa `int printf(const char*, ...)`, lässt sich nicht deklarieren, auch nicht mit einer festen Zahl von Parametern: Auf manchen Plattformen erwartet sie ihre Argumente an anderen Stellen und liest sonst falsche Werte. Der Compiler kann das nicht erkennen; es ist eine der Bedingungen aus R-15.16. Ein Programm ruft sie über eine eigene C-Funktion mit festen Parametern auf (R-15.20) (ergänzt am 24.12.2026).

**R-15.29 (Anzahl der Parameter).** Eine `extern`-Methode hat höchstens 24 Parameter in C (V-15.20): Ein `byte[]` zählt zwei, ein `Func` zwei, ein `own Func` drei, jeder andere Parameter einen. Mehr ist ein Fehler an der Deklaration. Dieselbe Grenze gilt für einen Rückruf (R-15.24), dessen Kontext mitzählt.

**R-15.7 (string als Parameter).** C bekommt eine nur lesbare Sicht auf den String in UTF-8 mit abschließendem Nullbyte. Sie gilt nur für die Dauer des Aufrufs; C darf sie weder ändern noch danach verwenden. Ob die Implementierung dafür eine Kopie anlegt, ist nicht festgelegt. Enthält der String das Zeichen U+0000, ist das ein Programmfehler (`NativeError`, V-15.9), bevor C aufgerufen wird.

**R-15.8 (string als Rückgabe).** Den zurückgegebenen Zeiger liest Cres bis zum ersten Nullbyte und kopiert den Inhalt in einen neuen String (V-15.4). Kein gültiges UTF-8 ist ein Programmfehler (`NativeError`). `NULL` ergibt bei `string?` den Wert `null` und ist bei `string` ein Programmfehler (`NativeError`).

**R-15.9 (byte[]).** Ein Parameter `byte[]` ist für die Dauer des Aufrufs lesend geliehen, `mut byte[]` veränderbar (Kapitel 5); C erhält Zeiger und Anzahl der Elemente (V-15.3). C darf über `mut byte[]` die Elemente ändern, nicht die Länge. Bei Länge 0 darf der Zeiger beliebig sein, auch `NULL`. Was C in ein `mut byte[]` geschrieben hat, steht nach dem Aufruf darin, auch wenn er mit einem Programmfehler endet (R-15.28) und nur noch `finally`-Blöcke und Destruktoren es lesen (ergänzt am 24.12.2026).

**R-15.10 (Handles).** Ein Handle-Typ besteht nur als `own`-Wert; `shared H`, `weak H` und `copy` eines Handles sind Fehler. Ein Parameter `H` leiht das Handle lesend, `mut H` veränderbar, beide nur für die Dauer des Aufrufs. Ein Parameter `own H` verschiebt das Handle nach C: Cres gibt es danach nicht mehr frei. Ein Rückgabewert `own H` gehört Cres; `NULL` ist dabei ein Programmfehler (`NativeError`), bei `own H?` wird es `null`. Gibt Cres ein Handle frei (Kapitel 5, R-12.11), ruft es die Freigabefunktion aus R-15.5 genau einmal auf. Auch das ist ein C-Aufruf: Cres leert vorher seine Ausgaben, und C darf darin Rückrufe rufen und mit `release` freigeben, wie in einem Aufruf einer `extern`-Methode (R-15.27, R-15.28; ergänzt am 24.12.2026).

## 3. Aufrufe

**R-15.11 (Ablauf).** Ein Aufruf einer Methode einer `extern`-Klasse läuft so ab:
1. Die Argumente werden ausgewertet wie bei jedem Aufruf (R-8.2).
2. Sie werden nach R-15.6 bis R-15.10 umgewandelt; schlägt das fehl, endet das Programm mit `NativeError`, und C wird nicht aufgerufen. Handles und Rückrufe, die mit `own` übergeben werden sollten, sind dann nicht an C gegangen: Cres gibt sie beim Aufräumen frei, das letzte Argument zuerst. Das gilt ebenso, wenn die optionale Bibliothek fehlt (R-15.22) (ergänzt am 24.12.2026).
3. Standard- und Fehlerausgabe werden geleert (V-15.6).
4. Die C-Funktion wird aufgerufen.
5. Das Ergebnis wird umgewandelt (R-15.8, R-15.10); danach enden alle Leihen des Aufrufs, und die Sichten aus R-15.7 verlieren ihre Gültigkeit.

Eine C-Funktion wirft keine Exceptions, auch keine von C++ (R-15.31); Fehler meldet sie über ihren Rückgabewert, den Cres-Code prüft und gegebenenfalls in eine Exception übersetzt.

Cres leert nur seine eigenen Puffer. Schreibt eine C-Funktion selbst auf die Standard- oder Fehlerausgabe, leert sie ihre Puffer (`fflush`), bevor sie zurückkehrt oder einen Rückruf aufruft; sonst ist nicht festgelegt, wann ihre Ausgabe erscheint. Eine gemeinsam genutzte Bibliothek kann eine eigene C-Laufzeit mit eigenen Puffern haben, die Cres nicht erreicht (ergänzt am 24.12.2026).

**R-15.12 (Laden).** Alle Bibliotheken, die `extern`-Klassen und Handle-Typen eines Programms nennen, werden vor `main` geladen, und jedes deklarierte Symbol wird aufgelöst (V-15.5), auch wenn das Programm es nie aufruft. Fehlt eine Bibliothek oder ein Symbol, meldet der Releasemodus das beim Bauen; der Debugmodus beendet das Programm vor `main` mit `NativeError` und Exit-Code 2. Ausgenommen sind optionale Bibliotheken (R-15.22); eine Bibliothek mit `files` (R-15.21) wird in beiden Modi beim Start geladen und nicht beim Bauen gebunden.

## 4. Sicherheitsgrenze

**R-15.13 (native).** Nur ein Projekt mit `native: true` in seiner `cres.yaml` darf `extern`-Klassen und Handle-Typen deklarieren; sonst ist jede solche Deklaration ein Fehler. Das gilt für Programme wie für Bibliotheken.

**R-15.14 (Freigabe).** Eine Bibliothek bringt C-Code mit, wenn sie `native: true` ist oder von einer Bibliothek abhängt, die C-Code mitbringt (V-15.8). Jede Abhängigkeit auf eine solche Bibliothek braucht in der `cres.yaml` des abhängigen Projekts `allowNative: true`, lokal wie aus dem Verzeichnis:

```yaml
dependencies:
  - name: acme.zlib
    version: "1.2"
    allowNative: true
```

Fehlt die Freigabe, ist das ein Fehler an dieser Anforderung, der die Bibliothek nennt, die den C-Code enthält. `allowNative: true` an einer Abhängigkeit ohne C-Code ergibt eine Warnung.

**R-15.15 (Sichtbarkeit).** Die Ausgabe von `project` zeigt bei jeder Bibliothek, ob sie C-Code mitbringt. In `cres.lock` (R-11.30) trägt jeder Eintrag einer Bibliothek mit `native: true` die Zeile `native: true`; weil die Prüfsumme `cres.yaml` umfasst (R-11.29), fällt auch eine nachträglich hinzugefügte Markierung auf.

**R-15.16 (Garantien).** Die Prüfungen der Kapitel 4 bis 6 gelten für den Cres-Code eines Programms unverändert, auch an Aufrufen von `extern`-Methoden. R-12.6 (kein undefiniertes Verhalten) gilt für ein Programm mit C-Code nur, solange sich jede aufgerufene C-Funktion an ihre Deklaration hält:
- sie hat die Signatur, die R-15.6 aus der Deklaration ergibt, und keine veränderliche Zahl von Argumenten;
- sie liest und schreibt nur den Speicher, den sie erhalten hat, und nur in den Grenzen aus R-15.9;
- sie behält keinen Zeiger auf übergebene Strings oder Arrays über den Aufruf hinaus;
- sie gibt keinen Speicher frei, der Cres gehört, und ein geliehenes Handle nicht;
- keine C++-Exception verlässt sie; für Bibliotheken mit C++-Quellen legt R-15.31 fest, was dann geschieht;
- sie ruft Cres-Code nur über Rückrufe nach R-15.24 bis R-15.28 auf und startet keine Threads, die nach dem Aufruf Cres-Werte berühren;
- sie ruft einen geliehenen Rückruf nur bis zum Ende des Aufrufs, einen übernommenen nur bis zu seinem `release`, und `release` genau einmal (R-15.25, R-15.26).

Für ein Programm, das `cres.native` benutzt (R-15.18), gilt R-12.6 ebenso nur, solange nie zwei Threads zugleich den Inhalt eines `Parcel` benutzen (R-13.94) und jeder Aufruf von `Native` eine Adresse, eine Signatur und Argumente nennt, die zur gerufenen Funktion oder Methode passen (R-13.95).

Verletzt ein Programm oder sein C-Code eine dieser Bedingungen, legt die Spezifikation das Verhalten des Programms nicht fest. Die Prüfung dieser Bedingungen ist nicht Aufgabe des Compilers; deshalb muss jede Stelle, an der sie gelten müssen, nach R-15.13 und R-15.14 ausdrücklich zugelassen sein.

Aufrufe von C werden nicht gegeneinander gesperrt: Ruft ein Programm Funktionen einer Bibliothek aus mehreren Threads zugleich auf (R-16.23), muss die Bibliothek das erlauben. Erlaubt sie es nicht, sorgt das Programm dafür, dass immer nur ein Thread sie ruft, zum Beispiel mit einem `Mutex`, der das Handle besitzt (R-16.38) (ergänzt am 24.12.2026).

**R-15.18 (cres.native).** Das Paket `cres.native` der Standardbibliothek (R-13.94, R-13.95, R-13.97) greift an den Prüfungen der Sprache vorbei: Es trägt Werte ungeprüft über Threadgrenzen und ruft C-Funktionen und eingebaute Methoden über ihren Namen auf. Es gehört deshalb auf die C-Seite dieser Grenze: Einen Typ aus `cres.native` darf nur ein Projekt mit `native: true` benutzen; in jedem anderen Projekt ist das `using` oder der qualifizierte Name ein Fehler. Für Bibliotheken, die es benutzen, gilt R-15.14 wie für jede Bibliothek mit `native: true`.

## 5. Bauen und Ausführen

**R-15.17 (Beide Modi).** C-Aufrufe verhalten sich im Debug- und im Releasemodus gleich (R-12.5 mit der Ergänzung aus V-15.5). Wie eine Implementierung die Bibliothek anbindet, ist ihr überlassen (präzisiert am 24.12.2026): `crescc` erzeugt Prototypen und direkte Aufrufe und bindet die Bibliothek beim Bauen; der Interpreter `cresi` lädt sie zur Laufzeit und ruft über `Native::callC` auf (R-13.95, Werkzeuge T-4.4); der Interpreter von `cresc` lädt sie zur Laufzeit und ruft über `libffi` auf. Wie das gebaute Programm die Bibliothek zur Laufzeit findet (Suchpfad, Kopie neben das Programm), bleibt der Implementierung überlassen, solange R-15.4 gilt. Außer der ausführbaren Datei braucht ein gebautes Programm nur die gemeinsam genutzten Bibliotheken, die es benutzt: Eine mitgebaute liegt neben ihm (R-15.20), eine fertige findet es nach R-15.4. Den Bau-Cache braucht es nicht, und ein späterer Bau in einen anderen Ordner ändert es nicht (ergänzt am 24.12.2026).

## 6. Bibliotheken in cres.yaml

**R-15.19 (nativeLibraries).** Ein Projekt mit `native: true` kann in seiner `cres.yaml` unter `nativeLibraries` C-Bibliotheken beschreiben (V-15.10, V-15.13). Jeder Eintrag der Liste hat einen `name`, den Namen aus `extern("…")` (R-15.4), und gilt für die `extern`-Klassen und Handle-Typen des eigenen Projekts. Haben zwei Projekte eines Programms je einen Eintrag desselben Namens, oder hat ihn nur eines von beiden, sind das zwei Bibliotheken: Jeder Aufruf geht an die Bibliothek des Projekts, das die Methode deklariert. Ein Eintrag mit `sources` nennt eine Bibliothek, die der Compiler baut (R-15.20), ein Eintrag ohne `sources` eine fertige Bibliothek (R-15.21, R-15.22). Eine Bibliothek ohne Eintrag ist eine fertige Bibliothek nach R-15.4 und R-15.12.

| Schlüssel | Bedeutung | erlaubt |
|---|---|---|
| `name` | Name der Bibliothek wie in `extern("…")` | immer, Pflicht |
| `sources` | C- und C++-Dateien (R-15.30), relativ zum Projektverzeichnis | – |
| `cppStandard` | Standard der C++-Quellen: `17`, `20` oder `latest` (R-15.30) | nur mit einer C++-Quelle |
| `include` | Ordner, in denen der Compiler Kopfdateien sucht (R-15.32) | nur mit `sources` |
| `defines` | Makros der Form `NAME` oder `NAME=WERT` | nur mit `sources` |
| `libs` | Bibliotheken, gegen die gebunden wird | nur mit `sources` |
| `libPaths` | Ordner, in denen der Binder die Bibliotheken aus `libs` zuerst sucht (R-15.32) | nur mit `sources` |
| `binPaths` | Ordner mit DLLs, die die Bibliothek zur Laufzeit braucht (R-15.32) | nur mit `sources` |
| `shared` | `true`: Die Bibliothek wird eine eigene gemeinsam genutzte Bibliothek (R-15.20) | nur mit `sources` |
| `dynamicRuntime` | `true`: unter Windows mit der dynamischen Laufzeit (R-15.33) | nur mit `shared: true` |
| `files` | Dateinamen, die statt des Namens aus R-15.4 versucht werden | nur ohne `sources` |
| `optional` | `true`: Die Bibliothek darf fehlen (R-15.22) | nur ohne `sources` |

`include`, `defines`, `libs`, `libPaths`, `binPaths` und `files` gibt es zusätzlich je Plattform, mit der Endung `Windows`, `Linux` oder `Macos` (`definesWindows`, `libsLinux`, `filesMacos`); die Einträge der eigenen Plattform kommen zu den allgemeinen hinzu.

Fehler sind: `nativeLibraries` ohne `native: true`; ein Eintrag ohne `name`; ein unbekannter Schlüssel (R-11.13); zwei Einträge mit demselben Namen; eine Quelle oder ein Ordner aus `include`, `libPaths` oder `binPaths` außerhalb des Projektverzeichnisses, außer nach R-15.32; das Projektverzeichnis selbst in `libPaths` oder `binPaths`; eine Quelle, die es nicht gibt; dieselbe Quelle zweimal; eine leere Liste `sources`; `sources` zusammen mit `optional` oder `files`; ein Schlüssel ohne `sources`, der nach der Tabelle `sources` braucht. Ein Eintrag, dessen Namen keine `extern`-Deklaration des Projekts nennt, ergibt eine Warnung.

```yaml
native: true
nativeLibraries:
  - name: demo
    sources: [native/demo.c, native/util.c]
    include: [native/include]
    defines: [DEMO_FAST=1]
    libsLinux: [m]
  - name: mariadb
    optional: true
    filesWindows: [libmariadb.dll]
    filesLinux: [libmariadb.so.3, libmysqlclient.so.21]
```

**R-15.20 (Mitgebaute Bibliothek).** Eine Bibliothek mit `sources` übersetzt der Compiler selbst, mit dem C-Compiler der Plattform, als C17 und mit Optimierung (für C++ gilt R-15.30), im Debug- wie im Releasemodus gleich (V-15.11). Der C-Compiler sucht Kopfdateien im Ordner der jeweiligen Quelle, in den Ordnern aus `include` und an den Orten des Systems. Ein gebautes Programm enthält die Bibliothek direkt; neben dem Programm entsteht dafür keine Datei. Mit `shared: true` entsteht stattdessen eine gemeinsam genutzte Bibliothek. Sie liegt in beiden Modi neben dem Programm und gehört zu ihm; von dort lädt es sie wie eine fertige. Im Bau-Cache liegt die Fassung, aus der kopiert wird und die der Interpreter lädt (Werkzeuge T-8.4) (ergänzt am 24.12.2026). Sichtbar für das Programm sind genau die Funktionen, die die `extern`-Klassen und Handle-Typen des Projekts für diese Bibliothek nennen; der C-Code braucht dafür keine Markierung. R-15.12 gilt unverändert: Ein deklariertes Symbol, das die Quellen nicht definieren, ist ein Fehler beim Bauen bzw. vor `main`. Fehlt der C-Compiler oder meldet er einen Fehler, ist das ein Fehler beim Bauen, im Interpreter ein Fehler vor `main`; die Meldung nennt die Bibliothek und gibt die Meldung des C-Compilers wieder. `diagnose`, `fmt` und der Sprachserver rufen den C-Compiler nie auf.

Zwei Bibliotheken eines Programms, die beide direkt in das Programm gebunden werden, dürfen dasselbe C-Symbol nicht definieren; der Binder meldet das als Fehler. `shared: true` an einer der beiden trennt sie. Auch mit dem übersetzten Programm darf eine direkt gebundene Bibliothek nicht zusammenstoßen: Keine ihrer Quellen definiert nach außen sichtbar `main`, einen Namen, der mit `rt_`, `rn_` oder `cres_` beginnt (R-15.3), oder eine Funktion der C-Standardbibliothek. Was nur die eigene Quelle benutzt, ist in C mit `static` nicht nach außen sichtbar (ergänzt am 24.12.2026).

Zur Bibliothek gehören ihre Quellen, jede Datei in und unter einem Ordner, in dem eine Quelle liegt, und jede Datei in und unter den Ordnern aus `include`, `libPaths` und `binPaths`, auch denen der anderen Plattformen. Ordner, die mit einer Umgebungsvariable beginnen (R-15.32), gehören nicht dazu. Ist der Ordner einer Quelle oder einer aus `include` das Projektverzeichnis selbst, zählen darin nur die C-Quellen und Kopfdateien (Endungen `c`, `cc`, `cpp`, `cxx`, `h`, `hh`, `hpp`, `hxx`), nicht seine übrigen Dateien und nicht seine Unterordner. Nie zählen Dateien mit der Endung `.cres` und alles, dessen Name mit einem Punkt beginnt. Bindet eine Quelle eine Kopfdatei von anderswo ein, etwa mit `#include "../other/e.h"`, gehört diese nur dazu, wenn `include` ihren Ordner nennt. Die Dateien der Bibliothek gehen in die Prüfsumme des Projekts ein (R-11.29, V-15.12) und werden mit ihm veröffentlicht (R-11.21) (berichtigt am 24.12.2026).

Ändern sich eine dieser Dateien, der Eintrag in `cres.yaml` oder die deklarierten Symbole, wird die Bibliothek neu gebaut, ebenso, wenn sich der Wert einer Umgebungsvariable nach R-15.32 ändert oder einer, die Compiler oder Binder selbst lesen (V-15.29). Ein Interpreter, der selbst nicht baut, lehnt eine Bibliothek ab, die nicht zu ihren heutigen Dateien passt: Das Programm endet vor `main` mit `NativeError` und Exit-Code 2, und die Meldung nennt den Befehl, der sie baut (Werkzeuge T-4.7). Mehrere Läufe dürfen dieselbe Bibliothek zugleich bauen und benutzen (ergänzt am 24.12.2026).

**R-15.21 (Dateinamen).** `files` an einer fertigen Bibliothek nennt Dateinamen ohne Pfad, die anstelle des Namens aus R-15.4 der Reihe nach versucht werden, an denselben Orten wie dort (V-15.13); die erste Datei, die sich laden lässt, gilt. Ein Dateiname mit Pfadtrenner ist ein Fehler. Eine Bibliothek mit `files` wird auch im Releasemodus erst beim Start des Programms geladen (R-15.12); fehlt sie oder eines ihrer Symbole, endet das Programm in beiden Modi vor `main` mit `NativeError` und Exit-Code 2.

**R-15.22 (Optionale Bibliothek).** Eine Bibliothek mit `optional: true` ist von R-15.12 ausgenommen (V-15.13, V-15.14): Das Programm startet auch, wenn sie fehlt. Sie wird geladen, wenn das Programm zum ersten Mal eine ihrer Methoden aufruft oder mit `NativeLibrary` (R-13.97) nach ihr fragt, höchstens einmal je Programm; dabei werden alle Symbole aufgelöst, die das Programm für sie deklariert. Sie ist verfügbar, wenn die Datei geladen ist und kein Symbol fehlt. Der Aufruf einer Methode einer Bibliothek, die nicht verfügbar ist, ist ein Programmfehler (`NativeError`); die Meldung nennt die Bibliothek und den Grund. Ein Handle einer optionalen Bibliothek kann nur entstehen, wenn sie verfügbar ist. Im Releasemodus wird eine optionale Bibliothek nicht beim Bauen gebunden; beide Modi verhalten sich gleich.

```
using cres.native.NativeLibrary;

if (NativeLibrary::isAvailable("mariadb")) {
    connect();
} else {
    Console::error(NativeLibrary::problem("mariadb") ?? "");
}
```

**R-15.30 (C++-Quellen).** Die Endung einer Quelle legt die Sprache fest (V-15.21): `.c` ist C, `.cpp`, `.cc` und `.cxx` sind C++, ohne Rücksicht auf Groß- und Kleinschreibung. Jede andere Endung ist ein Fehler. Eine Bibliothek darf beide Sprachen mischen; für beide gilt R-15.20.

`cppStandard` nennt den Standard der C++-Quellen (V-15.22): `17`, `20` oder `latest`, ohne Angabe `17`. `latest` ist der neueste Standard, den der C++-Compiler anbietet. Was er enthält, wechselt mit dem Compiler; eine Bibliothek, die andere bauen, nennt deshalb besser einen festen Standard. Ein anderer Wert ist ein Fehler, ebenso `cppStandard` an einem Eintrag ohne C++-Quelle.

C++ wird in beiden Modi gleich übersetzt (V-15.23): Exceptions sind eingeschaltet, und wird eine innerhalb der Bibliothek gefangen, laufen die Destruktoren aller Objekte dazwischen. Das Makro `__cplusplus` hat den Wert des gewählten Standards. Globale Objekte entstehen vor `main`. Die Standardbibliothek von C++ bindet der Compiler selbst; `libs` nennt sie nicht. Fehlt der C++-Compiler, gilt R-15.20 wie für den C-Compiler.

Über die Grenze gehen auch hier nur die Typen aus R-15.6. Eine Funktion, die eine `extern`-Klasse oder ein Handle-Typ nennt, ist in C++ mit `extern "C"` erklärt. Ihr Name darf kein Schlüsselwort von C++ sein; sonst scheitert das Bauen.

**R-15.31 (C++-Exceptions).** Eine Funktion, die eine `extern`-Klasse oder ein Handle-Typ nennt, darf keine C++-Exception verlassen (V-15.24). Verlässt doch eine die Funktion einer Bibliothek mit C++-Quellen, ist das ein Programmfehler (`NativeError`):
- Die Meldung nennt die Funktion und, wenn die Exception von `std::exception` erbt, ihren Text aus `what()`; Bytes darin, die kein gültiges UTF-8 sind, erscheinen als `?`. Nach 1.000 Bytes darf eine Implementierung den Text abschneiden.
- Kein `catch` in Cres fängt ihn. Das Programm endet wie bei jedem Programmfehler (R-9.2, Exit-Code 2); die Destruktoren von C++ und von Cres laufen.
- Das gilt auch für eine Freigabefunktion (R-15.5) und auf jedem Thread von Cres.
- Ist im selben Aufruf vorher ein Rückruf gescheitert (R-15.28), bleibt dessen Fehler der gemeldete.

Für eine fertige Bibliothek gilt R-15.16: Was geschieht, wenn eine Exception sie verlässt, ist nicht festgelegt. Dasselbe gilt für eine Exception auf einem Thread, den C++ selbst gestartet hat; nach den Regeln von C++ endet das Programm dann.

**R-15.32 (Ordner installierter Pakete).** Ein Eintrag in `include`, `libPaths` und `binPaths` ist ein Ordner relativ zum Projektverzeichnis und in ihm, oder er beginnt mit `${NAME}` (V-15.26). Dann steht er für den Wert der Umgebungsvariable `NAME` und den Rest des Eintrags; `NAME` besteht aus Buchstaben, Ziffern und `_`, der Rest ist leer oder beginnt mit einem Pfadtrenner. `${` an anderer Stelle und ein anderer Name sind Fehler.

Die Variable wird erst gelesen, wenn die Bibliothek gebaut oder geladen wird. Ist sie dann nicht gesetzt oder leer, ist ihr Wert kein absoluter Pfad oder gibt es den Ordner nicht, ist das ein Fehler beim Bauen, im Interpreter ein Fehler vor `main`; die Meldung nennt die Bibliothek, den Schlüssel und die Variable. `diagnose`, `fmt`, `lock` und der Sprachserver lesen sie nicht.

In den Ordnern aus `libPaths` sucht der Binder die Bibliotheken aus `libs` zuerst (V-15.27); unter Linux und macOS findet auch das laufende Programm sie dort. `binPaths` nennt Ordner mit DLLs für Windows (V-15.28): Startet der Compiler das Programm (`run`, `test`) oder führt der Interpreter es aus, werden DLLs dort vor den Ordnern aus `PATH` gesucht. Ein Programm, das man selbst startet, findet seine DLLs auf den Wegen des Systems; `build` kopiert nichts. Auf anderen Plattformen hat `binPaths` keine Wirkung.

**R-15.33 (Dynamische Laufzeit).** Mit `dynamicRuntime: true` entsteht eine Bibliothek unter Windows mit der dynamischen Laufzeit von Microsoft (`/MD`) statt mit der statischen (V-15.25). Fertige C++-Pakete sind üblicherweise so gebaut, und beide Arten lassen sich nicht zusammen binden. Der Schlüssel braucht `shared: true`; ohne ist er ein Fehler. Auf dem Zielrechner muss die Laufzeit von Microsoft dann installiert sein. Auf anderen Plattformen hat der Schlüssel keine Wirkung.

## 7. Rückrufe

**R-15.24 (Funktionstyp als Parameter).** Ein Parameter einer `extern`-Methode darf den Typ `Func<P₁, …, Pₙ, R>` haben (V-15.15); C kann den übergebenen Funktionswert dann aufrufen. Die Typen eines Rückrufs bilden sich so ab:

| Cres | Parameter `Pᵢ` des Rückrufs (von C nach Cres) | Ergebnis `R` (von Cres nach C) |
|---|---|---|
| Ganzzahl- und Gleitkommatypen, `bool`, `byte` | wie in R-15.6 | wie in R-15.6 |
| `string` | `const char*`; Cres kopiert bis zum ersten Nullbyte | – |
| `string?` | wie `string`; `NULL` wird `null` | – |
| `byte[]` | `const uint8_t*`, `size_t`; Cres kopiert die Elemente | – |
| `void` | – | `void` |

Andere Typen sind ein Fehler an der Deklaration, darunter Handles, Klassen, Funktionstypen, `string` als Ergebnis und Parameter mit `mut` oder `own`. Die Werte, die der Rückruf erhält, sind Kopien: Sie gelten über den Rückruf hinaus, und C behält seinen Speicher. `NULL` für einen Parameter vom Typ `string` und ein String, der kein gültiges UTF-8 ist, sind Programmfehler (`NativeError`); der Rückruf läuft dann nicht. Ein Funktionstyp ist kein Rückgabetyp einer `extern`-Methode.

**R-15.25 (Geliehener Rückruf).** Ein Parameter `Func<P₁, …, Pₙ, R> f` wird in C zu zwei Parametern (V-15.16): dem Funktionszeiger `R (*)(void* ctx, P₁, …, Pₙ)` und dem Kontext `void* ctx`. C übergibt den Kontext bei jedem Aufruf unverändert als erstes Argument. Der Funktionswert ist für die Dauer des Aufrufs geliehen: C darf die Funktion nur aufrufen, bis der Aufruf der `extern`-Methode zurückkehrt, und Zeiger und Kontext danach nicht mehr verwenden. Als Argument steht ein Lambda oder ein vorhandener Funktionswert, wie bei jedem Parameter eines Funktionstyps (R-10.16). Methoden sind keine Werte (Kapitel 4); eine Methode wird in ein Lambda gehüllt.

```
extern("demo") class Demo {
public:
    static i64 demo_each(byte[] data, Func<byte, bool> visit);
}
```

```c
int64_t demo_each(const uint8_t* data, size_t n, bool (*visit)(void* ctx, uint8_t), void* ctx) {
    int64_t seen = 0;
    for (size_t i = 0; i < n && visit(ctx, data[i]); i++)
        seen++;
    return seen;
}
```

**R-15.26 (Übernommener Rückruf).** Ein Parameter `own Func<P₁, …, Pₙ, R> f` verschiebt den Funktionswert nach C (V-15.17) und wird zu drei Parametern: Funktionszeiger, Kontext und `void (*release)(void* ctx)`. C darf die Funktion aufrufen, auch in späteren Aufrufen von `extern`-Methoden desselben Threads (R-15.27), bis es `release` mit dem Kontext aufgerufen hat; `release` wird genau einmal aufgerufen. Mit `release` gibt Cres den Funktionswert frei; die Destruktoren der erfassten Werte laufen in diesem Moment (R-12.11). C darf `release` auch aufrufen, während der Rückruf läuft, zum Beispiel weil er sich selbst abmeldet oder durch einen anderen ersetzt: Er läuft dann zu Ende und benutzt seine erfassten Werte weiter, und freigegeben werden sie genau einmal, sobald sein äußerster Lauf zurückkehrt und bevor C weiterläuft (ergänzt am 24.12.2026). Ein Aufruf des Rückrufs nach `release` und ein zweites `release` sind Verstöße gegen R-15.16; eine Implementierung, die sie bemerkt, beendet das Programm mit `NativeError`.

**R-15.27 (Threads und Schachtelung).** C darf einen Rückruf und `release` nur auf dem Thread aufrufen, der den Rückruf übergeben hat, und nur, während dieser Thread in einem Aufruf einer `extern`-Methode oder der Freigabefunktion eines Handles (R-15.10) steht (V-15.18). Das gilt für einen geliehenen Rückruf (R-15.25) wie für einen übernommenen (R-15.26). Ein Rückruf oder `release` auf einem anderen Thread ist ein Programmfehler (`NativeError`), gleich ob C den Thread selbst gestartet hat oder ob es ein Thread von Cres ist, der seinerseits in einem Aufruf einer `extern`-Methode steht: Das Programm endet sofort mit Exit-Code 2, ohne dass der Rückruf läuft und ohne dass Destruktoren laufen (Ausnahme von R-9.14). Was ein Lambda erfasst, muss deshalb nicht übertragbar sein (R-16.7): Zwei Threads führen denselben Funktionswert nie zugleich aus (präzisiert am 24.12.2026). Im Rückruf gelten die Leihen des umgebenden Aufrufs weiter; was dieser Aufruf `mut` verliehen hat, kann das Lambda nach den Regeln der Kapitel 5 und 10 nicht erfassen. Ein Rückruf darf selbst `extern`-Methoden aufrufen, auch solche mit Rückrufen. Die Ausgaben von Cres werden vor der Rückkehr eines Rückrufs nach C geleert, wie vor einem C-Aufruf (R-15.11).

**R-15.28 (Fehler im Rückruf).** Die Rahmen von C lassen sich nicht abwickeln (V-15.19). Verlässt eine Exception einen Rückruf, ist das deshalb ein Programmfehler (`NativeError`), dessen Meldung die Klasse und die Meldung der Exception nennt; kein `catch` um den Aufruf der `extern`-Methode fängt sie. Ein Programmfehler im Rückruf bleibt der Programmfehler, der er ist. In beiden Fällen kehrt der Rückruf mit dem Wert 0 seines Ergebnistyps (`false`, `0.0`) nach C zurück, weitere Rückrufe und `release` desselben Programms kehren sofort zurück, ohne dass Cres-Code läuft (was ein übernommener Rückruf erfasst hat, wird dann nicht mehr freigegeben), und sobald der Aufruf der `extern`-Methode zurückkehrt, endet das Programm mit dem Programmfehler (R-9.2, Exit-Code 2); die Destruktoren laufen wie bei jedem Programmfehler. C muss deshalb damit rechnen, dass ein Rückruf 0 liefert.

## 8. Beispiel

`cres.yaml` einer Bibliothek, die zlib anbindet:

```yaml
name: acme.zlib
version: 1.0.0
type: library
sources: [src]
native: true
```

`src/acme/zlib/Zlib.cres`:

```
package acme.zlib;

extern("z") class ZlibC {
public:
    static ui32 crc32(ui32 crc, byte[] data);
}

export class Crc32 {
public:
    static ui32 of(byte[] data) {
        return ZlibC::crc32(0, data);
    }
}
```

Ein Programm, das sie nutzt, gibt sie frei (R-15.14):

```yaml
name: app
version: 0.1.0
type: executable
main: src/main.cres
sources: [src]
dependencies:
  - name: acme.zlib
    version: "1.0"
    allowNative: true
```

### C++ anbinden

Cres ruft Funktionen mit den Typen aus R-15.6 auf, keine Klassen, Templates oder Überladungen von C++. Zwischen beiden steht deshalb eine Brücke: eine C++-Datei mit Funktionen in `extern "C"`. Ein C++-Objekt wird dabei ein Handle, dessen Freigabefunktion `delete` aufruft. Dieses Projekt bindet `std::regex` an:

`cres.yaml`:

```yaml
name: acme.pattern
version: 1.0.0
type: library
sources: [src]
native: true
nativeLibraries:
  - name: rx
    sources: [native/rx.cpp]
```

`native/rx.cpp`:

```cpp
#include <exception>
#include <regex>
#include <string>

struct Rx {
    std::regex pattern;
    std::string problem;
};

extern "C" Rx* rx_new(const char* pattern) {
    Rx* rx = new Rx();
    try {
        rx->pattern = pattern;
    } catch (const std::exception& e) {
        rx->problem = e.what();
    }
    return rx;
}

extern "C" void rx_free(Rx* rx) { delete rx; }

extern "C" const char* rx_problem(const Rx* rx) {
    return rx->problem.empty() ? nullptr : rx->problem.c_str();
}

extern "C" bool rx_matches(Rx* rx, const char* text) {
    try {
        return std::regex_match(text, rx->pattern);
    } catch (const std::exception& e) {
        rx->problem = e.what();
        return false;
    }
}
```

`src/acme/pattern/Pattern.cres`:

```
package acme.pattern;

extern("rx") handle Rx(rx_free);

extern("rx") class RxC {
public:
    static own Rx rx_new(string pattern);
    static string? rx_problem(Rx rx);
    static bool rx_matches(mut Rx rx, string text);
}

export class PatternError : Exception {
public:
    constructor(string message) : base(message) { }
}

export class Pattern {
private:
    own Rx rx;

    void check() {
        string? problem = RxC::rx_problem(rx);
        if (problem != null) {
            throw new PatternError(problem);
        }
    }

public:
    constructor(string pattern) {
        rx = RxC::rx_new(pattern);
        check();
    }

    bool matches(string text) mut {
        bool found = RxC::rx_matches(mut rx, text);
        check();
        return found;
    }
}
```

Jede Funktion, in der C++ werfen kann, fängt die Exception und legt ihren Text ab; Cres fragt danach und wirft seine eigene. Vergisst die Brücke ein `catch`, endet das Programm mit `NativeError` und dem Text der Exception (R-15.31).

Ein installiertes Paket findet die Brücke über eine Umgebungsvariable (R-15.32), hier ein Paket `vision` im Ordner `VISION_DIR`:

```yaml
native: true
nativeLibraries:
  - name: vision
    sources: [native/vision.cpp]
    shared: true
    dynamicRuntime: true
    include: ["${VISION_DIR}/include"]
    libPaths: ["${VISION_DIR}/lib"]
    binPathsWindows: ["${VISION_DIR}/bin"]
    libs: [vision_core]
```

- Welche Variable eine Bibliothek braucht, gehört in ihre Beschreibung; der Name steht nur in ihrer `cres.yaml`.
- Speicher gibt immer die Seite frei, die ihn angelegt hat: Handles gehen an die Freigabefunktion der Brücke, Texte kopiert Cres. So dürfen Programm und Brücke verschiedene Laufzeiten haben.
- Ein ausgeliefertes Programm braucht die DLLs des Pakets neben sich oder im Suchpfad des Zielrechners, mit `dynamicRuntime` unter Windows auch die Laufzeit von Microsoft und unter Linux die gemeinsam genutzte Standardbibliothek von C++.
- Wird ein Paket unter demselben Pfad erneuert, bemerkt der Bau-Cache das nicht; `crescc cache clean` leert ihn.

## 9. Änderungen an anderen Kapiteln

Mit diesem Kapitel haben sich die folgenden Stellen geändert (eingetragen am 27.11.2026). `Cres.g4` und die Parser von `cresc` und `crescc` folgten mit der Umsetzung in M10 (27.11.2026).

| Stelle | Änderung |
|---|---|
| Gerüst, Kapitel 2 | `extern` in der Liste der reservierten Wörter |
| `Cres.g4` | `externClassDecl` und `externHandleDecl` als Typdeklarationen |
| R-9.2 | neue Art `NativeError` (V-15.9) |
| R-11.13 | Einträge `native` und `nativePaths` (V-15.7) |
| R-11.15 | `allowNative` an Abhängigkeiten |
| R-11.30 | Zeile `native: true` in `cres.lock` |
| R-12.5 | fehlende Bibliothek: beim Bauen bzw. beim Start (V-15.5) |
| R-12.6 | Verweis auf die Grenze aus R-15.16 |

Mit den Regeln R-15.19 bis R-15.22 und R-15.24 bis R-15.29 (M35, eingetragen am 7.12.2026):

| Stelle | Änderung |
|---|---|
| R-11.13 | Eintrag `nativeLibraries` (R-15.19) |
| R-11.21, R-11.29 | Die C-Dateien nach R-15.20 gehören zum veröffentlichten Quelltext und zur Prüfsumme |
| R-13.95, R-13.97 | `Native::callCb` für Rückrufe im Interpreter; `NativeLibrary` |
| R-10.16 | Lambdas als Argumente von `extern`-Methoden |
| R-15.4, R-15.6, R-15.12, R-15.16 | Verweise auf mitgebaute und optionale Bibliotheken und auf Rückrufe |
| Werkzeuge | `fmt` schreibt `extern("…")` ohne Leerzeichen; der Zwischenspeicher umfasst die C-Quellen |

Mit den Regeln R-15.30 bis R-15.33 (M64, eingetragen am 24.12.2026):

| Stelle | Änderung |
|---|---|
| R-11.13, R-11.29 | C++-Quellen und die Ordner aus `libPaths` und `binPaths` |
| R-13.97 | `NativeLibrary` bei gleichen Namen in mehreren Projekten |
| R-15.3, R-15.19 | Eine Bibliothek mit Eintrag gehört ihrem Projekt; gleiche Namen in zwei Projekten sind zwei Bibliotheken |
| R-15.11, R-15.16, R-15.20 | C++-Exceptions; C++ neben C; was einen neuen Bau auslöst |
| Werkzeuge | `CRES_CXX`; der Zwischenspeicher umfasst C++-Quellen und die Umgebung der Compiler (T-8.4) |

## 10. Konformitätstests

Die Testprogramme liegen in `conformance/ch15_c_interop/`. Die Tests bringen eine kleine C-Bibliothek `native/crestest.c` mit, die der Testlauf vor den Tests mit dem C-Compiler der Plattform übersetzt; die Projekte der Tests nennen ihren Ordner in `nativePaths`. Tests zu R-15.20 bringen ihre C-Quellen im eigenen Ordner mit.

| Regeln | Akzeptiert bzw. Laufzeit | Abgelehnt |
|---|---|---|
| R-15.1, R-15.2 | `l01_call_integers` | `n01_extern_with_body`, `n02_extern_field`, `n03_extern_instance`, `n28_extern_base_class`, `n29_shared_extern_class` |
| R-15.3 | `l28_same_symbol_two_libraries`, `l29_symbol_named_like_local`, `l58_symbols_named_like_the_runtime`, `l59_free_function_as_method` | `n04_overloaded_symbol`, `n05_conflicting_signatures`, `n38_c_keyword_as_symbol`, `n39_reserved_symbol`, `n40_main_as_symbol`, `n41_reserved_free_function`, `n43_free_function_other_signature`, `n44_free_function_borrows_handle` |
| R-15.4 | – | `n06_library_name_with_path` |
| R-15.5, R-15.10 | `l02_handle_release`, `l03_handle_to_c`, `l62_free_function_calls_and_releases_callback`; `l57_handle_after_failed_callback`, `l63_callback_fails_in_free_function` (Laufzeit: `NativeError`) | `n07_shared_handle`, `n08_handle_copy` |
| R-15.6 | `l04_floats_and_bool`, `l64_cpp_all_types` | `n09_class_parameter`, `n10_char_parameter`, `n17_function_result`, `n42_own_string_parameter` |
| R-15.7, R-15.8 | `l05_strings`; `l06_null_string`, `l11_invalid_utf8`, `l12_nul_in_string` (Laufzeit: `NativeError`) | – |
| R-15.9 | `l07_byte_arrays`; `l56_bytes_after_failed_callback` (Laufzeit: `NativeError`) | `n11_byte_array_return` |
| R-15.11 | `l08_output_order`; `l54_arguments_of_a_failed_call`, `l55_arguments_for_a_missing_library` (Laufzeit: `NativeError`) | – |
| R-15.12 | `l09_missing_symbol`, `l69_missing_library_beside_file_names` (Laufzeit: Exit-Code 2 im Debugmodus, Fehler beim Bauen im Releasemodus) | – |
| R-15.13 | – | `n12_extern_without_native` |
| R-15.14, R-15.15 | `l10_allowed_dependency`, `a01_allow_native_without_c_code` | `n13_not_allowed`, `n14_not_allowed_indirect`, `n30_lock_without_native` |
| R-15.18 | `l13_native_parcel` | `n15_native_package_without_native`, `n47_new_native`, `n48_new_native_library` |
| R-13.94 (24.12.2026) | `a04_parcel_transferable`, `l48_parcel_holds_any_value` (Laufzeit: `NativeError`) | – |
| R-15.19 | `a02_native_library_not_used`, `l39_library_name_in_two_projects`, `l40_library_name_in_two_projects_shared`; `l43_library_name_without_entry` (Laufzeit: `NativeError`) | `n21_source_outside_project`, `n22_built_and_optional`, `n23_native_libraries_without_native`, `n24_library_listed_twice`, `n26_missing_source`, `n27_unknown_library_entry`, `n35_library_directory_outside`, `n49_library_directory_is_project`, `n45_source_listed_twice`, `n46_empty_sources` |
| R-15.20 | `l14_built_from_sources`, `l60_sources_with_the_same_name`, `l61_shared_beside_linked_library`, `l65_cpp_same_class_shared` | – |
| R-15.21 | `l18_file_names`; `l67_file_names_missing`, `l68_file_names_without_symbol` (Laufzeit: `NativeError` in beiden Modi) | `n25_file_name_with_path` |
| R-15.22, R-13.97 | `l15_optional_library`, `l30_optional_library_threads`, `l66_optional_library_in_two_projects`, `l70_library_file_path`; `l16_optional_missing_call`, `l17_optional_missing_symbol` (Laufzeit: `NativeError`) | – |
| R-15.24, R-15.25 | `l19_callback_numbers`, `l20_callback_text`, `l26_callback_bad_text` (Laufzeit: `NativeError`) | `n16_handle_in_callback`, `n19_callback_string_result`, `n20_callback_mut_parameter` |
| R-15.26 | `l22_callback_stored`, `l50_callback_releases_itself`; `l52_destructor_fails_after_release` (Laufzeit: `DestructorError`) | – |
| R-15.27 | `l21_callback_nested`, `l41_callback_in_release`, `l47_callbacks_per_thread`; Laufzeit mit `NativeError`: `l25_callback_foreign_thread`, `l44_callback_other_cres_thread` bis `l46_callback_lent_other_thread` | – |
| R-15.28 | `l23_callback_exception`, `l24_callback_program_error`, `l42_error_while_thread_in_c`, `l51_callback_throws_after_release`, `l53_release_after_failed_callback` (Laufzeit: Exit-Code 2) | – |
| R-15.29 | `l27_many_parameters` | `n18_too_many_parameters` |
| R-15.30 | `l31_cpp_sources`, `l37_cpp_standard_20`, `l38_cpp_standard_latest`, `l64_cpp_all_types`, `l65_cpp_same_class_shared` | `n31_source_neither_c_nor_cpp`, `n32_unknown_cpp_standard`, `n33_cpp_standard_without_cpp` |
| R-15.31 | `l32_cpp_exception`, `l33_cpp_exception_without_text`, `l34_cpp_exception_in_release`, `l35_cpp_exception_in_thread`, `l36_cpp_exception_through_callback` (Laufzeit: `NativeError`) | – |
| R-15.32 | – | `n36_variable_inside_path`, `n37_variable_name` |
| R-15.33 | – | `n34_dynamic_runtime_not_shared` |

Ordner außerhalb des Projekts (R-15.32) und `dynamicRuntime` (R-15.33) prüft `check.py native` mit einem kleinen Paket, das es selbst baut.

R-15.16 und R-15.17 sind nicht durch einzelne Programme prüfbar; sie werden durch den Vergleich beider Modi in allen Laufzeittests dieses Kapitels abgedeckt.
