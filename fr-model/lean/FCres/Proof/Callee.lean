import FCres.Proof.Borrow

/-!
# Stufe C, der Rahmen eines Aufrufs

Der Rahmen der aufgerufenen Methode hat keine Loans und keinen Geist: `this` und die
Borrow-Parameter sind Basen, die Wertparameter halten Bäume. Er entsteht Variable für Variable
aus den Werten der Argumente; die Bereiche sind getrennt, weil die Loans der laufenden Argumente
paarweise unvergleichbar sind, wenn einer `mut` ist. Ein Loan über einer `shared`-Wurzel hält
die Sperre seiner Zelle; sein Ziel liegt im Bereich dieser Zelle.
-/

namespace FCres

set_option linter.unusedSectionVars false
variable [Bolt]

open LSet

variable {P : Program} {Γ : Ctx} {L : Loans} {s : St} {E : Env} {G : Ghost}

def G0 : Ghost := fun _ => none

theorem LoanStruct.empty (Γ : Ctx) : LoanStruct Γ [] G0 where
  hold y i a h := by simp [G0] at h
  base y i a h := by simp [G0] at h
  inj y y' i a a' h := by simp [G0] at h
  mutW j q h := by simp at h
  roots j κ q h := by simp at h
  pair i j κi qi κj qj hij h := by simp at h

theorem FrameOk.empty (s : St) : FrameOk P [] [] s [] G0 :=
  ⟨List.nodup_nil, fun x t z h => by simp [Ctx.get_nil] at h, fun x v _ h => by simp [Env.get] at h,
    fun x e h => by simp [G0] at h,
    LoanStruct.empty [], fun y i a h => by simp [G0] at h, fun j κ q h => by simp at h,
    fun y y' _ w h => by obtain ⟨_, _, _, h, _⟩ := h; simp [Ctx.get_nil] at h,
    fun y b w h => by obtain ⟨_, _, _, h, _⟩ := h; simp [Ctx.get_nil] at h,
    fun b b' _ w h => by obtain ⟨_, _, h, _⟩ := h; simp [Ctx.get_nil] at h⟩

theorem Env.set_fresh {E : Env} {x : Var} (h : E.get x = none) (v : Val) : E.set x v = (x, v) :: E := by
  unfold Env.set
  have : E.any (fun e => e.1 == x) = false := by
    cases ha : E.any (fun e => e.1 == x)
    · rfl
    · obtain ⟨e, he, hx⟩ := List.any_eq_true.mp ha
      exfalso
      unfold Env.get at h
      cases hf : E.find? (fun e => e.1 == x) with
      | none => exact (List.find?_eq_none.mp hf) e he hx
      | some e' => rw [hf] at h; cases h
  rw [this]; rfl

/-- Eine frische Variable in einem Rahmen ohne Loans und Geist. -/
theorem FrameOk.pushNone (hF : FrameOk P Γ [] s E G0) {x : Var} {t : Ty} {v : Val}
    (hx : Γ.get x = none) (hv : VarOk P s (E.set x v) G0 x t true)
    (hd : ∀ w, VFoot s (E.set x v) x w → (∀ y, ¬ OwnTree Γ s E y w) ∧
      (∀ b, ¬ BaseReg Γ s E G0 .mut b w) ∧ ((∀ C, t ≠ .ref C) → ∀ b, ¬ BaseReg Γ s E G0 .ro b w)) :
    FrameOk P ((x, t, true) :: Γ) [] s (E.set x v) G0 := by
  have hΓ : ∀ y, y ≠ x → Ctx.get ((x, t, true) :: Γ) y = Γ.get y := fun y h => Ctx.get_cons_ne _ _ (Ne.symm h)
  have hE : ∀ y, y ≠ x → (E.set x v).get y = E.get y := fun y h => Env.get_set_ne _ _ h
  have hown : ∀ y, y ≠ x → OwnTree ((x, t, true) :: Γ) s (E.set x v) y = OwnTree Γ s E y := by
    intro y hy; funext w; simp only [OwnTree, hΓ y hy, hE y hy]
  have hbase : ∀ κ b, b ≠ x → BaseReg ((x, t, true) :: Γ) s (E.set x v) G0 κ b = BaseReg Γ s E G0 κ b := by
    intro κ b hb; funext w; simp only [BaseReg, hΓ b hb, hE b hb]
  have hownx : ∀ w, OwnTree ((x, t, true) :: Γ) s (E.set x v) x w → VFoot s (E.set x v) x w ∧ ∃ C, t = .own C := by
    rintro w ⟨C, z, l, h1, h2, h3⟩
    rw [Ctx.get_cons_self] at h1; cases h1
    exact ⟨⟨l, Or.inl h2, h3⟩, C, rfl⟩
  have hbasex : ∀ κ w, BaseReg ((x, t, true) :: Γ) s (E.set x v) G0 κ x w →
      VFoot s (E.set x v) x w ∧ ∃ C, t = brw κ C := by
    rintro κ w ⟨C, l, h1, _, h2, h3⟩
    rw [Ctx.get_cons_self] at h1; cases h1
    exact ⟨⟨l, Or.inr h2, h3⟩, C, rfl⟩
  refine ⟨?_, ?_, ?_, fun y e h => by simp [G0] at h, LoanStruct.empty _,
    fun y i a h => by simp [G0] at h, fun j κ q h => by simp at h, ?_, ?_, ?_⟩
  · simp only [List.map_cons, List.nodup_cons]
    refine ⟨fun h => ?_, hF.nodup⟩
    have := (Ctx.get_isSome_iff Γ x).mpr h; rw [hx] at this; cases this
  · intro y t' z hy
    by_cases hyx : y = x
    · subst hyx; rw [Ctx.get_cons_self] at hy; cases hy; exact hv
    · rw [hΓ y hyx] at hy
      exact (hF.vars y t' z hy).congr (hE y hyx) (fun i a h => by simp [G0] at h)
  · intro y w hy hw
    have hyx : y ≠ x := by rintro rfl; rw [Ctx.get_cons_self] at hy; cases hy
    rw [hΓ y hyx] at hy; rw [hE y hyx] at hw
    exact hF.stale y w hy hw
  · intro y y' hne w h1 h2
    by_cases hyx : y = x
    · subst hyx
      have hy' : y' ≠ y := Ne.symm hne
      rw [hown y' hy'] at h2
      exact (hd w (hownx w h1).1).1 y' h2
    · by_cases hyx' : y' = x
      · subst hyx'
        rw [hown y hyx] at h1
        exact (hd w (hownx w h2).1).1 y h1
      · rw [hown y hyx] at h1; rw [hown y' hyx'] at h2
        exact hF.disjOwn y y' hne w h1 h2
  · intro y b w h1 h2
    by_cases hyx : y = x
    · subst hyx
      obtain ⟨hv1, C, rfl⟩ := hownx w h1
      by_cases hbx : b = y
      · subst hbx
        rcases h2 with h2 | h2
        · obtain ⟨_, C', h⟩ := hbasex _ w h2; cases h
        · obtain ⟨_, C', h⟩ := hbasex _ w h2; cases h
      · rcases h2 with h2 | h2
        · rw [hbase _ b hbx] at h2
          exact (hd w hv1).2.2 (fun C h => by cases h) b h2
        · rw [hbase _ b hbx] at h2
          exact (hd w hv1).2.1 b h2
    · rw [hown y hyx] at h1
      by_cases hbx : b = x
      · subst hbx
        rcases h2 with h2 | h2
        · exact (hd w (hbasex _ w h2).1).1 y h1
        · exact (hd w (hbasex _ w h2).1).1 y h1
      · have : AnyBase Γ s E G0 b w := by
          rcases h2 with h2 | h2
          · rw [hbase _ b hbx] at h2; exact Or.inl h2
          · rw [hbase _ b hbx] at h2; exact Or.inr h2
        exact hF.disjOB y b w h1 this
  · intro b b' hne w h1 h2
    by_cases hbx : b = x
    · subst hbx
      obtain ⟨hv1, C, hC⟩ := hbasex _ w h1
      have hb' : b' ≠ b := Ne.symm hne
      rcases h2 with h2 | h2
      · rw [hbase _ b' hb'] at h2
        exact (hd w hv1).2.2 (fun C' h => by rw [hC] at h; cases h) b' h2
      · rw [hbase _ b' hb'] at h2
        exact (hd w hv1).2.1 b' h2
    · rw [hbase _ b hbx] at h1
      by_cases hbx' : b' = x
      · subst hbx'
        rcases h2 with h2 | h2
        · exact (hd w (hbasex _ w h2).1).2.1 b h1
        · exact (hd w (hbasex _ w h2).1).2.1 b h1
      · have : AnyBase Γ s E G0 b' w := by
          rcases h2 with h2 | h2
          · rw [hbase _ b' hbx'] at h2; exact Or.inl h2
          · rw [hbase _ b' hbx'] at h2; exact Or.inr h2
        exact hF.disjMB b b' hne w h1 this

theorem ownTree_cons_ne {x y : Var} {e : Ty × Bool} {v : Val} (h : y ≠ x) :
    OwnTree ((x, e) :: Γ) s (E.set x v) y = OwnTree Γ s E y := by
  funext w; simp only [OwnTree, Ctx.get_cons_ne _ _ (Ne.symm h), Env.get_set_ne _ _ h]

theorem baseReg_cons_ne {x b : Var} {e : Ty × Bool} {v : Val} {κ : Kind} (h : b ≠ x) :
    BaseReg ((x, e) :: Γ) s (E.set x v) G κ b = BaseReg Γ s E G κ b := by
  funext w; simp only [BaseReg, Ctx.get_cons_ne _ _ (Ne.symm h), Env.get_set_ne _ _ h]

/-! ## Der Parameterrahmen aus den Argumentwerten -/

def paramCtx (names : List Var) (Ts : List Ty) : Ctx := (names.zip Ts).map (fun e => (e.1, e.2, true))

theorem paramCtx_cons (x : Var) (names : List Var) (T : Ty) (Ts : List Ty) :
    paramCtx (x :: names) (T :: Ts) = (x, T, true) :: paramCtx names Ts := rfl

theorem paramCtx_get_none {names : List Var} {Ts : List Ty} {x : Var} (h : x ∉ names) :
    (paramCtx names Ts).get x = none := by
  cases h' : (paramCtx names Ts).get x with
  | none => rfl
  | some e =>
    exfalso; apply h
    have := (Ctx.get_isSome_iff _ x).mp (by rw [h']; rfl)
    rw [paramCtx, List.map_map, List.mem_map] at this
    obtain ⟨e', he', hx⟩ := this
    simp only [Function.comp] at hx
    rw [← hx]; exact (List.of_mem_zip he').1

theorem zip_get_none {names : List Var} {vs : List Val} {x : Var} (h : x ∉ names) :
    Env.get (names.zip vs) x = none := by
  unfold Env.get
  rw [List.find?_eq_none.mpr]
  · rfl
  · intro e he hx
    apply h
    have := (List.of_mem_zip he).1
    simp at hx; rw [← hx]; exact this

section
variable {Γc : Ctx} {L'' : Loans} {s₂ : St} {E₁ : Env} (hT : TableOk P)
  (hFc : FrameOk P Γc L'' s₂ E₁ G) {Z : Loc → Bool} {Tz : Loc → Nat} {Hz : List Held}
  (hHz : HeapOk P s₂ Z Tz (locksOf L'' E₁ ++ Hz)) {Wtot : LSet} (hW : Disj Wtot (Occ Γc s₂ E₁ G))
  (hWF : Disj Wtot (Foreign s₂ Z)) {L0 : Nat}
  (hfl : ∀ (j j' : Nat) (κ κ' : Kind) (q q' : Place) (o o' : Loc), L0 ≤ j → L0 ≤ j' → j ≠ j' →
    L''[j]? = some (κ, q) → L''[j']? = some (κ', q') → (κ = .mut ∨ κ' = .mut) →
    target s₂ E₁ (canon G q) = .ok o → target s₂ E₁ (canon G q') = .ok o' →
    Disj (Foot s₂ o) (Foot s₂ o'))
include hT hFc hHz hW hWF hfl

omit hT hW hWF hfl in
/-- Das Ziel eines Loans liegt mit seinem Bereich im Rahmen des Aufrufers oder im gesperrten
Bereich seiner `shared`-Wurzel. -/
theorem FrameOk.loanFoot {j : Nat} {κ : Kind} {q : Place} (hj : L''[j]? = some (κ, q)) {o : Loc}
    (ho : target s₂ E₁ (canon G q) = .ok o) :
    (∀ w, Foot s₂ o w → Occ Γc s₂ E₁ G w ∨ Regs s₂ Z w) ∧ ∃ C F, ObjT P s₂ o C F := by
  obtain ⟨hin, hg, _⟩ := hFc.prot_base (Or.inl ⟨j, κ, q, hj, rfl⟩)
  obtain ⟨lb, hr, hreach⟩ := reach_of_targetS ho
  rcases hr with hr | hr
  · obtain ⟨CB, FB, hO⟩ := hFc.root_tree hin hg hr
    obtain ⟨C, F, hOo, _⟩ := hO.subtree hreach
    exact ⟨fun w hw => Or.inl ((hFc.occ_iff s₂ w).mpr ⟨_, hin, hg, lb, hr, Foot.trans ⟨_, hreach⟩ hw⟩),
      C, F, hOo⟩
  · obtain ⟨κ', hκ, _⟩ := hFc.loans.loan_locked hj hr
    have ha := hHz.held _ (List.mem_append_left _ hκ)
    obtain ⟨c, fs, k, FB, _, hO⟩ := hHz.tree lb ha
    obtain ⟨C, F, hOo, _⟩ := hO.subtree hreach
    exact ⟨fun w hw => Or.inr ⟨lb, ha, Foot.trans ⟨_, hreach⟩ hw⟩, C, F, hOo⟩

theorem ArgVals.callee : ∀ {Ts : List Ty} {vs : List Val} {Lb : Loans} {W : LSet} (m : Nat),
    ArgVals P s₂ E₁ G Ts vs Lb W → L0 ≤ m → (∀ i (h : i < Lb.length), L''[m + i]? = some Lb[i]) →
    Sub W Wtot → ∀ (names : List Var), names.length = Ts.length → names.Nodup →
    FrameOk P (paramCtx names Ts) [] s₂ (names.zip vs) G0 ∧
    (∀ y w, OwnTree (paramCtx names Ts) s₂ (names.zip vs) y w → W w) ∧
    (∀ κ b w, BaseReg (paramCtx names Ts) s₂ (names.zip vs) G0 κ b w →
      ∃ j q o, m ≤ j ∧ L''[j]? = some (κ, q) ∧ target s₂ E₁ (canon G q) = .ok o ∧ Foot s₂ o w) ∧
    (∀ (κ : Kind) (b : Var) (C : CName) (l : Loc), (paramCtx names Ts).get b = some (FCres.brw κ C, true) →
      Env.get (names.zip vs) b = some (.ref l) →
      ∃ j q, m ≤ j ∧ L''[j]? = some (κ, q) ∧ target s₂ E₁ (canon G q) = .ok l)
  | _, _, _, _, m, .nil, _, _, _, names, hlen, _ => by
    cases names with
    | cons _ _ => cases hlen
    | nil =>
      refine ⟨FrameOk.empty s₂, ?_, ?_, ?_⟩
      · rintro y w ⟨_, _, _, h, _⟩; cases h
      · rintro κ b w ⟨_, _, h, _⟩; cases h
      · intro κ b C l h; exact absurd h (by simp [paramCtx, Ctx.get_nil])
  | _, _, _, _, m, .val (T := T) (v := v) (Ts := Ts) (vs := vs) (V := V) (W := W) hv hd rest, hm, hLb, hsub,
      names, hlen, hnd => by
    cases names with
    | nil => cases hlen
    | cons x names =>
    simp only [List.length_cons, Nat.add_right_cancel_iff] at hlen
    obtain ⟨hxn, hnd'⟩ := List.nodup_cons.mp hnd
    obtain ⟨hF', hown', hbase', hroot'⟩ := rest.callee m hm hLb (fun w h => hsub w (Or.inr h)) names hlen hnd'
    have hxg : (paramCtx names Ts).get x = none := paramCtx_get_none hxn
    have hxe : Env.get (names.zip vs) x = none := zip_get_none hxn
    have heq : (x :: names).zip (v :: vs) = Env.set (names.zip vs) x v := by
      rw [Env.set_fresh hxe]; rfl
    rw [paramCtx_cons, heq]
    have hVfoot : ∀ w, VFoot s₂ (Env.set (names.zip vs) x v) x w → V w := by
      rintro w ⟨lb, hr, hf⟩
      rcases hr with hr | hr <;> rw [Env.get_set_self] at hr <;> cases hr
      · exact hv.foot rfl hf
      · cases hv
    refine ⟨hF'.pushNone hxg (hv.varOk x true) ?_, ?_, ?_, ?_⟩
    · intro w hw
      have hVw := hVfoot w hw
      refine ⟨fun y hy => hd w hVw (hown' y w hy), fun b hb => ?_, fun _ b hb => ?_⟩
      · obtain ⟨j, q, o, _, hj, ho, hf⟩ := hbase' _ b w hb
        exact ((hFc.loanFoot hHz hj ho).1 w hf).elim (hW w (hsub w (Or.inl hVw)))
          (fun h => hWF w (hsub w (Or.inl hVw)) (Or.inl h))
      · obtain ⟨j, q, o, _, hj, ho, hf⟩ := hbase' _ b w hb
        exact ((hFc.loanFoot hHz hj ho).1 w hf).elim (hW w (hsub w (Or.inl hVw)))
          (fun h => hWF w (hsub w (Or.inl hVw)) (Or.inl h))
    · intro y w hy
      by_cases hyx : y = x
      · subst hyx
        obtain ⟨C, z, l, h1, h2, h3⟩ := hy
        exact Or.inl (hVfoot w ⟨l, Or.inl h2, h3⟩)
      · rw [ownTree_cons_ne hyx] at hy; exact Or.inr (hown' y w hy)
    · intro κ b w hb
      by_cases hbx : b = x
      · subst hbx
        obtain ⟨C, l, h1, _, h2, h3⟩ := hb
        rw [Ctx.get_cons_self] at h1
        cases hv <;> cases κ <;> simp [FCres.brw] at h1
      · rw [baseReg_cons_ne hbx] at hb; exact hbase' κ b w hb
    · intro κ b C l hb he
      by_cases hbx : b = x
      · subst hbx
        rw [Ctx.get_cons_self] at hb; cases hb
        cases κ <;> cases hv
      · rw [Ctx.get_cons_ne _ _ (Ne.symm hbx)] at hb; rw [Env.get_set_ne _ _ hbx] at he
        exact hroot' κ b C l hb he
  | _, _, _, _, m, .brw (T := T) (k := k) (c := c) (q := q) (l := l) (Ts := Ts) (vs := vs) (Lb := Lb)
      hsubT ht hcell rest, hm, hLb, hsub, names, hlen, hnd => by
    cases names with
    | nil => cases hlen
    | cons x names =>
    simp only [List.length_cons, Nat.add_right_cancel_iff] at hlen
    obtain ⟨hxn, hnd'⟩ := List.nodup_cons.mp hnd
    have hjm : L''[m]? = some (k, q) := by
      have h := hLb 0 (by simp); simp only [Nat.add_zero, List.getElem_cons_zero] at h; exact h
    obtain ⟨hF', hown', hbase', hroot'⟩ := rest.callee (m + 1) (Nat.le_succ_of_le hm)
      (fun i h => by have := hLb (i + 1) (by simp; omega); simpa [Nat.add_assoc, Nat.add_comm 1] using this)
      hsub names hlen hnd'
    have hxg : (paramCtx names Ts).get x = none := paramCtx_get_none hxn
    have hxe : Env.get (names.zip vs) x = none := zip_get_none hxn
    have heq : (x :: names).zip (Val.ref l :: vs) = Env.set (names.zip vs) x (.ref l) := by
      rw [Env.set_fresh hxe]; rfl
    rw [paramCtx_cons, heq]
    -- der Typ des Parameters
    obtain ⟨c', hTc, hcc⟩ : ∃ c', T = FCres.brw k c' ∧ P.sub c c' = true := by
      cases k <;> cases T <;> simp [FCres.brw, Program.subTy] at hsubT <;> exact ⟨_, rfl, hsubT⟩
    subst hTc
    obtain ⟨hocc, Co, Fo, hOo⟩ := hFc.loanFoot hHz hjm ht
    obtain ⟨cd, fs, kk, hc, hcd⟩ := hcell
    have hO' : ObjT P s₂ l c' Fo := hOo.retype hc (Program.sub_trans hT hcd hcc)
    have hVfoot : ∀ w, VFoot s₂ (Env.set (names.zip vs) x (.ref l)) x w → Foot s₂ l w := by
      rintro w ⟨lb, hr, hf⟩
      rcases hr with hr | hr <;> rw [Env.get_set_self] at hr <;> cases hr
      exact hf
    have hRef : RefOk P s₂ (Env.set (names.zip vs) x (.ref l)) G0 x c' :=
      ⟨l, Env.get_set_self _ _ _, by simp only [G0]; exact ⟨Fo, hO'⟩⟩
    refine ⟨hF'.pushNone hxg (by cases k <;> exact ⟨rfl, hRef⟩) ?_, ?_, ?_, ?_⟩
    · intro w hw
      have hl := hVfoot w hw
      refine ⟨fun y hy => ((hocc w hl).elim (hW w (hsub w (hown' y w hy)))
        (fun h => hWF w (hsub w (hown' y w hy)) (Or.inl h))), fun b hb => ?_, fun hnr b hb => ?_⟩
      · obtain ⟨j, q', o', hjm', hj, ho, hf⟩ := hbase' _ b w hb
        exact hfl m j k .mut q q' l o' hm (Nat.le_trans hm (Nat.le_of_succ_le hjm'))
          (Nat.ne_of_lt hjm') hjm hj (Or.inr rfl) ht ho w hl hf
      · obtain ⟨j, q', o', hjm', hj, ho, hf⟩ := hbase' _ b w hb
        have hk : k = .mut := by cases k; exact absurd rfl (hnr c'); rfl
        exact hfl m j k .ro q q' l o' hm (Nat.le_trans hm (Nat.le_of_succ_le hjm'))
          (Nat.ne_of_lt hjm') hjm hj (Or.inl hk) ht ho w hl hf
    · intro y w hy
      by_cases hyx : y = x
      · subst hyx
        obtain ⟨C, z, l', h1, _⟩ := hy
        rw [Ctx.get_cons_self] at h1; cases k <;> simp [FCres.brw] at h1
      · rw [ownTree_cons_ne hyx] at hy; exact hown' y w hy
    · intro κ b w hb
      by_cases hbx : b = x
      · subst hbx
        obtain ⟨C, l', h1, _, h2, h3⟩ := hb
        rw [Ctx.get_cons_self] at h1
        rw [Env.get_set_self] at h2; cases h2
        have hκ : κ = k := by cases k <;> cases κ <;> simp [FCres.brw] at h1 <;> rfl
        subst hκ
        exact ⟨m, q, l, Nat.le_refl _, hjm, ht, h3⟩
      · rw [baseReg_cons_ne hbx] at hb
        obtain ⟨j, q', o', hjm', hj, ho, hf⟩ := hbase' κ b w hb
        exact ⟨j, q', o', Nat.le_of_succ_le hjm', hj, ho, hf⟩
    · intro κ b C l' hb he
      by_cases hbx : b = x
      · subst hbx
        rw [Ctx.get_cons_self] at hb
        rw [Env.get_set_self] at he; cases he
        have hκ : κ = k := by cases k <;> cases κ <;> simp [FCres.brw] at hb <;> rfl
        subst hκ
        exact ⟨m, q, Nat.le_refl _, hjm, ht⟩
      · rw [Ctx.get_cons_ne _ _ (Ne.symm hbx)] at hb; rw [Env.get_set_ne _ _ hbx] at he
        obtain ⟨j, q', hjm', hj, ho⟩ := hroot' κ b C l' hb he
        exact ⟨j, q', Nat.le_of_succ_le hjm', hj, ho⟩

end

end FCres
