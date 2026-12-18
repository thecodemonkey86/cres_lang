import FCres.Proof.Spec
import FCres.Proof.SafeDrop

/-!
# Stufe B, Änderungen am Rahmen

Bausteine für die Fälle der Hauptinduktion: eine Variable setzen oder anhängen, einen
abgetrennten Baum freigeben, Verfügbarkeiten abschwächen, Schritte verketten.
-/

namespace FCres

set_option linter.unusedSectionVars false
variable [Bolt]

open LSet

variable {P : Program}

/-! ## Umgebungen der Laufzeit -/

theorem target_congr {s : St} {E E' : Env} :
    ∀ {p : Place}, E.get p.root = E'.get p.root → target s E p = target s E' p
  | .var x, h => by
    simp only [Place.root] at h
    simp only [target, envVal, h]
  | .fld p f, h => by
    simp only [Place.root] at h
    simp only [target, target_congr (p := p) h]

theorem target_set_ne {s : St} {E : Env} {x : Var} {v : Val} {p : Place} (h : p.root ≠ x) :
    target s (E.set x v) p = target s E p :=
  target_congr (by rw [Env.get_set_ne _ _ h])

theorem Env.set_set (E : Env) (x : Var) (u v : Val) : (E.set x u).set x v = E.set x v := by
  by_cases h : E.any (fun e => e.1 == x) = true
  · have e1 : E.set x u = E.map (fun e => if e.1 == x then (x, u) else e) := by
      unfold Env.set; rw [if_pos h]
    have e2 : E.set x v = E.map (fun e => if e.1 == x then (x, v) else e) := by
      unfold Env.set; rw [if_pos h]
    have h2 : (E.map (fun e => if e.1 == x then (x, u) else e)).any (fun e => e.1 == x) = true := by
      obtain ⟨e, he, hx⟩ := List.any_eq_true.mp h
      exact List.any_eq_true.mpr ⟨(x, u), List.mem_map.mpr ⟨e, he, by simp [hx]⟩, by simp⟩
    have e3 : Env.set (E.map (fun e => if e.1 == x then (x, u) else e)) x v =
        (E.map (fun e => if e.1 == x then (x, u) else e)).map
          (fun e => if e.1 == x then (x, v) else e) := by
      unfold Env.set; rw [if_pos h2]
    rw [e1, e3, e2, List.map_map]
    congr 1; funext e
    by_cases he : e.1 = x
    · simp [he]
    · simp only [Function.comp, he, beq_iff_eq, if_false]
  · have e1 : E.set x u = (x, u) :: E := by unfold Env.set; rw [if_neg h]
    have e2 : E.set x v = (x, v) :: E := by unfold Env.set; rw [if_neg h]
    have h2 : ((x, u) :: E).any (fun e => e.1 == x) = true := by simp
    have e3 : Env.set ((x, u) :: E) x v = ((x, u) :: E).map (fun e => if e.1 == x then (x, v) else e) := by
      unfold Env.set; rw [if_pos h2]
    rw [e1, e3, e2, List.map_cons]
    simp only [beq_self_eq_true, if_true]
    congr 1
    conv => rhs; rw [← List.map_id E]
    apply List.map_congr_left
    intro e he
    have : (e.1 == x) = false := by
      cases h' : (e.1 == x)
      · rfl
      · exact absurd (List.any_eq_true.mpr ⟨e, he, h'⟩) h
    simp [this]

/-! ## Statische Struktur der Loans unter `Ext` -/

theorem writable_ext {Γ Γ' : Ctx} {D : List Var} (h : Ext Γ Γ' D) {q : Place}
    (hq : (Γ.get q.root).isSome) : writable Γ' q = writable Γ q := by
  obtain ⟨⟨t, z⟩, ht⟩ := Option.isSome_iff_exists.mp hq
  obtain ⟨z', ht'⟩ := h.old _ t z ht
  simp [writable, Ctx.rootTy, ht, ht']

theorem LoanStruct.ext {Γ Γ' : Ctx} {L : Loans} {G : Ghost} {D : List Var} (hS : LoanStruct Γ L G)
    (h : Ext Γ Γ' D) : LoanStruct Γ' L G where
  hold y i a hy := by
    obtain ⟨κ, q, π, κy, C, h1, h2, h3, h4, h5⟩ := hS.hold y i a hy
    exact ⟨κ, q, π, κy, C, h1, h2, h.brw y κy C h3, h4, h5⟩
  base := hS.base
  inj := hS.inj
  mutW j q hj := by rw [writable_ext h (hS.roots j _ q hj)]; exact hS.mutW j q hj
  roots j κ q hj := by
    obtain ⟨⟨t, z⟩, ht⟩ := Option.isSome_iff_exists.mp (hS.roots j κ q hj)
    obtain ⟨z', ht'⟩ := h.old _ t z ht
    simp [ht']
  pair := hS.pair

/-! ## Variablen setzen -/

variable {Γ : Ctx} {L : Loans} {s : St} {E : Env} {G : Ghost}

theorem VarOk.congr {x : Var} {t : Ty} {z : Bool} {E' : Env} (hv : VarOk P s E G x t z)
    (h1 : E'.get x = E.get x) (h2 : ∀ i a, G x = some (i, a) → target s E' a = target s E a) :
    VarOk P s E' G x t z := by
  have hR : RefOk P s E G x = RefOk P s E' G x := by
    funext C
    simp only [RefOk, h1]
    cases hg : G x with
    | none => rfl
    | some e => obtain ⟨i, a⟩ := e; simp only [h2 i a hg]
  cases t with
  | int => simp only [VarOk] at hv ⊢; rw [h1]; exact hv
  | own C => simp only [VarOk] at hv ⊢; rw [h1]; exact hv
  | ref C => simp only [VarOk] at hv ⊢; rw [← hR]; exact hv
  | mutb C => simp only [VarOk] at hv ⊢; rw [← hR]; exact hv
  | shared C => exact hv
  | weak C => exact hv

theorem FrameOk.ghost_ne (hF : FrameOk P Γ L s E G) {x : Var} {t : Ty} {z : Bool}
    (hx : Γ.get x = some (t, z)) (ht : t.storage = true) : G x = none := by
  cases hg : G x with
  | none => rfl
  | some e =>
    obtain ⟨κ, C, h⟩ := hF.ghost x e hg
    rw [hx] at h; cases h; cases κ <;> simp [brw, Ty.storage] at ht

/-- Eine Variable mit Speichertyp bekommt einen neuen Wert. -/
theorem FrameOk.setVar (hF : FrameOk P Γ L s E G) {x : Var} {t : Ty} {z z' : Bool}
    (hx : Γ.get x = some (t, z)) (ht : t.storage = true) (hp : ∀ c, Prot L G c → c.root ≠ x)
    {v : Val} (hv : VarOk P s (E.set x v) G x t z')
    (hd : ∀ l', v = .own l' → ∀ w, Foot s l' w →
      ¬ ((∃ y, y ≠ x ∧ OwnTree Γ s E y w) ∨ ∃ κ b, BaseReg Γ s E G κ b w)) :
    FrameOk P (Γ.set x (t, z')) L s (E.set x v) G := by
  have hΓ : ∀ y, y ≠ x → (Γ.set x (t, z')).get y = Γ.get y := fun y h => Ctx.get_set_ne _ _ h
  have hΓx : (Γ.set x (t, z')).get x = some (t, z') := Ctx.get_set_self (by simp [hx])
  have hE : ∀ y, y ≠ x → (E.set x v).get y = E.get y := fun y h => Env.get_set_ne _ _ h
  have hgx := hF.ghost_ne hx ht
  have hgy : ∀ y e, G y = some e → y ≠ x := by
    intro y e h hyx; subst hyx; rw [hgx] at h; cases h
  have hanc : ∀ y i a, G y = some (i, a) → a.root ≠ x := fun y i a h => hp a (Or.inr ⟨y, i, h⟩)
  have hown : ∀ y, y ≠ x → OwnTree (Γ.set x (t, z')) s (E.set x v) y = OwnTree Γ s E y := by
    intro y hy; funext w; simp only [OwnTree, hΓ y hy, hE y hy]
  have hbase : ∀ κ b, BaseReg (Γ.set x (t, z')) s (E.set x v) G κ b = BaseReg Γ s E G κ b := by
    intro κ b; funext w
    by_cases hb : b = x
    · subst hb
      simp only [BaseReg, hΓx, hx]
      apply propext; constructor
      · rintro ⟨C, l, h, _⟩; cases h; cases κ <;> simp [brw, Ty.storage] at ht
      · rintro ⟨C, l, h, _⟩; cases h; cases κ <;> simp [brw, Ty.storage] at ht
    · simp only [BaseReg, hΓ b hb, hE b hb]
  have hany : ∀ b, AnyBase (Γ.set x (t, z')) s (E.set x v) G b = AnyBase Γ s E G b := by
    intro b; simp only [AnyBase, hbase]
  have hownx : ∀ w, OwnTree (Γ.set x (t, z')) s (E.set x v) x w → ∃ l', v = .own l' ∧ Foot s l' w := by
    rintro w ⟨C, z'', l, _, h2, h3⟩
    rw [Env.get_set_self] at h2; cases h2; exact ⟨l, rfl, h3⟩
  have hdx : ∀ w, OwnTree (Γ.set x (t, z')) s (E.set x v) x w →
      ¬ ((∃ y, y ≠ x ∧ OwnTree Γ s E y w) ∨ ∃ κ b, BaseReg Γ s E G κ b w) := by
    intro w h; obtain ⟨l', rfl, hf⟩ := hownx w h; exact hd l' rfl w hf
  refine ⟨by rw [Ctx.set_keys]; exact hF.nodup, ?_, ?_, ?_, hF.loans.ext (Ext.set hx (fun κ C h => by
    subst h; cases κ <;> simp [brw, Ty.storage] at ht)), ?_, ?_, ?_, ?_, ?_⟩
  · intro y t' z'' hy
    by_cases hyx : y = x
    · subst hyx; rw [hΓx] at hy; cases hy; exact hv
    · rw [hΓ y hyx] at hy
      exact (hF.vars y t' z'' hy).congr (hE y hyx) (fun i a h => target_set_ne (hanc y i a h))
  · intro y w hy hw
    have hyx : y ≠ x := by rintro rfl; rw [hΓx] at hy; cases hy
    rw [hΓ y hyx] at hy; rw [hE y hyx] at hw
    exact hF.stale y w hy hw
  · intro y e he
    rw [hΓ y (hgy y e he)]; exact hF.ghost y e he
  · intro y i a h
    by_cases hax : a.root = x
    · rw [hax, hΓx]; rfl
    · rw [hΓ _ hax]; exact hF.ancIn y i a h
  · intro j κ q hj
    rw [target_set_ne (hp _ (Or.inl ⟨j, κ, q, hj, rfl⟩))]
    exact hF.loanOk j κ q hj
  · intro y y' hne w h1 h2
    by_cases hyx : y = x
    · subst hyx
      exact hdx w h1 (Or.inl ⟨y', Ne.symm hne, by rw [← hown y' (Ne.symm hne)]; exact h2⟩)
    · by_cases hyx' : y' = x
      · subst hyx'
        exact hdx w h2 (Or.inl ⟨y, hne, by rw [← hown y hyx]; exact h1⟩)
      · rw [hown y hyx] at h1; rw [hown y' hyx'] at h2
        exact hF.disjOwn y y' hne w h1 h2
  · intro y b w h1 h2
    rw [hany] at h2
    by_cases hyx : y = x
    · subst hyx
      rcases h2 with h2 | h2
      · exact hdx w h1 (Or.inr ⟨_, b, h2⟩)
      · exact hdx w h1 (Or.inr ⟨_, b, h2⟩)
    · rw [hown y hyx] at h1; exact hF.disjOB y b w h1 h2
  · intro b b' hne w h1 h2
    rw [hbase] at h1; rw [hany] at h2
    exact hF.disjMB b b' hne w h1 h2

/-- Eine frische Variable mit Speichertyp. -/
theorem FrameOk.push (hF : FrameOk P Γ L s E G) {x : Var} {t : Ty} (hx : Γ.get x = none)
    (ht : t.storage = true) {v : Val} (hv : VarOk P s (E.set x v) G x t true)
    (hd : ∀ l', v = .own l' → ∀ w, Foot s l' w →
      ¬ ((∃ y, OwnTree Γ s E y w) ∨ ∃ κ b, BaseReg Γ s E G κ b w)) :
    FrameOk P ((x, t, true) :: Γ) L s (E.set x v) G := by
  have hΓ : ∀ y, y ≠ x → Ctx.get ((x, t, true) :: Γ) y = Γ.get y := fun y h => Ctx.get_cons_ne _ _ (Ne.symm h)
  have hΓx : Ctx.get ((x, t, true) :: Γ) x = some (t, true) := Ctx.get_cons_self _ _ _
  have hE : ∀ y, y ≠ x → (E.set x v).get y = E.get y := fun y h => Env.get_set_ne _ _ h
  have hgx : G x = none := by
    cases hg : G x with
    | none => rfl
    | some e => obtain ⟨κ, C, h⟩ := hF.ghost x e hg; rw [hx] at h; cases h
  have hgy : ∀ y e, G y = some e → y ≠ x := by
    intro y e h hyx; subst hyx; rw [hgx] at h; cases h
  have hp : ∀ c, Prot L G c → c.root ≠ x := by
    intro c hc h
    have := (hF.prot_base hc).1; rw [h, hx] at this; cases this
  have hanc : ∀ y i a, G y = some (i, a) → a.root ≠ x := fun y i a h => hp a (Or.inr ⟨y, i, h⟩)
  have hown : ∀ y, y ≠ x → OwnTree ((x, t, true) :: Γ) s (E.set x v) y = OwnTree Γ s E y := by
    intro y hy; funext w; simp only [OwnTree, hΓ y hy, hE y hy]
  have hbase : ∀ κ b, BaseReg ((x, t, true) :: Γ) s (E.set x v) G κ b = BaseReg Γ s E G κ b := by
    intro κ b; funext w
    by_cases hb : b = x
    · subst hb
      simp only [BaseReg, hΓx, hx]
      apply propext; constructor
      · rintro ⟨C, l, h, _⟩; cases h; cases κ <;> simp [brw, Ty.storage] at ht
      · rintro ⟨C, l, h, _⟩; cases h
    · simp only [BaseReg, hΓ b hb, hE b hb]
  have hany : ∀ b, AnyBase ((x, t, true) :: Γ) s (E.set x v) G b = AnyBase Γ s E G b := by
    intro b; simp only [AnyBase, hbase]
  have hdx : ∀ w, OwnTree ((x, t, true) :: Γ) s (E.set x v) x w →
      ¬ ((∃ y, OwnTree Γ s E y w) ∨ ∃ κ b, BaseReg Γ s E G κ b w) := by
    rintro w ⟨C, z'', l, _, h2, h3⟩
    rw [Env.get_set_self] at h2; cases h2; exact hd l rfl w h3
  refine ⟨?_, ?_, ?_, ?_, hF.loans.ext ((Ext.refl Γ).cons (by simp [Ctx.fresh, hx]) ht), ?_, ?_, ?_, ?_, ?_⟩
  · simp only [List.map_cons, List.nodup_cons]
    refine ⟨?_, hF.nodup⟩
    intro h; have := (Ctx.get_isSome_iff Γ x).mpr h; rw [hx] at this; cases this
  · intro y t' z'' hy
    by_cases hyx : y = x
    · subst hyx; rw [hΓx] at hy; cases hy; exact hv
    · rw [hΓ y hyx] at hy
      exact (hF.vars y t' z'' hy).congr (hE y hyx) (fun i a h => target_set_ne (hanc y i a h))
  · intro y w hy hw
    have hyx : y ≠ x := by rintro rfl; rw [hΓx] at hy; cases hy
    rw [hΓ y hyx] at hy; rw [hE y hyx] at hw
    exact hF.stale y w hy hw
  · intro y e he
    rw [hΓ y (hgy y e he)]; exact hF.ghost y e he
  · intro y i a h
    rw [hΓ _ (hanc y i a h)]; exact hF.ancIn y i a h
  · intro j κ q hj
    rw [target_set_ne (hp _ (Or.inl ⟨j, κ, q, hj, rfl⟩))]
    exact hF.loanOk j κ q hj
  · intro y y' hne w h1 h2
    by_cases hyx : y = x
    · subst hyx
      exact hdx w h1 (Or.inl ⟨y', by rw [← hown y' (Ne.symm hne)]; exact h2⟩)
    · by_cases hyx' : y' = x
      · subst hyx'
        exact hdx w h2 (Or.inl ⟨y, by rw [← hown y hyx]; exact h1⟩)
      · rw [hown y hyx] at h1; rw [hown y' hyx'] at h2
        exact hF.disjOwn y y' hne w h1 h2
  · intro y b w h1 h2
    rw [hany] at h2
    by_cases hyx : y = x
    · subst hyx
      rcases h2 with h2 | h2
      · exact hdx w h1 (Or.inr ⟨_, b, h2⟩)
      · exact hdx w h1 (Or.inr ⟨_, b, h2⟩)
    · rw [hown y hyx] at h1; exact hF.disjOB y b w h1 h2
  · intro b b' hne w h1 h2
    rw [hbase] at h1; rw [hany] at h2
    exact hF.disjMB b b' hne w h1 h2

end FCres
