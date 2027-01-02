import Transfer.Lift

/-!
# Belegungen eines geschlossenen Typs

`match_sound`: Jede Belegung in der Liste macht aus dem Typ über der Klasse den geschlossenen Typ.
Legt er alle Typ-Parameter der Klasse fest, erfüllt sie auch deren Einschränkungen.
-/

namespace Transfer

variable {P : Program}

/-! ## Vergleichen ohne Platzhalter -/

mutual
theorem meet_lift : ∀ (x y : CTy) {r : ATy × List Fact}, meet P x.lift y.lift = some r → x = y ∧ r = (x.lift, [])
  | .leaf _ v, _, _, _ => v.elim
  | _, .leaf _ v, _, _ => v.elim
  | .con q c ts, .con q' c' ts', r, h => by
    simp only [lift_con, meet] at h ⊢
    split at h
    · rename_i e
      obtain ⟨rfl, rfl⟩ := e
      simp only [Option.map_eq_some_iff] at h
      obtain ⟨a, h1, rfl⟩ := h
      obtain ⟨rfl, rfl⟩ := meetL_lift ts ts' h1
      exact ⟨rfl, rfl⟩
    · cases h
theorem meetL_lift : ∀ (xs ys : List CTy) {r : List ATy × List Fact},
    meetL P (xs.map Ty.lift) (ys.map Ty.lift) = some r → xs = ys ∧ r = (xs.map Ty.lift, [])
  | [], [], r, h => by simp only [List.map_nil, meetL, Option.some.injEq] at h; exact ⟨rfl, h.symm⟩
  | x :: xs, y :: ys, r, h => by
    simp only [List.map_cons, meetL] at h
    split at h
    · rename_i a f as f' h1 h2
      obtain ⟨rfl, e1⟩ := meet_lift x y h1
      obtain ⟨rfl, e2⟩ := meetL_lift xs ys h2
      cases e1; cases e2; cases h
      exact ⟨rfl, rfl⟩
    · cases h
  | [], _ :: _, _, h => by simp [meetL] at h
  | _ :: _, [], _, h => by simp [meetL] at h
end

theorem choicesA_lift {q : Bool} {t : CTy} {a : ATy} (h : a ∈ choicesA P q t.lift) : ∃ x ∈ choices q t, a = x.lift := by
  obtain ⟨q', c, ts, rfl⟩ := con_of t
  cases q with
  | false => simp only [choicesA, Bool.false_eq_true, ite_false, List.mem_singleton] at h; exact ⟨_, by simp [choices], h⟩
  | true =>
    simp only [lift_con, choicesA, ite_true] at h
    cases q' with
    | false => simp at h
    | true =>
      simp only [ite_true, List.mem_cons, List.not_mem_nil, or_false] at h
      rcases h with rfl | rfl
      · exact ⟨.con false c ts, by simp [choices, Ty.isNull, Ty.strip], (lift_con _ _ _).symm⟩
      · exact ⟨.con true c ts, by simp [choices, Ty.isNull], (lift_con _ _ _).symm⟩

/-- `r` ist die Belegung `s`, ohne Platzhalter. -/
def Same (r : Found) (s : Asg Empty) : Prop := r.facts = [] ∧ ∀ u, r.s.lookup u = (s.lookup u).map Ty.lift

theorem bindA_lift {u : Name} {t : CTy} {r r' : Found} {s : Asg Empty} (hs : Same r s)
    (h : r' ∈ bindA P u t.lift r) : ∃ s' ∈ bindC u t s, Same r' s' := by
  unfold bindA at h
  have hl := hs.2 u
  unfold bindC
  cases e : s.lookup u with
  | none =>
    simp only [e, Option.map_none] at hl
    simp only [hl, List.mem_singleton] at h; subst h
    refine ⟨_, List.mem_cons_self, hs.1, fun v => ?_⟩
    by_cases ev : v = u
    · subst ev; rw [lookup_cons_self, lookup_cons_self]; rfl
    · rw [lookup_cons_ne ev, lookup_cons_ne ev]; exact hs.2 v
  | some x =>
    simp only [e, Option.map_some] at hl
    simp only [hl] at h
    split at h
    · exact absurd h List.not_mem_nil
    · rename_i y f hm
      obtain ⟨rfl, e'⟩ := meet_lift x t hm
      cases e'
      simp only [List.mem_singleton] at h; subst h
      refine ⟨s, by simp, by simpa using hs.1, fun v => ?_⟩
      by_cases ev : v = u
      · subst ev; rw [lookup_cons_self, e]; rfl
      · rw [lookup_cons_ne ev]; exact hs.2 v

mutual
theorem matchA_lift : ∀ (h : Ty Name) (t : CTy) {r r' : Found} {s : Asg Empty}, Same r s →
    r' ∈ matchA P h t.lift r → ∃ s' ∈ matchC h t s, Same r' s'
  | .leaf q u, t, r, r', s, hs, h => by
    simp only [matchA, List.mem_flatMap] at h
    obtain ⟨a, ha, h⟩ := h
    obtain ⟨x, hx, rfl⟩ := choicesA_lift ha
    obtain ⟨s', h1, h2⟩ := bindA_lift hs h
    exact ⟨s', by simp only [matchC, List.mem_flatMap]; exact ⟨x, hx, h1⟩, h2⟩
  | .con q c hs, .leaf _ v, _, _, _, _, _ => v.elim
  | .con q c hs, .con q' c' ts, r, r', s, hr, h => by
    simp only [lift_con, matchA] at h
    simp only [matchC]
    split at h
    · rename_i e
      rw [ite_eq_left e]
      exact matchAL_lift hs ts hr h
    · exact absurd h List.not_mem_nil
theorem matchAL_lift : ∀ (hs : List (Ty Name)) (ts : List CTy) {r r' : Found} {s : Asg Empty}, Same r s →
    r' ∈ matchAL P hs (ts.map Ty.lift) r → ∃ s' ∈ matchCL hs ts s, Same r' s'
  | [], [], r, r', s, hr, h => by
    simp only [List.map_nil, matchAL, List.mem_singleton] at h; subst h
    exact ⟨s, by simp [matchCL], hr⟩
  | h :: hs, t :: ts, r, r', s, hr, hm => by
    simp only [List.map_cons, matchAL, List.mem_flatMap] at hm
    obtain ⟨r₁, h1, h2⟩ := hm
    obtain ⟨s₁, k1, k2⟩ := matchA_lift h t hr h1
    obtain ⟨s₂, l1, l2⟩ := matchAL_lift hs ts k2 h2
    exact ⟨s₂, by simp only [matchCL, List.mem_flatMap]; exact ⟨s₁, k1, l1⟩, l2⟩
  | [], _ :: _, _, _, _, _, h => by simp [matchAL] at h
  | _ :: _, [], _, _, _, _, h => by simp [matchAL] at h
end

/-! ## Die Liste der Belegungen -/

theorem weaken_lift (fx : List Param) (t : CTy) : weaken fx t.lift = t.lift := lift_subst _ t
theorem learn_lift (p : Param) (t : CTy) : learn p t.lift = t.lift := by
  obtain ⟨q, c, ts, rfl⟩ := con_of t; rw [lift_con]; rfl

theorem assign_lift {d : Decl} {r : Found} {s : Asg Empty} (hs : Same r s) {u : Name}
    (hu : u ∈ d.params.map (·.name)) (hb : (s.lookup u).isSome = true) :
    (d.assign r).getA u = (s.get u).lift := by
  let f : Param → Name × ATy := fun p => (p.name, match r.s.lookup p.name with
      | some a => learn { p with owner := d.name } (weaken (fixed r.facts) a)
      | none => .leaf false (Param.know { p with owner := d.name }))
  have e : d.assign r = d.params.map f := rfl
  rw [e]; unfold Asg.getA
  obtain ⟨x, hx⟩ := Option.isSome_iff_exists.1 hb
  rcases lookup_map (ps := d.params) f (fun _ => rfl) u with ⟨p, h1, h2, h3⟩ | h3
  · rw [h3, Option.getD_some]
    subst h2
    have : r.s.lookup p.name = some x.lift := by rw [hs.2, hx]; rfl
    simp only [f, this, weaken_lift, learn_lift, Asg.get, hx, Option.getD_some]
  · exfalso
    obtain ⟨p, hp, rfl⟩ := List.mem_map.1 hu
    have := List.lookup_eq_none_iff.1 h3 (f p) (List.mem_map_of_mem hp)
    simp [f] at this

/-- Legt `h` alle Typ-Parameter fest, fragt die Prüfung nach den Einschränkungen selbst. -/
theorem allows_eq {d : Decl} {h : Ty Name} (hd : d.scoped = true) (hf : d.free h = []) (f : Name → ATy) :
    d.allows P h f = allowedA P d f := by
  simp only [Decl.scoped, List.all_eq_true] at hd
  rw [Bool.eq_iff_iff]
  simp only [Decl.allows, allowedA, List.all_eq_true]
  refine forall_congr' fun p => forall_congr' fun hp => forall_congr' fun b => forall_congr' fun hb => ?_
  have hb' := hd p hp b hb
  cases b with
  | ty t =>
    simp only [List.all_eq_true, decide_eq_true_eq] at hb'
    simp only [meets]
    rw [subst_on (fun v hv => by simp [free_nil hf v (hb' v hv)] :
      ∀ v ∈ t.leaves, (if v = p.name ∨ v ∈ h.leaves then f v else top) = f v)]
  | _ => exact Iff.rfl

/-- **Jede gefundene Belegung stimmt**: Sie macht aus dem Typ `h` über `d` den geschlossenen Typ
`t`. Legt `h` alle Typ-Parameter von `d` fest, erfüllt sie auch die Einschränkungen von `d`. -/
theorem match_sound {d : Decl} {h : Ty Name} {t : CTy} {s : Asg Know} (hs : s ∈ d.matches P h t.lift) :
    ∃ σ : Name → CTy, h.subst σ = t ∧
      (∀ u ∈ h.leaves, u ∈ d.params.map (·.name) → s.getA u = (σ u).lift) ∧
      (d.scoped = true → d.free h = [] → Allowed P d h σ) := by
  simp only [Decl.matches, List.mem_filter, List.mem_map] at hs
  obtain ⟨⟨r, hr, rfl⟩, ha⟩ := hs
  obtain ⟨s', h1, h2⟩ := matchA_lift h t (s := []) ⟨rfl, fun _ => rfl⟩ hr
  obtain ⟨_, hd, he⟩ := matchC_sound _ _ _ _ h1
  have eq : ∀ u ∈ h.leaves, u ∈ d.params.map (·.name) → (d.assign r).getA u = (Asg.get s' u).lift :=
    fun u hu hp => assign_lift h2 hp (hd u hu)
  refine ⟨Asg.get s', he, eq, fun hsc hf => ?_⟩
  rw [allows_eq hsc hf, allowedA_on hsc (fun u hu => eq u (free_nil hf u hu) hu), allowedA_lift] at ha
  exact allowed_of ha

end Transfer
