import Transfer.Types

/-!
# Suche

`explore` besucht alles, was über `succ` erreichbar ist, und endet mit `no`, sobald etwas Verbotenes
dabei ist. Endet es mit `yes`, hat es eine abgeschlossene Menge ohne Verbotenes gefunden
(`explore_yes`), mit `no` einen Weg dorthin (`explore_no`); in einer endlichen Menge endet es
(`explore_total`).
-/

namespace Transfer

inductive Out where
  /-- alles besucht, nichts Verbotenes gefunden -/
  | yes
  /-- etwas Verbotenes gefunden -/
  | no
  /-- mehr Schritte nötig -/
  | open
  deriving DecidableEq, Repr

variable {α : Type} [DecidableEq α]

def fresh : List α → List α → List α
  | [], _ => []
  | x :: xs, seen => if x ∈ seen then fresh xs seen else x :: fresh xs (x :: seen)

/-- Suche von `todo` aus über `succ`; `none` heißt verboten. -/
def explore (succ : α → Option (List α)) : Nat → List α → List α → Out
  | _, [], _ => .yes
  | 0, _ :: _, _ => .open
  | n + 1, a :: todo, seen =>
    match succ a with
    | none => .no
    | some more => let new := fresh more seen; explore succ n (new ++ todo) (new ++ seen)

theorem mem_fresh : ∀ {more seen : List α} {x : α}, x ∈ fresh more seen ↔ x ∈ more ∧ x ∉ seen
  | [], _, x => by simp [fresh]
  | y :: more, seen, x => by
    by_cases h : y ∈ seen
    · simp only [fresh, h, ite_true, mem_fresh, List.mem_cons]
      exact ⟨fun h => ⟨.inr h.1, h.2⟩, fun ⟨h1, h2⟩ => ⟨h1.resolve_left (fun e => h2 (e ▸ h)), h2⟩⟩
    · simp only [fresh, h, ite_false, mem_fresh, List.mem_cons, not_or]
      constructor
      · rintro (rfl | ⟨h1, _, h2⟩)
        · exact ⟨.inl rfl, h⟩
        · exact ⟨.inr h1, h2⟩
      · rintro ⟨h1, h2⟩
        by_cases e : x = y
        · exact .inl e
        · exact .inr ⟨h1.resolve_left e, e, h2⟩

/-- Endet die Suche mit `yes`, hat sie eine Menge gefunden, in der nichts verboten ist und die mit
jedem Element auch seine Nachfolger enthält. -/
theorem explore_yes {succ : α → Option (List α)} : ∀ {n : Nat} {todo seen : List α},
    explore succ n todo seen = .yes → (∀ x ∈ todo, x ∈ seen) → ∃ V : List α, (∀ x ∈ seen, x ∈ V) ∧
      ∀ x ∈ V, x ∉ seen ∨ x ∈ todo → ∃ more, succ x = some more ∧ ∀ y ∈ more, y ∈ V
  | _, [], seen, _, _ => ⟨seen, fun _ h => h, fun x hx h => h.elim (fun h => absurd hx h) (fun h => absurd h List.not_mem_nil)⟩
  | 0, _ :: _, _, h, _ => by simp [explore] at h
  | n + 1, a :: todo, seen, h, ht => by
    simp only [explore] at h
    cases e : succ a with
    | none => simp [e] at h
    | some more =>
      simp only [e] at h
      obtain ⟨V, h1, h2⟩ := explore_yes h (fun x hx => by
        rcases List.mem_append.1 hx with hx | hx
        · exact List.mem_append_left _ hx
        · exact List.mem_append_right _ (ht x (List.mem_cons_of_mem _ hx)))
      refine ⟨V, fun x hx => h1 x (List.mem_append_right _ hx), fun x hx h => ?_⟩
      have new : ∀ y ∈ more, y ∈ V := fun y hy => by
        by_cases hs : y ∈ seen
        · exact h1 y (List.mem_append_right _ hs)
        · exact h1 y (List.mem_append_left _ (mem_fresh.2 ⟨hy, hs⟩))
      have rest : x ∉ seen ∨ x ∈ todo → ∃ more, succ x = some more ∧ ∀ y ∈ more, y ∈ V := fun h => by
        refine h2 x hx ?_
        by_cases hf : x ∈ fresh more seen
        · exact .inr (List.mem_append_left _ hf)
        · exact h.elim (fun h => .inl (fun hm => (List.mem_append.1 hm).elim hf h))
            (fun h => .inr (List.mem_append_right _ h))
      rcases h with h | h
      · exact rest (.inl h)
      · rcases List.mem_cons.1 h with rfl | h
        · exact ⟨more, e, new⟩
        · exact rest (.inr h)

/-- Von `a` kommt man über `succ` zu `b`. -/
inductive Path (succ : α → Option (List α)) : α → α → Prop where
  | refl (a : α) : Path succ a a
  | step {a b c : α} {more : List α} : succ a = some more → b ∈ more → Path succ b c → Path succ a c

theorem explore_no {succ : α → Option (List α)} : ∀ {n : Nat} {todo seen : List α},
    explore succ n todo seen = .no → ∃ a ∈ todo, ∃ b, Path succ a b ∧ succ b = none
  | _, [], _, h => by simp [explore] at h
  | 0, _ :: _, _, h => by simp [explore] at h
  | n + 1, a :: todo, seen, h => by
    simp only [explore] at h
    cases e : succ a with
    | none => exact ⟨a, List.mem_cons_self, a, .refl a, e⟩
    | some more =>
      simp only [e] at h
      obtain ⟨x, hx, b, hp, hb⟩ := explore_no h
      rcases List.mem_append.1 hx with hx | hx
      · exact ⟨a, List.mem_cons_self, b, .step e (mem_fresh.1 hx).1 hp, hb⟩
      · exact ⟨x, List.mem_cons_of_mem _ hx, b, hp, hb⟩

theorem fresh_nodup : ∀ (more seen : List α), (fresh more seen).Nodup
  | [], _ => by simp [fresh]
  | x :: more, seen => by
    simp only [fresh]
    split
    · exact fresh_nodup more seen
    · refine List.nodup_cons.2 ⟨fun h => (mem_fresh.1 h).2 List.mem_cons_self, fresh_nodup more _⟩

/-- Liegt alles, was die Suche findet, in einer endlichen Liste `W`, genügen so viele Schritte, wie
`W` Elemente hat. -/
theorem explore_total {succ : α → Option (List α)} {W : List α}
    (hW : ∀ a ∈ W, ∀ more, succ a = some more → ∀ b ∈ more, b ∈ W) : ∀ {n : Nat} {todo seen : List α},
    seen.Nodup → (∀ a ∈ seen, a ∈ W) → (∀ a ∈ todo, a ∈ seen) → todo.length + (W.length - seen.length) ≤ n →
    explore succ n todo seen ≠ .open
  | _, [], _, _, _, _, _ => by simp [explore]
  | 0, _ :: _, _, _, _, _, h => by simp at h
  | n + 1, a :: todo, seen, hn, hs, ht, h => by
    simp only [explore]
    cases e : succ a with
    | none => simp
    | some more =>
      have hnew : ∀ b ∈ fresh more seen ++ seen, b ∈ W := fun b hb => by
        rcases List.mem_append.1 hb with hb | hb
        · exact hW a (hs a (ht a List.mem_cons_self)) more e b (mem_fresh.1 hb).1
        · exact hs b hb
      have hnd : (fresh more seen ++ seen).Nodup := by
        refine List.nodup_append.2 ⟨fresh_nodup _ _, hn, fun x hx y hy e => ?_⟩
        subst e; exact (mem_fresh.1 hx).2 hy
      refine explore_total hW hnd hnew (fun b hb => ?_) ?_
      · rcases List.mem_append.1 hb with hb | hb
        · exact List.mem_append_left _ hb
        · exact List.mem_append_right _ (ht b (List.mem_cons_of_mem _ hb))
      · have := List.Nodup.length_le_of_subset hnd hnew
        simp only [List.length_append, List.length_cons] at this h ⊢
        omega

end Transfer
