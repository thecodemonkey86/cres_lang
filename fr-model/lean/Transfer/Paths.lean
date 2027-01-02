import Transfer.Relation

/-!
# Wege

Hilfssätze zur Relation: Ob von einem Typ ein Weg ins Verbotene führt, hängt nicht von `?` ab und
nicht von Annahmen, die aus anderen folgen. `BlockedN` zählt die Schritte mit.
-/

namespace Transfer

variable {P : Program}

theorem Safe.trans {S S' : List CTy} (h : ∀ s ∈ S, Safe S' s) : ∀ {t : CTy}, Safe S t → Safe S' t := by
  intro t ht
  induction ht with
  | mem hm => exact h _ hm
  | null _ e ih => exact ih.null e
  | part _ hc hm ih => exact ih.part hc hm

theorem not_safe_nil {t : CTy} : ¬ Safe [] t := fun h => by
  induction h with
  | mem h => exact absurd h List.not_mem_nil
  | null _ _ ih => exact ih
  | part _ _ _ ih => exact ih

theorem ty_ext {x y : CTy} (h : x.strip = y.strip) : ∃ q q' c ts, x = .con q c ts ∧ y = .con q' c ts := by
  cases x with
  | leaf _ v => exact v.elim
  | con q c ts => cases y with
    | leaf _ v => exact v.elim
    | con q' c' ts' =>
      simp only [Ty.strip, Ty.con.injEq, true_and] at h
      obtain ⟨rfl, rfl⟩ := h
      exact ⟨q, q', c, ts, rfl, rfl⟩

theorem forbidden_strip {x y : CTy} (h : x.strip = y.strip) : forbidden P x = forbidden P y := by
  obtain ⟨_, _, _, _, rfl, rfl⟩ := ty_ext h; rfl

theorem supersN_strip {V : Type} (q q' : Bool) (c : Con) (ts : List (Ty V)) :
    ∀ n, P.supersN n (.con q c ts) = P.supersN n (.con q' c ts)
  | 0 => rfl
  | n + 1 => by simp only [Program.supersN, Program.direct, Program.at]; cases c <;> rfl

theorem fields_strip {V : Type} (q q' : Bool) (c : Con) (ts : List (Ty V)) : P.fields (.con q c ts) = P.fields (.con q' c ts) := by
  have h : P.own (.con q c ts) = P.own (.con q' c ts) := by
    simp only [Program.own, Program.at]; cases c <;> rfl
  simp only [Program.fields, Program.supers, List.flatMap_cons, h, supersN_strip q q']

theorem Step.strip {S S' : List CTy} {x y s : CTy} (h : x.strip = y.strip) (hs : Step P S x S' s) : Step P S y S' s := by
  obtain ⟨q, q', c, ts, rfl, rfl⟩ := ty_ext h
  cases hs with
  | part h1 h2 => exact .part h1 h2
  | field h1 => exact .field (by rw [fields_strip q' q]; exact h1)
  | below h1 h2 h3 h4 h5 => exact .below h1 h2 h3 h4 h5

/-! ## Wege mit begrenzter Länge -/

/-- Von `t` führt ein Weg mit höchstens `n` Schritten zu einem Typ, der nicht hinüber darf. -/
inductive BlockedN (P : Program) : Nat → List CTy → CTy → Prop where
  | here {n : Nat} {S : List CTy} {t : CTy} : ¬ Safe S t → forbidden P t = true → BlockedN P n S t
  | step {n : Nat} {S S' : List CTy} {t s : CTy} :
      ¬ Safe S t → Step P S t S' s → BlockedN P n S' s → BlockedN P (n + 1) S t

theorem BlockedN.up {n : Nat} {S : List CTy} {t : CTy} (h : BlockedN P n S t) : BlockedN P (n + 1) S t := by
  induction h with
  | here h1 h2 => exact .here h1 h2
  | step h1 h2 _ ih => exact .step h1 h2 ih

theorem blocked_n {S : List CTy} {t : CTy} (h : Blocked P S t) : ∃ n, BlockedN P n S t := by
  induction h with
  | here h1 h2 => exact ⟨0, .here h1 h2⟩
  | step h1 h2 _ ih => obtain ⟨n, h⟩ := ih; exact ⟨n + 1, .step h1 h2 h⟩

theorem n_blocked {n : Nat} {S : List CTy} {t : CTy} (h : BlockedN P n S t) : Blocked P S t := by
  induction h with
  | here h1 h2 => exact .here h1 h2
  | step h1 h2 _ ih => exact .step h1 h2 ih

theorem BlockedN.safe {n : Nat} {S : List CTy} {t : CTy} (h : BlockedN P n S t) : ¬ Safe S t := by
  cases h with
  | here h _ => exact h
  | step h _ _ => exact h

theorem BlockedN.strip {n : Nat} {S : List CTy} {x y : CTy} (e : x.strip = y.strip) (h : BlockedN P n S x) :
    BlockedN P n S y := by
  have hs : ¬ Safe S y := fun h' => h.safe (h'.null e)
  cases h with
  | here _ h => exact .here hs (by rw [← forbidden_strip e]; exact h)
  | step _ h1 h2 => exact .step hs (h1.strip e) h2

/-- Mit weniger Annahmen gibt es nicht weniger Wege. -/
theorem BlockedN.fewer {n : Nat} {S : List CTy} {t : CTy} (h : BlockedN P n S t) :
    ∀ {S₀ : List CTy}, (∀ s ∈ S₀, Safe S s) → BlockedN P n S₀ t := by
  induction h with
  | here h1 h2 => exact fun h => .here (fun hs => h1 (hs.trans h)) h2
  | step h1 h2 _ ih =>
    intro S₀ h
    have hs := fun hs => h1 (Safe.trans h hs)
    cases h2 with
    | part a b => exact .step hs (.part a b) (ih h)
    | field a => exact .step hs (.field a) (ih h)
    | below a b c d e =>
      refine .step hs (.below a b c d e) (ih (fun s hs => ?_))
      rcases List.mem_append.1 hs with hs | hs
      · exact .mem (List.mem_append_left _ hs)
      · exact (h s hs).trans (fun s hs => .mem (List.mem_append_right _ hs))

end Transfer
