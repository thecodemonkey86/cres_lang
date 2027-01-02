import Transfer.Closed
import Transfer.Programs

/-!
# Was für die Programme gilt

Ob die geprüften Typen übertragbar sind und ob sie wachsen, nach der Relation und ohne die Prüfung.
Die Gegenproben (`mutants.py`) stellen dem das Urteil einer geschwächten Prüfung gegenüber,
`Examples.lean` das der richtigen.
-/

namespace Transfer.Programs

/-- `Base<i32?>` hält über `Child<i32?>` ein `Plain<i32?>` und damit ein `Hidden`. -/
theorem nullable_fact : ¬ Transferable nullable (cls "Base" [i32 true]) :=
  refute_sound (cs := []) (L := 3) (n := 9) (by decide)

/-- Das dritte `Node` hat eine Unterklasse mit `shared`. -/
theorem growing_fact : ¬ Transferable growing (cls "Node" [i32]) :=
  refute_sound (cs := []) (L := 6) (n := 20) (by decide)

/-- Unter `Base<i32>` gibt es keine Klasse. -/
theorem bounded_fact : Transferable bounded (cls "Base" [i32]) := settle_sound (L := 3) (n := 9) (by decide)
theorem number_fact : Transferable number (cls "Base" [i32]) := settle_sound (L := 3) (n := 9) (by decide)

/-- Unter `Base<Yes>` zählt `Child` mit jedem `V`, nicht nur mit `i32`. -/
theorem pinned_fact : ¬ Transferable pinned (cls "Base" [cls "Yes"]) := by
  refine not_not_intro (.step not_safe_nil (s := shared (cls "Box") true) (.below (d := pinned[4])
    (h := cls "Base" [var "U"]) (σ := fun u => if u = "U" then cls "Yes" else shared (cls "Box")) (by simp [pinned])
    (by decide) (by simp [cls, var]) ?_ (by decide)) (.here not_safe_nil (by decide)))
  intro p hp b hb
  refine ⟨fun u => if u = "U" then cls "Yes" else i32, ?_⟩
  simp only [pinned, List.getElem_cons_succ, List.getElem_cons_zero, List.mem_cons, List.not_mem_nil, or_false] at hp
  rcases hp with rfl | rfl
  · rw [List.mem_singleton.1 hb]
    exact ⟨rfl, by decide, by decide⟩
  · exact absurd hb List.not_mem_nil

/-- `V : Equatable<i32>` kann ein fremder Typ sein. -/
theorem foreign_fact : ¬ Transferable foreign (cls "Base") :=
  refute_sound (cs := [alien]) (L := 2) (n := 9) (by decide)

/-- Beide Typen wachsen nicht, und jede Klasse ist festgelegt. -/
theorem bounded_tame : (∀ d ∈ bounded, d.scoped = true) ∧ Bounded bounded (cls "Base" [i32]) ∧
    Determined bounded (cls "Base" [i32]) :=
  have h := tame_sound (P := bounded) (L := 3) (n := 9) (t := cls "Base" [i32]) (by decide)
  ⟨h.1, h.2.1, h.2.2.1⟩
theorem number_tame : (∀ d ∈ number, d.scoped = true) ∧ Bounded number (cls "Base" [i32]) ∧
    Determined number (cls "Base" [i32]) :=
  have h := tame_sound (P := number) (L := 3) (n := 9) (t := cls "Base" [i32]) (by decide)
  ⟨h.1, h.2.1, h.2.2.1⟩

end Transfer.Programs
