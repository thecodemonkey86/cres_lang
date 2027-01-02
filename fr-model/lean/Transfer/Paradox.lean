import Transfer.Closed
import Transfer.Programs

/-!
# Warum die Schranke `Transferable` nichts ausschließt (F-55)

Eine Klasse zählt nur mit Belegungen, die ihre Einschränkungen erfüllen (R-16.7/j). Für
`Transferable` gilt das nicht. Hier steht, warum: Schlösse auch diese Schranke Klassen aus, hinge
„übertragbar“ von sich selbst ab, und für das Programm aus F-55 gäbe es kein Urteil.

```
class Base<T> { }
class Child<U : Transferable> : Base<U> { shared Box? box; }
class Item { Base<Item>? other; }
```

Ist `Item` übertragbar, zählt `Child<Item>` unter `Base<Item>` und `Item` ist es nicht. Ist es
`Item` nicht, zählt `Child<Item>` nicht, und `Item` ist es doch.
-/

namespace Transfer

/-- Wie `Step`, nur dass eine Klasse auch dann nicht zählt, wenn für einen Typ-Parameter mit der
Schranke `Transferable` ein Typ steht, der nach `T` nicht übertragbar ist. -/
inductive StepT (P : Program) (T : CTy → Prop) : CTy → CTy → Prop where
  | part {q : Bool} {c : Con} {ts : List CTy} {s : CTy} : c.structural = true → s ∈ ts → StepT P T (.con q c ts) s
  | field {t s : CTy} : s ∈ P.fields t → StepT P T t s
  | below {q : Bool} {n : Name} {ts : List CTy} {s : CTy} {d : Decl} {h : Ty Name} {σ : Name → CTy} :
      d ∈ P → h ∈ P.supers d.me → h.subst σ = .con false (.cls n) ts → Allowed P d h σ →
      (∀ p ∈ d.params, Bound.transferable ∈ p.bounds → T (σ p.name)) →
      s ∈ P.fields (d.me.subst σ) → StepT P T (.con q (.cls n) ts) s

/-- `T` ist ein Urteil nach dieser Lesart: Übertragbar ist genau, was nicht verboten ist und nur
Übertragbares halten kann. Für R-16.7, wie es ist, sagt das `transferable_iff`. -/
def Verdict (P : Program) (T : CTy → Prop) : Prop :=
  ∀ t, T t ↔ forbidden P t = false ∧ ∀ s, StepT P T t s → T s

namespace Programs

theorem paradox_pairs : paradox.pairs.map (fun e => (e.1.name, e.1.params, e.1.me, e.2)) =
    [("Child", [{ name := "U", bounds := [.transferable] }], cls "Child" [var "U"], cls "Base" [var "U"])] := by
  decide

/-- **Schlösse die Schranke `Transferable` Klassen aus, hätte das Programm aus F-55 kein Urteil.** -/
theorem transferable_bound_paradox : ¬ ∃ T, Verdict paradox T := by
  rintro ⟨T, h⟩
  -- `Child` ist die einzige Klasse mit einem Typ über sich
  have only : ∀ d ∈ paradox, ∀ t ∈ paradox.supers d.me, d.params = [{ name := "U", bounds := [.transferable] }] ∧
      t = cls "Base" [var "U"] := by
    intro d hd t ht
    have := List.mem_map_of_mem (f := fun e : Decl × Ty Name => (e.1.name, e.1.params, e.1.me, e.2)) (mem_pairs hd ht)
    rw [paradox_pairs, List.mem_singleton] at this
    simp only [Prod.mk.injEq] at this
    exact ⟨this.2.1, this.2.2.2⟩
  have fields_item : paradox.fields (cls "Item" : CTy) = [cls "Base" [cls "Item"] true] := by decide
  have fields_base : paradox.fields (cls "Base" [cls "Item"] true : CTy) = [] := by decide
  -- ist `Item` übertragbar, ist es nicht übertragbar
  have hno : ¬ T (cls "Item") := by
    intro hT
    have hb := ((h _).1 hT).2 (cls "Base" [cls "Item"] true) (.field (by rw [fields_item]; exact List.mem_cons_self))
    have hs := ((h _).1 hb).2 (shared (cls "Box") true) (.below (d := paradox[2]) (h := cls "Base" [var "U"])
      (σ := fun _ => cls "Item") (by simp [paradox]) (by decide) (by simp [cls, var]) (allowed_of (by decide))
      (fun _ _ _ => hT) (by decide))
    exact Bool.noConfusion ((h _).1 hs).1
  -- ist es `Item` nicht, ist es übertragbar
  refine hno ((h _).2 ⟨rfl, fun s hs => ?_⟩)
  cases hs with
  | part hc => exact Bool.noConfusion hc
  | below hd hh he =>
    obtain ⟨_, rfl⟩ := only _ hd _ hh
    simp [cls, var] at he
  | field hm =>
    rw [fields_item, List.mem_singleton] at hm; subst hm
    refine (h _).2 ⟨rfl, fun s hs => ?_⟩
    cases hs with
    | part hc => exact Bool.noConfusion hc
    | field hm => rw [fields_base] at hm; exact absurd hm List.not_mem_nil
    | below hd hh he _ ht =>
      obtain ⟨hp, rfl⟩ := only _ hd _ hh
      have := ht { name := "U", bounds := [.transferable] } (by rw [hp]; exact List.mem_cons_self) List.mem_cons_self
      simp only [cls, var, Ty.subst_con, List.map_cons, Ty.subst_leaf, Ty.orq_false, List.map_nil, Ty.con.injEq,
        List.cons.injEq, true_and, and_true] at he
      rw [he] at this
      exact absurd this hno

/-- Nach R-16.7, wie es ist, hat das Programm ein Urteil: `Child<Item>` zählt, und `Item` ist nicht
übertragbar. -/
theorem paradox_verdict : ¬ Transferable paradox (cls "Item") :=
  refute_sound (cs := []) (L := 2) (n := 9) (by decide)

end Programs
end Transfer
