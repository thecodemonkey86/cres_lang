# Cres Lambdas und Funktionstypen (Kapitel 10)

[English](Cres%20Lambdas.md)

Dieses Dokument ist Kapitel 10 der Sprachspezifikation; alle Kapitel zeigt das „Cres Spezifikationsgerüst“. Es legt fest, was Lambdas sind, wie sie Variablen erfassen und wie Funktionstypen arbeiten. Die Typregeln für `Func` stehen in Kapitel 4 (R-4.37, R-4.38); wie Erfassen auf Borrows und Moves abgebildet wird, in Kapitel 5 (Abschnitt 7); Verengung in Lambdas in Kapitel 6 (R-6.13).

Alle Festlegungen sind entschieden (siehe „Cres Designentscheidungen“, Abschnitte 11 und 23). Jede normative Regel trägt eine Nummer `R-10.n`. Die Konformitätstests liegen in `conformance/ch10_lambdas/`.

## 1. Überblick

| | Normales Lambda | `own`-Lambda |
|---|---|---|
| Schreibweise | `(i32 x) => x + offset` | `own (i32 x) => x + offset` |
| Erfasst | per Borrow, lesend oder veränderbar | per Wert: Kopie, geteilt oder verschoben |
| Darf stehen | nur als Argument eines Aufrufs oder direkt aufgerufen | überall, wo ein `Func`-Wert stehen darf |
| Lebensdauer | bis zum Ende des Aufrufs | wie jeder `own`-Wert |
| Typische Verwendung | `list.seq().forEach(…)`, `list.sortBy(…)` | Rückrufe speichern, Funktionen zurückgeben |

## 2. Lambdas

**R-10.1 (Schreibweise).** Ein Lambda besteht aus einer Parameterliste mit Typen, `=>` und einem Rumpf: einem Ausdruck oder einem Block. Ein vorangestelltes `own` macht es zu einem `own`-Lambda. Parameter tragen dieselben Markierungen wie Methodenparameter: ohne Markierung lesend geliehen, `mut` veränderbar geliehen, `own` übernommen; `mut` und `own` zugleich ist ein Fehler (entschieden am 23.12.2026). Ein Parameter darf ein Tupel zerlegen (R-10.19). Eine Capture-Liste gibt es nicht.

**R-10.2 (Ausdrucksebene).** Ein Lambda steht auf Ausdrucksebene; sein Rumpf reicht bis zum Ende des umgebenden Ausdrucks. Als Operand oder für einen direkten Aufruf wird es geklammert: `((i32 a) => a)(3)` (Gerüst, Abschnitt 3.1).

**R-10.3 (Rückgabetyp).** Bei einem Ausdrucksrumpf ist der Rückgabetyp der Typ des Ausdrucks; ist dieser `void`, ist der Rückgabetyp `void`. Bei einem Blockrumpf ist er der gemeinsame Typ aller `return`-Werte nach den Regeln für `? :` (R-8.9); ohne `return` mit Wert ist er `void`. Liefert das Lambda nur `null`, steht damit kein Rückgabetyp fest; nennt ihn kein erwarteter `Func`-Typ, ist das ein Fehler (R-4.40). Ist ein `Func`-Typ erwartet, wird das Lambda gegen ihn geprüft, und Literale passen sich an den erwarteten Rückgabetyp an.

**R-10.4 (Typ ohne Kontext).** Steht ein Lambda ohne erwarteten Funktionstyp, etwa in `var f = own (i32 x) => x + 1;`, bekommt es den Typ `Func<P₁, …, Pₙ, R>` aus seinen Parametertypen und dem Rückgabetyp nach R-10.3. Ein normales Lambda kann so nicht stehen, weil es nur Argument sein oder direkt aufgerufen werden darf (R-10.7). Das gilt auch für ein Lambda in einem Tupel oder Vektor, der seinerseits Argument oder Ergebnis eines Lambdas ist: `f(((i32 a) => a, 1))` mit `f<T>(T x)` ist ein Fehler.

**R-10.5 (Rumpf).** Im Rumpf gelten dieselben Regeln wie in einem Methodenrumpf: sichere Rückgabe (R-8.26), unbenutzte Ergebnisse (R-8.13), Exceptions (Kapitel 9). `return` verlässt nur das Lambda, nicht die umgebende Methode. `break` und `continue` können das Lambda nicht verlassen. Ein Lambda liefert nie einen Borrow (Kapitel 5, V-4); der Rumpf des Lambdas von `flatMap` nennt eine Quelle und liefert keinen Wert (R-13.114; präzisiert am 1.1.2027).

## 3. Erfassen

**R-10.6 (Was erfasst wird).** Ein Lambda erfasst jede lokale Variable und jeden Parameter der umgebenden Methode, die es im Rumpf verwendet, außerdem `this`, wenn es `this` oder Member ohne Objekt verwendet.

**R-10.7 (Normales Lambda).** Ein normales Lambda erfasst per Borrow:
- **veränderbar**, wenn der Rumpf der Variable etwas zuweist, sie veränderbar leiht (`mut x`) oder eine `mut`-Methode auf ihr aufruft, und dasselbe für ihre Felder;
- sonst **lesend**.

Verschieben kann ein normales Lambda eine erfasste Variable nicht: Es leiht sie nur und kann mehrmals laufen. Das gilt auch für ein `own`-Lambda in seinem Rumpf, das sie in sich verschieben müsste (R-10.8): `f((i32 a) => own (i32 z) => v[0] + z)` ist mit einem `i32[] v` von außen ein Fehler. Kopierbare Werte und Variablen, die erst im äußeren Lambda entstehen, darf es erfassen (präzisiert am 24.12.2026).

Ein normales Lambda darf nur als Argument eines Aufrufs stehen oder geklammert direkt aufgerufen werden (`((i32 v) => v + 1)(3)`). Seine Borrows gelten für die Dauer dieses Aufrufs und gehen in die Loan-Prüfung des Aufrufs ein wie Borrow-Argumente (Kapitel 5, R-5.9 und R-5.10), auch gegenüber den Argumenten nach dem Lambda und für jeden Typ, auch einen kopierbaren (entschieden am 23.12.2026): `f(() => { x = new B(9); return 1; }, x)` ist ein Fehler wie `f(mut x, x)`, ebenso zwei Lambdas eines Aufrufs, von denen eines schreibt, was das andere benutzt. `list.sortBy((Foo a, Foo b) => a.x - list[0].x)` ist deshalb ein Fehler, weil `list` zugleich veränderbar und lesend geliehen würde. Die Stufen und Endoperationen einer Kette (Kapitel 13, R-13.109) nehmen normale Lambdas als Argumente; der Compiler setzt sie in die verschmolzene Schleife ein.

**R-10.8 (`own`-Lambda).** Ein `own`-Lambda erfasst per Wert, und zwar in dem Moment, in dem der Lambda-Ausdruck ausgewertet wird:
- primitive Werte werden kopiert,
- Strings und `shared`-Werte werden geteilt (Zähler + 1), `weak`-Werte kopiert,
- `own`-Werte werden hineinverschoben; die Variable ist danach verschoben (Kapitel 5, R-5.3).

Spätere Änderungen an der Variable sieht das Lambda nicht.

**R-10.9 (Keine Borrows per Wert).** Ein `own`-Lambda kann keine Variable erfassen, die nur einen Borrow auf ein Objekt hält: Parameter ohne `own`, `ref`-Variablen, lokale Slices, Schleifenelemente und Variablen aus Borrow-Blöcken. Ein Borrow lässt sich weder kopieren noch verschieben; man schreibt vorher `copy(x)`. Für einen Wert von kopierbarem Typ (R-5.26) gilt das nicht: Primitive Werte, Strings, `shared`- und `weak`-Werte, Enums ohne Daten, Tupel aus kopierbaren Teilen, `T?` über einem solchen Typ und ein Typ-Parameter mit der Schranke `Copyable` werden kopiert, auch aus einem lesenden Parameter, einer Schleifenvariablen oder einer `case`-Bindung heraus (präzisiert am 24.12.2026).

**R-10.10 (Kein this in `own`-Lambdas).** Ein `own`-Lambda darf `this` weder direkt noch indirekt (über Member ohne Objekt) verwenden, denn `this` ist ein Borrow. Man holt die benötigten Werte vorher in lokale Variablen.

**R-10.11 (Unveränderlich).** Im Rumpf eines `own`-Lambdas sind die erfassten Werte unveränderlich: keine Zuweisung an eine erfasste Variable, kein Move aus ihr, auch nicht in ein inneres `own`-Lambda (R-10.8), und auf einem erfassten `own`-Objekt weder `mut`-Borrow noch `mut`-Methode. Ein Aufruf verändert das Lambda deshalb nie. Ausgenommen sind Objekte hinter einem erfassten `shared`-Verweis: Sie bleiben veränderbar, wie über jeden `shared`-Verweis (Kapitel 5, V-1 und V-8, mit Laufzeitprüfung). Veränderlichen Zustand hält man deshalb in einem erfassten `shared`-Objekt.

**R-10.12 (Verengung).** Eine verengte Variable ist auch im Lambda verengt, außer das Lambda weist ihr einen nullbaren Wert zu, auch mit `replace` oder `take`; dann endet ihre Verengung im Rumpf und ab dem Lambda auch außen (Kapitel 6, R-6.13).

## 4. Funktionstypen und Funktionswerte

**R-10.13 (Func).** `Func<P₁, …, Pₙ, R>` ist der Typ einer Funktion mit den Parametern `P₁ … Pₙ` und dem Rückgabetyp `R`. Für die Parameter gelten die Markierungen aus R-10.1: `Func<Foo, void>` leiht lesend, `Func<mut Foo, void>` veränderbar, `Func<own Foo, void>` übernimmt. `mut` ist nur an Parametern von `Func` erlaubt, nicht am Rückgabetyp und nicht in anderen generischen Typen. `void` steht nur an letzter Stelle. Funktionstypen sind strukturell und invariant (R-4.37).

**R-10.14 (Passen).** Ein Lambda passt zu `Func<P₁, …, Pₙ, R>`, wenn es `n` Parameter mit genau den Typen und Markierungen `Pᵢ` hat und sein Rückgabewert in `R` umgewandelt werden kann (bei `R = void`: kein Wert). Das Argument einer Kette wird dagegen mit dem Element aufgerufen und darf breitere Parametertypen haben, der erste Parameter von `fold` auch ohne `own` (R-13.111; ergänzt am 24.12.2026).

**R-10.15 (Funktionswerte).** Ein Wert vom Typ `Func<…>` ist ein `own`-Objekt; er entsteht nur aus einem `own`-Lambda. Zuweisen und Übergeben an einen `own`-Parameter verschieben ihn. Er kann `shared` werden (`shared Func<i32, i32> f = …;`) und ist dann ein geteilter Wert (Kapitel 4, R-4.53): Alle Halter rufen dieselbe Funktion auf, `same` vergleicht die Identität, `weak Func<…>` verweist auf ihn, und die erfassten Werte werden einmal freigegeben, nach dem letzten Halter. Ein `own`-Lambda als Argument für einen Parameter `shared Func<…>` wird ebenso ein geteilter Wert. Kopiert werden kann ein Funktionswert nicht (`copy(f)` ist ein Fehler), auch nicht als Teil eines anderen Werts (Kapitel 7, R-7.11).

**R-10.16 (Parameter vom Typ Func).** Ein Parameter `Func<…> f` ohne Markierung nimmt ein normales Lambda, ein `own`-Lambda oder einen vorhandenen Funktionswert als lesenden Borrow. Die Methode darf `f` beliebig oft aufrufen und als Argument weitergeben, aber nicht speichern oder zurückgeben. Ein Parameter `own Func<…> f` nimmt nur `own`-Lambdas und Funktionswerte; die Methode besitzt sie danach. Ein normales Lambda ist auch an jeder anderen Stelle ein Fehler, die den Funktionswert behält, denn seine Borrows enden mit dem Aufruf: an einem Parameter mit `shared`, an `own T`, wenn `T` der Funktionstyp ist (`same<R>(own R x)`), beim Einfügen in eine Sammlung (`all.push(() => k)`) und am `own`-Parameter eines Funktionswerts. Ausgenommen ist nur die Funktion eines Threads in einem Scope (Kapitel 16, R-16.12; präzisiert am 24.12.2026). Für Parameter einer `extern`-Methode gilt dasselbe: Ein `Func`-Parameter leiht den Funktionswert für die Dauer des C-Aufrufs, ein `own Func`-Parameter verschiebt ihn nach C, bis C ihn freigibt (R-15.25, R-15.26).

**R-10.17 (Aufruf).** Ein Funktionswert wird mit `f(a₁, …, aₙ)` aufgerufen, auch als Feld (`this.handler(x)`), als Tupelelement (`t.0(x)`; ergänzt am 24.12.2026) oder als Parameter. Er darf nicht nullbar sein (R-6.2), gleich ob er aus einer Variable, einem Feld, einem Element oder einem Ergebnis kommt: `h.f(5)` mit einem Feld `Func<i64, i64>? f` ist ein Fehler. Die Argumente folgen den Regeln für Methodenaufrufe (Kapitel 5 und 8). Ein Aufruf liest den Funktionswert nur und ist über jeden Borrow möglich. Er leiht ihn dabei wie einen Empfänger, schon solange die Argumente ausgewertet werden (Kapitel 5, 4.2; entschieden am 23.12.2026): `f(eat(f))` mit einem `own`-Parameter ist ein Fehler. Liegt der Funktionswert in einem `shared`-Objekt, ist es bis zum Ende des Aufrufs lesend gesperrt; ein Lambda, das sich selbst ersetzt oder entfernt, während es läuft, wirft `BorrowError`. Liefert er einen Wert, gilt R-8.13 (unbenutztes Ergebnis ist ein Fehler, `discard` verwirft).

**R-10.18 (Überladen).** Ein Lambda-Argument passt bei der Auflösung überladener Methoden mit Rang „genau“, wenn es nach R-10.14 zum Parametertyp passt; sonst kommt die Variante nicht in Frage (Kapitel 7, R-7.17). Dazu gehört sein Ergebnis: Varianten mit gleichen Parametertypen unterscheiden sich daran, in welchen Rückgabetyp es sich umwandeln lässt. Passt es zu mehreren, ist der Aufruf mehrdeutig. Ein Fehler im Rumpf, der bei jeder Variante bleibt, wird als solcher gemeldet, nicht als Fehler in der Wahl (ergänzt am 24.12.2026). Leitet eine Variante einen Typ-Parameter aus dem Rückgabetyp des Lambdas ab (R-7.28), passt ein Lambda mit Rückgabewert nicht zu einem Funktionstyp mit `void` und umgekehrt.

**R-10.19 (Zerlegender Parameter).** Ein Parameter eines Lambdas darf ein Tupel zerlegen: `((T₁ a, …, Tₙ z)) => …` hat einen Parameter vom Typ `(T₁, …, Tₙ)`. Ohne Markierung sind die Namen lesende Borrows auf die Elemente nach R-4.49 (bei Grundtypen und `string` Kopien); mit `own` vor der Klammer wird das übernommene Tupel nach R-4.36 zerlegt, und die Namen besitzen ihre Elemente. Vor einem einzelnen Teil steht `own` nicht, denn das Tupel wird als Ganzes geliehen oder übernommen (ergänzt am 24.12.2026). `mut` vor einem zerlegenden Parameter ist ein Fehler. Die Zahl der Namen muss der Zahl der Elemente entsprechen, die Typen müssen ohne Umwandlung passen (R-4.34). Gemischt mit gewöhnlichen Parametern ist erlaubt: `(i64 i, (string k, i64 v)) => …`. Die Namen gelten im ganzen Rumpf; ein Ausdrucksrumpf eines Lambdas mit `void` darf wie sonst einen Ausdruck ohne Wert haben (R-10.3).

## 5. Beispiel

```
class Button {
private:
    Func<void>? onClick;              // gespeicherter Rückruf: nur own-Lambdas
public:
    void setHandler(own Func<void> f) mut {
        this.onClick = f;
    }
    void click() {
        ref Func<void>? h = this.onClick;   // nullbares own-Feld mit ref holen (R-6.15)
        if (h != null) {
            h();
        }
    }
}

class Demo {
public:
    static void each(mut Foo[] list, Func<mut Foo, void> f) {
        for (mut Foo x : mut list) {
            f(mut x);
        }
    }

    void run(mut Foo[] list, mut Button b, shared Counter c) {
        i32 limit = 10;
        i32 sum = 0;
        list.seq().forEach((Foo f) => { if (f.x < limit) { sum += f.x; } });   // limit lesend, sum veränderbar geliehen
        Demo::each(mut list, (mut Foo f) => f.bump());                         // Func<mut Foo, void>
        b.setHandler(own () => { c.increment(); });                            // c wird geteilt
        var square = own (i32 x) => x * x;                                     // Func<i32, i32>
        i32 n = square(4);
    }
}
```

`click` zeigt das Zusammenspiel mit Kapitel 5 und 6: `Func<void>? h = this.onClick;` wäre ein Move aus dem Feld; zum Aufrufen holt man das nullbare Feld deshalb mit `ref` und prüft es. In `run` verändert das `own`-Lambda den Zähler über den erfassten `shared`-Verweis `c` (R-10.11).

## 6. Konformitätstests

Die Testprogramme liegen in `conformance/ch10_lambdas/`. Die Syntax prüft `cres-grammar/tools/run_tests.py`, die Semantik `crescc test` und als Gegenprobe `cresc test`. Das Beispiel aus Abschnitt 5 ist der Laufzeittest `l20_example_lambdas`.

| Regeln | Akzeptiert | Abgelehnt |
|---|---|---|
| R-10.3, R-10.4 Rückgabetyp, `var` | `a01_basics.cres`; Laufzeit `l11_own_lambdas_in_inferred_types.cres` | `n01_non_own_lambda_in_var.cres`, `n02_return_type_mismatch.cres`, `n17_inferred_lambda_missing_return.cres` bis `n19_inferred_lambda_value_and_empty_return.cres`, `n46_regular_lambda_in_tuple_argument.cres` bis `n52_called_lambda_result_null.cres` |
| R-10.5 Rumpf | `a01_basics.cres` | `n03_break_from_lambda.cres` |
| R-10.7 normales Lambda | `a02_capture.cres`, Laufzeit `l02_lambda_writes_outer.cres`, `l10_lambda_loans_end_with_call.cres`, `l13_lambda_sets_bound_names.cres` | `n04_store_non_own_lambda.cres`, `n05_loan_conflict.cres`, `n25_regular_lambda_moves_captured.cres`, `n31_lambda_loan_covers_later_argument.cres` bis `n41_lambda_loan_covers_argument_of_direct_call.cres`, `n45_string_argument_in_second_lambda.cres`, `n53_own_lambda_moves_out_of_lambda.cres`; Kapitel 13: `n158_chain_first_moves_captured.cres` bis `n160_chain_source_of_for_moves_captured.cres` |
| R-10.7 Erfasst werden eine `case`-Bindung, `ref mut` auf eine Variable, ein Parameter im Argument von `base` und eine Variable vom Typ `T` (24.12.2026) | Laufzeit `l14_lambda_uses_case_binding.cres`, `l15_lambda_captures_ref_mut_of_variable.cres`, `l16_lambda_in_base_arguments.cres`, `l17_ref_mut_to_captured_variable.cres`, `l18_captured_type_parameter_as_mut_argument.cres` | –, `n56_comparator_reads_sorted_vector.cres` |
| R-10.8 – R-10.11 `own`-Lambda | `a02_capture.cres`; Laufzeit `l12_own_lambda_inside_lambda.cres`, Laufzeit `l01_capture.cres`, `l03_capture_weak_parameter.cres`, `l04_capture_ref_local.cres` | `n06_borrow_by_value.cres`, `n07_this_in_own_lambda.cres`, `n08_mutate_captured_value.cres`, `n09_moved_after_capture.cres`, `n54_own_lambda_moves_out_of_own_lambda.cres`, `n24_own_lambda_moves_captured.cres`, `n26_own_lambda_mut_method_on_captured.cres` bis `n29_own_lambda_captured_mut_argument.cres` |
| R-10.9 Werte von kopierbarem Typ (24.12.2026) | Laufzeit `l28_own_lambda_captures_copied_values.cres` | `n64_own_lambda_captures_borrowed_tuple.cres` |
| R-10.13, R-10.14 Func | `a03_function_types.cres`; Kapitel 13: Laufzeit `l252_chain_wider_parameter_types.cres`, `l253_chain_sorted_with_wider_types.cres` | `n10_mut_on_return_type.cres`, `n11_mut_in_other_type.cres`, `n12_parameter_mismatch.cres`, `n20_lambda_parameter_form.cres`; Kapitel 13: `n171_chain_sorted_with_narrower_type.cres`, `n172_chain_sorted_by_narrower_type.cres` |
| R-10.15 – R-10.17 Funktionswerte | `a03_function_types.cres`, Laufzeit `l06_direct_call_arguments.cres`, `l08_shared_function_value.cres`, `l09_function_types_run.cres`; Kapitel 5: Laufzeit `l133_running_function_value_replaces_itself.cres` bis `l135_function_value_replaced_by_its_argument.cres`, `l260_choice_as_argument_of_function_value.cres` | `n13_copy_func.cres`, `n14_store_parameter.cres`, `n15_unused_result.cres`, `n30_copy_shared_func.cres`, `n42_function_value_moved_by_own_argument.cres` bis `n44_function_value_of_choice_moved_by_argument.cres`; Kapitel 6: `n34` bis `n39` |
| R-10.17 Funktionswert in einem Feld mit `mut`- und `own`-Parametern (24.12.2026) | Laufzeit `l19_function_value_in_field_with_mut.cres` | – |
| R-10.2, R-10.3, R-10.8 sofort aufgerufenes `own`-Lambda (24.12.2026) | Laufzeit `l26_own_lambda_called_at_once.cres`, `l27_result_type_of_called_lambda.cres` | – |
| R-10.5, R-10.8, R-10.15 Zwischenwerte im Rumpf, Funktionswerte als Zwischenwerte, erfasste Tupel (24.12.2026) | Laufzeit `l22_own_lambda_copies_ref_mut_name.cres`, `l23_temporaries_of_lambda_bodies.cres`, `l24_function_values_as_temporaries.cres`, `l25_replaced_function_value.cres` | – |
| R-10.17 Funktionswert in einem Tupelelement (24.12.2026) | Laufzeit `l29_call_of_tuple_element.cres` | `n67_call_of_tuple_element_without_function.cres`, `n68_call_of_nullable_tuple_element.cres`, `n69_unused_result_of_tuple_element_call.cres` |
| R-10.16 Ein normales Lambda für einen Parameter, der den Funktionswert behält; Typ-Parameter mit dem Typ eines Lambdas (24.12.2026) | Laufzeit `l21_lambda_types_type_parameter.cres` | `n57_regular_lambda_for_own_parameter.cres` bis `n62_regular_lambda_for_function_value.cres`; R-4.51: `n63_inferred_lambda_returns_slice.cres` |
| R-10.18 Überladen | `a04_overloading.cres` | `n16_lambda_matches_no_overload.cres` |
| R-5.9, R-4.41, R-10.18 Lambda an einem `mut`- oder `weak`-Parameter, Fehler im Rumpf (1.1.2027) | – | `n72_lambda_for_mut_parameter.cres`, `n73_mut_before_lambda.cres`, `n74_own_lambda_for_weak_parameter.cres`, `n75_error_in_lambda_body_stays.cres` |
| R-10.10 Methode von `this` ohne Empfänger im `own`-Lambda (1.1.2027) | – | `n76_method_of_this_in_own_lambda.cres` |
| R-10.17 Zahl der Argumente (1.1.2027) | – | `n77_function_value_with_too_few_arguments.cres`, `n78_lambda_called_with_too_many_arguments.cres` |
| R-10.1, R-10.19 zerlegender Parameter | `l05_destructuring_parameter.cres` | `n21_destructuring_parameter_mut.cres`, `n22_destructuring_parameter_count.cres`, `n23_destructuring_parameter_widened.cres`, `n55_lambda_part_parameter_assigned.cres` |
| R-10.1, R-10.19 `own` neben `mut` und vor einem Teil (24.12.2026) | `a05_own_beside_owned_tuple.cres` | `n65_own_next_to_mut.cres`, `n66_own_part_of_borrowed_tuple.cres`, `n70_own_part_of_owned_tuple.cres`, `n71_own_second_part_of_owned_tuple.cres` |
