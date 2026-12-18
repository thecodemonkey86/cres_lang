import FCres.Proof.BCall

/-!
# Stufe B, das Zerlegen (F-14)

`unpack (x̄) = y`: Der Baum von `y` wird aus dem Rahmen gelöst; die Destruktoren seiner Klasse
laufen, die Felder hinter denen von `C` werden freigegeben, das Objekt stirbt, und die Felder von
`C` gehen an die frischen Variablen `x̄`.
-/

namespace FCres

set_option linter.unusedSectionVars false
variable [Bolt]

open LSet

variable {P : Program} {Γ : Ctx} {L : Loans} {s : St} {E : Env} {G : Ghost}

/-! ## Umgebungen mit gleichen Werten -/

theorem FrameOk.congrE {E' : Env} (hF : FrameOk P Γ L s E G) (he : ∀ x, E'.get x = E.get x) :
    FrameOk P Γ L s E' G := by
  have hown : ∀ y, OwnTree Γ s E' y = OwnTree Γ s E y := by
    intro y; funext w; simp only [OwnTree, he]
  have hbase : ∀ κ b, BaseReg Γ s E' G κ b = BaseReg Γ s E G κ b := by
    intro κ b; funext w; simp only [BaseReg, he]
  refine ⟨hF.nodup, fun x t z hx => (hF.vars x t z hx).congr (he x) (fun i a _ => target_congr (he _)),
    fun x v hx hv => hF.stale x v hx (by rw [← he]; exact hv), hF.ghost, hF.loans, hF.ancIn,
    fun j κ q hj => by rw [target_congr (he _)]; exact hF.loanOk j κ q hj, ?_, ?_, ?_⟩
  · intro y y' hne; rw [hown, hown]; exact hF.disjOwn y y' hne
  · intro y b; simp only [AnyBase, hown, hbase]; exact hF.disjOB y b
  · intro b b' hne; simp only [AnyBase, hbase]; exact hF.disjMB b b' hne

theorem Step.congrE {Γ' : Ctx} {L' : Loans} {s' : St} {E' E'' : Env} {V : LSet}
    (h : Step P Γ L s E G Γ' L' s' E' V) (he : ∀ x, E''.get x = E'.get x) :
    Step P Γ L s E G Γ' L' s' E'' V where
  frame := h.frame.congrE he
  unch := h.unch
  incl x hx := by
    have : Res Γ' s' E'' G = Res Γ' s' E' G := by funext w; simp only [Res, OwnTree, BaseReg, he]
    rw [this] at hx; exact h.incl x hx
  keep := h.keep
  prot c hc := by rw [target_congr (he _)]; exact h.prot c hc
  envB x κ C hx := by rw [he]; exact h.envB x κ C hx

/-! ## Den Baum einer Variablen lösen -/

section
variable (hWT : WellTyped P)
include hWT

omit hWT in
theorem Step.moveOut (hF : FrameOk P Γ L s E G) {y : Var} {c : CName} (hy : Γ.get y = some (.own c, true))
    (ha : allowed Γ L .mut (.var y) = true) {l : Loc} (hEy : E.get y = some (.own l)) {F : LSet}
    (hO : ObjT P s l c F) :
    Step P Γ L s E G (Γ.set y (.own c, false)) L s (E.set y .bot) F ∧
      Disj F (Occ (Γ.set y (.own c, false)) s (E.set y .bot) G) := by
  have ht : (Ty.own c).storage = true := rfl
  have hg := hF.ghost_ne hy ht
  have hp : ∀ c', Prot L G c' → c'.root ≠ y :=
    fun c' hc => move_prot hF.loans ha (by simp [writable, Ctx.rootTy, hy, Place.root]) hg hc
  have hfr : FrameOk P (Γ.set y (.own c, false)) L s (E.set y .bot) G := by
    refine hF.setVar hy ht hp ⟨.bot, Env.get_set_self _ _ _, Or.inl ⟨rfl, rfl⟩⟩ ?_
    intro l' h; cases h
  have hFy : ∀ w, F w → OwnTree Γ s E y w := fun w hw => ⟨c, true, l, hy, hEy, (hO.foot w).mp hw⟩
  refine ⟨⟨hfr, fun _ _ _ => rfl, ?_, Keep.refl s, fun c' hc => target_set_ne (hp c' hc),
    envB_set hy ht⟩, ?_⟩
  · intro w hw
    rcases hw with hw | hw
    · rcases res_set hy ht hw with ⟨l', h, _⟩ | h
      · cases h
      · exact Or.inl h
    · exact Or.inl (Or.inl ⟨y, hFy w hw⟩)
  · intro w h1 h2
    rcases occ_set hy ht h2 with ⟨l', h, _⟩ | ⟨y', hyx, hy'⟩ | ⟨κ, b, hb⟩
    · cases h
    · exact hF.disjOwn y y' (Ne.symm hyx) w (hFy w h1) hy'
    · exact hF.disjOB y b w (hFy w h1) (by cases κ; exact Or.inl hb; exact Or.inr hb)

end

/-! ## Frische Variablen binden -/

/-- `Step.trans_in`, wenn nur die Borrow-Variablen bleiben. -/
theorem Step.trans_inB {Γ₁ Γ₂ : Ctx} {L₁ L₂ : Loans} {s₁ s₂ : St} {E₁ E₂ : Env} {V₁ V₂ : LSet}
    (h₁ : Step P Γ L s E G Γ₁ L₁ s₁ E₁ V₁)
    (h₂ : StepIn P Γ₁ L₁ s₁ E₁ G V₁ Γ₂ L₂ s₂ E₂ V₂)
    (hL : ∃ Lb, L₁ = L ++ Lb)
    (hB : ∀ x κ C, Γ.get x = some (brw κ C, true) → Γ₁.get x = some (brw κ C, true))
    (hd : Disj V₁ (Occ Γ₁ s₁ E₁ G)) : Step P Γ L s E G Γ₂ L₂ s₂ E₂ V₂ where
  frame := h₂.frame
  unch := by
    intro x hlt hn
    have hfrz : ¬ Res Γ s E G x ∨ Frz L₁ G s₁ E₁ x := by
      by_cases hr0 : Res Γ s E G x
      · have : Frz L G s E x := Classical.byContradiction (fun hc => hn ⟨hr0, hc⟩)
        exact Or.inr (frz_prefix hL (frz_carry h₁.unch h₁.prot this))
      · exact Or.inl hr0
    rw [h₂.unch x (Nat.lt_of_lt_of_le hlt h₁.keep.size) ?_, h₁.unch x hlt hn]
    rintro (⟨hr, hf⟩ | hv)
    · rcases hfrz with hr0 | hfz
      · rcases h₁.incl x (Or.inl hr) with h | h
        · exact hr0 h
        · omega
      · exact hf hfz
    · rcases hfrz with hr0 | hfz
      · rcases h₁.incl x (Or.inr hv) with h | h
        · exact hr0 h
        · omega
      · exact hd x hv (h₁.frame.frz_occ hfz)
  incl := by
    intro x hx
    rcases h₂.incl x hx with h | h | h
    · exact h₁.incl x (Or.inl h)
    · exact h₁.incl x (Or.inr h)
    · exact Or.inr (Nat.le_trans h₁.keep.size h)
  keep := h₁.keep.trans h₂.keep
  prot c hc := by rw [h₂.prot c (prot_prefix hL hc), h₁.prot c hc]
  envB x κ C hxb := by rw [h₂.envB x κ C (hB x κ C hxb), h₁.envB x κ C hxb]


theorem Step.bindOne {Γ₁ : Ctx} {s₁ : St} {E₁ : Env} {V V₁ Vr : LSet} {x : Var} {v : Val} {t : Ty}
    (h₁ : Step P Γ L s E G Γ₁ L s₁ E₁ V)
    (hB : ∀ x κ C, Γ.get x = some (brw κ C, true) → Γ₁.get x = some (brw κ C, true))
    (hv : VT P s₁ v t V₁) (hsub : Sub V₁ V) (hd : Disj V (Occ Γ₁ s₁ E₁ G)) (hx : Γ₁.get x = none)
    (ht : t.storage = true) (hr : Sub Vr V) (hrd : Disj Vr V₁) :
    Step P Γ L s E G ((x, t, true) :: Γ₁) L s₁ (E₁.set x v) Vr ∧
      Disj Vr (Occ ((x, t, true) :: Γ₁) s₁ (E₁.set x v) G) := by
  have hF₁ := h₁.frame
  have hp : ∀ c, Prot L G c → c.root ≠ x := by
    intro c hc h
    have := (hF₁.prot_base hc).1; rw [h, hx] at this; cases this
  have hocc : ∀ w, Occ ((x, t, true) :: Γ₁) s₁ (E₁.set x v) G w → V₁ w ∨ Occ Γ₁ s₁ E₁ G w := by
    rintro w (⟨y, C, z, l, h1, h2, h3⟩ | ⟨κ, b, C, l, h1, hg, h2, h3⟩)
    · by_cases hyx : y = x
      · subst hyx; rw [Env.get_set_self] at h2; cases h2; exact Or.inl (hv.foot rfl h3)
      · rw [Ctx.get_cons_ne _ _ (Ne.symm hyx)] at h1; rw [Env.get_set_ne _ _ hyx] at h2
        exact Or.inr (Or.inl ⟨y, C, z, l, h1, h2, h3⟩)
    · by_cases hbx : b = x
      · subst hbx; rw [Ctx.get_cons_self] at h1; cases h1; cases κ <;> simp [brw, Ty.storage] at ht
      · rw [Ctx.get_cons_ne _ _ (Ne.symm hbx)] at h1; rw [Env.get_set_ne _ _ hbx] at h2
        exact Or.inr (Or.inr ⟨κ, b, C, l, h1, hg, h2, h3⟩)
  refine ⟨h₁.trans_inB ⟨hF₁.push hx ht (hv.varOk x true) ?_, fun _ _ _ => rfl, ?_, Keep.refl _,
    fun c hc => target_set_ne (hp c hc), ?_⟩ ⟨[], by simp⟩ hB hd, ?_⟩
  · intro l' hl w hw h
    exact hd w (hsub w (hv.foot hl hw)) h
  · intro w hw
    rcases hw with hw | hw
    · rcases res_push hx ht hw with ⟨l, hl, hf⟩ | h
      · exact Or.inr (Or.inl (hsub w (hv.foot hl hf)))
      · exact Or.inl h
    · exact Or.inr (Or.inl (hr w hw))
  · intro y κ C hy
    apply Env.get_set_ne
    rintro rfl; rw [hx] at hy; cases hy
  · intro w h1 h2
    rcases hocc w h2 with h | h
    · exact hrd w h1 h
    · exact hd w (hr w h1) h

theorem FT.length_eq {s : St} : ∀ {fs : List (FName × Val)} {ts : List (Ty × FName)} {F : LSet},
    FT P s fs ts F → fs.length = ts.length
  | _, _, _, .nil => rfl
  | _, _, _, .cons _ hf _ => by simp [hf.length_eq]

theorem FT.split {s : St} : ∀ (k : Nat) {fs : List (FName × Val)} {ts : List (Ty × FName)} {F : LSet},
    FT P s fs ts F → ∃ F₁ F₂, Sub F₁ F ∧ Sub F₂ F ∧ Disj F₁ F₂ ∧
      FT P s (fs.take k) (ts.take k) F₁ ∧ FT P s (fs.drop k) (ts.drop k) F₂
  | 0, _, _, _, h => ⟨emp, _, fun _ h => h.elim, fun _ h => h, fun _ h _ => h, .nil, h⟩
  | _ + 1, _, _, _, .nil => ⟨emp, emp, fun _ h => h, fun _ h => h, fun _ h _ => h, .nil, .nil⟩
  | k + 1, _, _, _, .cons (F₁ := A) (F₂ := B) hv hf hd => by
    obtain ⟨F₁, F₂, h1, h2, h3, h4, h5⟩ := FT.split k hf
    refine ⟨uni A F₁, F₂, fun x hx => hx.imp id (h1 x), fun x hx => Or.inr (h2 x hx), ?_,
      .cons hv h4 (fun x ha hb => hd x ha (h1 x hb)), h5⟩
    rintro x (ha | hb) hc
    · exact hd x ha (h2 x hc)
    · exact h3 x hb hc

theorem Step.bindAll (hT : TableOk P) {s₁ : St} : ∀ (xs : List (Ty × Var)) {Γ₁ : Ctx} {E₁ : Env} {V : LSet}
    {fs : List (FName × Val)} {ts : List (Ty × FName)} {F : LSet},
    Step P Γ L s E G Γ₁ L s₁ E₁ V →
    (∀ x κ C, Γ.get x = some (brw κ C, true) → Γ₁.get x = some (brw κ C, true)) →
    FT P s₁ fs ts F → xs.length = fs.length → (ts.zip xs).all (fun e => P.subTy e.1.1 e.2.1) = true →
    (∀ e ∈ xs, e.1.storage = true ∧ Γ₁.get e.2 = none) → (xs.map Prod.snd).Nodup →
    Sub F V → Disj V (Occ Γ₁ s₁ E₁ G) →
    Step P Γ L s E G ((xs.map (fun e => (e.2, e.1, true))).reverse ++ Γ₁) L s₁
      ((xs.zip fs).foldl (fun E' e => E'.set e.1.2 e.2.2) E₁) emp
  | [], _, _, _, _, _, _, h₁, _, _, _, _, _, _, _, _ => by
    simpa using h₁.monoV (fun _ h => h.elim)
  | _ :: _, _, _, _, _, _, _, _, _, .nil, hlen, _, _, _, _, _ => by cases hlen
  | (t, x) :: xs, Γ₁, E₁, V, _, _, _, h₁, hB, .cons (f := f) (v := v) (t := T) (F₁ := A) (F₂ := B) hv hf hd,
      hlen, hsub, hfr, hnd, hFV, hdV => by
    simp only [List.zip_cons_cons, List.all_cons, Bool.and_eq_true] at hsub
    obtain ⟨hst, hx⟩ := hfr (t, x) (List.mem_cons_self ..)
    simp only [List.map_cons, List.nodup_cons] at hnd
    obtain ⟨hxn, hnd'⟩ := hnd
    obtain ⟨h₂, hd₂⟩ := h₁.bindOne hB (hv.sub hT hsub.1) (fun w h => hFV w (Or.inl h)) hdV hx hst
      (fun w h => hFV w (Or.inr h)) (fun w h1 h2 => hd w h2 h1)
    have hB' : ∀ x' κ C, Γ.get x' = some (brw κ C, true) → Ctx.get ((x, t, true) :: Γ₁) x' = some (brw κ C, true) := by
      intro x' κ C h
      have h' := hB x' κ C h
      have hne : x' ≠ x := by rintro rfl; rw [hx] at h'; cases h'
      rw [Ctx.get_cons_ne _ _ (Ne.symm hne)]; exact h'
    have hfr' : ∀ e ∈ xs, e.1.storage = true ∧ Ctx.get ((x, t, true) :: Γ₁) e.2 = none := by
      intro e he
      obtain ⟨h1, h2⟩ := hfr e (List.mem_cons_of_mem _ he)
      have hne : e.2 ≠ x := by
        rintro h; apply hxn; rw [← h]; exact List.mem_map_of_mem he
      exact ⟨h1, by rw [Ctx.get_cons_ne _ _ (Ne.symm hne)]; exact h2⟩
    have := Step.bindAll hT xs h₂ hB' hf (by simpa using hlen) hsub.2 hfr' hnd' (fun _ h => h) hd₂
    simp only [List.map_cons, List.reverse_cons, List.append_assoc, List.singleton_append,
      List.zip_cons_cons, List.foldl_cons]
    exact this

/-! ## Umgebungen nach dem Binden -/

theorem Env.get_set_if (E : Env) (x : Var) (v : Val) (z : Var) :
    (E.set x v).get z = if z = x then some v else E.get z := by
  by_cases h : z = x
  · subst h; rw [Env.get_set_self, if_pos rfl]
  · rw [Env.get_set_ne _ _ h, if_neg h]

theorem foldl_set_congr : ∀ (ps : List ((Ty × Var) × (FName × Val))) {E E' : Env},
    (∀ z, E.get z = E'.get z) →
    ∀ z, (ps.foldl (fun E'' e => E''.set e.1.2 e.2.2) E).get z =
      (ps.foldl (fun E'' e => E''.set e.1.2 e.2.2) E').get z
  | [], _, _, h => h
  | e :: ps, E, E', h => by
    simp only [List.foldl_cons]
    apply foldl_set_congr ps
    intro z; rw [Env.get_set_if, Env.get_set_if, h]

theorem foldl_set_comm : ∀ (ps : List ((Ty × Var) × (FName × Val))) {y : Var} (w : Val),
    (∀ e ∈ ps, e.1.2 ≠ y) → ∀ (E : Env) z,
    (ps.foldl (fun E'' e => E''.set e.1.2 e.2.2) (E.set y w)).get z =
      ((ps.foldl (fun E'' e => E''.set e.1.2 e.2.2) E).set y w).get z
  | [], _, _, _, _, _ => rfl
  | e :: ps, y, w, h, E, z => by
    simp only [List.foldl_cons]
    rw [foldl_set_congr ps (E' := (E.set e.1.2 e.2.2).set y w) (fun z' => by
      rw [Env.get_set_if, Env.get_set_if, Env.get_set_if, Env.get_set_if]
      have := h e (List.mem_cons_self ..)
      by_cases h1 : z' = e.1.2 <;> by_cases h2 : z' = y <;> simp_all)]
    exact foldl_set_comm ps w (fun e' he' => h e' (List.mem_cons_of_mem _ he')) _ z

theorem zip_take_length {α β : Type} : ∀ (xs : List α) (ys : List β), xs.zip ys = xs.zip (ys.take xs.length)
  | [], _ => rfl
  | _ :: _, [] => rfl
  | x :: xs, y :: ys => by simp [zip_take_length xs ys]

section
variable (hWT : WellTyped P)
include hWT

theorem spec_unpack {n : Nat} (ih : AllSpec P n) {ln : Nat} {xs : List (Ty × Var)} {y : Var} {Γ' : Ctx}
    (hty : StmtTy P Γ L (.unpack ln xs y) Γ') (hF : FrameOk P Γ L s E G) :
    (evalS P (n + 1) s E (.unpack ln xs y)).Safe (fun r => Step P Γ L s E G Γ' L r.1 r.2 emp) := by
  have hT := hWT.table
  cases hty with
  | @R_5_25_unpack _ _ _ _ _ c hy ha hdt hlen hkn hsubT hfr hnd =>
  obtain ⟨v, hEy, hv⟩ := hF.vars y _ _ hy
  rcases hv with ⟨_, h⟩ | ⟨l, F, rfl, hO⟩
  · cases h
  have hEnv : envVal E y = .ok (.own l) := by simp [envVal, hEy]
  obtain ⟨cd, fs, hcell, hcd⟩ := hO.cell
  simp only [evalS, Out.bind_def, hEnv, Out.bind, liveCell_ok hcell]
  obtain ⟨hmv, hmd⟩ := Step.moveOut hF hy ha hEy hO
  have hOd : ObjT P s l cd F := hO.retype hcell (Program.sub_refl hT (Program.sub_known hT hcd).1)
  refine Out.Safe.seqB (ih.dtors s l cd fs F (P.dtors cd) hcell hOd
    (fun b hb => Program.dtor_found hb)) ?_
  rintro s₁ ⟨hk1, hu1, F', hO1, hF'⟩
  cases hO1 with
  | @mk _ c1 fs1 _ F₁' hc1 _ _ hf1 hl1 =>
  have hc1d : c1 = cd := by
    rcases hk1.live l cd fs none hcell with h | ⟨fs', k', h⟩ <;> rw [h] at hc1 <;> cases hc1; rfl
  subst hc1d
  simp only [liveCell_ok hc1]
  obtain ⟨ext, hext⟩ := Program.fields_sub hT hcd
  have hk : xs.length ≤ fs1.length := by
    rw [hf1.length_eq, hext, List.length_append, ← hlen]; omega
  rw [if_pos hk]
  obtain ⟨F₁, F₂, hs1, hs2, hd12, hft, hfd⟩ := FT.split xs.length hf1
  refine Out.Safe.seqB (ih.dropAll s₁ _ F₂ hfd.dropList) ?_
  rintro s₂ ⟨hk2, hu2⟩
  have hc2 : s₂.cell l = some (.live c1 fs1 none) := by
    rw [hu2 l (St.cell_lt hc1) (fun h => hl1 (hs2 l h))]; exact hc1
  simp only [liveCell_ok hc2]
  -- das Ergebnis
  have hk3 := keep_kill (l := l) hc2
  have hkeep : Keep s (s₂.setCell l .dead) := (hk1.trans hk2).trans hk3
  have hlF : F l := hO.mem
  have hcells : ∀ w, w < s.heap.size → ¬ F w → (s₂.setCell l .dead).cell w = s.cell w := by
    intro w hlt hn
    have hne : l ≠ w := by rintro rfl; exact hn hlF
    rw [St.cell_setCell_ne hne]
    have hn' : ¬ F₂ w := by
      intro h
      rcases hF' w (Or.inr (hs2 w h)) with h' | h'
      · exact hn h'
      · omega
    rw [hu2 w (Nat.lt_of_lt_of_le hlt hk1.size) hn', hu1 w hlt hn]
  have hFy := hmv.frame
  obtain ⟨hFd, hocc, hres, hprot⟩ := hFy.detach hkeep (fun w hw =>
    hcells w (hFy.occ_lt hw) (fun h => hmd w h hw))
  have hIn : StepIn P (Γ.set y (.own c, false)) L s (E.set y .bot) G F (Γ.set y (.own c, false)) L
      (s₂.setCell l .dead) (E.set y .bot) F₁ := {
    frame := hFd
    unch := fun x hlt hn => hcells x hlt (fun h => hn (Or.inr h))
    incl := by
      rintro x (hr | hr)
      · rw [hres] at hr; exact Or.inl hr
      · rcases hF' x (Or.inr (hs1 x hr)) with h | h
        · exact Or.inr (Or.inl h)
        · exact Or.inr (Or.inr h)
    keep := hkeep
    prot := hprot
    envB := fun _ _ _ _ => rfl }
  have hAB := Step.trans_in hmv hIn ⟨[], by simp⟩
    (Ext.set hy (fun κ C h => by cases κ <;> cases h)) hmd
  have hdF₁ : Disj F₁ (Occ (Γ.set y (.own c, false)) (s₂.setCell l .dead) (E.set y .bot) G) := by
    rw [hocc]
    intro x h1 h2
    rcases hF' x (Or.inr (hs1 x h1)) with h | h
    · exact hmd x h h2
    · exact absurd (hFy.occ_lt h2) (Nat.not_lt.mpr h)
  -- die Felder von C an die Variablen
  have hft3 : FT P (s₂.setCell l .dead) (fs1.take xs.length) ((P.fields c1).take xs.length) F₁ := by
    refine hft.frame (fun w hw => ?_)
    have hne : l ≠ w := by rintro rfl; exact hl1 (hs1 l hw)
    rw [St.cell_setCell_ne hne]
    exact hu2 w (by
      obtain ⟨c', fs', h⟩ := hf1.live w (hs1 w hw)
      exact St.cell_lt h) (fun h => hd12 w hw h)
  rw [hext, List.take_left' hlen] at hft3
  have hB : ∀ x κ C, Γ.get x = some (brw κ C, true) →
      (Γ.set y (.own c, false)).get x = some (brw κ C, true) := by
    intro x κ C h
    have hne : x ≠ y := by rintro rfl; rw [hy] at h; cases κ <;> cases h
    rw [Ctx.get_set_ne _ _ hne]; exact h
  have hfr' : ∀ e ∈ xs, e.1.storage = true ∧ (Γ.set y (.own c, false)).get e.2 = none := by
    intro e he
    have := List.all_eq_true.mp hfr e he
    simp only [Bool.and_eq_true] at this
    obtain ⟨h1, h2⟩ := this
    have h0 : Γ.get e.2 = none := by simpa [Ctx.fresh] using h2
    have hne : e.2 ≠ y := by rintro h; rw [h, hy] at h0; cases h0
    exact ⟨h1, by rw [Ctx.get_set_ne _ _ hne]; exact h0⟩
  have hlen' : xs.length = (fs1.take xs.length).length := by simp; omega
  have hfin := Step.bindAll hT xs hAB hB hft3 hlen' hsubT hfr' hnd (fun _ h => h) hdF₁
  refine hfin.congrE (fun z => ?_)
  rw [zip_take_length xs fs1]
  refine (foldl_set_comm _ .bot (fun e he h => ?_) E z).symm
  have hm := (List.of_mem_zip he).1
  have := (hfr' e.1 hm).2
  rw [h, Ctx.get_set_self (by simp [hy])] at this; cases this

end

end FCres
