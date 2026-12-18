import FCres.Proof.Sub

/-!
# Stufe C, einfache Anweisungen und Blöcke

`decl`, `asgV`, `asgF`, Ausdruck, `print`, `if`, `while`, Folgen und Blöcke. Ein Wert, der danach
freigegeben wird, schwebt neben dem Rahmen (`Step.dropOut`); sein Zähler steht im Anteil `W` von
`HeapC`.
-/

namespace FCres

set_option linter.unusedSectionVars false
variable [Bolt]

open LSet

variable {P : Program} {Γ : Ctx} {L : Loans} {s : St} {E : Env} {G : Ghost} {o : Outer}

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
  | own hO hu => exact ⟨.own _, Env.get_set_self _ _ _, Or.inr ⟨_, _, rfl, hO, hu⟩⟩
  | sh h => exact ⟨.sh _, Env.get_set_self _ _ _, Or.inr ⟨_, rfl, h⟩⟩
  | wk h => exact ⟨.wk _, Env.get_set_self _ _ _, Or.inr ⟨_, rfl, h⟩⟩

theorem VT.foot {v : Val} {t : Ty} {V : LSet} (hv : VT P s v t V) {l : Loc} (hl : v = .own l) {w : Loc}
    (hw : Foot s l w) : V w := by
  cases hv with
  | own hO _ => cases hl; exact (hO.foot w).mpr hw
  | int n => cases hl
  | sh _ => cases hl
  | wk _ => cases hl

theorem VT.closed {v : Val} {t : Ty} {V : LSet} (hv : VT P s v t V) {y z : Loc} (hy : V y)
    (hz : Foot s y z) : V z := by
  cases hv with
  | own hO _ => exact (hO.foot z).mpr (Foot.trans ((hO.foot y).mp hy) hz)
  | int n => exact hy.elim
  | sh _ => exact hy.elim
  | wk _ => exact hy.elim

theorem DropOk.closed {v : Val} {V : LSet} (h : DropOk P s v V) {y z : Loc} (hy : V y)
    (hz : Foot s y z) : V z := by
  rcases h with ⟨_, rfl⟩ | ⟨t, hv⟩
  · exact hy.elim
  · exact hv.closed hy hz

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
  ⟨Nat.le_refl _, fun _ _ fs k h => Or.inr ⟨fs, k, h⟩, fun _ h => h,
    fun _ _ fs e h => Or.inr ⟨fs, e, h⟩, fun _ _ fs b h => Or.inr ⟨fs, b, h⟩⟩

/-- Die Ausgabe ändert den Heap nicht. -/
theorem HeapOk.out {Z : Loc → Bool} {T : Loc → Nat} {H : List Held} (hH : HeapOk P s Z T H)
    (o : Array Int) : HeapOk P { s with out := o } Z T H := by
  have hsim : ∀ x, Sim (({ s with out := o } : St).cell x) (s.cell x) := fun x => Sim.refl _
  have hfoot := foot_allSim hsim
  have hkeep : Keep s { s with out := o } := keep_out s o
  have hregs : ∀ x, Regs { s with out := o } Z x ↔ Regs s Z x := by
    intro x; constructor
    · rintro ⟨m, ha, hx⟩; exact ⟨m, ha, by rw [← hfoot]; exact hx⟩
    · rintro ⟨m, ha, hx⟩; exact ⟨m, ha, by rw [hfoot]; exact hx⟩
  refine ⟨fun m hm => hH.count m hm, fun m ha => ?_, fun m m' hmm ha ha' => ?_, hH.agree, hH.held,
    fun m hm => ?_, hH.nob⟩
  · obtain ⟨c', fs', k', F, hm, hO⟩ := hH.tree m ha
    exact ⟨c', fs', k', F, hm, hO.frame (fun x _ => hsim x) hkeep⟩
  · rw [hfoot, hfoot]; exact hH.disj m m' hmm ha ha'
  · obtain ⟨h1, h2⟩ := hH.zomb m hm
    exact ⟨h1, fun h => h2 ((hregs m).mp h)⟩

/-! ## Einen schwebenden Wert freigeben -/

theorem Step.dropOut {n : Nat} (ih : AllSpec P n) {Γ₁ : Ctx} {s₁ : St} {E₁ : Env} {V : LSet}
    {D : List Var} (h₁ : Step P Γ L s E G o Γ₁ L s₁ E₁ V) (hext : Ext Γ Γ₁ D) {v : Val}
    (hH₁ : HeapC P L s₁ E₁ o (fun l => shc l v)) (hv : DropOk P s₁ v V)
    (hd : Disj V (Occ Γ₁ s₁ E₁ G)) (hdF : Disj V (Foreign s₁ o.Z)) :
    (drop P n s₁ v).Safe (fun s₂ => SPost P Γ L s E G o Γ₁ (s₂, E₁)) := by
  refine (ih.drop s₁ v V o.Z (fun m => o.X m + cntE E₁ m) (locksOf L E₁ ++ o.H) hv hdF hH₁
    (HeapC.pinned h₁.frameC hH₁)).mono ?_
  intro s₂ hD
  obtain ⟨hSI, _⟩ := StepIn.ofPost (A := V) h₁.frame h₁.frameC hH₁ hD.keep hD.unch hd
    (fun x h1 h2 => hdF x h1 (Or.inl h2)) (fun y z hy hz => hv.closed hy hz) hD.regs hD.heap
  exact ⟨h₁.trans_in hSI ⟨[], by simp⟩ hext (Disj.not_frz h₁.frame hH₁ hd hdF),
    HeapOk.congr_T hD.heap (fun m => by simp)⟩

/-! ## Eine frische Variable binden -/

theorem Step.bindNew {Γ₁ : Ctx} {s₁ : St} {E₁ : Env} {V : LSet} {x : Var} {v : Val} {t : Ty}
    (h₁ : Step P Γ L s E G o Γ₁ L s₁ E₁ V) (hext : Ext Γ Γ₁ [])
    (hH₁ : HeapC P L s₁ E₁ o (fun l => shc l v)) (hv : VT P s₁ v t V)
    (hd : Disj V (Occ Γ₁ s₁ E₁ G)) (hdF : Disj V (Foreign s₁ o.Z)) (hxΓ : Γ.get x = none)
    (ht : t.storage = true) :
    SPost P Γ L s E G o ((x, t, true) :: Γ₁) (s₁, E₁.set x v) := by
  have hF₁ := h₁.frame
  have hC₁ := h₁.frameC
  have hx : Γ₁.get x = none := by
    have := hext.new x hxΓ; simp at this
    cases h : Γ₁.get x with
    | none => rfl
    | some e => simp [h] at this
  have hp : ∀ c, Prot L G c → c.root ≠ x := by
    intro c hc h
    have := (hF₁.prot_base hc).1; rw [h, hx] at this; cases this
  have hlit : ∀ (j : Nat) (κ : Kind) (q : Place), L[j]? = some (κ, q) → q.root ≠ x := by
    intro j κ q hj h
    have := hF₁.loans.roots j κ q hj; rw [h, hx] at this; cases this
  have hSI : StepIn P Γ₁ L s₁ E₁ G o V ((x, t, true) :: Γ₁) L s₁ (E₁.set x v) emp := by
    refine ⟨hF₁.push hx ht (hv.varOk x true) ?_,
      hC₁.push hx ht (fun l hl w hw hf => hdF w (hv.foot hl hw) hf),
      fun _ _ _ => Sim.refl _, ?_, fun _ h => Or.inl h, fun _ h => Or.inl h, Keep.refl _,
      fun c hc => target_set_ne (hp c hc), ?_, fun j κ q hj => Env.get_set_ne _ _ (hlit j κ q hj),
      fun _ _ _ _ _ _ _ h => h⟩
    · intro l' hl w hw h
      have hV := hv.foot hl hw
      rcases h with ⟨y, hy⟩ | ⟨κ, b, hb⟩
      · exact hd w hV (Or.inl ⟨y, hy⟩)
      · exact hd w hV (Or.inr ⟨κ, b, hb⟩)
    · intro w hw
      rcases hw with hw | hw
      · rcases res_push hx ht hw with ⟨l, hl, hf⟩ | h
        · exact Or.inr (Or.inr (Or.inl (hv.foot hl hf)))
        · exact Or.inl h
      · exact hw.elim
    · intro y κ C hy
      apply Env.get_set_ne
      rintro rfl; rw [hx] at hy; cases hy
  refine ⟨h₁.trans_in hSI ⟨[], by simp⟩ hext (Disj.not_frz hF₁ hH₁ hd hdF), ?_⟩
  show HeapOk P s₁ o.Z _ (locksOf L (E₁.set x v) ++ o.H)
  rw [locksOf_congr (fun j κ q hj => Env.get_set_ne _ _ (hlit j κ q hj))]
  refine HeapOk.congr_T hH₁ (fun m => ?_)
  have h1 := cntE_set hC₁.envNd x v m
  have h0 : shc m ((E₁.get x).getD .bot) = 0 := by
    cases he : E₁.get x with
    | none => rfl
    | some w =>
      have := hF₁.stale x w hx he
      cases w <;> simp [Val.weak, shc] at this ⊢
  simp only; omega

/-! ## Eine Variable neu belegen -/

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
    rcases h2 with ⟨rfl, _⟩ | ⟨l, F, rfl, hO, hu⟩
    · exact Or.inl ⟨trivial, hemp _ h1 (fun l h => by cases h)⟩
    · refine Or.inr ⟨.own C, ?_⟩
      have : OwnTree Γ' s₁ E₁ x = F := by
        funext w; apply propext; constructor
        · rintro ⟨C', z', l', h3, h4, h5⟩; rw [h1] at h4; cases h4; exact (hO.foot w).mpr h5
        · intro h; exact ⟨C, z, l, hx, h1, (hO.foot w).mp h⟩
      rw [this]; exact .own hO hu
  | shared C =>
    obtain ⟨v, h1, h2⟩ := hv
    rw [h1]
    rcases h2 with ⟨rfl, _⟩ | ⟨l, rfl, hs⟩
    · exact Or.inl ⟨trivial, hemp _ h1 (fun l h => by cases h)⟩
    · rw [hemp _ h1 (fun l h => by cases h)]; exact Or.inr ⟨_, .sh hs⟩
  | weak C =>
    obtain ⟨v, h1, h2⟩ := hv
    rw [h1]
    rcases h2 with ⟨rfl, _⟩ | ⟨l, rfl, _⟩
    · exact Or.inl ⟨trivial, hemp _ h1 (fun l h => by cases h)⟩
    · exact Or.inl ⟨trivial, hemp _ h1 (fun l h => by cases h)⟩
  | ref C => simp [Ty.storage] at ht
  | mutb C => simp [Ty.storage] at ht

section
variable (hWT : WellTyped P)
include hWT

theorem spec_decl {n : Nat} (ih : AllSpec P n) {ln : Nat} {t : Ty} {x : Var} {e : Expr} {Γ' : Ctx}
    (hty : StmtTy P Γ L (.decl ln t x e) Γ') (hns : ShOkE (Stmt.decl ln t x e).noSh)
    (hF : FrameOk P Γ L s E G) (hC : FrameC Γ L s E G o) (hH : HeapC P L s E o (fun _ => 0)) :
    (evalS P (n + 1) s E (.decl ln t x e)).Safe (SPost P Γ L s E G o Γ') := by
  cases hty with
  | R_5_11_decl ht _ hx he hsub =>
  simp only [evalS, Out.bind_def]
  refine Out.Safe.seqB (ih.e _ _ _ _ _ _ _ _ _ he hns hF hC hH) ?_
  rintro ⟨v, s₁, E₁⟩ ⟨V, h₁, hH₁, hv, hd, hdF⟩
  exact h₁.bindNew he.ext hH₁ (hv.sub hWT.table hsub) hd hdF (by simpa [Ctx.fresh] using hx) ht

theorem spec_asgV {n : Nat} (ih : AllSpec P n) {ln : Nat} {x : Var} {e : Expr} {Γ' : Ctx}
    (hty : StmtTy P Γ L (.asgV ln x e) Γ') (hns : ShOkE (Stmt.asgV ln x e).noSh)
    (hF : FrameOk P Γ L s E G) (hC : FrameC Γ L s E G o) (hH : HeapC P L s E o (fun _ => 0)) :
    (evalS P (n + 1) s E (.asgV ln x e)).Safe (SPost P Γ L s E G o Γ') := by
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
  have hlit : ∀ (j : Nat) (κ : Kind) (q : Place), L[j]? = some (κ, q) → q.root ≠ x := by
    intro j κ q hj hq
    apply hp _ (Or.inl ⟨j, κ, q, hj, rfl⟩)
    rw [canon_root, hq, anc_none hg]; rfl
  simp only [evalS, Out.bind_def]
  refine Out.Safe.seqB (ih.e _ _ _ _ _ _ _ _ _ he hns hF hC hH) ?_
  rintro ⟨v, s₁, E₁⟩ ⟨V, h₁, hH₁, hv0, hd, hdF⟩
  dsimp only at h₁ hH₁ hv0 hd hdF ⊢
  have hv := hv0.sub hWT.table hsub
  have hF₁ := h₁.frame
  have hC₁ := h₁.frameC
  have hdrop := hF₁.dropOk_var hx ht
  obtain ⟨old, hold⟩ : ∃ old, E₁.get x = some old := by
    have hvx := hF₁.vars x t z₁ hx
    cases t with
    | int => obtain ⟨v', h1, _⟩ := hvx; exact ⟨v', h1⟩
    | own C => obtain ⟨v', h1, _⟩ := hvx; exact ⟨v', h1⟩
    | shared C => obtain ⟨v', h1, _⟩ := hvx; exact ⟨v', h1⟩
    | weak C => obtain ⟨v', h1, _⟩ := hvx; exact ⟨v', h1⟩
    | ref C => simp [Ty.storage] at ht
    | mutb C => simp [Ty.storage] at ht
  have henv : envVal E₁ x = .ok old := by simp [envVal, hold]
  simp only [henv, Out.bind]
  rw [hold, Option.getD_some] at hdrop
  -- erst der neue Wert, der alte schwebt
  have hSI : StepIn P Γ₁ L s₁ E₁ G o V (Γ₁.set x (t, true)) L s₁ (E₁.set x v)
      (OwnTree Γ₁ s₁ E₁ x) := by
    refine ⟨hF₁.setVar hx ht hp (hv.varOk x true) ?_,
      hC₁.setVar hx ht (fun l hl w hw hf => hdF w (hv.foot hl hw) hf),
      fun _ _ _ => Sim.refl _, ?_, fun _ h => Or.inl h, fun _ h => Or.inl h, Keep.refl _,
      fun c hc => target_set_ne (hp c hc), envB_set hx ht,
      fun j κ q hj => Env.get_set_ne _ _ (hlit j κ q hj), fun _ _ _ _ _ _ _ h => h⟩
    · intro l' hl w hw h
      have hV := hv.foot hl hw
      rcases h with ⟨y, _, hy⟩ | ⟨κ, b, hb⟩
      · exact hd w hV (Or.inl ⟨y, hy⟩)
      · exact hd w hV (Or.inr ⟨κ, b, hb⟩)
    · intro w hw
      rcases hw with hw | hw
      · rcases res_set hx ht hw with ⟨l, hl, hf⟩ | h
        · exact Or.inr (Or.inr (Or.inl (hv.foot hl hf)))
        · exact Or.inl h
      · exact Or.inl (Or.inl ⟨x, hw⟩)
  have h₂ := h₁.trans_in hSI ⟨[], by simp⟩ hext (Disj.not_frz hF₁ hH₁ hd hdF)
  have hH₂ : HeapC P L s₁ (E₁.set x v) o (fun l => shc l old) := by
    show HeapOk P s₁ o.Z _ (locksOf L (E₁.set x v) ++ o.H)
    rw [locksOf_congr (fun j κ q hj => Env.get_set_ne _ _ (hlit j κ q hj))]
    refine HeapOk.congr_T hH₁ (fun m => ?_)
    have h1 := cntE_set hC₁.envNd x v m
    rw [hold, Option.getD_some] at h1
    simp only; omega
  have hVdO : Disj (OwnTree Γ₁ s₁ E₁ x) (Occ (Γ₁.set x (t, true)) s₁ (E₁.set x v) G) := by
    intro w hw ho
    rcases occ_set hx ht ho with ⟨l, hl, hf⟩ | ⟨y, hyx, hy⟩ | ⟨κ, b, hb⟩
    · exact hd w (hv.foot hl hf) (Or.inl ⟨x, hw⟩)
    · exact hF₁.disjOwn x y (Ne.symm hyx) w hw hy
    · exact hF₁.disjOB x b w hw (by cases κ; exact Or.inl hb; exact Or.inr hb)
  have hVdF : Disj (OwnTree Γ₁ s₁ E₁ x) (Foreign s₁ o.Z) := by
    rintro w ⟨C, z', l, h1, h2, h3⟩ hf
    exact hC₁.own x C z' l h1 h2 w h3 hf
  have hext₂ : Ext Γ (Γ₁.set x (t, true)) ([] ++ []) :=
    hext.trans (Ext.set hx (fun κ C h => by subst h; cases κ <;> simp [brw, Ty.storage] at ht))
  exact Out.Safe.seqB (h₂.dropOut ih hext₂ hH₂ hdrop hVdO hVdF) (fun _ h => h)

omit hWT in
/-- Ein Ausdruck, dessen Wert danach freigegeben wird. -/
theorem spec_dropE {n : Nat} (ih : AllSpec P n) {e : Expr} {S : Ty} {Γ' : Ctx}
    (he : ExprTy P Γ L e S Γ') (hns : ShOkE e.noSh) (hF : FrameOk P Γ L s E G)
    (hC : FrameC Γ L s E G o) (hH : HeapC P L s E o (fun _ => 0)) :
    (evalE P n s E e >>= fun r => match r with
      | (v, s₁, E₁) => Out.bind (drop P n s₁ v) (fun s₂ => Out.ok (s₂, E₁))).Safe
      (SPost P Γ L s E G o Γ') := by
  refine Out.Safe.seq (ih.e _ _ _ _ _ _ _ _ _ he hns hF hC hH) ?_
  rintro ⟨v, s₁, E₁⟩ ⟨V, h₁, hH₁, hv, hd, hdF⟩
  exact Out.Safe.seqB (h₁.dropOut ih he.ext hH₁ (Or.inr ⟨_, hv⟩) hd hdF) (fun _ h => h)

omit hWT in
theorem spec_asgF {n : Nat} (ih : AllSpec P n) {ln : Nat} {p : Place} {f : FName} {e : Expr}
    {Γ' : Ctx} (hty : StmtTy P Γ L (.asgF ln p f e) Γ') (hns : ShOkE (Stmt.asgF ln p f e).noSh)
    (hF : FrameOk P Γ L s E G) (hC : FrameC Γ L s E G o) (hH : HeapC P L s E o (fun _ => 0)) :
    (evalS P (n + 1) s E (.asgF ln p f e)).Safe (SPost P Γ L s E G o Γ') := by
  cases hty with
  | R_5_13_asgF he =>
  exact spec_dropE ih he hns hF hC hH

omit hWT in
theorem spec_expr {n : Nat} (ih : AllSpec P n) {ln : Nat} {e : Expr}
    {Γ' : Ctx} (hty : StmtTy P Γ L (.expr ln e) Γ') (hns : ShOkE (Stmt.expr ln e).noSh)
    (hF : FrameOk P Γ L s E G) (hC : FrameC Γ L s E G o) (hH : HeapC P L s E o (fun _ => 0)) :
    (evalS P (n + 1) s E (.expr ln e)).Safe (SPost P Γ L s E G o Γ') := by
  cases hty with
  | R_5_14_expr he =>
  exact spec_dropE ih he hns hF hC hH

omit hWT in
theorem spec_print {n : Nat} (ih : AllSpec P n) {ln : Nat} {e : Expr}
    {Γ' : Ctx} (hty : StmtTy P Γ L (.print ln e) Γ') (hns : ShOkE (Stmt.print ln e).noSh)
    (hF : FrameOk P Γ L s E G) (hC : FrameC Γ L s E G o) (hH : HeapC P L s E o (fun _ => 0)) :
    (evalS P (n + 1) s E (.print ln e)).Safe (SPost P Γ L s E G o Γ') := by
  cases hty with
  | print he =>
  simp only [evalS, Out.bind_def]
  refine Out.Safe.seqB (ih.e _ _ _ _ _ _ _ _ _ he hns hF hC hH) ?_
  rintro ⟨v, s₁, E₁⟩ ⟨V, h₁, hH₁, hv, hd, hdF⟩
  cases hv with
  | int k =>
  obtain ⟨hst, _⟩ := Step.ofSim h₁.frame h₁.frameC (s' := { s₁ with out := s₁.out.push k })
    (fun _ => Sim.refl _) (fun _ => Iff.rfl) (keep_out s₁ _)
  exact ⟨(h₁.trans hst ⟨[], by simp⟩ he.ext).monoV (fun _ h => h.elim),
    HeapOk.out (HeapOk.congr_T (T' := fun l => o.X l + cntE E₁ l + 0) hH₁ (fun m => by simp [shc])) _⟩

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
    {Γ' : Ctx} (hty : StmtTy P Γ L (.ite ln p b₁ b₂) Γ') (hns : ShOkE (Stmt.ite ln p b₁ b₂).noSh)
    (hF : FrameOk P Γ L s E G) (hC : FrameC Γ L s E G o) (hH : HeapC P L s E o (fun _ => 0)) :
    (evalS P (n + 1) s E (.ite ln p b₁ b₂)).Safe (SPost P Γ L s E G o Γ') := by
  cases hty with
  | R_5_15_if hp _ hb₁ hb₂ =>
  have hns' := hns
  simp only [Stmt.noSh] at hns'
  obtain ⟨hn1, hn2⟩ := ShOkE.and hns'
  obtain ⟨v, hv, k, rfl⟩ := hF.readVal hWT.table hH.shOk hp
  have hHs : HeapOk P s o.Z _ (locksOf L E ++ o.H) := hH
  simp only [evalS, Out.bind_def]
  refine Out.Safe.seqB (readPl_cases hHs (fun l => by omega) p (Q := fun w => w = .int k)
    (by rw [hv]; exact Out.Safe.ok rfl)) ?_
  rintro w rfl
  simp only
  split
  · exact (ih.b _ _ _ _ _ _ _ _ hb₁ hn1 hF hC hH).mono
      (fun r h => ⟨h.1.weaken (weaker_join hF hb₂.ext), h.2⟩)
  · exact (ih.b _ _ _ _ _ _ _ _ hb₂ hn2 hF hC hH).mono
      (fun r h => ⟨h.1.weaken (weaker_join' hF hb₁.ext), h.2⟩)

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
    {Γ' : Ctx} (hty : StmtTy P Γ L (.while ln p b) Γ') (hns : ShOkE (Stmt.while ln p b).noSh)
    (hF : FrameOk P Γ L s E G) (hC : FrameC Γ L s E G o) (hH : HeapC P L s E o (fun _ => 0)) :
    (evalS P (n + 1) s E (.while ln p b)).Safe (SPost P Γ L s E G o Γ') := by
  have hty' := hty
  cases hty with
  | R_5_16_while hp _ hb hc =>
  obtain ⟨v, hv, k, rfl⟩ := hF.readVal hWT.table hH.shOk hp
  have hHs : HeapOk P s o.Z _ (locksOf L E ++ o.H) := hH
  simp only [evalS, Out.bind_def]
  refine Out.Safe.seqB (readPl_cases hHs (fun l => by omega) p (Q := fun w => w = .int k)
    (by rw [hv]; exact Out.Safe.ok rfl)) ?_
  rintro w rfl
  simp only
  split
  · refine Out.Safe.seqB (ih.b _ _ _ _ _ _ _ _ hb hns hF hC hH) ?_
    rintro ⟨s₁, E₁⟩ ⟨h₁, hH₁⟩
    have h₁' := h₁.weaken (weaker_covers hF hc)
    exact (ih.s _ _ _ _ _ _ _ _ hty' hns h₁'.frame h₁'.frameC hH₁).mono
      (fun r h₂ => ⟨(h₁'.trans h₂.1 ⟨[], by simp⟩ (Ext.refl Γ)).monoV (fun _ h => Or.inl h), h₂.2⟩)
  · exact ⟨Step.refl hF hC, hH⟩

omit hWT in
theorem spec_seq_succ {n : Nat} (ih : AllSpec P n) : SpecSeq P (n + 1) := by
  intro Γ L b Γ' s E G o hty hns hF hC hH
  cases hty with
  | nil => exact ⟨Step.refl hF hC, hH⟩
  | R_5_19_seq hs hss =>
    have hns' := hns
    simp only [Block.noSh] at hns'
    obtain ⟨hn1, hn2⟩ := ShOkE.and hns'
    simp only [evalSeq, Out.bind_def]
    refine Out.Safe.seqB (ih.s _ _ _ _ _ _ _ _ hs hn1 hF hC hH) ?_
    rintro ⟨s₁, E₁⟩ ⟨h₁, hH₁⟩
    exact (ih.seq _ _ _ _ _ _ _ _ hss hn2 h₁.frame h₁.frameC hH₁).mono
      (fun r h₂ => ⟨(h₁.trans h₂.1 ⟨[], by simp⟩ hs.ext).monoV (fun _ h => Or.inl h), h₂.2⟩)

omit hWT in
/-- Am Ende eines Blocks: die neuen Variablen `D` freigeben und in den Rahmen davor zurück. -/
theorem drop_decls {n : Nat} (ih : AllSpec P n) {Γ Γ' : Ctx} {D : List Var} (hext : Ext Γ Γ' D)
    (hF : FrameOk P Γ L s E G) {s₁ : St} {E₁ : Env}
    (h₁ : Step P Γ L s E G o Γ' L s₁ E₁ emp) (hH₁ : HeapC P L s₁ E₁ o (fun _ => 0)) :
    (dropVars P n s₁ E₁ D.reverse).Safe (SPost P Γ L s E G o (Γ.restrict Γ')) := by
  have hF₁ := h₁.frame
  have hC₁ := h₁.frameC
  have hHs₁ : HeapOk P s₁ o.Z (fun l => o.X l + cntE E₁ l) (locksOf L E₁ ++ o.H) :=
    HeapOk.congr_T hH₁ (fun l => by simp)
  -- die Variablen des Blocks
  have hD : ∀ x ∈ D.reverse, Γ.get x = none ∧ ∃ t z, Γ'.get x = some (t, z) ∧ t.storage = true := by
    intro x hx
    rw [List.mem_reverse] at hx
    have h0 := hext.fresh x hx
    refine ⟨h0, ?_⟩
    obtain ⟨⟨t, z⟩, h⟩ := Option.isSome_iff_exists.mp ((hext.new x h0).mpr hx)
    exact ⟨t, z, h, hext.newTy x h0 t z h⟩
  have hdrop : ∀ x ∈ D.reverse, DropOk P s₁ ((E₁.get x).getD .bot) (OwnTree Γ' s₁ E₁ x) := by
    intro x hx
    obtain ⟨_, t, z, h, ht⟩ := hD x hx
    exact hF₁.dropOk_var h ht
  have hVF : ∀ x ∈ D.reverse, Disj (OwnTree Γ' s₁ E₁ x) (Foreign s₁ o.Z) := by
    rintro x _ w ⟨C, z, l, h1, h2, h3⟩ hf
    exact hC₁.own x C z l h1 h2 w h3 hf
  have hnot : ∀ y, (Γ.get y).isSome → y ∉ D.reverse := by
    intro y hy hm
    rw [(hD y hm).1] at hy; cases hy
  have hlitE : ∀ (j : Nat) (κ : Kind) (q : Place), L[j]? = some (κ, q) → q.root ∉ D.reverse :=
    fun j κ q hj => hnot _ (hF.loans.roots j κ q hj)
  have hpin : ∀ h ∈ locksOf L E₁ ++ o.H,
      0 < o.X h.1 ∨ ∃ y, y ∉ D.reverse ∧ E₁.get y = some (.sh h.1) := by
    intro h hh
    rcases List.mem_append.mp hh with hh | hh
    · obtain ⟨j, q, hj, hq⟩ := mem_locksOf.mp hh
      exact Or.inr ⟨q.root, hlitE j _ q hj, hq⟩
    · exact Or.inl (hC₁.opin h hh)
  refine (ih.dropVars s₁ E₁ D.reverse (OwnTree Γ' s₁ E₁) o.Z o.X (locksOf L E₁ ++ o.H) hdrop
    (fun x _ y _ hxy => hF₁.disjOwn x y hxy) hVF hC₁.envNd hHs₁ hpin).mono ?_
  rintro ⟨s₂, E₂⟩ ⟨hDP, hE₂, hnd₂⟩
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
  have hEeq : ∀ y, (Γ.get y).isSome → E₂.get y = E₁.get y := by
    intro y hy; rw [hE₂ y, if_neg (hnot y hy)]
  obtain ⟨hFs, _, hres, _⟩ := hF₁.sub hsub (E'' := E₂)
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
  have hCs : FrameC (Γ.restrict Γ') L s₁ E₂ G o :=
    hC₁.sub hsub (fun y hy => hEeq y ((hinΓ y).mp hy)) hnd₂
  have hlk : locksOf L E₂ = locksOf L E₁ :=
    locksOf_congr (fun j κ q hj => by rw [hE₂ q.root, if_neg (hlitE j κ q hj)])
  -- die Bäume der Blockvariablen sind schreibend und nicht eingefroren
  have hWx : ∀ x ∈ D.reverse, ∀ w, OwnTree Γ' s₁ E₁ x w →
      Writer Γ' G x ∧ VFoot s₁ E₁ x w := by
    intro x hx w hw
    obtain ⟨C, z, l, h1, h2, h3⟩ := hw
    exact ⟨⟨hF₁.ghost_ne h1 rfl, Or.inl ⟨C, z, h1⟩⟩, l, Or.inl h2, h3⟩
  have hpx : ∀ x ∈ D.reverse, ∀ c, Prot L G c → c.root ≠ x := by
    intro x hx c hc h
    have := (hF.prot_base hc).1; rw [h, (hD x hx).1] at this; cases this
  have hdisj : ∀ w, Occ (Γ.restrict Γ') s₁ E₂ G w → ¬ ∃ x ∈ D.reverse, OwnTree Γ' s₁ E₁ x w := by
    rintro w hw ⟨x, hx, hxw⟩
    obtain ⟨y, hy, hg, hv⟩ := (hFs.occ_iff s₁ w).mp hw
    have hyΓ := (hinΓ y).mp hy
    rw [VFoot.congr (hEeq y hyΓ)] at hv
    obtain ⟨hW, hv'⟩ := hWx x hx w hxw
    have hne : x ≠ y := by rintro rfl; exact hnot x hyΓ hx
    obtain ⟨⟨t, z⟩, hyt⟩ := Option.isSome_iff_exists.mp hyΓ
    obtain ⟨z', hy'⟩ := hext.old y t z hyt
    exact hF₁.base_disj hW hne hg (by simp [hy']) w hv' hv
  have hfrz : ∀ w, Frz L G s₁ E₂ w → Frz L G s₁ E₁ w := by
    rintro w ⟨j, q, o', hj, ht, hf⟩
    refine ⟨j, q, o', hj, ?_, hf⟩
    rw [← target_congr (hEeq _ (hF.canon_base (hF.loans.roots j _ q hj)).1)]; exact ht
  -- erst schweben die Blockvariablen, dann werden sie freigegeben
  have hSI₁ : StepIn P Γ' L s₁ E₁ G o emp (Γ.restrict Γ') L s₁ E₂
      (fun z => ∃ x ∈ D.reverse, OwnTree Γ' s₁ E₁ x z) := by
    refine ⟨hFs, hCs, fun _ _ _ => Sim.refl _, ?_, fun _ h => Or.inl h, fun _ h => Or.inl h,
      Keep.refl _, fun c hc => target_congr (hEeq _ (hF.prot_base hc).1), ?_,
      fun j κ q hj => by rw [hE₂ q.root, if_neg (hlitE j κ q hj)], fun _ _ _ _ _ _ _ h => h⟩
    · intro w hw
      rcases hw with hw | ⟨x, _, hx⟩
      · exact Or.inl (hres w hw)
      · exact Or.inl (Or.inl ⟨x, hx⟩)
    · intro y κ C hy
      rw [hE₂ y]
      split
      · rename_i hm
        obtain ⟨_, t, z, h, ht⟩ := hD y hm
        rw [hy] at h; cases h; cases κ <;> simp [brw, Ty.storage] at ht
      · rfl
  have h₂ := h₁.trans_in hSI₁ ⟨[], by simp⟩ hext (fun _ h _ => h)
  have hHr : HeapOk P s₁ o.Z (fun l => o.X l + cntE E₁ l) (locksOf L E₂ ++ o.H) := by
    rw [hlk]; exact hHs₁
  obtain ⟨hSI₂, _⟩ := StepIn.ofPost (A := fun z => ∃ x ∈ D.reverse, OwnTree Γ' s₁ E₁ x z)
    hFs hCs hHr hDP.keep (by rw [hlk]; exact hDP.unch) (fun w hA hw => hdisj w hw hA)
    (by rintro w ⟨x, hx, hxw⟩ hr; exact hVF x hx w hxw (Or.inl hr))
    (by rintro y z ⟨x, hx, C, z', l, h1, h2, h3⟩ hz; exact ⟨x, hx, C, z', l, h1, h2, Foot.trans h3 hz⟩)
    hDP.regs (by rw [hlk]; exact hDP.heap)
  refine ⟨h₂.trans_in hSI₂ ⟨[], by simp⟩ (ext_restrict hext.availB) ?_, ?_⟩
  · rintro w ⟨x, hx, hxw⟩ hf
    obtain ⟨hW, hv'⟩ := hWx x hx w hxw
    exact hF₁.frz_disj hC₁ hH₁ hW (hpx x hx) w hv' (hfrz w hf)
  · show HeapOk P s₂ o.Z _ (locksOf L E₂ ++ o.H)
    rw [hlk]; exact HeapOk.congr_T hDP.heap (fun l => by simp)

omit hWT in
theorem spec_b_succ {n : Nat} (ih : AllSpec P n) : SpecB P (n + 1) := by
  intro Γ L b Γ' s E G o hty hns hF hC hH
  simp only [evalB, Out.bind_def]
  refine Out.Safe.seqB (ih.seq _ _ _ _ _ _ _ _ hty hns hF hC hH) ?_
  rintro ⟨s₁, E₁⟩ ⟨h₁, hH₁⟩
  exact drop_decls ih hty.ext hF h₁ hH₁

end

end FCres
