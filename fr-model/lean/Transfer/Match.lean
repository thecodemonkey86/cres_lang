import Transfer.Relation

/-!
# Belegungen für geschlossene Typen

`matchC h t` zählt auf, mit welchen Typargumenten der Typ `h` aus dem Kopf einer Klasse der
geschlossene Typ `t` ist. Über gewöhnliches Vergleichen von Termen geht nur das `?` hinaus:
`U?` ist der Typ `X?` mit `U = X` und mit `U = X?` (R-6.20, R-16.7/i; CRES-065).
-/

namespace Transfer

/-- Was für `U` stehen kann, damit `U` (oder `U?`, wenn `q`) der Typ `t` ist. -/
def choices (q : Bool) (t : CTy) : List CTy :=
  if q then (if t.isNull then [t.strip, t] else []) else [t]

/-- `u` mit `t` belegen; ist es schon belegt, muss es derselbe Typ sein. -/
def bindC (u : Name) (t : CTy) (s : Asg Empty) : List (Asg Empty) :=
  match s.lookup u with
  | none => [(u, t) :: s]
  | some x => if x = t then [s] else []

mutual
def matchC : Ty Name → CTy → Asg Empty → List (Asg Empty)
  | .leaf q u, t, s => (choices q t).flatMap (fun x => bindC u x s)
  | .con q c hs, t, s => match t with
    | .leaf _ v => v.elim
    | .con q' c' ts => if q = q' ∧ c = c' then matchCL hs ts s else []
def matchCL : List (Ty Name) → List CTy → Asg Empty → List (Asg Empty)
  | [], [], s => [s]
  | h :: hs, t :: ts, s => (matchC h t s).flatMap (matchCL hs ts)
  | _, _, _ => []
end

/-- `s` enthält `s₀` und belegt dasselbe. -/
def Ext {V : Type} (s₀ s : Asg V) : Prop := ∀ u x, s₀.lookup u = some x → s.lookup u = some x

theorem Ext.refl {V : Type} (s : Asg V) : Ext s s := fun _ _ h => h
theorem Ext.trans {V : Type} {a b c : Asg V} (h : Ext a b) (h' : Ext b c) : Ext a c :=
  fun u x hx => h' u x (h u x hx)

theorem choices_sound {q : Bool} {t x : CTy} (h : x ∈ choices q t) : x.orq q = t := by
  unfold choices at h
  cases q with
  | false => simp at h; subst h; simp
  | true =>
    simp only [ite_true] at h
    split at h
    · rename_i hn
      rcases List.mem_cons.1 h with h | h
      · subst h; have := t.strip_orq_isNull; rwa [hn] at this
      · simp at h; subst h; exact Ty.orq_of_null hn true
    · simp at h

theorem choices_complete {q : Bool} {t x : CTy} (h : x.orq q = t) : x ∈ choices q t := by
  subst h
  unfold choices
  cases q with
  | false => simp
  | true =>
    simp only [ite_true, Ty.isNull_orq, Bool.or_true, Ty.strip_orq]
    cases hx : x.isNull with
    | true => simp [Ty.orq_of_null hx]
    | false => simp [Ty.strip_of_not_null hx]

theorem bindC_sound {u : Name} {t : CTy} {s₀ s : Asg Empty} (h : s ∈ bindC u t s₀) :
    Ext s₀ s ∧ s.lookup u = some t := by
  unfold bindC at h
  split at h
  · rename_i hn
    simp at h; subst h
    refine ⟨fun v x hv => ?_, by simp [List.lookup]⟩
    by_cases e : v = u
    · subst e; rw [hn] at hv; cases hv
    · simp [List.lookup, beq_eq_false_iff_ne.2 e, hv]
  · rename_i x hx
    split at h
    · rename_i e; simp at h; subst h; subst e; exact ⟨.refl _, hx⟩
    · simp at h

/-- Was eine Belegung festlegt, legt jede fest, die sie enthält. -/
theorem subst_ext {s s' : Asg Empty} (h : Ext s s') (t : Ty Name)
    (hd : ∀ u ∈ t.leaves, (s.lookup u).isSome = true) : t.subst s'.get = t.subst s.get := by
  induction t using Ty.ind with
  | leaf q u =>
    have := hd u (by simp [Ty.leaves])
    obtain ⟨x, hx⟩ := Option.isSome_iff_exists.1 this
    simp [Asg.get, hx, h u x hx]
  | con q c ts ih =>
    simp only [Ty.subst_con]
    congr 1
    exact List.map_congr_left (fun t ht => ih t ht (fun u hu => hd u (by
      simp only [Ty.leaves]; exact Ty.mem_leavesL.2 ⟨t, ht, hu⟩)))

mutual
/-- Jede gefundene Belegung macht aus `h` den Typ `t` und belegt alle Typ-Parameter von `h`. -/
theorem matchC_sound : ∀ (h : Ty Name) (t : CTy) (s₀ s : Asg Empty), s ∈ matchC h t s₀ →
    Ext s₀ s ∧ (∀ u ∈ h.leaves, (s.lookup u).isSome = true) ∧ h.subst s.get = t
  | .leaf q u, t, s₀, s, hm => by
    simp only [matchC, List.mem_flatMap] at hm
    obtain ⟨x, hx, hb⟩ := hm
    obtain ⟨he, hl⟩ := bindC_sound hb
    refine ⟨he, fun v hv => by simp only [Ty.leaves, List.mem_singleton] at hv; subst hv; rw [hl]; rfl, ?_⟩
    simp only [Ty.subst_leaf, Asg.get, hl, Option.getD_some]
    exact choices_sound hx
  | .con q c hs, .leaf _ v, _, _, _ => v.elim
  | .con q c hs, .con q' c' ts, s₀, s, hm => by
    simp only [matchC] at hm
    split at hm
    · rename_i e
      obtain ⟨he, hd, hs'⟩ := matchCL_sound hs ts s₀ s hm
      refine ⟨he, by simpa only [Ty.leaves] using hd, ?_⟩
      rw [Ty.subst_con, hs', e.1, e.2]
    · simp at hm
theorem matchCL_sound : ∀ (hs : List (Ty Name)) (ts : List CTy) (s₀ s : Asg Empty), s ∈ matchCL hs ts s₀ →
    Ext s₀ s ∧ (∀ u ∈ Ty.leavesL hs, (s.lookup u).isSome = true) ∧ hs.map (Ty.subst s.get) = ts
  | [], [], s₀, s, hm => by
    simp [matchCL] at hm; subst hm; exact ⟨.refl _, by simp [Ty.leavesL], rfl⟩
  | h :: hs, t :: ts, s₀, s, hm => by
    simp only [matchCL, List.mem_flatMap] at hm
    obtain ⟨s₁, h1, h2⟩ := hm
    obtain ⟨e1, d1, r1⟩ := matchC_sound h t s₀ s₁ h1
    obtain ⟨e2, d2, r2⟩ := matchCL_sound hs ts s₁ s h2
    refine ⟨e1.trans e2, fun u hu => ?_, ?_⟩
    · simp only [Ty.leavesL, List.mem_append] at hu
      rcases hu with hu | hu
      · obtain ⟨x, hx⟩ := Option.isSome_iff_exists.1 (d1 u hu)
        simp [e2 u x hx]
      · exact d2 u hu
    · simp only [List.map_cons, r2]
      rw [subst_ext e2 h d1, r1]
  | [], _ :: _, _, _, hm => by simp [matchCL] at hm
  | _ :: _, [], _, _, hm => by simp [matchCL] at hm
end

/-- `σ` ist ein Sonderfall von `s`: Was `s` belegt, belegt `σ` ebenso. -/
def Under (σ : Name → CTy) (s : Asg Empty) : Prop := ∀ u x, s.lookup u = some x → σ u = x

mutual
/-- Jede Belegung, die aus `h` den Typ `t` macht, ist ein Sonderfall einer gefundenen. -/
theorem matchC_complete (σ : Name → CTy) : ∀ (h : Ty Name) (t : CTy) (s₀ : Asg Empty),
    h.subst σ = t → Under σ s₀ → ∃ s ∈ matchC h t s₀, Under σ s
  | .leaf q u, t, s₀, he, hs => by
    simp only [Ty.subst_leaf] at he
    have hx := choices_complete he
    cases hl : s₀.lookup u with
    | none =>
      refine ⟨(u, σ u) :: s₀, ?_, fun v x hv => ?_⟩
      · simp only [matchC, List.mem_flatMap]; exact ⟨σ u, hx, by simp [bindC, hl]⟩
      · by_cases e : v = u
        · subst e; simp [List.lookup] at hv; exact hv
        · simp [List.lookup, beq_eq_false_iff_ne.2 e] at hv; exact hs v x hv
    | some y =>
      have hy := hs u y hl
      refine ⟨s₀, ?_, hs⟩
      simp only [matchC, List.mem_flatMap]; exact ⟨σ u, hx, by simp [bindC, hl, hy]⟩
  | .con q c hs, .leaf _ v, _, _, _ => v.elim
  | .con q c hs, .con q' c' ts, s₀, he, hu => by
    simp only [Ty.subst_con, Ty.con.injEq] at he
    obtain ⟨e1, e2, e3⟩ := he
    simp only [matchC, e1, e2, and_self, ite_true]
    exact matchCL_complete σ hs ts s₀ e3 hu
theorem matchCL_complete (σ : Name → CTy) : ∀ (hs : List (Ty Name)) (ts : List CTy) (s₀ : Asg Empty),
    hs.map (Ty.subst σ) = ts → Under σ s₀ → ∃ s ∈ matchCL hs ts s₀, Under σ s
  | [], [], s₀, _, hu => ⟨s₀, by simp [matchCL], hu⟩
  | h :: hs, t :: ts, s₀, he, hu => by
    simp only [List.map_cons, List.cons.injEq] at he
    obtain ⟨s₁, h1, u1⟩ := matchC_complete σ h t s₀ he.1 hu
    obtain ⟨s₂, h2, u2⟩ := matchCL_complete σ hs ts s₁ he.2 u1
    exact ⟨s₂, by simp only [matchCL, List.mem_flatMap]; exact ⟨s₁, h1, h2⟩, u2⟩
  | [], _ :: _, _, he, _ => by simp at he
  | _ :: _, [], _, he, _ => by simp at he
end

end Transfer
