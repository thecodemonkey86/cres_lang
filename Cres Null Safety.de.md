# Cres Null-Sicherheit (Kapitel 6)

[English](Cres%20Null%20Safety.md)

Dieses Dokument ist Kapitel 6 der Sprachspezifikation; alle Kapitel zeigt das „Cres Spezifikationsgerüst“. Es legt fest, wann ein nullbarer Wert benutzt werden darf, wie der Compiler das prüft (Typverengung) und was die Kurzformen `?.` und `??` bedeuten. Welche Typen nullbar sind, regelt Kapitel 4 (Abschnitt 11); wie Verengung mit Besitz und Borrows zusammenspielt, Kapitel 5.

Alle Festlegungen dieses Kapitels sind entschieden (siehe „Cres Designentscheidungen“, Abschnitte 4 und 19), einschließlich der Klarstellung V-6.1 aus der ersten Implementierung (Abschnitt 9). Jede normative Regel trägt eine Nummer `R-6.n`. Die Konformitätstests liegen in `conformance/ch06_null_safety/`.

## 1. Ziel

**Satz 6.1 (keine Null-Dereferenzierung).** In einem Programm, das die Regeln dieses Kapitels erfüllt, wird nie ein Member eines Werts aufgerufen oder gelesen, der `null` ist. Es gibt deshalb keine `NullPointerException` oder vergleichbare Laufzeitfehler.

Der Satz ist hier nicht formal bewiesen. Er folgt aus R-6.2 (nur nicht nullbare Werte werden dereferenziert) und R-6.4 bis R-6.14 (Verengung nur dort, wo der Wert auf jedem Weg geprüft ist). Eine Erweiterung des Kernkalküls FCres um `null` würde ihn beweisbar machen.

## 2. Grundregeln

**R-6.1 (Nicht nullbar als Standard).** Ein Typ ohne `?` enthält `null` nicht. Nie `null` sind außerdem `this`, das Ergebnis von `new`, Literale außer `null`, Parameter ohne `?` und Ergebnisse von Methoden mit nicht nullbarem Rückgabetyp.

**R-6.2 (Dereferenzierung).** Feldzugriff `x.f`, Methodenaufruf `x.m(…)`, der Aufruf eines Funktionswerts `x(…)`, Indexzugriff `x[i]`, `for (… : x)`, die Arithmetik und Vergleiche aus Kapitel 4 und das Zerlegen eines Tupels verlangen einen Operanden mit nicht nullbarem Typ. Ist der statische Typ `T?` und der Operand an dieser Stelle nicht verengt (Abschnitt 3), ist das ein Fehler.

**R-6.3 (Vergleich mit null).** `x == null` und `x != null` (auch `null == x`) sind nur erlaubt, wenn `x` einen nullbaren Typ hat. Bei nicht nullbarem `x` steht das Ergebnis schon fest; der Compiler lehnt den Vergleich ab. `null == null` ist ebenfalls ein Fehler.

Es gibt keinen Operator, der die Prüfung überspringt (kein `x!`).

## 3. Typverengung

### 3.1 Was verengt wird

**R-6.4 (Verengbare Ausdrücke).** Verengt werden nur lokale Variablen (auch `ref`-Variablen und Schleifenvariablen) und Parameter. Felder (`this.child`, `x.next`), Array-Elemente (`list[i]`) und Aufrufergebnisse werden nie verengt, weil sich ihr Wert zwischen Prüfung und Verwendung ändern könnte. Man holt sie zuerst in eine lokale Variable (R-6.15).

**R-6.5 (Verengter Typ).** Ist eine Variable `x` vom Typ `T?` an einer Stelle verengt, hat sie dort den Typ `T`. Besitzform und Borrow-Art bleiben unverändert: Ein `ref Foo? c` wird zu `ref Foo`, ein `shared Foo? s` zu `shared Foo`.

### 3.2 Fakten aus Bedingungen

Für jeden `bool`-Ausdruck `c` bestimmt der Compiler zwei Mengen von Variablen: `W(c)` sind nicht null, wenn `c` wahr ist; `F(c)` sind nicht null, wenn `c` falsch ist.

**R-6.6 (Fakten).**

| Ausdruck `c` | `W(c)` | `F(c)` |
|---|---|---|
| `x != null`, `null != x` | `{x}` | `{}` |
| `x == null`, `null == x` | `{}` | `{x}` |
| `!a` | `F(a)` | `W(a)` |
| `a && b` | `W(a) ∪ W(b)` | `F(a) ∩ F(b)` |
| `a \|\| b` | `W(a) ∩ W(b)` | `F(a) ∪ F(b)` |
| `(a)` | `W(a)` | `F(a)` |
| alles andere | `{}` | `{}` |

Die Tabelle nennt, was die Prüfungen mit `null` beitragen. Allgemein gilt ein Fakt über `x` nach einer Bedingung, wenn er auf jedem Weg gilt, auf dem sie wahr (für `W`) bzw. falsch (für `F`) wird; Fakten von vorher zählen mit. Hebt `b` in `a && b` oder `a || b` die Verengung von `x` auf, etwa mit `take(mut x)` oder in einem Lambda (R-6.11, R-6.13), bleibt deshalb kein Fakt aus `a`: In `if (x != null && eat(take(mut x))) { … }` ist `x` nicht verengt. Prüft `b` danach noch einmal, gilt der neue Fakt (präzisiert am 24.12.2026).

**R-6.7 (Innerhalb von Ausdrücken).** In `a && b` wird `b` unter `W(a)` geprüft, in `a || b` unter `F(a)`. In `c ? a : b` wird `a` unter `W(c)` und `b` unter `F(c)` geprüft. Beispiel: `x != null && x.ok()` und `x == null || x.empty()` sind erlaubt. Nach einem Teilausdruck, der nur manchmal ausgewertet wird (`b` in `a && b`, `a || b` und `a ?? b`, ein Zweig von `?:`, der Rest einer Kette hinter `?.`), gilt ein Fakt nur, wenn er in beiden Fällen gilt (ergänzt am 24.12.2026).

### 3.3 Anweisungen

Eine Anweisung **endet nicht normal**, wenn sie `return`, `throw`, `break` oder `continue` ist, ein Aufruf von `fail` (Kapitel 9, R-9.19), ein Block, dessen letzte erreichbare Anweisung nicht normal endet, ein `if` mit `else`, dessen beide Zweige nicht normal enden, ein vollständiges `switch`, dessen Fälle alle nicht normal enden, eine Endlosschleife ohne ein `break`, das sie verlässt, oder ein `try`, dessen Block und `catch`-Blöcke alle nicht normal enden oder dessen `finally` nicht normal endet. Endlosschleifen sind `while (true)`, `do … while (true)` und `for` ohne Bedingung; es zählt nur das Literal `true`, kein anderer Ausdruck, der immer wahr ist. (Schleifen und `try` ergänzt am 24.12.2026.)

**R-6.8 (if).** In `if (c) S₁ else S₂` wird `S₁` unter `W(c)` und `S₂` unter `F(c)` geprüft. Danach gilt:
- endet `S₁` nicht normal: der Stand nach `S₂` (bei fehlendem `else`: `F(c)`);
- endet `S₂` nicht normal: der Stand nach `S₁`;
- sonst: die Schnittmenge beider Stände.

Daraus folgt die bisherige Form: Nach `if (x == null) { return; }` ist `x` für den Rest des Blocks verengt. Für `switch` gilt dasselbe: Jeder Fall wird unter dem Stand vor dem `switch` geprüft, und danach gilt die Schnittmenge der Stände am Ende aller Fälle, die normal enden, und an jedem `break`, das den `switch` verlässt (ergänzt am 24.12.2026).

**R-6.9 (Schleifen).** In `while (c) S` und `for (…; c; …) S` wird `S` unter `W(c)` geprüft. Am Schleifenkopf gilt die größte Menge von Fakten, die vor der Schleife gilt und am Ende jedes Durchlaufs (auch bei `continue`) wieder gilt. Nach der Schleife gilt `F(c)` geschnitten mit den Ständen an allen `break`. Für `do S while (c)` gilt dasselbe, nur wird `S` ohne `W(c)` geprüft.

**R-6.10 (assert).** `assert(c, text)` wird in beiden Modi ausgewertet und ist bei `false` ein Programmfehler (`AssertError`, R-9.2). Danach gilt `W(c)`. `text` wird nur ausgewertet, wenn `c` falsch ist und das Programm deshalb endet; was er ändert, zählt danach nicht (ergänzt am 24.12.2026).

**R-6.11 (Zuweisung).** Nach `x = e;` ist `x` genau dann verengt, wenn `e` einen nicht nullbaren Typ hat (oder selbst eine verengte Variable ist). `x = null;` hebt die Verengung auf, `x = new Foo();` verengt `x`. Wird `x` mit seinem nullbaren Typ `T?` als `mut`-Argument übergeben oder mit `ref mut T? r = mut x;` gebunden, endet die Verengung ebenso, denn über den Borrow kann `null` nach `x` kommen; mit dem verengten Typ (`mut T`) bleibt sie bestehen (Kapitel 5, „Der Typ am Ort“; ergänzt am 24.12.2026). Ein Move (Kapitel 5) beendet die Verfügbarkeit von `x` ohnehin. `replace(mut x, e)` und `take(mut x)` (Kapitel 5, R-5.7) setzen eine Variable ebenso und wirken auf ihre Verengung wie `x = e;` und `x = null;`. Auch `replace` prüft `e` gegen den deklarierten Typ von `x`, nimmt also `null` an, wenn `x` gerade verengt ist, und liefert den alten Wert mit dem verengten Typ: `if (x != null) { Foo alt = replace(mut x, null); … }`. `x op= e;`, `x++` und `x--` lesen `x` und verlangen deshalb ein verengtes `x` (R-6.23); danach ist es wieder verengt (ergänzt am 24.12.2026).

**R-6.12 (try).** In einem `catch`-Block gelten nur Fakten, die vor dem `try` galten und an keiner Stelle des `try`-Blocks aufgehoben werden, auch nicht mitten in einer Anweisung: In `x = make(take(mut x));` ist `x` `null`, solange `make` läuft. Für den `finally`-Block zählen ebenso die `catch`-Blöcke. Nach dem `try` und nach einem Sprung durch einen `finally`-Block gilt, was auf jedem Weg dorthin gilt (Kapitel 9, R-9.17; präzisiert am 24.12.2026).

**R-6.13 (Lambdas).** Ein normales Lambda sieht die Fakten an der Stelle, an der es steht; die erfassten Variablen können während des Aufrufs nicht von außen geändert werden (Kapitel 5). Weist sein Rumpf einer erfassten Variable einen nullbaren Wert zu, auch mit `replace` oder `take`, oder leiht er sie mit ihrem nullbaren Typ veränderbar (R-6.11), auch in einem inneren Lambda, endet ihre Verengung wie nach jeder Zuweisung (R-6.14): außen ab der Stelle des Lambdas, auch innerhalb desselben Ausdrucks, und im Rumpf schon an seinem Anfang, weil das Lambda mehrmals laufen kann. Das gilt auch, wenn der Rumpf danach wieder einen nicht nullbaren Wert zuweist, und ebenso für das Lambda einer Stufe oder Endoperation einer Kette (Kapitel 13, R-13.110; präzisiert am 30.12.2026). Steht ein solches Lambda in einer Bedingung, gilt für die Variable kein Fakt, den die Bedingung davor gebracht hat (R-6.6): Ist `x != null && f(() => { x = null; })` wahr, ist `x` nicht verengt. Ein Ziel wird nach dem zugewiesenen Wert bestimmt, ein Behälter nach Index und Grenzen (R-8.4); liegt es unter einer Variable, deren Verengung der Wert oder der Index so aufhebt, ist das ein Fehler. Ein `own`-Lambda erfasst den Wert mit dem verengten Typ.

**R-6.14 (Gültigkeit).** Ein Fakt gilt nur innerhalb der Methode, in der er entsteht, und nur bis zur nächsten Zuweisung an die Variable. Eine weitere Prüfung hebt ihn nicht auf: In `if (x != null) { if (x == null || b) { … } }` ist `x` im ganzen äußeren Block verengt (ergänzt am 24.12.2026).

## 4. Nullbare Felder und Array-Elemente

**R-6.15 (Holen).** Ein nullbares Feld oder Element wird vor der Prüfung in eine lokale Variable geholt, je nach Besitzform:

| Feld | Holen zum Prüfen | Bemerkung |
|---|---|---|
| `Foo? child` (own) | `ref Foo? c = this.child;` | ein normales `Foo? c = this.child;` wäre ein Move aus dem Feld (Kapitel 5, V-3) |
| `Foo? child` (own), herausnehmen | `Foo? c = take(mut this.child);` | das Feld ist danach `null` |
| `shared Foo? next` | `shared Foo? n = this.next;` | kopiert den Verweis (Zähler + 1) |
| `weak Foo w` | `shared Foo? n = this.w.lock();` | |
| Element von `Foo?[] list` | `ref Foo? e = list[i];` | |
| primitiv, z. B. `i32? count` | `i32? c = this.count;` | primitive Werte werden kopiert |

Danach wird die lokale Variable wie in Abschnitt 3 geprüft.

## 5. Kurzformen

**R-6.16 (Sicherer Zugriff `?.`).** `x?.m(…)` und `x?.f` verlangen einen nullbaren Operanden `x` (bei nicht nullbarem `x` ist `?.` ein Fehler). Ist `x` `null`, ist das Ergebnis `null`, und der **Rest der Kette** wird übersprungen, einschließlich der Argumente: In `a?.b.c(f())` wird bei `a == null` weder `.b`, `.c` noch `f()` ausgewertet. Sonst wird die Kette normal ausgewertet.

Zum Rest der Kette gehören neben Feldern, Tupelelementen und Aufrufen auch Elemente `[i]` und Bereiche `[a..b]` (präzisiert am 27.12.2026, F-34). In `p?.v[f()]` und `p?.v[f()..]` läuft `f()` bei `p == null` nicht, und nach dem Index geht die Kette weiter, etwa mit `p?.items[0].n`. Eine Klammer beendet sie: `(p?.v)[0]` ist ein Fehler, weil `(p?.v)` nullbar ist (R-6.2). Eine eigene Form `?[` gibt es nicht. Liefert ein Aufruf hinter `?.` einen Funktionswert, gehört dessen Aufruf nicht mehr zur Kette: `x?.f()(5)` ist ein Fehler (R-6.2).

Der Wert von `x` steht fest, bevor ein Argument, ein Index oder eine Grenze dahinter läuft, und ist bis dahin lesend geliehen (R-5.10, R-8.4): Ändert ein Index die Variable `p` in `p?.v[…]`, ist das ein Fehler, und ändert er das `shared`-Objekt, aus dem gelesen wird, wird `BorrowError` geworfen.

**R-6.17 (Typ von `?.`).** Hat die Kette ohne `?.` den Typ `R`, hat sie mit `?.` den Typ `R?` (bei `R = S?` bleibt es `S?`). Das gilt auch, wenn der Rest eine Kette über `seq()` mit ihrer Endoperation ist (R-13.109; ergänzt am 24.12.2026). Ein Element hinter `?.` hat also den Typ `T?` und ein Bereich den Typ `Slice<T>?`. Liefert die Kette `void`, ist sie nur als Anweisung erlaubt. Ist das Ergebnis ein `own`-Feld oder ein eigenes Element, ist es ein Borrow `ref F?` und kein Move. Wie das Ergebnis eines Aufrufs mit `ref T` (Kapitel 5, R-5.24) bindet man es mit `ref`; eine besitzende Variable, ein Ergebnis oder ein Zweig von `??` mit besitzendem Ziel ist ein Fehler (`Item? y = b?.item;`, richtig `ref Item? y = b?.item;`).

**R-6.18 (Ersatzwert `??`).** `a ?? b` verlangt ein nullbares `a` vom Typ `T?` (sonst Fehler). Das Literal `null` hat links von `??` keinen Typ und ist dort ein Fehler, auch wenn das Ziel einen nennt; der Ausdruck wäre immer `b`. Das gilt ebenso für eine Auswahl, die nur `null` liefern kann (`(c ? null : null) ?? 2`), und für die Mitte von `a ?? null ?? 2` (F-72, ergänzt am 1.1.2027). `b` wird nur ausgewertet, wenn `a` `null` ist. Hat `b` den Typ `T` (oder wird automatisch in `T` umgewandelt), ist das Ergebnis `T`; hat `b` den Typ `T?`, ist es `T?`. Lässt sich umgekehrt `T` in den Typ von `b` umwandeln, weil dieser eine Basisklasse oder ein Mixin von `T` ist, hat das Ergebnis den Typ von `b`: Mit `Circle? c` und `Shape e` ist `c ?? e` eine `Shape` (F-74, ergänzt am 1.1.2027). Für Zahlen gilt das nicht: Mit `i8? q` und `i64 l` ist `q ?? l` ein Fehler. Trifft nichts davon zu, ist das ein Fehler, auch wenn das Ziel eine gemeinsame Basisklasse nennt (wie bei `?:`, R-8.9; Wortlaut ergänzt am 1.1.2027). `??` ist rechtsassoziativ: `a ?? b ?? c` ist `a ?? (b ?? c)`. Für Besitz gilt: Ist `a` eine `own`-Variable und das Ziel ein Besitzer, wird `a` verschoben (Kapitel 5). Ist `a` oder `b` geteilt, ist das Ergebnis `shared T` bzw. `shared T?` (wie in R-8.9); `Foo f = m.get(1) ?? new Foo();` mit `shared Foo` in der Map ist deshalb ein Fehler.

**R-6.19 (Kein `??=`).** Einen Zuweisungsoperator `??=` gibt es in Version 1 nicht; man schreibt `x = x ?? y;`.

## 6. Zusammenspiel mit anderen Kapiteln

**R-6.20 (Generics).** Ist ein Typ-Parameter `T` mit einem nullbaren Typ belegt, fällt `T?` mit ihm zusammen: Für `T = Foo?` ist `T?` einfach `Foo?`. `Map<K, V>.get(k)` mit Rückgabetyp `V?` funktioniert deshalb für jedes `V`; ein `null`-Ergebnis unterscheidet dann nicht zwischen „kein Eintrag“ und „Eintrag ist null“.

**R-6.21 (Downcast).** `e as C` liefert `C?` (Kapitel 4, R-4.23) und wird wie jeder nullbare Wert verengt: `ref Circle? c = s as Circle; if (c != null) { … }`.

**R-6.22 (weak).** `w.lock()` liefert `shared T?`; erst nach der Prüfung kann man auf das Objekt zugreifen (Kapitel 5, V-6).

**R-6.23 (Primitive).** Nullbare primitive Werte (`i32?`) haben keine Arithmetik und keine Vergleiche außer mit `null`, solange sie nicht verengt sind: `a + 1` mit `a : i32?` ist ein Fehler; `(a ?? 0) + 1` ist erlaubt.

## 7. Beispiel

```
string describe(Node? n, Shape s) {
    if (n == null) {
        return "leer";
    }
    // ab hier ist n verengt
    ref Node? child = n.child;    // Feld holen (R-6.15)
    string c = child?.name ?? "-";
    ref Circle? circle = s as Circle;
    if (circle != null && circle.r > 1.0) {
        return n.name + " groß";
    }
    assert(child != null, "Kind fehlt");
    return child.name;            // nach assert verengt
}
```

## 8. Konformitätstests

Die Testprogramme liegen in `conformance/ch06_null_safety/`. Die Syntax prüft `cres-grammar/tools/run_tests.py`, die Semantik `crescc test` und als Gegenprobe `cresc test`.

| Regeln | Akzeptiert | Abgelehnt |
|---|---|---|
| R-6.2 Dereferenzierung | `a01_narrowing.cres`; Laufzeit `l05_checked_function_values.cres` | `n01_unchecked.cres`, `n10_nullable_arithmetic.cres`, `n34_nullable_function_field_called.cres` bis `n39_nullable_function_in_tuple_called.cres` |
| R-6.3 Vergleich mit null | `a01_narrowing.cres` | `n06_compare_non_nullable.cres` |
| R-6.4 Felder, Elemente | `a03_fields.cres` | `n02_narrow_field.cres`, `n11_narrow_element.cres` |
| R-6.6 – R-6.8 Bedingungen, `if`, `switch`, `try` | `a01_narrowing.cres`; Laufzeit `l07_facts_after_condition.cres`, `a09_facts_after_loop_try_switch.cres` | `n04_if_without_exit.cres`, `n05_wrong_side_of_or.cres`, `n42_take_in_and_condition.cres` bis `n45_take_in_conditional_expression.cres`, `n47_replace_in_right_operand.cres` bis `n50_replace_in_fallback.cres`, `n57_loop_with_break_completes.cres`, `n58_fact_missing_in_one_case.cres` |
| R-6.9 Schleifen | `a01_narrowing.cres`, `a08_loop_chain_keeps_facts.cres` | `n12_loop_invalidates_narrowing.cres`, `n33_loop_fact_lost_after_many_passes.cres` |
| R-6.10 `assert` | `a01_narrowing.cres`; Laufzeit `l07_facts_after_condition.cres` | `n51_replace_in_assert_text.cres`, `n59_assert_or_narrows_nothing.cres`, `n60_assert_of_null_narrows_nothing.cres`; Kapitel 9: `n31_program_error_in_assert_text.cres` |
| R-6.11 Zuweisung | `a01_narrowing.cres`; Laufzeit `l08_mut_narrowed_variable.cres`; Laufzeit `l06_replace_on_narrowed_variable.cres` | `n03_assignment_invalidates_narrowing.cres`, `n55_mut_nullable_argument_ends_narrowing.cres`, `n56_ref_mut_nullable_ends_narrowing.cres`, `n46_replace_with_null.cres`, `n52_target_cleared_by_value.cres`, `n53_container_cleared_by_index.cres`, `n54_null_for_type_without_question_mark.cres`, `n75_first_parameter_nullable_again_after_mut.cres`, `n76_first_variable_nullable_again_after_tuple_target.cres` |
| R-6.12 try, catch, finally | Kapitel 9: Laufzeit `l19_state_after_finally.cres`, `l21_exception_inside_statement.cres` | Kapitel 9: `n19_finally_clears_before_break.cres`, `n25_exception_after_take.cres`, `n27_exception_between_condition_and_branches.cres` |
| R-6.15 Holen | `a03_fields.cres` | `n13_move_out_of_field.cres` |
| R-6.16 – R-6.18 `?.`, `??` | `a02_shorthand.cres`; Kapitel 13: Laufzeit `l250_chain_behind_safe_access.cres` | `n07_safe_access_on_non_nullable.cres`, `n08_fallback_not_nullable.cres`, `n09_void_as_value.cres`, `n18_coalesce_incompatible_fallback.cres`, `n29_safe_access_own_field_cannot_be_moved.cres`, `n30_safe_access_own_field_of_temporary_cannot_be_moved.cres`, `n31_safe_access_own_field_cannot_be_returned.cres`, `n32_safe_access_own_field_in_coalesce_to_owner.cres`; Kapitel 5: `n109_shared_before_fallback.cres`; Kapitel 13: `n167_chain_behind_safe_access_in_for.cres` bis `n169_chain_behind_safe_access_is_nullable.cres` |
| R-6.18 `null` links von `??`, Ersatzwert vom Typ einer Basisklasse (§24ae, 1.1.2027) | Laufzeit `l20_coalesce_with_fallback_of_base_class.cres` | `n86_null_left_of_coalesce.cres`, `n87_null_left_of_coalesce_with_target.cres`, `n88_choice_of_nulls_left_of_coalesce.cres`, `n89_null_in_the_middle_of_coalesce.cres`, `n90_null_left_of_coalesce_as_argument.cres`, `n91_coalesce_with_fallback_of_base_class_is_no_subclass.cres`, `n92_coalesce_does_not_widen_numbers.cres`, `n93_fault_left_of_coalesce_is_reported_once.cres` |
| R-6.18 Ersatzwert einer Geschwisterklasse, auch wenn das Ziel die Basisklasse nennt (1.1.2027) | – | `n84_coalesce_fallback_of_sibling_class.cres`, `n85_coalesce_fallback_of_sibling_class_as_argument.cres` |
| R-6.16 Funktionswert hinter `?.` (24.12.2026) | Laufzeit `l09_function_value_after_safe_access.cres` | – |
| R-6.16, R-6.17 Index und Bereich hinter `?.` (27.12.2026) | `a10_index_after_safe_access.cres`; Laufzeit `l10_index_after_safe_access.cres` bis `l17_index_after_parenthesised_chain_locks.cres` | `n61_parentheses_end_safe_chain.cres` bis `n74_index_after_index_changes_value.cres` |
| R-6.13 Lambdas an einer Kette (30.12.2026) | Laufzeit `l18_chain_lambda_narrows_again.cres` | `n77_chain_lambda_clears_at_start.cres` bis `n83_chain_filter_lambda_clears.cres` |
| R-6.13, R-6.20 Lambdas, Generics | `a04_lambdas_generics.cres`, `a07_lambda_assignments.cres`, Laufzeit `l04_lambda_assignments.cres` | `n22_lambda_invalidates_narrowing.cres`, `n23_lambda_body_runs_again.cres`, `n24_lambda_in_assigned_value.cres`, `n25_lambda_in_index.cres`, `n26_lambda_in_condition.cres`, `n27_lambda_before_operand.cres`, `n28_nested_lambda.cres`, `n40_take_in_lambda.cres`, `n41_replace_in_lambda.cres` |

## 9. Klarstellungen aus der Implementierung

| Nr. | Vorschlag |
|---|---|
| V-6.1 | (angenommen am 21.11.2026) Ob ein Ausdruck „einen nullbaren Typ hat“ (R-6.3, R-6.16, R-6.18), richtet sich bei einer Variablen nach ihrem deklarierten Typ, nicht nach dem verengten. Nach `Node? v = new Node();` ist `v` verengt (R-6.11), aber `v?.run()`, `v ?? w` und `v == null` bleiben erlaubt. Für Felder, Elemente und Aufrufe zählt ihr Typ. Begründung: Sonst würde jede Verengung benachbarten, bisher korrekten Code ungültig machen; der Laufzeittest `l02_safe_access.cres` verwendet genau diese Form. |
| V-6.2 | (entschieden am 16.12.2026) R-6.13 sagte nur, welche Fakten ein Lambda sieht, nicht, was eine Zuweisung in seinem Rumpf bewirkt. Beide Prüfer verwarfen den Stand des Rumpfs ganz: `K? n = new K(); if (n != null) { U::call(() => { n = null; }); print(n.ns[0].toString()); }` wurde angenommen, das native Programm las Adresse 0, `cresc` und `cresi` endeten mit `InternalError`. Die Zuweisung im Lambda beendet die Verengung jetzt wie jede andere (R-6.14), mit den Ergänzungen in R-6.13. Verworfen: jede Zuweisung an eine verengte erfasste Variable abzulehnen (zu streng, denn `n = null;` im Lambda ist harmlos, nur die spätere Verwendung nicht) und die Verengung erst mit dem Aufruf aufzuheben, dem das Lambda übergeben wird (genauer für Argumente nach dem Lambda, aber an einer Stelle, die man dem Text des Lambdas nicht ansieht). Ein `mut`-Argument war damals nicht betroffen: Über einen Borrow ließ sich eine nullbare Variable nicht auf `null` setzen. Seit dem 24.12.2026 geht das, wenn ihr Typ kopierbar ist (R-8.19); ein `mut`-Argument und eine Bindung `ref mut` vom Typ `T?` zählen deshalb wie die Zuweisung (R-6.11). Übersehen waren `take(mut x)` und `replace(mut x, null)` auf der erfassten Variable selbst; seit dem 24.12.2026 zählen sie wie die Zuweisung (R-6.11). |
