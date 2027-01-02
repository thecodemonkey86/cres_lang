import Transfer.Judge
import Transfer.Facts
import Transfer.Paradox

/-!
# Beispiele

Zu jedem Satz ein Programm, das seine Voraussetzungen erfüllt, im Kern ausgewertet: Kein Satz ist
leer. Die vier Programme der Gegenproben (`mutants.py`) stehen auch hier, richtig beurteilt.
-/

namespace Transfer.Programs

/-! ## Belegungen -/

/-- `Child<U> : Base<U?>` ist mit `U = i32` und mit `U = i32?` ein `Base<i32?>` (CRES-065). -/
theorem two_matches : (nullable[4].matches nullable (cls "Base" [var "U" true]) (cls "Base" [i32 true])).map
    (fun s => s.getA "U") = [i32, i32 true] := by decide

/-- Über jede von ihnen sagt `match_sound` etwas. -/
theorem match_sound_applies : ∀ s ∈ nullable[4].matches nullable (cls "Base" [var "U" true]) (Ty.lift (cls "Base" [i32 true])),
    ∃ σ : Name → CTy, (cls "Base" [var "U" true]).subst σ = cls "Base" [i32 true] ∧ s.getA "U" = (σ "U").lift ∧
      Allowed nullable nullable[4] (cls "Base" [var "U" true]) σ := by
  intro s hs
  obtain ⟨σ, h1, h2, h3⟩ := match_sound hs
  exact ⟨σ, h1, h2 "U" (by decide) (by decide), h3 (by decide) (by decide)⟩

/-- `match_complete` findet die Belegung `U = i32?`. Als übertragbar gilt dabei nichts. -/
theorem match_complete_applies : ∃ s ∈ nullable[4].matches nullable (cls "Base" [var "U" true]) (cls "Base" [i32 true]),
    Le nullable (fun _ => False) (i32 true) (s.getA "U") := by
  obtain ⟨s, h1, h2⟩ := match_complete (P := nullable) (G := fun _ => False) ⟨fun h _ => h, fun h _ _ => h⟩
    (d := nullable[4]) (h := cls "Base" [var "U" true]) (σ := fun _ => i32 true) (a := cls "Base" [i32 true])
    (by simp [cls, var, i32, Ty.orq]) (allowed_of (by decide)) (by decide)
  exact ⟨s, h1, h2 "U"⟩

/-- `WithNeed` ist nie ein `Base<i32>` (CRES-052), aber ein `Base<Yes>`. -/
theorem no_match : bounded[4].matches bounded (cls "Base" [var "U"]) (cls "Base" [i32]) = [] := by decide
theorem one_match : (bounded[4].matches bounded (cls "Base" [var "U"]) (cls "Base" [cls "Yes"])).length = 1 := by decide

/-! ## Korrektheit -/

def free : Param := { owner := "test", name := "T", bounds := [.transferable] }

/-- Generischer Code: `Base<T?>` ist für `T : Transferable` angenommen, denn `T?` ist nie
`shared i32`; `Base<T>` nicht, denn `T` kann es sein. -/
theorem generic_accepted : check number [free] 3 9 (cls "Base" [var "T" true]) = .yes := by decide
theorem generic_rejected : check number [free] 3 9 (cls "Base" [var "T"]) = .no := by decide

/-- Mit `T = i32` sind die Voraussetzungen von `transfer_sound` erfüllt. -/
theorem sound_applies : Transferable number (cls "Base" [i32 true]) := by
  have hf : Fills number [free] (fun _ => i32) := by
    intro p hp
    rw [List.mem_singleton.1 hp]
    refine ⟨fun b hb => ?_, fun _ => check_yes (L := 3) (n := 9) (by decide)⟩
    rw [List.mem_singleton.1 hb]; rfl
  simpa [cls, var, i32, Ty.orq] using transfer_sound generic_accepted _ hf

/-- Ein wachsender Typ, den die Prüfung annimmt: Ohne `Sub` hält kein `Node` ein `shared`. -/
theorem growing_accepted : Transferable (growing.take 2) (cls "Node" [i32]) :=
  check_yes (L := 3) (n := 20) (by decide)

/-! ## Vollständigkeit -/

/-- Die Voraussetzungen von `transfer_complete` sind für `Base<i32>` erfüllt. -/
theorem complete_applies : ∃ L n, check number [] L n (cls "Base" [i32]) = .yes :=
  transfer_complete number_tame.1 number_tame.2.1 number_tame.2.2 number_fact

/-- Für einen Typ, der nicht übertragbar ist, sind sie es auch: Die Ablehnung ist dann bewiesen. -/
theorem complete_rejects : ¬ Transferable number (cls "Base" [shared i32]) :=
  tame_no (L := 3) (m := 9) (n := 9) (by decide) (by decide)

/-! ## Die Programme der Gegenproben -/

theorem nullable_no : check nullable [] 3 9 (cls "Base" [i32 true]) = .no := by decide
theorem bounded_yes : check bounded [] 3 9 (cls "Base" [i32]) = .yes := by decide
theorem growing_no : check growing [] 0 20 (cls "Node" [i32]) = .no := by decide
theorem number_yes : check number [] 3 9 (cls "Base" [i32]) = .yes := by decide

/-! ## Offene Typ-Parameter -/

theorem pinned_no : check pinned [] 3 9 (cls "Base" [cls "Yes"]) = .no := by decide
theorem foreign_no : check foreign [] 3 9 (cls "Base") = .no := by decide

/-! ## Wo R-16.7 mehr ablehnt als die Relation

Die Prüfung tut es auch (`Relation.lean` sagt, warum kein Satz davon handelt). -/

theorem tail_yes : check tail [] 3 20 (cls "Node" [i32]) = .yes := by decide
theorem tail_no : check tail [] 3 20 (cls "Node" [shared (cls "Box")]) = .no := by decide
theorem settled_no : check settled [free] 3 9 (cls "Two" [var "T", var "T"]) = .no := by decide
theorem opened_no : check opened [] 3 9 (cls "Base") = .no := by decide
theorem narrow_no : check narrow [] 3 9 (cls "Base") = .no := by decide

end Transfer.Programs
