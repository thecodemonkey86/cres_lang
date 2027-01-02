import Transfer.Exact

/-!
# Vollständigkeit der Prüfung

`transfer_complete`: Ist ein geschlossener Typ übertragbar, nimmt `check` ihn an, wenn er nicht
wächst und keine Klasse unter ihm einen Typ-Parameter offen lässt. Beides lässt sich für ein
Programm ausrechnen (`tame`, `tame_sound`).
-/

namespace Transfer

variable {P : Program}

/-! ## Die Prüfung folgt genau den Wegen der Relation -/

theorem held_exact {x : CTy} (hP : ∀ d ∈ P, d.scoped = true) (hx : x.strip = x)
    (hd : ∀ d ∈ P, ∀ h ∈ P.supers d.me, ∀ σ : Name → CTy, h.subst σ = x → d.free h = []) :
    (heldA P x.lift = none → forbidden P x = true) ∧
    ∀ as, heldA P x.lift = some as → ∀ a ∈ as, ∃ s, a = s.lift ∧ Step P [] x [] s := by
  obtain ⟨q, c, ts, rfl⟩ := con_of x
  have hq : false = q := by simpa [Ty.strip] using hx
  subst hq
  have mapped : ∀ a ∈ ts.map (Ty.lift (V := Know)), c.structural = true →
      ∃ s, a = s.lift ∧ Step P [] (.con false c ts) [] s := fun a ha hc => by
    obtain ⟨s, hs, rfl⟩ := List.mem_map.1 ha
    exact ⟨s, rfl, .part hc hs⟩
  rw [lift_con]
  cases c with
  | prim n =>
    simp only [heldA, Option.some.injEq]
    exact ⟨fun h => by simp at h, fun as h a ha => by subst h; exact absurd ha List.not_mem_nil⟩
  | vec =>
    simp only [heldA, Option.some.injEq]
    exact ⟨fun h => by simp at h, fun as h a ha => mapped a (by rw [h]; exact ha) rfl⟩
  | arr k =>
    simp only [heldA, Option.some.injEq]
    exact ⟨fun h => by simp at h, fun as h a ha => mapped a (by rw [h]; exact ha) rfl⟩
  | tup =>
    simp only [heldA, Option.some.injEq]
    exact ⟨fun h => by simp at h, fun as h a ha => mapped a (by rw [h]; exact ha) rfl⟩
  | weak => exact ⟨fun _ => rfl, fun as h => by simp [heldA] at h⟩
  | func => exact ⟨fun _ => rfl, fun as h => by simp [heldA] at h⟩
  | alien => exact ⟨fun _ => rfl, fun as h => by simp [heldA] at h⟩
  | shared =>
    simp only [heldA, copyableL_lift _ (Empty.elim : Empty → Bool)]
    constructor
    · intro h
      split at h
      · cases h
      · rename_i h'; simp only [forbidden]; simpa using h'
    · intro as h a ha
      split at h
      · cases h; exact mapped a ha rfl
      · cases h
  | cls n =>
    simp only [heldA]
    refine ⟨fun h => by simp at h, fun as h a ha => ?_⟩
    simp only [Option.some.injEq] at h; subst h
    rw [← lift_con] at ha
    rcases List.mem_append.1 ha with ha | ha
    · rw [fields_lift] at ha
      obtain ⟨s, hs, rfl⟩ := List.mem_map.1 ha
      exact ⟨s, rfl, .field hs⟩
    · simp only [belowA, List.mem_flatMap] at ha
      obtain ⟨d, hdP, h, hh, s, hs, ha⟩ := ha
      obtain ⟨σ, he, hg, hal⟩ := match_sound hs
      have hf := hd d hdP h hh σ he
      have hn := free_nil hf
      rw [me_on (fun u hu => hg u (hn u hu) hu), ← subst_lift, fields_lift] at ha
      obtain ⟨s', hs', rfl⟩ := List.mem_map.1 ha
      have := Step.below (S := []) (q := false) hdP hh he (hal (hP d hdP) hf) hs'
      have ha : assumed d h σ = [] := by simp [assumed, hf]
      rw [ha] at this
      exact ⟨s', rfl, this⟩

theorem strip_depth {V : Type} (t : Ty V) : t.strip.depth = t.depth := by cases t <;> rfl

theorem expand_lift {L : Nat} {s : CTy} (h : s.depth ≤ L + 1) : expand L s.lift = [s.strip.lift] := by
  unfold expand
  rw [lift_depth, ite_eq_left h, lift_strip]

/-- Was die Prüfung von einem erreichbaren Typ aus findet, ist erreichbar. -/
theorem succ_exact {L : Nat} {t x : CTy} (hP : ∀ d ∈ P, d.scoped = true) (hd : Determined P t)
    (hL : ∀ x, Reach P t x → x.depth ≤ L + 1) (hx : Reach P t x) :
    (succA P L x.lift = none → forbidden P x = true) ∧
    ∀ as, succA P L x.lift = some as → ∀ a ∈ as, ∃ s, a = s.strip.lift ∧ Step P [] x [] s ∧ Reach P t s.strip := by
  obtain ⟨h1, h2⟩ := held_exact hP (reach_strip hx) (hd x hx)
  unfold succA
  refine ⟨fun h => h1 (by simpa using h), fun as h a ha => ?_⟩
  simp only [Option.map_eq_some_iff] at h
  obtain ⟨ts, h, rfl⟩ := h
  obtain ⟨b, hb, ha⟩ := List.mem_flatMap.1 ha
  obtain ⟨s, rfl, hs⟩ := h2 ts h b hb
  have hr := Reach.step hx hs
  rw [expand_lift (by rw [← strip_depth]; exact hL _ hr), List.mem_singleton] at ha
  exact ⟨s, ha, hs, hr⟩

theorem start_lift {L : Nat} {t : CTy} (hL : ∀ x, Reach P t x → x.depth ≤ L + 1) :
    expand L (start [] t.lift) = [t.strip.lift] := by
  unfold start; rw [lift_subst]
  exact expand_lift (by rw [← strip_depth]; exact hL _ .start)

/-- Ist jede Klasse unter `t` festgelegt und nichts tiefer als die Grenze, lehnt die Prüfung nichts
Übertragbares ab, gleich wie viele Schritte sie hat. -/
theorem check_no {t : CTy} (hP : ∀ d ∈ P, d.scoped = true) (hd : Determined P t) {L n : Nat}
    (hL : ∀ x, Reach P t x → x.depth ≤ L + 1) (h : check P [] L n t.lift = .no) : ¬ Transferable P t := by
  unfold check at h; rw [start_lift hL] at h
  obtain ⟨a, ha, b, hp, hb⟩ := explore_no h
  rw [List.mem_singleton.1 ha] at hp
  have back : ∀ {a b : ATy}, Path (succA P L) a b → succA P L b = none → ∀ x, a = x.lift → Reach P t x →
      Blocked P [] x := by
    intro a b hp hb
    induction hp with
    | refl a => rintro x rfl hx; exact .here not_safe_nil ((succ_exact hP hd hL hx).1 hb)
    | step e hm _ ih =>
      rintro x rfl hx
      obtain ⟨s, rfl, h1, h2⟩ := (succ_exact hP hd hL hx).2 _ e _ hm
      obtain ⟨m, hm⟩ := blocked_n (ih hb _ rfl h2)
      exact .step not_safe_nil h1 (n_blocked (hm.strip (Ty.strip_strip s)))
  obtain ⟨m, hm⟩ := blocked_n (back hp hb _ rfl .start)
  exact fun ht => ht (n_blocked (hm.strip (Ty.strip_strip t)))

theorem lift_self (t : CTy) : (t.lift : CTy) = t := by
  induction t using Ty.ind with
  | leaf _ v => exact v.elim
  | con q c ts ih => rw [lift_con]; congr 1; exact (List.map_congr_left ih).trans (List.map_id _)

/-- Für geschlossene Typen ohne Typ-Parameter in der Umgebung. -/
theorem check_yes {t : CTy} {L n : Nat} (h : check P [] L n t.lift = .yes) : Transferable P t := by
  have := transfer_sound h (fun _ => alien) (fun p hp => absurd hp List.not_mem_nil)
  rwa [lift_subst, lift_self] at this

/-- Mit genügend Stufen und Schritten entscheidet die Prüfung genau die Relation. -/
theorem check_exact {t : CTy} (hP : ∀ d ∈ P, d.scoped = true) (hd : Determined P t) {U : List CTy}
    (hU : ∀ x, Reach P t x → x ∈ U) {L n : Nat} (hL : ∀ x, Reach P t x → x.depth ≤ L + 1) (hn : U.length ≤ n) :
    (Transferable P t → check P [] L n t.lift = .yes) ∧ (¬ Transferable P t → check P [] L n t.lift = .no) := by
  have hstart := start_lift hL
  -- die Suche endet, denn sie bleibt in `U`
  have hopen : check P [] L n t.lift ≠ .open := by
    unfold check; rw [hstart]
    -- nur die erreichbaren Typen aus `U` zählen
    have key : ∀ (U : List CTy), ∃ W : List ATy, W.length ≤ U.length ∧ ∀ a, a ∈ W ↔ ∃ x ∈ U, Reach P t x ∧ a = x.lift := by
      intro U
      induction U with
      | nil => exact ⟨[], Nat.le_refl _, fun a => by simp⟩
      | cons x U ih =>
        obtain ⟨W, h1, h2⟩ := ih
        by_cases hx : Reach P t x
        · refine ⟨x.lift :: W, by simp only [List.length_cons]; omega, fun a => ?_⟩
          simp only [List.mem_cons, h2]
          constructor
          · rintro (rfl | ⟨y, hy, hr, rfl⟩)
            · exact ⟨x, .inl rfl, hx, rfl⟩
            · exact ⟨y, .inr hy, hr, rfl⟩
          · rintro ⟨y, rfl | hy, hr, rfl⟩
            · exact .inl rfl
            · exact .inr ⟨y, hy, hr, rfl⟩
        · refine ⟨W, by simp only [List.length_cons]; omega, fun a => ?_⟩
          simp only [List.mem_cons, h2]
          constructor
          · rintro ⟨y, hy, hr, rfl⟩; exact ⟨y, .inr hy, hr, rfl⟩
          · rintro ⟨y, rfl | hy, hr, rfl⟩
            · exact absurd hr hx
            · exact ⟨y, hy, hr, rfl⟩
    obtain ⟨W, h1, h2⟩ := key U
    have hin : t.strip.lift ∈ W := (h2 _).2 ⟨_, hU _ .start, .start, rfl⟩
    refine explore_total (W := W) (fun a ha more e b hb => ?_) (by simp) (by simpa using hin) (by simp) ?_
    · obtain ⟨x, _, hr, rfl⟩ := (h2 a).1 ha
      obtain ⟨s, rfl, _, hr'⟩ := (succ_exact hP hd hL hr).2 more e b hb
      exact (h2 _).2 ⟨_, hU _ hr', hr', rfl⟩
    · have : 0 < W.length := List.length_pos_of_mem hin
      simp only [List.length_singleton]; omega
  have hyes := check_yes (P := P) (t := t) (L := L) (n := n)
  have hno := check_no (n := n) hP hd hL
  constructor
  · intro ht
    cases e : check P [] L n t.lift with
    | yes => rfl
    | no => exact absurd ht (hno e)
    | «open» => exact absurd e hopen
  · intro ht
    cases e : check P [] L n t.lift with
    | yes => exact absurd (hyes e) ht
    | no => rfl
    | «open» => exact absurd e hopen

/-- **Was übertragbar ist, nimmt die Prüfung an**, wenn der geschlossene Typ nicht wächst und jede
Klasse unter ihm festgelegt ist. -/
theorem transfer_complete {t : CTy} (hP : ∀ d ∈ P, d.scoped = true) (hb : Bounded P t) (hd : Determined P t)
    (ht : Transferable P t) : ∃ L n, check P [] L n t.lift = .yes := by
  obtain ⟨U, hU⟩ := hb
  have hL : ∀ U : List CTy, ∃ L, ∀ x ∈ U, x.depth ≤ L + 1 := by
    intro U
    induction U with
    | nil => exact ⟨0, fun _ h => absurd h List.not_mem_nil⟩
    | cons x U ih =>
      obtain ⟨L, h⟩ := ih
      refine ⟨max L x.depth, fun y hy => ?_⟩
      rcases List.mem_cons.1 hy with rfl | hy
      · omega
      · have := h y hy; omega
  obtain ⟨L, h⟩ := hL U
  exact ⟨L, U.length, (check_exact hP hd hU (fun x hx => h x (hU x hx)) (Nat.le_refl _)).1 ht⟩

/-- Dann entscheidet die Prüfung genau: Was sie ablehnt, ist nicht übertragbar. -/
theorem tame_no {L m n : Nat} {t : CTy} (h : tame P L m t = true) (hc : check P [] L n t.lift = .no) :
    ¬ Transferable P t := by
  obtain ⟨hP, _, hd, hL⟩ := tame_sound h
  exact check_no hP hd hL hc

end Transfer
