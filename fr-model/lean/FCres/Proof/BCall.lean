import FCres.Proof.CallSpec

/-!
# Stufe C, `upgrade` und `borrow x = p.m(…)`

Der Borrow-Aufruf ist ein Aufruf, dessen Ergebnis wie bei `borrow` an `x` gebunden wird, mit dem
Loan des Empfängers als Halter. Die Sperren der Argumente enden mit dem Aufruf, die des
Empfängers mit dem Block.
-/

namespace FCres

set_option linter.unusedSectionVars false
variable [Bolt]

open LSet

variable {P : Program} {Γ : Ctx} {L : Loans} {s : St} {E : Env} {G : Ghost} {o : Outer}

section
variable (hWT : WellTyped P)
include hWT

omit hWT in
theorem weaker_joinB' {Γ Γ₁ Γ₂ : Ctx} (hF : FrameOk P Γ L s E G)
    (hb₁ : ∀ y κ C, Γ.get y = some (FCres.brw κ C, true) → Γ₁.avail y = true) :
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
      simp [h2, hb₁ x κ C hx]

omit hWT in
/-- Nach `upgrade` mit Erfolg: der Rahmen ohne `x`. -/
theorem weaker_join_up {Γ Γ₁ Γ₂ : Ctx} {x : Var} {e₀ : Ty × Bool} (hF : FrameOk P Γ L s E G)
    (hx : Γ.get x = none) (hb₂ : ∀ y κ C, Γ.get y = some (FCres.brw κ C, true) → Γ₂.avail y = true) :
    Weaker (Γ.restrict (Ctx.restrict ((x, e₀) :: Γ) Γ₁)) (Γ.join Γ₁ Γ₂) := by
  have hav : ∀ y, (Γ.get y).isSome → (Ctx.restrict ((x, e₀) :: Γ) Γ₁).avail y = Γ₁.avail y := by
    intro y hy
    have hne : x ≠ y := by rintro rfl; rw [hx] at hy; cases hy
    obtain ⟨⟨t, z⟩, h⟩ := Option.isSome_iff_exists.mp hy
    unfold Ctx.avail
    rw [Ctx.get_restrict, Ctx.get_cons_ne _ _ hne, h]
    rfl
  refine ⟨by rw [Ctx.join_keys, Ctx.restrict_keys], fun y t z' h => ?_, fun y κ C h => ?_⟩
  · rw [Ctx.get_join] at h
    cases hy : Γ.get y with
    | none => rw [hy] at h; cases h
    | some e =>
      rw [hy] at h; simp at h
      obtain ⟨rfl, rfl⟩ := h
      refine ⟨(Ctx.restrict ((x, e₀) :: Γ) Γ₁).avail y, by rw [Ctx.get_restrict, hy]; rfl, fun h => ?_⟩
      rw [hav y (by simp [hy])]
      simp at h; exact h.1
  · rw [Ctx.get_restrict] at h
    cases hy : Γ.get y with
    | none => rw [hy] at h; cases h
    | some e =>
      rw [hy] at h; simp at h
      obtain ⟨t, z⟩ := e
      obtain ⟨h1, h2⟩ := h; simp at h1; subst h1
      have hz := hF.brw_avail y κ C z hy; subst hz
      rw [hav y (by simp [hy])] at h2
      rw [Ctx.get_join, hy]
      simp [h2, hb₂ y κ C hy]

/-- `upgrade x = p { b₁ } else { b₂ }`: Lebt das Ziel mit `rc > 0`, zählt `x` mit, bis der Block
endet; sonst läuft `b₂`. -/
theorem spec_upgrade {n : Nat} (ih : AllSpec P n) {ln : Nat} {x : Var} {p : Place} {b₁ b₂ : Block}
    {Γ' : Ctx} (hty : StmtTy P Γ L (.upgrade ln x p b₁ b₂) Γ')
    (hns : ShOkE (Stmt.upgrade ln x p b₁ b₂).noSh) (hF : FrameOk P Γ L s E G)
    (hC : FrameC Γ L s E G o) (hH : HeapC P L s E o (fun _ => 0)) :
    (evalS P (n + 1) s E (.upgrade ln x p b₁ b₂)).Safe (SPost P Γ L s E G o Γ') := by
  cases hty with
  | @R_5_18_upgrade _ _ _ _ _ _ _ c₀ Γ₁ Γ₂ hp _ hx hb₁ hb₂ =>
  have hns' := hns
  simp only [Stmt.noSh] at hns'
  obtain ⟨hn1, hn2⟩ := ShOkE.and hns'
  have hT := hWT.table
  have hHs : HeapOk P s o.Z _ (locksOf L E ++ o.H) := hH
  have hx' : Γ.get x = none := by simpa [Ctx.fresh] using hx
  have hav₁ := hb₁.ext.availB_cons hx
  obtain ⟨v, hv, l, rfl, hs⟩ := hF.readVal hT hH.shOk hp
  have helse : (evalB P n s E b₂).Safe (SPost P Γ L s E G o (Γ.join Γ₁ Γ₂)) :=
    (ih.b _ _ _ _ _ _ _ _ hb₂ hn2 hF hC hH).mono
      (fun r h => ⟨h.1.weaken (weaker_joinB' hF hav₁), h.2⟩)
  simp only [evalS, Out.bind_def]
  refine Out.Safe.seqB (readPl_cases hHs (fun l => by omega) p (Q := fun w => w = .wk l)
    (by rw [hv]; exact Out.Safe.ok rfl)) ?_
  rintro w rfl
  have hs0 := hs
  rcases hs with ⟨c, fs, ⟨rc, b⟩, hcl, _⟩ | hd
  · simp only [hcl]
    split
    · rename_i hrc
      obtain ⟨r, rfl⟩ : ∃ r, rc = r + 1 := ⟨rc - 1, by omega⟩
      have hz : o.Z l = false := by
        cases h : o.Z l with
        | false => rfl
        | true =>
          obtain ⟨⟨c', fs', k', hc', hk'⟩, _⟩ := hHs.zomb l h
          rw [hcl] at hc'; cases hc'
          have := hk' _ rfl; simp at this
      obtain ⟨hsim, hact, hk⟩ := rc_sim (r' := r + 1) (b' := b) hcl
      obtain ⟨hstep0, _⟩ := Step.ofSim hF hC hsim (hact o.Z) hk
      have hH₁ : HeapC P L (s.setCell l (.live c fs (some ⟨r + 1 + 1, b⟩))) E o
          (fun m => shc m (.sh l)) := by
        refine hHs.setRc hcl hz (fun m hm => ?_) ?_ (fun _ => by omega) (fun _ _ _ => by omega)
        · simp [shc, Ne.symm hm]
        · have hc0 := hHs.count l
          dsimp only at hc0 ⊢
          simp only [shc, if_true]
          by_cases h0 : 0 < cnt s o.Z l + (o.X l + cntE E l + 0)
          · obtain ⟨_, c', fs', rc', b', hc', hle⟩ := hc0 h0
            rw [hcl] at hc'; cases hc'
            omega
          · omega
      have hbn := hstep0.bindNew (Ext.refl Γ) hH₁ (t := .shared c₀) (.sh (hs0.keep hk))
        (fun _ h _ => h) (fun _ h _ => h) hx' rfl
      refine Out.Safe.seqB (ih.b _ _ _ _ _ _ _ _ hb₁ hn1 hbn.1.frame hbn.1.frameC hbn.2) ?_
      rintro ⟨s₂, E₂⟩ ⟨hst1, hH₂⟩
      have hext0 : Ext Γ ((x, .shared c₀, true) :: Γ) [x] := (Ext.refl Γ).cons hx rfl
      have hall := (Step.trans hbn.1 hst1 ⟨[], by simp⟩ hext0).monoV (V' := emp) (fun _ h => h.elim)
      have hext : Ext Γ (Ctx.restrict ((x, .shared c₀, true) :: Γ) Γ₁) [x] := by
        simpa using hext0.trans (ext_restrict hb₁.ext.availB)
      have hd := drop_decls ih hext hF hall hH₂
      rw [List.reverse_singleton] at hd
      refine Out.Safe.seqB hd ?_
      rintro ⟨s₃, E₃⟩ h
      exact Out.Safe.ok ⟨h.1.weaken (weaker_join_up hF hx' hb₂.ext.availB), h.2⟩
    · exact helse
  · simp only [hd]; exact helse

theorem spec_bcall {n : Nat} (ih : AllSpec P n) {ln : Nat} {x : Var} {p : Place} {m : MName}
    {as : Args} {b : Block} {Γ' : Ctx}
    (hty : StmtTy P Γ L (.bcall ln x p m as b) Γ')
    (hns : ShOkE (Stmt.bcall ln x p m as b).noSh) (hF : FrameOk P Γ L s E G) (hC : FrameC Γ L s E G o)
    (hH : HeapC P L s E o (fun _ => 0)) :
    (evalS P (n + 1) s E (.bcall ln x p m as b)).Safe (SPost P Γ L s E G o Γ') := by
  cases hty with
  | @R_5_24_bcall _ _ _ _ _ _ _ _ τ c mt k c' Γ₁ L' Γ'' hp hc hm hbk ha hw has hx hb =>
  obtain ⟨hns1, hns2⟩ := ShOkE.and hns
  simp only [evalS, Out.bind_def]
  refine Out.Safe.seqB (ih.call _ _ _ _ _ _ _ _ _ _ _ _ _ _ hp hc hm ha hw has hns1 hF hC hH) ?_
  rintro ⟨v, s₁, E₁, h₀, hs⟩ ⟨Lb, hL', hh0, hhs, hlr, V, hst, hH₁, htgt, hret⟩
  simp only at hh0 hhs hlr hst hH₁ htgt hret ⊢
  obtain ⟨rfl, l, π, rfl, ht, hcell, hkm⟩ := hret.2 k c' hbk
  subst hh0; subst hhs
  simp only [Out.bind]
  have hx' : Γ₁.get x = none := by simpa [Ctx.fresh] using hx
  have hlt : ∀ y j b, G y = some (j, b) → j < L.length := hF.ghost_lt
  have hpL : (L ++ [(mt.mode, p)])[L.length]? = some (mt.mode, p) := by simp
  -- die Sperren der Argumente enden mit dem Aufruf
  have hH₁' : HeapC P (L ++ [(mt.mode, p)] ++ Lb) s₁ E₁ o (fun _ => 0) := by
    show HeapOk P s₁ o.Z _ _
    exact hH₁.congr_T (fun m => by simp [shc])
  refine Out.Safe.seqB (unlock_endS (E₀ := E₁) hst.frame hst.frameC hH₁' rfl) ?_
  rintro s₂ ⟨hu, hH₂, hsim⟩
  have ht₂ : target s₂ E₁ ((canon G p).app π) = .ok l := target_same ht (fun _ _ w _ => hsim w)
  obtain ⟨cd, fs, sk, hc1, hsub⟩ := hcell
  have hs2 := hsim l
  rw [hc1] at hs2
  obtain ⟨k', hc2, _⟩ := Sim.lv hs2
  have hFb := hu.frame.pushBorrow hx' (κy := k) (C := c') (π := π) hpL hlt hkm ht₂ ⟨cd, fs, k', hc2, hsub⟩
  have hCb : FrameC ((x, brw k c', true) :: Γ₁) (L ++ [(mt.mode, p)]) s₂ (E₁.set x (.ref l))
      (G.upd x (L.length, (canon G p).app π)) o := hu.frameC.pushBorrow
  have hlitx : ∀ (j : Nat) (κ : Kind) (q : Place), (L ++ [(mt.mode, p)])[j]? = some (κ, q) → q.root ≠ x := by
    intro j κ q hj h
    have := hu.frame.loans.roots j κ q hj
    rw [h, hx'] at this; cases this
  have hHb : HeapC P (L ++ [(mt.mode, p)]) s₂ (E₁.set x (.ref l)) o (fun _ => 0) := by
    show HeapOk P s₂ o.Z _ (locksOf (L ++ [(mt.mode, p)]) (E₁.set x (.ref l)) ++ o.H)
    rw [locksOf_congr (fun j κ q hj => Env.get_set_ne _ _ (hlitx j κ q hj))]
    refine HeapOk.congr_T hH₂ (fun m => ?_)
    have h1 := cntE_set hu.frameC.envNd x (.ref l) m
    have h0 : shc m ((E₁.get x).getD .bot) = 0 := by
      cases he : E₁.get x with
      | none => rfl
      | some w =>
        have := hu.frame.stale x w hx' he
        cases w <;> simp [Val.weak, shc] at this ⊢
    rw [h0] at h1
    simp only [shc] at h1 ⊢
    omega
  refine Out.Safe.seqB (ih.b _ _ _ _ _ _ _ _ hb hns2 hFb hCb hHb) ?_
  rintro ⟨s₃, E₃⟩ ⟨hsb, hH₃⟩
  have hFL₁ : FrameOk P Γ₁ L s₁ E₁ G := hst.frame.dropLoans hlt
  have hFL : FrameOk P Γ₁ L s₂ E₁ G := hu.frame.dropLoans hlt
  have hroot : (Γ₁.get p.root).isSome := by
    obtain ⟨⟨t, z⟩, h⟩ := Option.isSome_iff_exists.mp hp.root_some
    obtain ⟨z', h'⟩ := has.ext.old _ t z h
    simp [h']
  have hpop := hsb.popBorrow hFL hx' hroot
  have hroot3 : E₃.get p.root = E₁.get p.root := by
    rw [hsb.lroots L.length _ p hpL, Env.get_set_ne _ _ (hlitx L.length _ p hpL)]
  refine Out.Safe.seqB (unlock_end (E₀ := E₁) hpop.frame hpop.frameC hH₃ (locksOf_congr (fun j κ q hj => by
    cases j with
    | zero => simp at hj; obtain ⟨_, rfl⟩ := hj; exact hroot3
    | succ j => simp at hj))) ?_
  rintro s₄ ⟨hst4, hH₄⟩
  have h1 := hst.dropL hF
  have hu' := hu.unLoan.dropL hFL₁
  have h23 := Step.trans hpop hst4 ⟨[], by simp⟩ (ext_restrict (hb.ext.availB_cons hx))
  have h0 := Step.trans hu' h23 ⟨[], by simp⟩ (Ext.refl Γ₁)
  exact ⟨(Step.trans h1 h0 ⟨[], by simp⟩ has.ext).monoV (fun _ h => h.elim), hH₄⟩

end

end FCres
