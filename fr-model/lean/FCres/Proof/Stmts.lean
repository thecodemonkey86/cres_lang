import FCres.Proof.Sub

/-!
# Stufe B, einfache Anweisungen und Blöcke

`decl`, `asgV`, `asgF`, Ausdruck, `print`, `if`, `while`, Folgen und Blöcke.
-/

namespace FCres

set_option linter.unusedSectionVars false
variable [Bolt]

open LSet

variable {P : Program} {Γ : Ctx} {L : Loans} {s : St} {E : Env} {G : Ghost}

/-! ## Hilfssätze -/

theorem Ctx.set_set (Γ : Ctx) (x : Var) (a b : Ty × Bool) : (Γ.set x a).set x b = Γ.set x b := by
  unfold Ctx.set
  rw [List.map_map]
  congr 1; funext e
  by_cases he : e.1 = x
  · simp [he]
  · simp only [Function.comp, he, beq_iff_eq, if_false]

theorem VT.varOk {v : Val} {t : Ty} {V : LSet} (hv : VT P s v t V) (x : Var) (z : Bool) :
    VarOk P s (E.set x v) G x t z := by
  cases hv with
  | int n => exact ⟨.int n, Env.get_set_self _ _ _, Or.inr ⟨n, rfl⟩⟩
  | own hO => exact ⟨.own _, Env.get_set_self _ _ _, Or.inr ⟨_, _, rfl, hO⟩⟩

theorem VT.foot {v : Val} {t : Ty} {V : LSet} (hv : VT P s v t V) {l : Loc} (hl : v = .own l) {w : Loc}
    (hw : Foot s l w) : V w := by
  cases hv with
  | int n => cases hl
  | own hO => cases hl; exact (hO.foot w).mpr hw

theorem res_push {x : Var} {t : Ty} (hx : Γ.get x = none) (ht : t.storage = true) {v : Val} {w : Loc}
    (h : Res ((x, t, true) :: Γ) s (E.set x v) G w) :
    (∃ l, v = .own l ∧ Foot s l w) ∨ Res Γ s E G w := by
  rcases h with ⟨y, C, z, l, h1, h2, h3⟩ | ⟨b, C, l, h1, hg, h2, h3⟩
  · by_cases hyx : y = x
    · subst hyx; rw [Env.get_set_self] at h2; cases h2; exact Or.inl ⟨l, rfl, h3⟩
    · rw [Ctx.get_cons_ne _ _ (Ne.symm hyx)] at h1; rw [Env.get_set_ne _ _ hyx] at h2
      exact Or.inr (Or.inl ⟨y, C, z, l, h1, h2, h3⟩)
  · by_cases hbx : b = x
    · subst hbx; rw [Ctx.get_cons_self] at h1; cases h1; simp [brw, Ty.storage] at ht
    · rw [Ctx.get_cons_ne _ _ (Ne.symm hbx)] at h1; rw [Env.get_set_ne _ _ hbx] at h2
      exact Or.inr (Or.inr ⟨b, C, l, h1, hg, h2, h3⟩)

theorem keep_out (s : St) (o : Array Int) : Keep s { s with out := o } :=
  ⟨Nat.le_refl _, fun _ _ fs k h => Or.inr ⟨fs, k, h⟩, fun _ h => h⟩

/-! ## Eine frische Variable binden -/

theorem Step.bindNew {Γ₁ : Ctx} {s₁ : St} {E₁ : Env} {V : LSet} {x : Var} {v : Val} {t : Ty}
    (h₁ : Step P Γ L s E G Γ₁ L s₁ E₁ V) (hext : Ext Γ Γ₁ []) (hv : VT P s₁ v t V)
    (hd : Disj V (Occ Γ₁ s₁ E₁ G)) (hxΓ : Γ.get x = none) (ht : t.storage = true) :
    Step P Γ L s E G ((x, t, true) :: Γ₁) L s₁ (E₁.set x v) emp := by
  have hF₁ := h₁.frame
  have hx : Γ₁.get x = none := by
    have := hext.new x hxΓ; simp at this
    cases h : Γ₁.get x with
    | none => rfl
    | some e => simp [h] at this
  have hp : ∀ c, Prot L G c → c.root ≠ x := by
    intro c hc h
    have := (hF₁.prot_base hc).1; rw [h, hx] at this; cases this
  refine h₁.trans_in ⟨hF₁.push hx ht (hv.varOk x true) ?_, fun _ _ _ => rfl, ?_, Keep.refl _,
    fun c hc => target_set_ne (hp c hc), ?_⟩ ⟨[], by simp⟩ hext hd
  · intro l' hl w hw h
    have hV := hv.foot hl hw
    rcases h with ⟨y, hy⟩ | ⟨κ, b, hb⟩
    · exact hd w hV (Or.inl ⟨y, hy⟩)
    · exact hd w hV (Or.inr ⟨κ, b, hb⟩)
  · intro w hw
    rcases hw with hw | hw
    · rcases res_push hx ht hw with ⟨l, hl, hf⟩ | h
      · exact Or.inr (Or.inl (hv.foot hl hf))
      · exact Or.inl h
    · exact hw.elim
  · intro y κ C hy
    apply Env.get_set_ne
    rintro rfl; rw [hx] at hy; cases hy

/-! ## Eine Variable neu belegen -/

section
variable (hWT : WellTyped P) (hNS : NoShare P)
include hWT

theorem spec_decl {n : Nat} (ih : AllSpec P n) {ln : Nat} {t : Ty} {x : Var} {e : Expr} {Γ' : Ctx}
    (hty : StmtTy P Γ L (.decl ln t x e) Γ') (hns : (Stmt.decl ln t x e).noSh = true)
    (hF : FrameOk P Γ L s E G) :
    (evalS P (n + 1) s E (.decl ln t x e)).Safe (fun r => Step P Γ L s E G Γ' L r.1 r.2 emp) := by
  cases hty with
  | R_5_11_decl ht _ hx he hsub =>
  simp only [evalS, Out.bind_def]
  refine Out.Safe.seqB (ih.e _ _ _ _ _ _ _ _ he hns hF) ?_
  rintro ⟨v, s₁, E₁⟩ ⟨V, h₁, hv, hd⟩
  exact h₁.bindNew he.ext (hv.sub hWT.table hsub) hd (by simpa [Ctx.fresh] using hx) ht

theorem spec_asgV {n : Nat} (ih : AllSpec P n) {ln : Nat} {x : Var} {e : Expr} {Γ' : Ctx}
    (hty : StmtTy P Γ L (.asgV ln x e) Γ') (hns : (Stmt.asgV ln x e).noSh = true)
    (hF : FrameOk P Γ L s E G) :
    (evalS P (n + 1) s E (.asgV ln x e)).Safe (fun r => Step P Γ L s E G Γ' L r.1 r.2 emp) := by
  cases hty with
  | R_5_12_asgV hx0 ht he hsub ha =>
  rename_i t z S Γ₁
  have hext := he.ext
  obtain ⟨z₁, hx⟩ := hext.old x t z hx0
  have hg := hF.ghost_ne hx0 ht
  have hp : ∀ c, Prot L G c → c.root ≠ x := fun c hc =>
    move_prot hF.loans ha (by
      unfold writable; simp only [Ctx.rootTy, hx0, Place.root, Option.map]
      cases t <;> simp_all [Ty.storage]) hg hc
  simp only [evalS, Out.bind_def]
  refine Out.Safe.seqB (ih.e _ _ _ _ _ _ _ _ he hns hF) ?_
  rintro ⟨v, s₁, E₁⟩ ⟨V, h₁, hv0, hd⟩
  have hv := hv0.sub hWT.table hsub
  have hF₁ := h₁.frame
  -- der alte Wert und sein Baum
  have hvx := hF₁.vars x t z₁ hx
  obtain ⟨old, hold, Vd, hdrop, hVd⟩ : ∃ old, E₁.get x = some old ∧ ∃ Vd, DropOk P s₁ old Vd ∧
      ∀ w, Vd w → OwnTree Γ₁ s₁ E₁ x w := by
    cases t with
    | int =>
      obtain ⟨v', h1, h2⟩ := hvx
      refine ⟨v', h1, emp, Or.inl ⟨?_, rfl⟩, fun _ h => h.elim⟩
      rcases h2 with ⟨rfl, _⟩ | ⟨k, rfl⟩ <;> trivial
    | own C =>
      obtain ⟨v', h1, h2⟩ := hvx
      rcases h2 with ⟨rfl, _⟩ | ⟨l, F, rfl, hO⟩
      · exact ⟨.bot, h1, emp, Or.inl ⟨trivial, rfl⟩, fun _ h => h.elim⟩
      · exact ⟨.own l, h1, F, Or.inr ⟨_, .own hO⟩, fun w hw => ⟨C, z₁, l, hx, h1, (hO.foot w).mp hw⟩⟩
    | shared C => exact hvx.elim
    | weak C => exact hvx.elim
    | ref C => simp [Ty.storage] at ht
    | mutb C => simp [Ty.storage] at ht
  have henv : envVal E₁ x = .ok old := by simp [envVal, hold]
  simp only [henv, Out.bind]
  refine Out.Safe.seqB (ih.drop s₁ old Vd hdrop) ?_
  rintro s₂ ⟨hk, hu⟩
  -- erst ⊥, dann freigeben, dann der neue Wert
  have hbot : VarOk P s₁ (E₁.set x .bot) G x t false := by
    cases t with
    | int => exact ⟨.bot, Env.get_set_self _ _ _, Or.inl ⟨rfl, rfl⟩⟩
    | own C => exact ⟨.bot, Env.get_set_self _ _ _, Or.inl ⟨rfl, rfl⟩⟩
    | shared C => exact hvx.elim
    | weak C => exact hvx.elim
    | ref C => simp [Ty.storage] at ht
    | mutb C => simp [Ty.storage] at ht
  have hFa := hF₁.setVar hx ht hp hbot (fun l' h => by cases h)
  have hx' : (Γ₁.set x (t, false)).get x = some (t, false) := Ctx.get_set_self (by simp [hx])
  have hVdOcc : ∀ w, Occ (Γ₁.set x (t, false)) s₁ (E₁.set x .bot) G w → ¬ Vd w := by
    intro w hw hv'
    rcases occ_set hx ht hw with ⟨l, h, _⟩ | ⟨y, hyx, hy⟩ | ⟨κ, b, hb⟩
    · cases h
    · exact hF₁.disjOwn x y (Ne.symm hyx) w (hVd w hv') hy
    · exact hF₁.disjOB x b w (hVd w hv') (by cases κ; exact Or.inl hb; exact Or.inr hb)
  obtain ⟨hFb, hoccb, hresb, hprotb⟩ := hFa.detach hk
    (fun w hw => hu w (hFa.occ_lt hw) (hVdOcc w hw))
  have hVocc : Disj V (Occ Γ₁ s₁ E₁ G) := hd
  have hVVd : Disj V Vd := fun w h1 h2 => hd w h1 (Or.inl ⟨x, hVd w h2⟩)
  have hv₂ : VT P s₂ v t V := hv.frame (fun l hl => hu l (hv.lt hl) (fun h => hVVd l hl h))
  have hsub' : ∀ w, Occ (Γ₁.set x (t, false)) s₂ (E₁.set x .bot) G w → Occ Γ₁ s₁ E₁ G w := by
    intro w hw
    rw [hoccb] at hw
    rcases occ_set hx ht hw with ⟨l, h, _⟩ | ⟨y, _, hy⟩ | ⟨κ, b, hb⟩
    · cases h
    · exact Or.inl ⟨y, hy⟩
    · exact Or.inr ⟨κ, b, hb⟩
  have hFc := hFb.setVar hx' ht hp (hv₂.varOk x true) (by
    intro l' hl w hw h
    have hV := hv₂.foot hl hw
    rcases h with ⟨y, _, hy⟩ | ⟨κ, b, hb⟩
    · exact hd w hV (hsub' w (Or.inl ⟨y, hy⟩))
    · exact hd w hV (hsub' w (Or.inr ⟨κ, b, hb⟩)))
  rw [Ctx.set_set, Env.set_set] at hFc
  have hW : ∀ w, Vd w → Writer Γ₁ G x := by
    intro w hw
    obtain ⟨C, z', l, h1, _⟩ := hVd w hw
    exact ⟨hF₁.ghost_ne h1 rfl, Or.inl ⟨C, z', h1⟩⟩
  have hp₁ : ∀ c, Prot L G c → c.root ≠ x := hp
  refine h₁.trans_in ⟨hFc, ?_, ?_, hk, ?_, ?_⟩ ⟨[], by simp⟩ hext hd
  · intro w hw hn
    by_cases hwd : Vd w
    · exfalso
      apply hn; left
      refine ⟨Or.inl ⟨x, hVd w hwd⟩, fun hf => hF₁.frz_disj (hW w hwd) hp₁ w ?_ hf⟩
      obtain ⟨C, z', l, h1, h2, h3⟩ := hVd w hwd
      exact ⟨l, Or.inl h2, h3⟩
    · exact hu w hw hwd
  · intro w hw
    rcases hw with hw | hw
    · have hw' : Res ((Γ₁.set x (t, false)).set x (t, true)) s₂ ((E₁.set x .bot).set x v) G w := by
        rw [Ctx.set_set, Env.set_set]; exact hw
      rcases res_set hx' ht hw' with ⟨l, hl, hf⟩ | h
      · exact Or.inr (Or.inl (hv₂.foot hl hf))
      · rw [hresb] at h
        rcases res_set hx ht h with ⟨l, hl, _⟩ | h
        · cases hl
        · exact Or.inl h
    · exact hw.elim
  · intro c hc
    rw [target_set_ne (hp c hc), ← target_set_ne (v := Val.bot) (hp c hc), hprotb c hc]
    exact target_set_ne (hp c hc)
  · intro y κ C hy
    apply Env.get_set_ne
    rintro rfl; rw [hx] at hy; cases hy; cases κ <;> simp [brw, Ty.storage] at ht

omit hWT in
/-- Ein Ausdruck, dessen Wert danach freigegeben wird. -/
theorem spec_dropE {n : Nat} (ih : AllSpec P n) {e : Expr} {S : Ty} {Γ' : Ctx}
    (he : ExprTy P Γ L e S Γ') (hns : e.noSh = true) (hF : FrameOk P Γ L s E G) :
    (evalE P n s E e >>= fun r => match r with
      | (v, s₁, E₁) => Out.bind (drop P n s₁ v) (fun s₂ => Out.ok (s₂, E₁))).Safe
      (fun r => Step P Γ L s E G Γ' L r.1 r.2 emp) := by
  refine Out.Safe.seq (ih.e _ _ _ _ _ _ _ _ he hns hF) ?_
  rintro ⟨v, s₁, E₁⟩ ⟨V, h₁, hv, hd⟩
  refine Out.Safe.seqB (ih.drop s₁ v V (Or.inr ⟨_, hv⟩)) ?_
  rintro s₂ ⟨hk, hu⟩
  exact h₁.trans_in (h₁.frame.dropStep hk hu hd) ⟨[], by simp⟩ he.ext hd

omit hWT in
theorem spec_asgF {n : Nat} (ih : AllSpec P n) {ln : Nat} {p : Place} {f : FName} {e : Expr}
    {Γ' : Ctx} (hty : StmtTy P Γ L (.asgF ln p f e) Γ') (hns : (Stmt.asgF ln p f e).noSh = true)
    (hF : FrameOk P Γ L s E G) :
    (evalS P (n + 1) s E (.asgF ln p f e)).Safe (fun r => Step P Γ L s E G Γ' L r.1 r.2 emp) := by
  cases hty with
  | R_5_13_asgF he =>
  exact spec_dropE ih he hns hF

omit hWT in
theorem spec_expr {n : Nat} (ih : AllSpec P n) {ln : Nat} {e : Expr}
    {Γ' : Ctx} (hty : StmtTy P Γ L (.expr ln e) Γ') (hns : (Stmt.expr ln e).noSh = true)
    (hF : FrameOk P Γ L s E G) :
    (evalS P (n + 1) s E (.expr ln e)).Safe (fun r => Step P Γ L s E G Γ' L r.1 r.2 emp) := by
  cases hty with
  | R_5_14_expr he =>
  exact spec_dropE ih he hns hF

omit hWT in
theorem spec_print {n : Nat} (ih : AllSpec P n) {ln : Nat} {e : Expr}
    {Γ' : Ctx} (hty : StmtTy P Γ L (.print ln e) Γ') (hns : (Stmt.print ln e).noSh = true)
    (hF : FrameOk P Γ L s E G) :
    (evalS P (n + 1) s E (.print ln e)).Safe (fun r => Step P Γ L s E G Γ' L r.1 r.2 emp) := by
  cases hty with
  | print he =>
  simp only [evalS, Out.bind_def]
  refine Out.Safe.seqB (ih.e _ _ _ _ _ _ _ _ he hns hF) ?_
  rintro ⟨v, s₁, E₁⟩ ⟨V, h₁, hv, hd⟩
  cases hv with
  | int k =>
  exact h₁.trans_in (h₁.frame.dropStep (keep_out s₁ _) (fun _ _ _ => rfl) (fun _ h _ => h))
    ⟨[], by simp⟩ he.ext hd

omit hWT in
/-- Ein Zweig in den Rahmen nach `if`. -/
theorem weaker_join {Γ Γ₁ Γ₂ : Ctx} (hF : FrameOk P Γ L s E G) {D₂ : List Var} (h₂ : Ext Γ Γ₂ D₂) :
    Weaker (Γ.restrict Γ₁) (Γ.join Γ₁ Γ₂) where
  keys := by rw [Ctx.join_keys, Ctx.restrict_keys]
  ty x t z h := by
    rw [Ctx.get_join] at h
    cases hx : Γ.get x with
    | none => rw [hx] at h; cases h
    | some e =>
      rw [hx] at h; simp at h
      obtain ⟨rfl, rfl⟩ := h
      refine ⟨Γ₁.avail x, by rw [Ctx.get_restrict, hx]; rfl, fun h => ?_⟩
      simp at h; exact h.1
  brw x κ C h := by
    rw [Ctx.get_restrict] at h
    cases hx : Γ.get x with
    | none => rw [hx] at h; cases h
    | some e =>
      rw [hx] at h; simp at h
      obtain ⟨t, z⟩ := e
      obtain ⟨h1, h2⟩ := h; simp at h1; subst h1
      have hz := hF.brw_avail x κ C z hx; subst hz
      rw [Ctx.get_join, hx]
      simp [h2, Ctx.avail_of_get (h₂.brw x κ C hx)]

omit hWT in
theorem weaker_join' {Γ Γ₁ Γ₂ : Ctx} (hF : FrameOk P Γ L s E G) {D₁ : List Var} (h₁ : Ext Γ Γ₁ D₁) :
    Weaker (Γ.restrict Γ₂) (Γ.join Γ₁ Γ₂) where
  keys := by rw [Ctx.join_keys, Ctx.restrict_keys]
  ty x t z h := by
    rw [Ctx.get_join] at h
    cases hx : Γ.get x with
    | none => rw [hx] at h; cases h
    | some e =>
      rw [hx] at h; simp at h
      obtain ⟨rfl, rfl⟩ := h
      refine ⟨Γ₂.avail x, by rw [Ctx.get_restrict, hx]; rfl, fun h => ?_⟩
      simp at h; exact h.2
  brw x κ C h := by
    rw [Ctx.get_restrict] at h
    cases hx : Γ.get x with
    | none => rw [hx] at h; cases h
    | some e =>
      rw [hx] at h; simp at h
      obtain ⟨t, z⟩ := e
      obtain ⟨h1, h2⟩ := h; simp at h1; subst h1
      have hz := hF.brw_avail x κ C z hx; subst hz
      rw [Ctx.get_join, hx]
      simp [h2, Ctx.avail_of_get (h₁.brw x κ C hx)]

theorem spec_ite {n : Nat} (ih : AllSpec P n) {ln : Nat} {p : Place} {b₁ b₂ : Block}
    {Γ' : Ctx} (hty : StmtTy P Γ L (.ite ln p b₁ b₂) Γ') (hns : (Stmt.ite ln p b₁ b₂).noSh = true)
    (hF : FrameOk P Γ L s E G) :
    (evalS P (n + 1) s E (.ite ln p b₁ b₂)).Safe (fun r => Step P Γ L s E G Γ' L r.1 r.2 emp) := by
  cases hty with
  | R_5_15_if hp _ hb₁ hb₂ =>
  simp only [Stmt.noSh, Bool.and_eq_true] at hns
  obtain ⟨v, hv, k, rfl⟩ := hF.readVal hWT.table hp
  simp only [evalS, Out.bind_def, hF.readPl_eq, hv, Out.bind]
  split
  · exact (ih.b _ _ _ _ _ _ _ hb₁ hns.1 hF).mono (fun r h => h.weaken (weaker_join hF hb₂.ext))
  · exact (ih.b _ _ _ _ _ _ _ hb₂ hns.2 hF).mono (fun r h => h.weaken (weaker_join' hF hb₁.ext))

omit hWT in
/-- Nach dem Rumpf einer Schleife: zurück in den Rahmen davor. -/
theorem weaker_covers {Γ Γ₁ : Ctx} (hF : FrameOk P Γ L s E G) (hc : Γ.covers Γ₁ = true) :
    Weaker (Γ.restrict Γ₁) Γ where
  keys := by rw [Ctx.restrict_keys]
  ty x t z h := by
    refine ⟨Γ₁.avail x, by rw [Ctx.get_restrict, h]; rfl, fun hz => ?_⟩
    subst hz; exact Ctx.covers_get hc h
  brw x κ C h := by
    rw [Ctx.get_restrict] at h
    cases hx : Γ.get x with
    | none => rw [hx] at h; cases h
    | some e =>
      rw [hx] at h; simp at h
      obtain ⟨t, z⟩ := e
      obtain ⟨h1, _⟩ := h; simp at h1; subst h1
      have hz := hF.brw_avail x κ C z hx; subst hz; rfl

theorem spec_while {n : Nat} (ih : AllSpec P n) {ln : Nat} {p : Place} {b : Block}
    {Γ' : Ctx} (hty : StmtTy P Γ L (.while ln p b) Γ') (hns : (Stmt.while ln p b).noSh = true)
    (hF : FrameOk P Γ L s E G) :
    (evalS P (n + 1) s E (.while ln p b)).Safe (fun r => Step P Γ L s E G Γ' L r.1 r.2 emp) := by
  have hty' := hty
  cases hty with
  | R_5_16_while hp _ hb hc =>
  obtain ⟨v, hv, k, rfl⟩ := hF.readVal hWT.table hp
  simp only [evalS, Out.bind_def, hF.readPl_eq, hv, Out.bind]
  split
  · refine Out.Safe.seqB (ih.b _ _ _ _ _ _ _ hb hns hF) ?_
    rintro ⟨s₁, E₁⟩ h₁
    have h₁' := h₁.weaken (weaker_covers hF hc)
    exact (ih.s _ _ _ _ _ _ _ hty' hns h₁'.frame).mono
      (fun r h₂ => (h₁'.trans h₂ ⟨[], by simp⟩ (Ext.refl Γ)).monoV (fun _ h => Or.inl h))
  · exact (Step.refl hF).monoV (fun _ h => h)

omit hWT in
theorem spec_seq_succ {n : Nat} (ih : AllSpec P n) : SpecSeq P (n + 1) := by
  intro Γ L b Γ' s E G hty hns hF
  cases hty with
  | nil => exact (Step.refl hF).monoV (fun _ h => h)
  | R_5_19_seq hs hss =>
    simp only [Block.noSh, Bool.and_eq_true] at hns
    simp only [evalSeq, Out.bind_def]
    refine Out.Safe.seqB (ih.s _ _ _ _ _ _ _ hs hns.1 hF) ?_
    rintro ⟨s₁, E₁⟩ h₁
    exact (ih.seq _ _ _ _ _ _ _ hss hns.2 h₁.frame).mono
      (fun r h₂ => (h₁.trans h₂ ⟨[], by simp⟩ hs.ext).monoV (fun _ h => Or.inl h))

omit hWT in
/-- Der Wert einer Variablen mit Speichertyp lässt sich freigeben; ihr Baum ist der Fußabdruck. -/
theorem FrameOk.dropOk_var {Γ' : Ctx} {s₁ : St} {E₁ : Env} (hF : FrameOk P Γ' L s₁ E₁ G) {x : Var} {t : Ty} {z : Bool}
    (hx : Γ'.get x = some (t, z)) (ht : t.storage = true) :
    DropOk P s₁ ((E₁.get x).getD .bot) (OwnTree Γ' s₁ E₁ x) := by
  have hv := hF.vars x t z hx
  have hemp : ∀ v, E₁.get x = some v → (∀ l, v ≠ .own l) → OwnTree Γ' s₁ E₁ x = emp := by
    intro v hv hn; funext w; apply propext; constructor
    · rintro ⟨C, z', l, _, h2, _⟩; rw [hv] at h2; cases h2; exact hn l rfl
    · intro h; exact h.elim
  cases t with
  | int =>
    obtain ⟨v, h1, h2⟩ := hv
    rw [h1]
    rcases h2 with ⟨rfl, _⟩ | ⟨k, rfl⟩
    · exact Or.inl ⟨trivial, hemp _ h1 (fun l h => by cases h)⟩
    · exact Or.inl ⟨trivial, hemp _ h1 (fun l h => by cases h)⟩
  | own C =>
    obtain ⟨v, h1, h2⟩ := hv
    rw [h1]
    rcases h2 with ⟨rfl, _⟩ | ⟨l, F, rfl, hO⟩
    · exact Or.inl ⟨trivial, hemp _ h1 (fun l h => by cases h)⟩
    · refine Or.inr ⟨.own C, ?_⟩
      have : OwnTree Γ' s₁ E₁ x = F := by
        funext w; apply propext; constructor
        · rintro ⟨C', z', l', h3, h4, h5⟩; rw [h1] at h4; cases h4; exact (hO.foot w).mpr h5
        · intro h; exact ⟨C, z, l, hx, h1, (hO.foot w).mp h⟩
      rw [this]; exact .own hO
  | shared C => exact hv.elim
  | weak C => exact hv.elim
  | ref C => simp [Ty.storage] at ht
  | mutb C => simp [Ty.storage] at ht

omit hWT in
theorem spec_b_succ {n : Nat} (ih : AllSpec P n) : SpecB P (n + 1) := by
  intro Γ L b Γ' s E G hty hns hF
  have hext := hty.ext
  simp only [evalB, Out.bind_def]
  refine Out.Safe.seqB (ih.seq _ _ _ _ _ _ _ hty hns hF) ?_
  rintro ⟨s₁, E₁⟩ h₁
  have hF₁ := h₁.frame
  -- die Variablen des Blocks
  have hD : ∀ x ∈ b.decls.reverse, Γ.get x = none ∧ ∃ t z, Γ'.get x = some (t, z) ∧ t.storage = true := by
    intro x hx
    rw [List.mem_reverse] at hx
    have h0 := hext.fresh x hx
    refine ⟨h0, ?_⟩
    obtain ⟨⟨t, z⟩, h⟩ := Option.isSome_iff_exists.mp ((hext.new x h0).mpr hx)
    exact ⟨t, z, h, hext.newTy x h0 t z h⟩
  have hdrop : ∀ x ∈ b.decls.reverse, DropOk P s₁ ((E₁.get x).getD .bot) (OwnTree Γ' s₁ E₁ x) := by
    intro x hx
    obtain ⟨_, t, z, h, ht⟩ := hD x hx
    exact hF₁.dropOk_var h ht
  refine (ih.dropVars s₁ E₁ b.decls.reverse (OwnTree Γ' s₁ E₁) hdrop
    (fun x _ y _ hxy => hF₁.disjOwn x y hxy)).mono ?_
  rintro ⟨s₂, E₂⟩ ⟨hk, hu, hE₂⟩
  -- der Rahmen ohne die Variablen des Blocks
  have hsub : SubCtx Γ' (Γ.restrict Γ') := {
    ty := fun y t z h => by
      rw [Ctx.get_restrict] at h
      cases hy : Γ.get y with
      | none => rw [hy] at h; cases h
      | some e =>
        rw [hy] at h; simp at h
        obtain ⟨t₀, z₀⟩ := e
        obtain ⟨h1, h2⟩ := h; simp at h1; subst h1; subst h2
        obtain ⟨z', h'⟩ := hext.old y _ z₀ hy
        exact ⟨z', h', fun h => by rw [Ctx.avail_of_get h'] at h; exact h⟩
    brw := fun y κ C z h => by
      rw [Ctx.get_restrict] at h
      cases hy : Γ.get y with
      | none => rw [hy] at h; cases h
      | some e =>
        rw [hy] at h; simp at h
        obtain ⟨t₀, z₀⟩ := e
        obtain ⟨h1, h2⟩ := h; simp at h1; subst h1; subst h2
        have := hF.brw_avail y κ C z₀ hy; subst this
        exact Ctx.avail_of_get (hext.brw y κ C hy)
    nodup := by rw [Ctx.restrict_keys]; exact hF.nodup }
  have hinΓ : ∀ y, ((Γ.restrict Γ').get y).isSome ↔ (Γ.get y).isSome := by
    intro y; rw [Ctx.get_restrict]; cases Γ.get y <;> simp
  have hnot : ∀ y, (Γ.get y).isSome → y ∉ b.decls.reverse := by
    intro y hy hm
    rw [(hD y hm).1] at hy; cases hy
  have hEeq : ∀ y, (Γ.get y).isSome → E₂.get y = E₁.get y := by
    intro y hy; rw [hE₂ y, if_neg (hnot y hy)]
  obtain ⟨hFs, hocc, hres, htc⟩ := hF₁.sub hsub (E'' := E₂)
    (fun y hy => hEeq y ((hinΓ y).mp hy))
    (by
      intro y v hy hv
      rw [hE₂ y] at hv
      split at hv
      · cases hv; trivial
      · have h0 : Γ.get y = none := by
          cases h : Γ.get y with
          | none => rfl
          | some e => have := (hinΓ y).mpr (by simp [h]); rw [hy] at this; cases this
        have : Γ'.get y = none := by
          have := hext.new y h0
          cases h' : Γ'.get y with
          | none => rfl
          | some e =>
            rename_i hm
            exact absurd (List.mem_reverse.mpr (this.mp (by simp [h']))) hm
        exact hF₁.stale y v this hv)
    (fun y e he => (hinΓ y).mpr (by obtain ⟨κ, C, h⟩ := hF.ghost y e he; simp [h]))
    (fun y i a h => (hinΓ _).mpr (hF.ancIn y i a h))
    (fun j κ q hj => (hinΓ _).mpr (hF.loans.roots j κ q hj))
  -- die Bäume der Blockvariablen sind schreibend und nicht eingefroren
  have hWx : ∀ x ∈ b.decls.reverse, ∀ w, OwnTree Γ' s₁ E₁ x w →
      Writer Γ' G x ∧ VFoot s₁ E₁ x w := by
    intro x hx w hw
    obtain ⟨C, z, l, h1, h2, h3⟩ := hw
    exact ⟨⟨hF₁.ghost_ne h1 rfl, Or.inl ⟨C, z, h1⟩⟩, l, Or.inl h2, h3⟩
  have hpx : ∀ x ∈ b.decls.reverse, ∀ c, Prot L G c → c.root ≠ x := by
    intro x hx c hc h
    have := (hF.prot_base hc).1; rw [h, (hD x hx).1] at this; cases this
  have hdisj : ∀ w, Occ (Γ.restrict Γ') s₁ E₂ G w → ¬ ∃ x ∈ b.decls.reverse, OwnTree Γ' s₁ E₁ x w := by
    rintro w hw ⟨x, hx, hxw⟩
    obtain ⟨y, hy, hg, hv⟩ := (hFs.occ_iff s₁ w).mp hw
    have hyΓ := (hinΓ y).mp hy
    rw [VFoot.congr (hEeq y hyΓ)] at hv
    obtain ⟨hW, hv'⟩ := hWx x hx w hxw
    have hne : x ≠ y := by rintro rfl; exact hnot x hyΓ hx
    obtain ⟨⟨t, z⟩, hyt⟩ := Option.isSome_iff_exists.mp hyΓ
    obtain ⟨z', hy'⟩ := hext.old y t z hyt
    exact hF₁.base_disj hW hne hg (by simp [hy']) w hv' hv
  obtain ⟨hFe, _, hrese, hprote⟩ := hFs.detach hk (fun w hw => hu w (hFs.occ_lt hw) (hdisj w hw))
  refine h₁.trans_in ⟨hFe, ?_, ?_, hk, ?_, ?_⟩ ⟨[], by simp⟩ hext (fun _ h _ => h)
  · intro w hw hn
    apply hu w hw
    rintro ⟨x, hx, hxw⟩
    obtain ⟨hW, hv'⟩ := hWx x hx w hxw
    exact hn (Or.inl ⟨Or.inl ⟨x, hxw⟩, fun hf => hF₁.frz_disj hW (hpx x hx) w hv' hf⟩)
  · intro w hw
    rcases hw with hw | hw
    · rw [hrese] at hw; exact Or.inl (hres w hw)
    · exact hw.elim
  · intro c hc
    obtain ⟨hin, _⟩ := hF.prot_base hc
    rw [hprote c hc]
    exact target_congr (hEeq _ hin)
  · intro y κ C hy
    rw [hE₂ y]
    split
    · rename_i hm
      obtain ⟨_, t, z, h, ht⟩ := hD y hm
      rw [hy] at h; cases h; cases κ <;> simp [brw, Ty.storage] at ht
    · rfl

end

end FCres
