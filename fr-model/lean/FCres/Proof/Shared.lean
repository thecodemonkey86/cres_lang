import FCres.Proof.Safety

/-!
# Stufe C, `shared`

Satz 5.1 ohne die Voraussetzung `NoShare`: Jedes wohlgetypte Programm bleibt bei der Auswertung
nicht stecken. Der Beweis ist `no_stuck` aus `Safety.lean`; er trägt `shared`-Objekte mit
Bereichen, Zählern und Sperren (`HeapOk`), `⚡` als sicheren Ausgang (`Bolt`) und I-5
(`lock_held`).
-/

namespace FCres

/-- **Satz 5.1** mit `shared` (Stufe C). -/
theorem safety_shared {P : Program} (hWT : WellTyped P) (n : Nat) (w : String) :
    run P n ≠ .stuck w :=
  no_stuck hWT n w

end FCres
