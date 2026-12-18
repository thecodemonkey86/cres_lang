import FCres.Proof.Safety

/-!
# Stufe C, `shared` (offen)

Mit `share` entstehen Objekte mit Zähler und Sperrzustand (I-5). Der Beweis von Stufe B trägt
nicht ohne Weiteres hinüber: Ein `shared`-Objekt liegt in keinem Besitzbaum (`OwnTree`), mehrere
Rahmen erreichen es, und die Sperre ersetzt zur Laufzeit, was `allowed` statisch zusichert.
Offen sind (Kalkül, Abschnitt 6.2):

1. eine Invariante für `shared`-Objekte: Zähler gleich Zahl der `sh`-Werte, Sperre nur bei
   lebender Wurzel (I-5), `weak`-Werte zeigen auf lebende oder tote Zellen;
2. Lemma 5.4 für Loans über `shared`-Wurzeln (die Sperre statt `allowed`);
3. das Freigeben bei Zähler 0 mitten in einem Rahmen (Destruktor über `sh`-Kanten);
4. `upgrade` mit Erfolg und Sperren über Aufrufe hinweg.

Der Satz unten ist Satz 5.1 ohne die Voraussetzung `NoShare`; er ist nur angegeben.
-/

namespace FCres

set_option linter.unusedSectionVars false
variable [Bolt]

/-- **Satz 5.1** mit `shared` (Stufe C, offen). -/
theorem safety_shared {P : Program} (hWT : WellTyped P) (n : Nat) (w : String) :
    run P n ≠ .stuck w := by
  sorry

end FCres
