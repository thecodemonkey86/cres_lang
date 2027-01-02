import Transfer.MatchLe

/-!
# Korrektheit der Prüfung

`transfer_sound`: Nimmt `check` einen Typ an, ist er übertragbar, und zwar mit jeder erlaubten
Belegung der Typ-Parameter, die in ihm vorkommen. Das gilt für jedes Programm, auch für Typen, die
mit jeder Stufe wachsen, und für generischen Code.
-/

namespace Transfer

variable {P : Program}

/-! ## Was als übertragbar gilt -/

/-- Von keinem Teil von `y` führt ein Weg mit höchstens `n` Schritten zu etwas Verbotenem. -/
def Good (P : Program) (n : Nat) (S : List CTy) (y : CTy) : Prop := ∀ z, Safe [y] z → ¬ BlockedN P n S z

theorem Good.self {n : Nat} {S : List CTy} {y : CTy} (h : Good P n S y) : ¬ BlockedN P n S y :=
  h y (.mem List.mem_cons_self)

theorem good_parts (P : Program) (n : Nat) (S : List CTy) : Parts (Good P n S) where
  null h e := fun z hz => h z (hz.trans (fun s hs => by
    rw [List.mem_singleton.1 hs]; exact (Safe.mem List.mem_cons_self).null e))
  part h hc ht := fun z hz => h z (hz.trans (fun s hs => by
    rw [List.mem_singleton.1 hs]; exact (Safe.mem List.mem_cons_self).part hc ht))

theorem Good.less {n : Nat} {S S' : List CTy} {y : CTy} (h : Good P (n + 1) S y) (hS : ∀ s ∈ S, Safe S' s) :
    Good P n S' y := fun z hz hb => h z hz (hb.up.fewer hS)

theorem good_assumed {n : Nat} {S : List CTy} {y : CTy} (h : y ∈ S) : Good P n S y := fun _ hz hb =>
  hb.safe (hz.trans (fun s hs => by rw [List.mem_singleton.1 hs]; exact .mem h))

/-! ## Kürzen -/

theorem mem_subsL : ∀ {ts : List ATy} {r : ATy}, r ∈ subsL ts ↔ ∃ t ∈ ts, r ∈ subs t
  | [], _ => by simp [subsL]
  | t :: ts, r => by simp [subsL, mem_subsL]

theorem mem_deepL : ∀ {n : Nat} {ts : List ATy} {r : ATy}, r ∈ deepL n ts ↔ ∃ t ∈ ts, r ∈ deep n t
  | _, [], _ => by simp [deepL]
  | n, t :: ts, r => by simp [deepL, mem_deepL]

theorem subs_self : ∀ a : ATy, a ∈ subs a
  | .leaf .. => by simp [subs]
  | .con .. => by simp [subs]

theorem subs_trans {a b c : ATy} (h : c ∈ subs b) (h' : b ∈ subs a) : c ∈ subs a := by
  induction a using Ty.ind with
  | leaf q k => simp only [subs, List.mem_singleton] at h'; subst h'; exact h
  | con q k ts ih =>
    simp only [subs, List.mem_cons] at h'
    rcases h' with rfl | h'
    · exact h
    · obtain ⟨t, ht, hb⟩ := mem_subsL.1 h'
      simp only [subs, List.mem_cons]
      exact .inr (mem_subsL.2 ⟨t, ht, ih t ht hb⟩)

theorem deep_subs : ∀ {n : Nat} {a r s : ATy}, r ∈ deep n a → s ∈ subs r → s ∈ deep n a
  | 0, a, r, s, h, hs => by simp only [deep] at h ⊢; exact subs_trans hs h
  | n + 1, .leaf .., _, _, h, _ => by simp [deep] at h
  | n + 1, .con q c ts, r, s, h, hs => by
    simp only [deep] at h ⊢
    obtain ⟨t, ht, h⟩ := mem_deepL.1 h
    exact mem_deepL.2 ⟨t, ht, deep_subs h hs⟩

theorem size_subs {a r : ATy} (h : r ∈ subs a) : r.size ≤ a.size := by
  induction a using Ty.ind with
  | leaf q k => simp only [subs, List.mem_singleton] at h; subst h; exact Nat.le_refl _
  | con q k ts ih =>
    simp only [subs, List.mem_cons] at h
    rcases h with rfl | h
    · exact Nat.le_refl _
    · obtain ⟨t, ht, hb⟩ := mem_subsL.1 h
      have := ih t ht hb
      have := Ty.size_le_sizeL ht
      simp only [Ty.size]; omega

/-- Was `cut (n + 1)` weglässt, ist kleiner als der Typ selbst. -/
theorem deep_small {n : Nat} {a r : ATy} (h : r ∈ deep (n + 1) a) : r ∈ subs a ∧ r.size < a.size := by
  have sub : ∀ {n : Nat} {a r : ATy}, r ∈ deep n a → r ∈ subs a := by
    intro n
    induction n with
    | zero => intro a r h; simpa only [deep] using h
    | succ n ih =>
      intro a r h
      cases a with
      | leaf => simp [deep] at h
      | con q c ts =>
        simp only [deep] at h
        obtain ⟨t, ht, h⟩ := mem_deepL.1 h
        simp only [subs, List.mem_cons]
        exact .inr (mem_subsL.2 ⟨t, ht, ih h⟩)
  refine ⟨sub h, ?_⟩
  cases a with
  | leaf => simp [deep] at h
  | con q c ts =>
    simp only [deep] at h
    obtain ⟨t, ht, h⟩ := mem_deepL.1 h
    have := size_subs (sub h)
    have := Ty.size_le_sizeL ht
    simp only [Ty.size]; omega

/-- Kürzen verliert keinen Typ, wenn alles, was es weglässt, als übertragbar gilt. -/
theorem cut_le {G : CTy → Prop} : ∀ (n : Nat) (a : ATy) (x : CTy), (∀ r ∈ deep n a, ∀ y, Le P G y r → G y) →
    Le P G x a → Le P G x (cut n a)
  | 0, .leaf .., _, _, h => by simpa [cut] using h
  | _ + 1, .leaf .., _, _, h => by simpa [cut] using h
  | 0, .con q c ts, x, hr, h => by
    simp only [cut]
    split
    · exact h
    · refine le_leaf.2 ⟨x, ?_, fun _ h => absurd h List.not_mem_nil, fun _ => hr _ (by simp [deep, subs]) x h,
        fun h => by simp at h⟩
      have := le_isNull_con h
      cases q with
      | false => simp
      | true => exact (Ty.orq_of_null this true).symm
  | n + 1, .con q c ts, x, hr, h => by
    simp only [cut]
    obtain ⟨xs, rfl, hl⟩ := le_con.1 h
    refine le_con_con.2 ⟨rfl, rfl, ?_⟩
    simp only [deep] at hr
    have list : ∀ (ts : List ATy) (xs : List CTy), (∀ r ∈ deepL n ts, ∀ y, Le P G y r → G y) → LeL P G xs ts →
        LeL P G xs (cutL n ts) := by
      intro ts
      induction ts with
      | nil => intro xs _ h; simpa [cutL] using h
      | cons t ts ih =>
        intro xs hr h
        cases xs with
        | nil => simp [LeL] at h
        | cons x xs =>
          rw [leL_cons] at h
          simp only [cutL, leL_cons]
          simp only [deepL, List.mem_append] at hr
          exact ⟨cut_le n t x (fun r h => hr r (.inl h)) h.1, ih xs (fun r h => hr r (.inr h)) h.2⟩
    exact list ts xs hr hl

/-! ## Der Beweis -/

/-- Eine Menge, die `explore` gefunden hat. -/
def Closed (P : Program) (L : Nat) (V : List ATy) : Prop :=
  ∀ a ∈ V, ∃ ts, heldA P a = some ts ∧ ∀ t ∈ ts, ∀ b ∈ expand L t, b ∈ V

/-- Von keinem Typ unter einem aus `V` führt ein Weg mit höchstens `n` Schritten ins Verbotene. -/
def Clean (P : Program) (V : List ATy) (n : Nat) : Prop :=
  ∀ S x a, a ∈ V → Le P (Good P n S) x a → ¬ BlockedN P n S x

/-- Das gilt auch für einen Typ, von dem `V` nur die gekürzte Fassung und den Rest enthält. -/
theorem clean_expand {L : Nat} {V : List ATy} {n : Nat} (hV : Closed P L V) (hc : Clean P V n) {S : List CTy}
    {x : CTy} {a : ATy} (hb : ∀ b ∈ expand L a, b ∈ V) (h : Le P (Good P n S) x a) : ¬ BlockedN P n S x := by
  unfold expand at hb
  split at hb
  · obtain ⟨x', e, h'⟩ := le_strip h
    exact fun hx => hc S x' _ (hb _ List.mem_cons_self) h' (hx.strip e.symm)
  · simp only [List.mem_map, List.mem_cons] at hb
    have hb' : ∀ r, r = a ∨ r ∈ deep (L + 1) a → (cut (L + 1) r).strip ∈ V := fun r hr => hb _ ⟨r, hr, rfl⟩
    -- alles unter dem Rest ist gut
    have rest : ∀ (m : Nat) (r : ATy), r.size ≤ m → r ∈ deep (L + 1) a → ∀ y, Le P (Good P n S) y r → Good P n S y := by
      intro m
      induction m with
      | zero => intro r hr; cases r <;> simp [Ty.size] at hr
      | succ m ih =>
        intro r hr hd y hy
        have hv := hb' r (.inr hd)
        cases r with
        | leaf q k =>
          obtain ⟨z, rfl, hz⟩ := le_leaf.1 hy
          simp only [cut, Ty.strip] at hv
          obtain ⟨ts, ht, _⟩ := hV _ hv
          have hk : k.safe = true := by
            cases hk : k.safe with
            | true => rfl
            | false => simp [heldA, hk] at ht
          exact (good_parts P n S).null (hz.safe hk) (Ty.strip_orq _ _)
        | con q c rs =>
          have small : ∀ s ∈ subs (.con q c rs), s.size < (Ty.con q c rs).size → ∀ y, Le P (Good P n S) y s → Good P n S y :=
            fun s hs hlt => ih s (by omega) (deep_subs hd hs)
          obtain ⟨ys, rfl, hl⟩ := le_con.1 hy
          intro z hz
          -- `z` ist `y` selbst oder ein Teil eines Arguments von `y`
          have split : z.strip = (Ty.con q c ys).strip ∨ ∃ y' ∈ ys, Safe [y'] z := by
            clear hy hv hd small hr
            induction hz with
            | mem h => exact .inl (by rw [List.mem_singleton.1 h])
            | null _ e ih =>
              rcases ih with h | ⟨y', h1, h2⟩
              · exact .inl (e.trans h)
              · exact .inr ⟨y', h1, h2.null e⟩
            | part _ hc' ht ih =>
              rcases ih with h | ⟨y', h1, h2⟩
              · simp only [Ty.strip, Ty.con.injEq, true_and] at h
                obtain ⟨rfl, rfl⟩ := h
                exact .inr ⟨_, ht, .mem List.mem_cons_self⟩
              · exact .inr ⟨y', h1, h2.part hc' ht⟩
          rcases split with e | ⟨y', h1, h2⟩
          · have h1 := cut_le (L + 1) _ _ (fun s hs => small s (deep_small hs).1 (deep_small hs).2) hy
            obtain ⟨x', e', h'⟩ := le_strip h1
            exact fun hx => hc S x' _ hv h' (hx.strip (e.trans e'.symm))
          · obtain ⟨r, hr', hl'⟩ := leL_mem hl y' h1
            refine small r ?_ ?_ y' hl' z h2
            · simp only [subs, List.mem_cons]; exact .inr (mem_subsL.2 ⟨r, hr', subs_self r⟩)
            · have := Ty.size_le_sizeL hr'
              simp only [Ty.size]; omega
    have h1 := cut_le (L + 1) a x (fun r hr => rest _ r (Nat.le_refl _) hr) h
    obtain ⟨x', e, h'⟩ := le_strip h1
    exact fun hx => hc S x' _ (hb' a (.inl rfl)) h' (hx.strip e.symm)

theorem copyableL_empty {xs : List CTy} (b b' : Empty → Bool) : copyableL P b xs = copyableL P b' xs := by
  rw [empty_fun b b']

theorem forbidden_held {G : CTy → Prop} {x : CTy} {q : Bool} {c : Con} {as ts : List ATy}
    (h : Le P G x (.con q c as)) (hh : heldA P (.con q c as) = some ts) : forbidden P x = false := by
  obtain ⟨xs, rfl, hl⟩ := le_con.1 h
  cases c with
  | shared =>
    simp only [heldA] at hh
    split at hh
    · rename_i hc
      simp only [forbidden, copyableL_le hl hc, Bool.not_true]
    · cases hh
  | weak => simp [heldA] at hh
  | func => simp [heldA] at hh
  | alien => simp [heldA] at hh
  | _ => rfl

/-- Was ein Wert unter `a` halten kann, liegt unter einem der Typen in `heldA`. -/
theorem held_le {n : Nat} {S S' : List CTy} {x s : CTy} {q : Bool} {c : Con} {as ts : List ATy}
    (hh : heldA P (.con q c as) = some ts) (hs : Step P S x S' s)
    (h : Le P (Good P n S') x (.con q c as)) : ∃ t ∈ ts, Le P (Good P n S') s t := by
  have hG := good_parts P n S'
  cases hs with
  | part hc hm =>
    obtain ⟨xs, e, hl⟩ := le_con.1 h
    cases e
    obtain ⟨t, h1, h2⟩ := leL_mem hl _ hm
    refine ⟨t, ?_, h2⟩
    cases c with
    | shared =>
      simp only [heldA] at hh
      split at hh
      · cases hh; exact h1
      · cases hh
    | vec => simp only [heldA, Option.some.injEq] at hh; subst hh; exact h1
    | arr _ => simp only [heldA, Option.some.injEq] at hh; subst hh; exact h1
    | tup => simp only [heldA, Option.some.injEq] at hh; subst hh; exact h1
    | _ => simp [Con.structural] at hc
  | field hm =>
    obtain ⟨xs, rfl, hl⟩ := le_con.1 h
    have none : ∀ {c : Con} {xs : List CTy}, (∀ m, c ≠ .cls m) → P.fields (.con q c xs) = [] := by
      intro c xs hc
      have h1 : P.at (.con q c xs) = Option.none := by
        cases c with
        | cls m => exact absurd rfl (hc m)
        | _ => rfl
      have h2 : ∀ k, P.supersN k (.con q c xs) = [] := by
        intro k
        cases k with
        | zero => rfl
        | succ k => simp [Program.supersN, Program.direct, h1]
      simp [Program.fields, Program.supers, h2, Program.own, h1]
    cases c with
    | cls m =>
      simp only [heldA, Option.some.injEq] at hh; subst hh
      obtain ⟨t, h1, h2⟩ := fields_le h s hm
      exact ⟨t, List.mem_append_left _ (by rw [fields_strip false q]; exact h1), h2⟩
    | _ => rw [none (by intro m hm; cases hm)] at hm; exact absurd hm List.not_mem_nil
  | @below _ m xs _ d t σ h1 h2 h3 h4 h5 =>
    obtain ⟨xs', e, hl⟩ := le_con.1 h
    cases e
    simp only [heldA, Option.some.injEq] at hh; subst hh
    have hle : Le P (Good P n (assumed d t σ ++ S)) (t.subst σ) (.con false (.cls m) as) := by
      rw [h3]; exact le_con_con.2 ⟨rfl, rfl, hl⟩
    obtain ⟨s', k1, k2⟩ := belowA_le hG h1 h2 hle h4 (fun x hx => good_assumed (List.mem_append_left _ hx)) h5
    exact ⟨s', List.mem_append_right _ k1, k2⟩

theorem clean {L : Nat} {V : List ATy} (hV : Closed P L V) : ∀ n, Clean P V n := by
  intro n
  induction n with
  | zero =>
    intro S x a ha h hb
    obtain ⟨ts, hh, _⟩ := hV a ha
    cases hb with
    | here hs hf =>
      cases a with
      | leaf q k =>
        obtain ⟨y, rfl, hy⟩ := le_leaf.1 h
        have hk : k.safe = true := by
          cases hk : k.safe with
          | true => rfl
          | false => simp [heldA, hk] at hh
        exact ((good_parts P 0 S).null (hy.safe hk) (Ty.strip_orq _ _)).self (.here hs hf)
      | con q c as => rw [forbidden_held h hh] at hf; exact Bool.noConfusion hf
  | succ n ih =>
    intro S x a ha h hb
    obtain ⟨ts, hh, hts⟩ := hV a ha
    cases a with
    | leaf q k =>
      obtain ⟨y, rfl, hy⟩ := le_leaf.1 h
      have hk : k.safe = true := by
        cases hk : k.safe with
        | true => rfl
        | false => simp [heldA, hk] at hh
      exact ((good_parts P (n + 1) S).null (hy.safe hk) (Ty.strip_orq _ _)).self hb
    | con q c as =>
      cases hb with
      | here hs hf => rw [forbidden_held h hh] at hf; exact Bool.noConfusion hf
      | @step _ _ S' _ s hs hst hb =>
        have hS : ∀ s ∈ S, Safe S' s := by
          cases hst with
          | part _ _ => exact fun s h => .mem h
          | field _ => exact fun s h => .mem h
          | below _ _ _ _ _ => exact fun s h => .mem (List.mem_append_right _ h)
        obtain ⟨t, h1, h2⟩ := held_le hh hst (Le.mono (fun _ hg => hg.less hS) _ _ h)
        exact clean_expand hV ih (hts t h1) h2 hb

/-- Übertragbar ist ein Typ mit seinen Teilen und unabhängig von `?`. -/
theorem good_of_transferable {y : CTy} (h : Transferable P y) (n : Nat) : Good P n [] y := by
  intro z hz
  have : ¬ Blocked P [] z := by
    induction hz with
    | mem hm => rw [List.mem_singleton.1 hm]; exact h
    | null _ e ih =>
      intro hb
      obtain ⟨m, hb⟩ := blocked_n hb
      exact ih (n_blocked (hb.strip e))
    | part _ hc ht ih => exact fun hb => ih (.step not_safe_nil (.part hc ht) hb)
  exact fun hb => this (n_blocked hb)

/-- **Die Prüfung nimmt nichts an, was nicht übertragbar ist**, auch nicht in generischem Code und
nicht bei Typen, die mit jeder Stufe wachsen. -/
theorem transfer_sound {Γ : List Param} {L n : Nat} {t : Ty Name} (h : check P Γ L n t = .yes)
    (σ : Name → CTy) (hσ : Fills P Γ σ) : Transferable P (t.subst σ) := by
  unfold check at h
  obtain ⟨V, h1, h2⟩ := explore_yes h (fun _ h => h)
  have hV : Closed P L V := by
    intro a ha
    obtain ⟨more, e, hm⟩ := h2 a ha (by by_cases h : a ∈ expand L (start Γ t) <;> simp [h])
    unfold succA at e
    cases hh : heldA P a with
    | none => simp [hh] at e
    | some ts =>
      simp only [hh, Option.map_some, Option.some.injEq] at e
      exact ⟨ts, rfl, fun t ht b hb => hm b (by rw [← e]; exact List.mem_flatMap.2 ⟨t, ht, hb⟩)⟩
  intro hb
  obtain ⟨m, hb⟩ := blocked_n hb
  refine clean_expand hV (clean hV m) h1 (subst_le (fun u => ?_) t) hb
  split
  · rename_i p hp
    have hn := List.find?_some hp
    have hu : p.name = u := by simpa using hn
    subst hu
    obtain ⟨h1, h2⟩ := hσ p (List.mem_of_find?_eq_some hp)
    exact know_le (fun b hb => ⟨σ, rfl, h1 b hb⟩) (fun hb => good_of_transferable (h2 hb) m)
  · exact le_top _

end Transfer
