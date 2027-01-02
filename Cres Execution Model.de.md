# Cres Ausführungsmodell (Kapitel 12)

[English](Cres%20Execution%20Model.md)

Dieses Dokument ist Kapitel 12 der Sprachspezifikation; alle Kapitel zeigt das „Cres Spezifikationsgerüst“. Es legt fest, wie Debug- und Releasemodus zusammenhängen, welches Verhalten eines Programms beobachtbar ist, worin sich die Modi unterscheiden dürfen, wie ein Programm startet und endet und was bei erschöpften Ressourcen geschieht.

Alle Festlegungen sind entschieden (siehe „Cres Designentscheidungen“, Abschnitte 1 und 25). Jede normative Regel trägt eine Nummer `R-12.n`. Die Konformitätstests liegen in `conformance/ch12_execution/`.

## 0. Ergänzungen beim Ausformulieren (angenommen am 21.11.2026)

| Nr. | Festlegung |
|---|---|
| V-12.1 | `args` in `main` enthält nur die Argumente, nicht den Programmnamen (wie Java und C#). |
| V-12.2 | Jede Implementierung garantiert mindestens 10 000 verschachtelte Methodenaufrufe, bevor ein Stacküberlauf eintreten darf. |

## 1. Zwei Modi, eine Sprache

**R-12.1 (Modi).** Ein Programm wird im **Debugmodus** oder im **Releasemodus** übersetzt; ohne Angabe gilt der Debugmodus. Der Modus entscheidet über Prüfungen zur Laufzeit (R-12.5) und über bedingte Kompilierung (R-11.24). Davon unabhängig ist die Umsetzung, die das Programm ausführt (präzisiert am 24.12.2026): `crescc` übersetzt es in ein natives Programm, der Interpreter `cresi` führt es ohne C-Compiler aus, und der Interpreter in `cresc` dient als Gegenprobe. Eine konforme Umsetzung (R-1.5) kennt beide Modi; eine mit nur einem ist höchstens für diesen konform (R-14.7; präzisiert am 28.12.2026).

**R-12.2 (Gemeinsamer Weg).** Beide Modi durchlaufen dasselbe Frontend: bedingte Kompilierung, Parsen, Namensauflösung, Typprüfung, Ownership- und Null-Prüfung. Ein Programm, das in einem Modus abgelehnt wird, wird auch im anderen abgelehnt, außer der Unterschied liegt in einem Zweig, der nur in einem Modus aktiv ist (`#if debug`). Wie eine Umsetzung das geprüfte Programm weiter übersetzt, ist ihr überlassen; verlangt ist dasselbe beobachtbare Verhalten (R-12.4, R-12.5; präzisiert am 24.12.2026).

**R-12.3 (Referenz).** Der Interpreter in Cres (seit M21; seit M32 das Programm `cresi`, das auch `crescc run --interp` startet; davor der in `cresc`, der als Gegenprobe bleibt) ist die Referenzimplementierung. Der Codegenerator von `crescc` wird gegen ihn getestet. Ist für ein Programm nur ein Verhalten erlaubt, ist der Codegenerator fehlerhaft, wenn das übersetzte Programm sich außerhalb der zulässigen Unterschiede (R-12.5) beobachtbar anders verhält (R-12.4). Mit mehreren Threads können mehrere Verhalten erlaubt sein (R-12.6), und ein Lauf des Interpreters zeigt nur eines davon. Dann ist der Codegenerator erst fehlerhaft, wenn das übersetzte Programm ein Verhalten zeigt, das nicht erlaubt ist, wenn also etwas in einer Reihenfolge geschieht, die R-16.18 ausschließt. Eine andere Reihenfolge ungeordneter Ausgaben ist kein Fehler (präzisiert am 28.12.2026).

## 2. Beobachtbares Verhalten

**R-12.4 (Was beobachtbar ist).** Beobachtbar sind
- die Ausgabe auf Standard- und Fehlerausgabe in ihrer Reihenfolge,
- die Inhalte geschriebener Dateien und Verzeichnisse,
- die gelesene Eingabe in ihrer Reihenfolge,
- der Exit-Code und ob das Programm endet.

Ein einzelner Aufruf, der auf Standard- oder Fehlerausgabe schreibt oder von der Standardeingabe liest, wird nicht mit einem solchen Aufruf eines anderen Threads verzahnt (R-16.18).

Nicht beobachtbar sind Laufzeit, Speicherverbrauch, Adressen von Objekten und die Reihenfolge von Vorgängen, die keine der obigen Wirkungen haben.

**R-12.5 (Zulässige Unterschiede).** Debug- und Releasemodus müssen dasselbe beobachtbare Verhalten zeigen; sind mehrere erlaubt (R-12.6), erlauben beide Modi dieselben (präzisiert am 28.12.2026). Unterscheiden dürfen sie sich nur in diesen Punkten:

| Punkt | Debug | Release | Regel |
|---|---|---|---|
| Ganzzahlüberlauf | Programmfehler | Rechnung modulo 2ⁿ | R-4.14 |
| Schiebeweite außerhalb des Bereichs | Programmfehler | modulo Bitbreite | R-4.16 |
| `cast` zwischen Ganzzahlen außerhalb des Zielbereichs | Programmfehler | untere Bits | R-4.9 |
| `cast` von Gleitkomma außerhalb des Bereichs, NaN | Programmfehler | Sättigung, NaN → 0 | R-4.10 |
| Stacktrace in Meldungen | immer, außer in den Fällen aus R-9.16 | der Implementierung überlassen | R-9.16 |
| Stacküberlauf, Speichermangel | Programmfehler | Programmfehler, aber an anderer Stelle möglich | R-12.10 |
| Code in `#if debug` bzw. `#if release` | aktiv bzw. inaktiv | umgekehrt | R-11.24 |
| Fehlende C-Bibliothek oder fehlendes Symbol, wenn die Bibliothek weder `files` noch `optional: true` hat; mit einem davon verhalten sich beide Modi gleich (R-15.21, R-15.22; präzisiert am 29.12.2026) | Programmfehler vor `main` (`NativeError`) | Fehler beim Bauen | R-15.12 |

Programmfehler lassen sich in keinem Modus fangen (Kapitel 9, R-9.14). Meldet ein Modus einen Programmfehler und rechnet der andere weiter, wählt der Fehler deshalb nie einen `catch`-Zweig. Für bedingt übersetzten Code (R-11.24) gilt diese Einschränkung nicht: Unter `#if debug` und `#if release` darf ein Programm je Modus verschiedene Exceptions werfen und so in derselben `try`-Anweisung verschiedene `catch`-Zweige nehmen (präzisiert am 28.12.2026).

Nicht vom Modus, sondern von der Umsetzung hängt ab, was `Env::executablePath()` liefert: in einem interpretierten Programm den Interpreter, in einem übersetzten das Programm selbst (R-13.44; ergänzt am 24.12.2026). Ebenso hängt von der Umsetzung ab, welche Methoden von `Native` es gibt (Kapitel 13, Abschnitt 28).

**R-12.6 (Kein undefiniertes Verhalten).** Für jedes übersetzte Programm legt die Spezifikation das beobachtbare Verhalten fest, bis auf die Punkte in R-12.5 und die Stellen, an denen Kapitel 13 ein Ergebnis ausdrücklich offenlässt, etwa weil `equals` oder `compareTo` eines Schlüssels sich nicht an seine Bedingungen hält (R-13.16, R-13.17, R-13.124); auch dort bleibt es bei einem der genannten Ergebnisse (präzisiert am 1.1.2027). Es gibt kein undefiniertes Verhalten: keine ungültigen Speicherzugriffe (Kapitel 5), keine Null-Dereferenzierung (Kapitel 6), keine uninitialisierten Werte (R-4.46), eine feste Auswertungsreihenfolge (R-8.2) und festgelegtes Verhalten bei Überlauf. Für Programme mit C-Code oder `cres.native` gilt das nur unter den Bedingungen aus R-15.16. Ein Programm mit mehreren Threads kann mehrere erlaubte Verhalten haben: Jede Verzahnung, die die Reihenfolge aus R-16.18 einhält, ist erlaubt (Kapitel 16, V-16.8).

**R-12.7 (Gleitkomma).** Gleitkommaoperationen werden in beiden Modi bitgenau nach IEEE 754 ausgeführt: jede Operation einzeln mit Rundung zum nächstliegenden Wert, ohne Zusammenfassen zu einer FMA-Operation und ohne erweiterte Zwischengenauigkeit. Debug und Release liefern dieselben Bits. Die mathematischen Funktionen der Standardbibliothek für Gleitkommazahlen liefern in beiden Modi dieselben Ergebnisse (für die mit ganzen Zahlen gilt bei Überlauf R-4.14; präzisiert am 1.1.2027); die transzendenten dürfen sich zwischen Plattformen unterscheiden (R-13.37, R-13.41).

## 3. Programmstart und -ende

**R-12.8 (Start).** Ein Programm beginnt mit dem Aufruf von `main(args)`. `args` enthält die Kommandozeilenargumente ohne den Programmnamen (V-12.1), als `string`-Werte in UTF-8; wo ein Argument kein Text ist, steht darin U+FFFD (ergänzt am 24.12.2026). Es gibt keine globalen Variablen und keine Initialisierung vor `main`: `static const`-Werte stehen zur Compilezeit fest; ein Programmfehler darin und eine Konstante, die von sich selbst abhängt, sind Übersetzungsfehler (Kapitel 7, R-7.3).

**R-12.9 (Ende).** Das Programm endet
- mit dem Rückgabewert von `main` als Exit-Code, nachdem die lokalen Variablen von `main` freigegeben sind;
- mit Exit-Code 1, wenn eine Exception `main` verlässt (R-9.15);
- mit Exit-Code 2 bei einem Programmfehler (R-9.14).

Unter Windows ist der Exit-Code der ganze `i32`. Linux und macOS geben nur seine niedrigen 8 Bit weiter, dort endet `return 300;` also mit 44. Ein Rückgabewert, der nicht 0 ist, erscheint aber nirgends als 0: Sind seine niedrigen 8 Bit 0, wie bei 256, ist der Exit-Code dort 1 (ergänzt am 24.12.2026).

Eine Funktion zum vorzeitigen Beenden gibt es nicht (V-13.3), außer `Native::exit` in Projekten mit `native: true` (R-13.95). Ausgaben werden vor dem Ende vollständig geschrieben; gelingt das nicht, endet das Programm mit dem Programmfehler `OutputError` (R-13.21), wenn es nicht schon mit einem Fehler endet (ergänzt am 24.12.2026).

**R-12.10 (Ressourcen).** Ein Stacküberlauf und fehlender Speicher sind Programmfehler: Das Programm endet mit einer Meldung und Exit-Code 2. Nach einem Stacküberlauf wird aufgeräumt, soweit es noch möglich ist; der Aufruf, der nicht beginnen kann, gibt seine Argumente frei (R-9.11; ergänzt am 24.12.2026). Fehlt Speicher (`OutOfMemoryError`), endet es sofort und ohne aufzuräumen, denn auch das brauchte Speicher: In keinem Thread laufen noch Destruktoren, `catch`- oder `finally`-Blöcke, was schon ausgegeben ist, bleibt ausgegeben, und die Meldung hat auch im Debugmodus keinen Stacktrace (R-9.16). Das gilt genauso, wenn ein Programm mit einem einzigen Aufruf mehr verlangt, als es gibt (`Fmt::padLeft("a", 4611686018427387904)`). Eine Kapazität ist kein Bedarf: Mit `reserve` (R-13.99), einem Kanal (R-16.14), einem Puffer (R-13.138) und als Grenze beim Lesen (`Console::read`, R-13.21; `readBytes`, R-13.129; `read` und `readWithin` einer Verbindung, R-13.76) darf ein Programm jede nennen (präzisiert am 24.12.2026). Jede Implementierung garantiert mindestens 10 000 verschachtelte Methodenaufrufe (V-12.2).

## 4. Speicher und Threads

**R-12.11 (Freigabe).** Objekte werden deterministisch freigegeben, sobald ihr Besitzer sie aufgibt (Kapitel 5); es gibt keine Garbage Collection. Destruktoren laufen in der festgelegten Reihenfolge (V-7, auch für die Teile eines Werts; für die Sammlungen der Bibliothek R-13.17, R-13.18, R-13.32, R-13.120, R-13.121 und R-13.123); Zwischenwerte einer Anweisung werden an ihrem Ende freigegeben, der zuletzt entstandene zuerst (M54); wird sie abgebrochen, gilt das auch für jeden fertigen eigenen Wert, der noch keinem Besitzer übergeben ist (Kapitel 9, R-9.11; ergänzt am 24.12.2026); ein Feldinitialisierer und ein Lambda-Rumpf aus einem Ausdruck zählen dabei als eigene Anweisung (ergänzt am 24.12.2026). Objekte in Zyklen aus `shared`-Verweisen oder aus Handles von `cres.sync` (R-16.4; ergänzt am 24.12.2026) werden nie freigegeben.

**R-12.12 (Threads).** Ein Programm beginnt in einem Thread und kann mit `cres.sync` weitere starten (Kapitel 16). Jedes Objekt gehört zu genau einem Thread oder zu einer Sperre (R-16.38 bis R-16.45); den Zustand einer Sperre benutzt nur der Thread, der sie hält. An einen anderen Thread gehen nur Werte übertragbarer Typen (R-16.7), deren Besitzbaum keine `shared`- oder `weak`-Verweise enthält (Kapitel 5, Abschnitt 7), ausgenommen den Inhalt eines `Parcel` (R-13.94). Strings sind davon ausgenommen und brauchen einen atomaren Zähler, ebenso die Handles von Sperren und atomaren Werten.

## 5. Konformitätstests

Die Laufzeittests liegen in `conformance/ch12_execution/runtime/` und legen das erwartete Verhalten je Modus fest (Format: Kapitel 14). `crescc test` führt sie als native Programme aus, `crescc test --interp` mit `cresi` und `cresc test` als Gegenprobe.

| Regeln | Laufzeittest |
|---|---|
| R-12.5 Überlauf, Schiebeweite | `l01_overflow.cres`, `l12_constructor_argument_overflow.cres`; je Typ und Operation `l13_overflow_ui8_add.cres` bis `l43_overflow_f32_cast.cres` |
| R-12.5 cast | `l02_cast.cres` |
| R-12.5 cast am Rand von `i64` und `ui64` (24.12.2026) | `l47_cast_float_at_i64_limit.cres`, `l48_cast_float_at_ui64_limit.cres` |
| R-12.5 die ersten Werte außerhalb jedes Ganzzahltyps (29.12.2026) | `l52_operations_beyond_every_limit.cres`, `l53_cast_beyond_every_limit.cres` |
| R-12.5 Überlauf mit großen Werten in `ui64` und `i64`, im Debugmodus je ein Fall (29.12.2026) | `l57_overflow_ui64_small_minus_large.cres` bis `l69_cast_float_far_below_i64.cres` |
| R-12.5 `cast<char>` ohne gültiges Zeichen (29.12.2026) | `l54_char_from_first_surrogate.cres`, `l55_char_from_last_surrogate.cres`, `l56_char_from_number_beyond_unicode.cres`, `l70_char_from_negative_number.cres` |
| R-12.5 Schiebeweite außerhalb des Typs (29.12.2026) | `l71_shift_width_outside_every_type.cres`, `l72_shift_width_i32.cres` bis `l75_shift_width_ui64.cres` |
| R-12.5 bedingt übersetzter Code wählt den `catch`-Zweig (28.12.2026) | `l51_catch_chosen_by_conditional_code.cres` |
| R-12.7 Gleitkomma | `l03_floating_point.cres`, `l46_product_and_sum_rounded_separately.cres` |
| R-12.8 Start | `l08_arguments.cres` |
| R-12.9 Exit-Codes | `l04_exit_code.cres`, `l05_exception_from_main.cres`, `l06_program_error.cres` |
| R-12.10, R-12.11 Aufruftiefe durch `try`, `catch` und `finally`, Freigabe langer Ketten (24.12.2026) | `l44_nested_calls_with_try.cres`, `l45_release_of_long_chain.cres` |
| R-12.10 Ressourcen | `l09_call_depth.cres`, `l10_stack_overflow.cres`, `l49_out_of_memory.cres`, `l76_deep_constructors.cres`; Aufräumen nach einem Stacküberlauf (24.12.2026): `l50_cleanup_after_stack_overflow.cres` |
| R-12.11 Freigabereihenfolge | `l07_destructors.cres`, `l11_static_initialization.cres`; Kapitel 5: `l181_release_order_of_parts.cres` |
| R-12.11 Zyklus aus `shared`-Verweisen, der in einem Block entsteht (2.1.2027) | `l77_cycle_in_a_block.cres` |
