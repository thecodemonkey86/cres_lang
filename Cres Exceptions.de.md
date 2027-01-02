# Cres Exceptions (Kapitel 9)

[English](Cres%20Exceptions.md)

Dieses Dokument ist Kapitel 9 der Sprachspezifikation; alle Kapitel zeigt das „Cres Spezifikationsgerüst“. Es legt fest, was geworfen und gefangen werden kann, wie `try`, `catch` und `finally` ablaufen, was beim Unwinding passiert und wie Programmfehler das Programm beenden. Für Besitz und Freigabe gilt Kapitel 5, für Verengung Kapitel 6 (R-6.12), für Erreichbarkeit Kapitel 8.

Alle Festlegungen sind entschieden (siehe „Cres Designentscheidungen“, Abschnitte 11 und 22). Jede normative Regel trägt eine Nummer `R-9.n`. Die Konformitätstests liegen in `conformance/ch09_exceptions/`.

## 0. Ergänzung beim Schreiben der Laufzeittests (angenommen am 21.11.2026)

| Nr. | Festlegung |
|---|---|
| V-9.1 | Jede Art von Programmfehler hat einen festen Namen, der in der Meldung erscheint (Tabelle in R-9.2); Laufzeittests prüfen ihn. Stacküberlauf und Speichermangel stehen als Art „Ressourcen“ in der Tabelle. |

## 1. Zwei Arten von Fehlern zur Laufzeit

**R-9.1 (Exceptions und Programmfehler).**
- Eine **Exception** wird mit `throw` ausgelöst und kann mit `catch` gefangen werden. Exceptions sind ungeprüft: Methoden geben nicht an, was sie werfen.
- Ein **Programmfehler** wird von der Sprache selbst oder von `fail` ausgelöst. Er kann nicht gefangen werden: Das Programm räumt noch auf (R-9.14) und endet dann.

**R-9.2 (Programmfehler).** Programmfehler sind:

| Art | Auslöser | Modus | Name in der Meldung (V-9.1) |
|---|---|---|---|
| Index | Index oder Bereich außerhalb der Grenzen (Arrays, Vektoren, Slices, Strings), ein fehlender Schlüssel bei `at` (R-13.17, R-13.120) | beide | `IndexError` |
| Überlauf | Ganzzahlüberlauf, Schiebeweite außerhalb des Bereichs | nur Debug (Release: Wraparound bzw. modulo) | `OverflowError` |
| Division | Ganzzahldivision oder ganzzahliges `%` durch 0 (R-4.15) | beide | `DivisionError` |
| Umwandlung | `cast` außerhalb des Zielbereichs, NaN zu Ganzzahl | nur Debug (Release: Abschneiden bzw. Sättigung) | `CastError` |
| Umwandlung | `cast<char>` ohne gültigen Skalarwert, `cast<E>` ohne passende Variante | beide | `CastError` |
| Zusicherung | `assert(c, text)` mit `c == false` | beide | `AssertError` |
| Sperre | Konflikt beim Zugriff auf ein `shared`-Objekt (Kapitel 5, V-1) | beide | `BorrowError` |
| Destruktor | eine Exception verlässt einen Destruktor (V-11) | beide | `DestructorError` |
| Abbruch | Aufruf von `fail(text)` (R-9.19) | beide | `FailError` |
| Ressourcen | Stacküberlauf, fehlender Speicher (Kapitel 12, R-12.10) | beide | `StackOverflowError`, `OutOfMemoryError` |
| C-Anbindung | ein Argument, Ergebnis oder Rückrufparameter, der sich nicht umwandeln lässt, eine fehlende Bibliothek oder ein fehlendes Symbol, eine Exception aus einem Rückruf, ein Rückruf nach `release` oder auf einem fremden Thread (Kapitel 15), eine unbekannte optionale Bibliothek (R-13.97), ein leeres `Parcel` (R-13.94), in einem interpretierten Programm eine Methode von `Native`, die nur übersetzte Programme anbieten (R-13.95) | beide; fehlt eine Bibliothek ohne `files` und ohne `optional: true` oder eines ihrer Symbole, ist das im Releasemodus ein Fehler beim Bauen (R-12.5, R-15.12; präzisiert am 29.12.2026) | `NativeError` |
| Ausgabe | die Standardausgabe lässt sich nicht schreiben (`print`, `Console::write` und das Ende des Programms, R-13.21; ergänzt am 24.12.2026) | beide | `OutputError` |
| Threads | ein zweites `join` und jedes Warten nach ihm, ein Thread, der auf sich selbst wartet, eine nicht abgeholte Exception bei der Freigabe eines Handles oder Pools, eine Verklemmung, eine Kanalkapazität, eine Zahl von Workern oder eine Grenze eines Bereichs unter 1, das Warten auf einen Pool oder seine Freigabe in einer seiner Aufgaben, ein `Select` ohne Kanal, das erneute Anfordern einer gehaltenen Sperre, ein Thread, der sich nicht starten lässt (Kapitel 16: R-16.2 bis R-16.4, R-16.14, R-16.19, R-16.25 bis R-16.28, R-16.34, R-16.35, R-16.37, R-16.43) | beide | `ThreadError` |

**R-9.3 (Sprechweise in anderen Kapiteln).** Sagt ein anderes Kapitel für eine dieser Prüfungen, dass „eine Exception geworfen wird“, ist ein Programmfehler nach R-9.2 gemeint. Programmfehler sind keine Klassen; ihre Namen (`IndexError`, `OverflowError`, `BorrowError` usw.) erscheinen nur in der Fehlermeldung.

Weil ein Programmfehler nicht gefangen werden kann, verzweigen Debug- und Releasemodus nie unterschiedlich, nur weil eine Prüfung im Debugmodus anschlägt.

## 2. Die Klasse Exception

**R-9.4 (Exception).** Die Standardbibliothek stellt die Klasse `cres.core.Exception` bereit:

```
export class Exception {
public:
    string message;
    Exception? cause;            // Ursache, besitzt sie
    Exception[] suppressed;      // während des Unwindings unterdrückt (R-9.10)
    constructor(string message);
    constructor(string message, own Exception cause);
    virtual string describe();   // Nachricht mit Ursachen und unterdrückten Exceptions
}
```

Eigene Exceptions erben direkt oder indirekt von `Exception` und können weitere Felder haben. Weil eine Exception mit `join()` in einen anderen Thread gelangt, muss jede solche Klasse übertragbar sein (R-16.10): Kein Feld in ihrem Baum hat einen Typ mit `weak` oder mit `shared` vor einem Typ, der nicht kopierbar ist; der Inhalt eines `Parcel` zählt dabei nicht (R-13.94).

## 3. throw

**R-9.5 (throw).** `throw e;` verlangt einen Ausdruck vom Typ `own C` mit `C <: Exception`. Der Wert wird verschoben; ein `shared`-Wert, ein Borrow oder ein nullbarer Wert kann nicht geworfen werden. `throw` ist eine Anweisung, die nicht normal endet (Kapitel 6, Abschnitt 3.3).

## 4. try, catch, finally

**R-9.6 (Aufbau).** Ein `try` hat mindestens ein `catch` oder ein `finally`. Der Typ in `catch (C e)` ist eine Klasse `C <: Exception`, ohne `?` und ohne Besitzform.

**R-9.7 (Auswahl).** Entsteht im `try`-Block eine Exception, wird der erste `catch` gewählt, dessen Typ die tatsächliche Klasse der Exception oder eine ihrer Oberklassen ist. Die Typargumente zählen mit (R-4.43): `catch (Failed<i32> e)` fängt keine Exception vom Typ `Failed<string>`. `catch (Exception e)` fängt jede Exception. Ein `catch`, der hinter einem `catch` für eine seiner Oberklassen steht, kann nie gewählt werden; der Compiler meldet ihn als unerreichbaren Code (Warnung, R-8.27). Passt kein `catch`, läuft die Exception weiter.

**R-9.8 (catch-Variable).** Die Variable eines `catch` besitzt die Exception (`own`). `throw e;` wirft sie weiter (Move); sonst wird sie am Ende des `catch`-Blocks freigegeben.

**R-9.9 (finally).** Der `finally`-Block läuft immer, wenn der `try`-Block oder ein `catch`-Block verlassen wird: am normalen Ende, durch `return`, `break` oder `continue` und während eine Exception läuft. Danach geht es so weiter, wie es ohne `finally` weitergegangen wäre. Endet das Programm, ohne aufzuräumen, oder hält ein blockierter Thread ohne Abwicklung an (beides R-9.14), wird der `try`-Block nicht verlassen, und sein `finally` läuft nicht (präzisiert am 28.12.2026).

**R-9.10 (Verlassen von finally).** Ein `finally`-Block darf nicht mit `return` verlassen werden; `break` und `continue` dürfen ihn nicht verlassen (innerhalb einer Schleife im `finally` sind sie erlaubt). Ein `throw` im `finally`-Block ist ein Fehler, auch in einem inneren `try`, dessen `catch` die Exception fangen würde (präzisiert am 24.12.2026); der Rumpf eines Lambdas gehört dabei nicht zum Block, auch nicht der eines Lambdas an einer Kette (`v.seq().forEach(…)`; präzisiert am 30.12.2026). Eine Exception aus einem Aufruf im `finally`-Block lässt sich dort fangen. Verlässt sie ihn, während schon eine Exception läuft, ersetzt die neue Exception die alte; die alte wird an das Feld `suppressed` der neuen angehängt und geht nicht verloren.

## 5. Unwinding

**R-9.11 (Ablauf).** Läuft eine Exception, werden die umgebenden Blöcke von innen nach außen verlassen, bis ein passender `catch` gefunden ist. Beim Verlassen jedes Blocks und jeder Methode
1. enden in der Anweisung, die abgebrochen wird, zuerst die Sperren ihrer Aufrufe und dann ihre Werte, der zuletzt entstandene zuerst: die Zwischenwerte (V-7) und jeder fertige eigene Wert, der noch nicht übergeben ist (ergänzt am 24.12.2026). Das sind die Argumente eines Aufrufs, der noch nicht begonnen hat (auch eines Konstruktors, von `base(…)`, einer eingebauten Methode und eines Funktionswerts), die Teile eines unfertigen Literals oder einer unfertigen Kopie, die Teile eines Tupels, die bei `(a, b) = e;` noch kein Ziel haben, auch der, dessen Ziel es nicht gibt, und der neue Wert einer Zuweisung, von `op=` und von `replace`, wenn sein Ort fehlt oder gesperrt ist (R-8.4; ergänzt am 26.12.2026); ein Argument vom Typ `shared T` oder `weak T` gibt seinen Verweis zurück,
2. enden die Variablen und die Sperren, die der Block hält (Kapitel 5, Abschnitt 5.2), gemeinsam in umgekehrter Reihenfolge ihrer Deklaration (Kapitel 5, E-Block; präzisiert am 24.12.2026); verschobene Variablen werden dank Drop-Flag übersprungen,
3. läuft ein vorhandener `finally`-Block.

Mit dem Beginn des Aufrufs gehören die Argumente seinen Parametern. Auch ein Aufruf, der wegen eines Stacküberlaufs oder des Abbruchs eines Threads nicht beginnen kann, gibt sie frei, das letzte zuerst. Punkt 2 gilt für jedes Verlassen eines Blocks, auch am normalen Ende und durch `return`, `break` und `continue`. Ein `return` berechnet seinen Wert, bevor der Block endet; tritt danach ein Programmfehler an seine Stelle (auch aus einem `finally`-Block), wird der Wert als Erstes freigegeben, vor dem, was noch lebt (ergänzt am 24.12.2026).

**R-9.12 (Destruktoren).** Destruktoren laufen beim Unwinding wie beim normalen Verlassen eines Blocks. Verlässt eine Exception einen Destruktor, ist das ein Programmfehler (R-9.2). Fängt ein Destruktor oder ein `finally`-Block selbst Exceptions, auch in gerufenen Methoden, bleibt die laufende Exception oder der laufende Programmfehler davon unberührt (ergänzt am 24.12.2026).

**R-9.13 (Konstruktoren).** Wirft ein Konstruktor, ist das Objekt nie fertig geworden. Freigegeben werden die bereits gesetzten Felder und, falls der Basiskonstruktor schon fertig war, der Basisanteil; dabei laufen die Destruktoren der Basisklassen. Der Destruktor der Klasse selbst läuft nicht. Wirft der Basiskonstruktor, sind die Felder der Unterklasse schon gesetzt (R-7.6) und werden zuerst freigegeben; wirft der Rumpf vorher, gibt es noch keinen Basisanteil. Für `copy` gilt dasselbe.

## 6. Programmfehler und Programmende

**R-9.14 (Abbruch).** Bei einem Programmfehler wird wie in R-9.11 aufgeräumt: Variablen werden freigegeben, Destruktoren und `finally`-Blöcke laufen, aber kein `catch` wird gewählt. Danach endet das Programm mit einer Meldung auf der Fehlerausgabe und dem Exit-Code **2**. Zwei Programmfehler beenden das ganze Programm sofort, ohne dass irgendein Thread aufräumt: Speichermangel (Kapitel 12, R-12.10) und ein Rückruf von C auf einem fremden Thread (R-15.27). Etwas anderes ist ein einzelner Thread, der beim Programmfehler eines anderen in einem Aufruf blockiert ist und darin bleibt, etwa beim Warten auf Eingabe: Nur er wird nicht abgewickelt, alle übrigen Threads räumen auf (R-16.6; präzisiert am 28.12.2026). Entsteht beim Aufräumen ein weiterer Programmfehler oder verlässt eine Exception einen Destruktor oder `finally`-Block, endet das Programm sofort; gibt es weitere Threads, endet damit nur die Abwicklung dieses Threads, und das Programm endet, wenn auch die anderen abgewickelt sind (R-16.6; präzisiert am 24.12.2026).

Scheitert eine Freigabe, während noch kein Programmfehler läuft, ist das der erste, und auch nach ihm wird aufgeräumt (ergänzt am 24.12.2026): Die Destruktoren der Basisklassen laufen noch, die Felder des Objekts, die übrigen Teile eines Werts und die übrigen Elemente einer Sammlung (auch bei `clear()`) werden freigegeben, danach die übrigen Zwischenwerte und Variablen. Lief schon eine Exception, tritt der Programmfehler an ihre Stelle; sie wird freigegeben, sobald die Variable oder der Zwischenwert ganz freigegeben ist, an dem er entstand. Erst der zweite Programmfehler beendet das Programm sofort, und die Meldung nennt dann beide: `X: …; during cleanup also Y: …`. Nach einem Stacküberlauf dürfen Destruktoren und `finally`-Blöcke 1000 verschachtelte Aufrufe weiter gehen als das Programm vorher.

**R-9.15 (Ungefangene Exception).** Verlässt eine Exception `main`, endet das Programm nach dem Aufräumen mit `describe()` der Exception auf der Fehlerausgabe und dem Exit-Code **1**. Wirft `describe()` dabei selbst eine Exception, steht ersatzweise der Klassenname mit dem Feld `message` der ursprünglichen Exception und dem Zusatz `(describe() threw X)` auf der Fehlerausgabe, wobei `X` der Klassenname der zweiten Exception ist; die zweite Exception wird freigegeben, und der Exit-Code bleibt 1. Entsteht in `describe()` oder bei der Freigabe der Exception ein Programmfehler, wird die Exception gemeldet (nach einem Programmfehler in `describe()` mit ihrem Klassennamen und dem Feld `message`) und danach der Programmfehler; der Exit-Code ist dann 2 (ergänzt am 24.12.2026).

**R-9.16 (Stacktrace).** Im Debugmodus tragen jede Exception und jeder Programmfehler einen Stacktrace, der in der Meldung erscheint und mindestens einen Aufruf nennt. Keinen Stacktrace haben nur Programmfehler, für die der Speicher dazu fehlt oder die in keinem Aufruf des Programms entstehen (präzisiert am 28.12.2026): Speichermangel (Kapitel 12, R-12.10), eine Verklemmung (R-16.19), ein Rückruf von C auf einem fremden Thread (R-15.27) und eine Bibliothek, die sich vor `main` nicht laden lässt oder in der dabei ein Symbol fehlt (R-15.12, R-15.21; präzisiert am 29.12.2026). Im Releasemodus ist ein Stacktrace der Implementierung überlassen.

## 7. Zusammenspiel mit anderen Kapiteln

**R-9.17 (Moves und Zuweisungen im try).** Eine Exception oder ein Programmfehler (R-9.14) kann an jeder Stelle eines Blocks entstehen, auch mitten in einer Anweisung. Daraus folgt, was der Compiler dort annimmt, wo es danach weitergeht (präzisiert am 24.12.2026):
- Am Anfang eines `catch`-Blocks gilt eine Variable als verschoben, wenn sie an irgendeiner Stelle des `try`-Blocks verschoben sein kann, auch wenn dieselbe Anweisung sie gleich wieder belegt: In `try { f = make(f); } catch (Exception e) { … }` ist `f` im `catch`-Block verschoben, weil `make` werfen kann. Als zugewiesen gilt sie nur, wenn sie es schon vor dem `try` war. Für Verengung gilt R-6.12.
- Am Anfang des `finally`-Blocks gilt dasselbe für den `try`-Block und die `catch`-Blöcke zusammen. Was ein `return e;` oder `throw e;` in ihnen verschiebt, ist dort schon verschoben: `try { return f; } finally { print(f.v); }` ist ein Fehler.
- Nach dem `try` gilt, was auf jedem Weg gilt, der dort ankommt: vom normalen Ende des `try`-Blocks und der `catch`-Blöcke, jeweils mit dem, was der `finally`-Block danach noch ändert. Nach `i32 y; try { y = 1; } finally { … }` ist `y` deshalb zugewiesen.
- Ein `break` oder `continue` kommt an seinem Ziel mit dem Stand an, den jeder `finally`-Block hinterlässt, durch den es läuft (R-9.9): Verschiebt der `finally`-Block `f`, ist `f` hinter der Schleife verschoben, auch wenn das `break` vor dem Verschieben steht.

Zur Laufzeit entscheiden Drop-Flags (Kapitel 5, V-5). Gibt ein `return` im `try`-Block oder in einem `catch`-Block einen Borrow zurück (Kapitel 5, R-5.23), bleiben die Orte, von denen er ausgeht, im `finally`-Block lesend geliehen, weil der Borrow über ihn hinaus gilt: `try { return it; } finally { it = new I(); }` ist ein Fehler. Bei einem Schleifenelement ist das die Quelle der Schleife, bei einem Ergebnis der Empfänger des Aufrufs, bei einer Auswahl sind es beide Seiten (präzisiert am 23.12.2026).

**R-9.18 (Kein try-with-resources).** Es gibt kein `using` und kein try-with-resources. Ressourcen wie Dateien gibt ihr Destruktor frei; er läuft auch beim Unwinding.

**R-9.19 (fail).** Die eingebaute Funktion `fail(string text)` löst einen Programmfehler mit der Meldung `text` aus und kehrt nie zurück. Ein Aufruf von `fail` endet deshalb nicht normal: Er zählt für Verengung (Kapitel 6, Abschnitt 3.3), für die sichere Rückgabe (R-8.26) und für unerreichbaren Code (R-8.27) wie `throw`. `assert` zählt nicht so, weil es normal endet, wenn die Bedingung erfüllt ist.

## 8. Beispiel

```
class ParseError : Exception {
public:
    i64 line;
    constructor(string message, i64 line) : base(message) {
        this.line = line;
    }
}

class Loader {
public:
    Config load(string path) {
        File f = File::open(path);        // Destruktor schließt die Datei, auch bei Exceptions
        try {
            return parse(f.readAllText());
        } catch (ParseError e) {
            throw new Exception("Konfiguration ungültig: " + path, e);   // e wird zur Ursache
        }
    }

    Config parse(string text) {
        if (text.length == 0) {
            throw new ParseError("leer", 1);
        }
        …
    }
}
```

## 9. Konformitätstests

Die Testprogramme liegen in `conformance/ch09_exceptions/`. Die Syntax prüft `cres-grammar/tools/run_tests.py`, die Semantik `crescc test` und als Gegenprobe `cresc test`. Das Beispiel aus Abschnitt 8 ist der Laufzeittest `l28_example_config_loader`.

| Regeln | Akzeptiert | Abgelehnt |
|---|---|---|
| R-9.4, R-9.5 Exception, throw | `a01_throw_and_catch.cres` | `n01_non_exception_type.cres`, `n02_throw_shared.cres` |
| R-9.6 – R-9.8 catch | `a01_throw_and_catch.cres`, `a02_rethrow.cres`; Laufzeit `l18_catch_type_arguments.cres` | `n03_catch_non_exception_type.cres`, `n11_catch_nullable_type.cres`, `n12_catch_ownership_mode.cres`, `n04_used_after_rethrow.cres` |
| R-9.7 unerreichbarer catch | `a04_warning.cres` | – |
| R-9.9, R-9.10 finally | `a01_throw_and_catch.cres`, `l01_finally.cres`, `l09_finally_exception_suppresses.cres`, `l27_exception_caught_inside_finally.cres` | `n05_return_in_finally.cres`, `n06_throw_in_finally.cres`, `n07_break_from_finally.cres`, `n33_throw_in_try_inside_finally.cres` |
| R-9.10 `throw` im Lambda einer Kette und daneben (30.12.2026) | Laufzeit `l55_throw_in_chain_lambda_in_finally.cres` | `n36_throw_in_loop_over_chain_in_finally.cres` bis `n38_throw_in_finally_in_chain_lambda.cres` |
| R-9.10 `continue` aus `finally` (24.12.2026) | – | `n34_continue_from_finally.cres` |
| R-9.11, R-9.12 Unwinding | `l02_unwinding.cres`, `l06_exception_from_destructor.cres`, `l30_destructor_catches_while_unwinding.cres` | – |
| R-9.11 fertige Werte vor ihrer Übergabe (24.12.2026) | Laufzeit `l37_aborted_call_releases_arguments.cres` bis `l45_argument_of_call_that_does_not_start.cres`, `l46_failed_release_in_tuple_assignment.cres`, `l47_aborted_nested_tuple_target.cres`, `l48_argument_of_constructor_that_does_not_start.cres` bis `l50_temporaries_of_aborted_tuple_target.cres`; Kapitel 5: `l197_call_locks_end_before_values.cres`; Kapitel 7: `l48_copy_failure_releases_parts.cres`, `l57_copy_body_throws.cres`, `l59_copy_failure_in_vector_of_tuples.cres`; Kapitel 15: `l49_aborted_call_releases_handle`; Kapitel 16: `l91_aborted_call_closes_channel.cres` | – |
| R-9.11 Variablen und Sperren gemeinsam (24.12.2026) | Kapitel 5, Laufzeit `l192_block_ends_in_reverse_order.cres` bis `l196_lock_ends_before_older_variable.cres` | – |
| R-9.13 Konstruktoren | `l03_constructor_throws.cres`, `l36_failed_destructor_of_unfinished_object.cres`, `l54_constructor_fails_at_every_step.cres` | – |
| R-9.2, R-9.14 Programmfehler | `l04_uncatchable_program_error.cres`, `l07_exception_leaves_finally_after_program_error.cres`, `l08_second_program_error_during_cleanup.cres` | – |
| R-9.14 Meldung bei einem zweiten Programmfehler (24.12.2026) | Laufzeit `l29_text_of_second_program_error.cres` | – |
| R-9.15, R-9.16 ungefangene Exception, Stacktrace | `l05_stacktrace.cres`, `l12_describe_throws.cres` | – |
| R-9.9, R-9.11 `try` unter Sperren (24.12.2026) | Laufzeit `l25_try_under_locks.cres` | – |
| R-9.17 Stand nach Exceptions und Sprüngen | `a02_rethrow.cres`; Laufzeit `l19_state_after_finally.cres` bis `l24_finally_reads_returned_borrow.cres`, `l53_finally_after_chain_break_sets_moved.cres` | `n08_move_in_try.cres`, `n35_chain_break_inside_try.cres`, `n13_finally_replaces_returned_borrow.cres`, `n17_finally_moves_before_break.cres` bis `n32_constructor_break_without_field.cres`, `n14_finally_clears_source_of_returned_loop_element.cres`, `n15_finally_clears_receiver_of_returned_result.cres`, `n16_finally_replaces_side_of_returned_choice.cres` |
| R-9.18 kein try-with-resources | – | `n10_try_with_resources.cres` |
| R-9.14 Programmfehler beim Aufräumen | Laufzeit `l26_second_error_names_line.cres` | – |
| R-9.14 Freigabe des Übrigen nach dem ersten Programmfehler (24.12.2026) | Laufzeit `l33_failed_destructor_releases_rest.cres`, `l34_failed_destructor_in_nested_values.cres`, `l35_program_error_replaces_exception.cres`; Kapitel 5: `l185_variable_released_when_temporary_fails.cres`, `l186_parts_released_when_temporary_fails.cres`; Kapitel 13: `l302_clear_continues_after_failure.cres`, `l303_map_clear_continues_after_failure.cres` | – |
| R-9.15 Programmfehler beim Melden der Exception (24.12.2026) | Laufzeit `l31_program_error_in_describe.cres`, `l32_destructor_of_uncaught_exception_throws.cres` | – |
| R-9.14 mit weiteren Threads (24.12.2026) | Kapitel 16: Laufzeit `l80_second_error_while_unwinding`, `l81_error_in_lost_exception_of_scope` | – |
| R-9.19 fail, assert | `a03_fail.cres` | `n09_assert_does_not_exit.cres` |
