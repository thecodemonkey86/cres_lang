import FCres.Proof.Call

/-!
# Stufe B, der Aufruf

`SpecCall`: Der Empfänger wird gesperrt (als Loan), die Argumente ausgewertet, der Rahmen der
aufgerufenen Methode gebaut und ihr Rumpf ausgeführt. Im Rahmen des Aufrufers ändern sich nur
die Teilbäume unter den `mut`-Argumenten (Löcher) und die übergebenen Werte.
-/

namespace FCres

set_option linter.unusedSectionVars false
variable [Bolt]

open LSet

variable {P : Program} {Γ : Ctx} {L : Loans} {s : St} {E : Env} {G : Ghost}

theorem ArgVals.length_eq {s : St} {E : Env} {G : Ghost} : ∀ {Ts : List Ty} {vs : List Val} {Lb : Loans}
    {W : LSet}, ArgVals P s E G Ts vs Lb W → vs.length = Ts.length
  | _, _, _, _, .nil => rfl
  | _, _, _, _, .val _ _ r => by simp [r.length_eq]
  | _, _, _, _, .brw _ _ _ r => by simp [r.length_eq]

theorem paramCtx_params (ps : List (Ty × Var)) :
    paramCtx (ps.map Prod.snd) (ps.map Prod.fst) = ps.map (fun e => (e.2, e.1, true)) := by
  induction ps with
  | nil => rfl
  | cons e ps ih => simp only [List.map_cons]; rw [paramCtx_cons, ih]

theorem target_app {s : St} {E : Env} {c : Place} {l o : Loc} (ht : target s E c = .ok l)
    (hsh : ∀ l, E.get c.root ≠ some (.sh l)) {π : List FName} (hr : Reach s l π o) :
    target s E (c.app π) = .ok o := by
  obtain ⟨lb, hrv, hreach⟩ := reach_of_target ht hsh
  apply target_of_rootVal (by rw [Place.root_app]; exact hrv)
  rw [Place.path_app]; exact hreach.append hr

section
variable (hWT : WellTyped P) (hNS : NoShare P)
include hWT hNS

theorem spec_call_succ {n : Nat} (ih : AllSpec P n) : SpecCall P (n + 1) := by
  intro Γ L p m as τ c mt Γ' L'' s E G hp hc hm ha hw has hns hF
  have hT := hWT.table
  have hR : Overrides P := fun k hk => (hWT.classes k hk).R_5_22_override
  simp only [evalCall, Out.bind_def]
  obtain ⟨l, hres, cd, fs, hcell, hcd⟩ := hF.resolve hT hp hc
  obtain ⟨ht, htc, _⟩ := hres
  simp only [Out.bind, ht, liveCell_ok hcell]
  obtain ⟨mt', k, hm', hsig, hkc, hmem⟩ := dispatch hT hR cd c mt hm hcd
  simp only [hm']
  have hmode : mt'.mode = mt.mode := congrArg (fun x => x.2.2) hsig
  have hpar : mt'.params.map Prod.fst = mt.params.map Prod.fst := congrArg (fun x => x.2.1) hsig
  have hretT : mt'.ret = mt.ret := congrArg Prod.fst hsig
  rw [hF.lockPl_ok]
  simp only [Out.bind]
  have hF₁ := hF.addLoan ha hw hp.root_some htc
  refine Out.Safe.seqB (ih.a _ _ _ _ _ _ _ _ _ has hns hF₁) ?_
  rintro ⟨vs, s₂, E₁, hs⟩ ⟨Lb, W, hL'', hhs, hav, hWd, hstA⟩
  simp only at hhs hav hWd hstA ⊢
  subst hhs
  have hF₂ := hstA.frame
  have hlt : ∀ y j b, G y = some (j, b) → j < L.length := hF.ghost_lt
  -- die Methode
  have hkP : k ∈ P.classes := Program.chain_mem_classes hT hkc
  have hmo := (hWT.classes k hkP).methods mt' hmem
  obtain ⟨hbn, hrn⟩ := hNS.methods k hkP mt' hmem
  have hnames : mt'.namesOk := by cases hmo <;> assumption
  have hlenv : mt'.params.length = vs.length := by
    rw [hav.length_eq, ← hpar, List.length_map]
  rw [if_pos hlenv]
  -- das Ziel des Empfängers bleibt
  have hpL : (L ++ [(mt.mode, p)])[L.length]? = some (mt.mode, p) := by simp
  have hpL'' : L''[L.length]? = some (mt.mode, p) := by
    rw [hL'', List.getElem?_append_left (by simp)]; exact hpL
  have ht₂ : target s₂ E₁ (canon G p) = .ok l := by
    rw [hstA.prot _ (Or.inl ⟨L.length, mt.mode, p, hpL, rfl⟩)]; exact htc
  have hfl := hF₂.flight_disj (L0 := L.length) hlt
  -- die Parameter
  have hLb : ∀ i (h : i < Lb.length), L''[L.length + 1 + i]? = some Lb[i] := by
    intro i h
    rw [hL'', List.getElem?_append_right (by simp)]
    simp only [List.length_append, List.length_singleton]
    rw [show L.length + 1 + i - (L.length + 1) = i by omega]
    exact List.getElem?_eq_getElem h
  obtain ⟨hnd1, hnd⟩ := List.nodup_cons.mp hnames
  have hlenN : (mt'.params.map Prod.snd).length = (mt.params.map Prod.fst).length := by
    rw [← hpar]; simp
  obtain ⟨hFp, hownp, hbasep, hrootp⟩ := ArgVals.callee hT hF₂ hWd hfl (L.length + 1) hav
    (Nat.le_succ _) hLb (fun _ h => h) _ hlenN hnd
  rw [← hpar, paramCtx_params] at hFp hownp hbasep hrootp
  -- der Empfänger im neuen Rahmen
  have hxg : Ctx.get (mt'.params.map (fun e => (e.2, e.1, true))) thisVar = none := by
    rw [← paramCtx_params]; exact paramCtx_get_none hnd1
  have hxe : Env.get ((mt'.params.map Prod.snd).zip vs) thisVar = none := zip_get_none hnd1
  have hFeq : ((thisVar, Val.ref l) :: (mt'.params.map Prod.snd).zip vs) =
      Env.set ((mt'.params.map Prod.snd).zip vs) thisVar (.ref l) := by rw [Env.set_fresh hxe]
  have hΓeq : mt'.ctx0 k.name = (thisVar, FCres.brw mt'.mode k.name, true) ::
      mt'.params.map (fun e => (e.2, e.1, true)) := rfl
  obtain ⟨hocc, Co, Fo, hOo⟩ := hF₂.loanFoot hpL'' ht₂
  have hcell₂ : ∃ fs₂, s₂.cell l = some (.live cd fs₂ none) := by
    obtain ⟨c₂, fs₂, h₂, _⟩ := hOo.cell
    rcases hstA.keep.live l cd fs none hcell with hd | ⟨fs₃, k₃, h₃⟩
    · rw [hd] at h₂; cases h₂
    · rw [h₃] at h₂; cases h₂; exact ⟨_, h₃⟩
  obtain ⟨fs₂, hc₂⟩ := hcell₂
  have hOk : ObjT P s₂ l k.name Fo := hOo.retype hc₂ (Program.sub_of_chain hkc)
  have hFp0 : FrameOk P (mt'.ctx0 k.name) [] s₂
      (Env.set ((mt'.params.map Prod.snd).zip vs) thisVar (.ref l)) G0 := by
    rw [hΓeq]
    refine hFp.pushNone hxg ?_ ?_
    · have hR : RefOk P s₂ (Env.set ((mt'.params.map Prod.snd).zip vs) thisVar (.ref l)) G0 thisVar k.name :=
        ⟨l, Env.get_set_self _ _ _, by simp only [G0]; exact ⟨Fo, hOk⟩⟩
      cases mt'.mode <;> exact ⟨rfl, hR⟩
    · intro w hw
      have hl : Foot s₂ l w := by
        obtain ⟨lb, hr, hf⟩ := hw
        rcases hr with hr | hr <;> rw [Env.get_set_self] at hr <;> cases hr
        exact hf
      refine ⟨fun y hy => hWd w (hownp y w hy) (hocc w hl), fun b hb => ?_, fun hnr b hb => ?_⟩
      · obtain ⟨j, q', o', hjm', hj, ho, hf⟩ := hbasep _ b w hb
        exact hfl L.length j mt.mode .mut p q' l o' (Nat.le_refl _) (Nat.le_of_succ_le hjm')
          (Nat.ne_of_lt hjm') hpL'' hj (Or.inr rfl) ht₂ ho w hl hf
      · obtain ⟨j, q', o', hjm', hj, ho, hf⟩ := hbasep _ b w hb
        have hk : mt.mode = .mut := by
          rw [← hmode]; cases h : mt'.mode
          · rw [h] at hnr; exact absurd rfl (hnr k.name)
          · rfl
        exact hfl L.length j mt.mode .ro p q' l o' (Nat.le_refl _) (Nat.le_of_succ_le hjm')
          (Nat.ne_of_lt hjm') hpL'' hj (Or.inl hk) ht₂ ho w hl hf
  rw [hFeq]
  refine spec_body hWT ih hmo hbn hrn hFp0 (fun v s₅ => Out.ok (v, s₅, E₁, [], [])) ?_
  intro v s₅ bo
  obtain ⟨Fp, hFp⟩ : ∃ Fp, Fp = Env.set ((mt'.params.map Prod.snd).zip vs) thisVar (.ref l) := ⟨_, rfl⟩
  obtain ⟨Γ₀, hΓ₀⟩ : ∃ Γ₀, Γ₀ = mt'.ctx0 k.name := ⟨_, rfl⟩
  rw [← hFp, ← hΓ₀] at bo
  -- die Basen des Rumpfs und ihre Loans
  have hroot4 : ∀ (κ : Kind) (b : Var) (C : CName) (l' : Loc), Γ₀.get b = some (FCres.brw κ C, true) →
      Fp.get b = some (.ref l') → ∃ j q, L.length ≤ j ∧ L''[j]? = some (κ, q) ∧
        target s₂ E₁ (canon G q) = .ok l' := by
    intro κ b C l' hb hl'
    rw [hΓ₀, hΓeq] at hb
    by_cases hbx : b = thisVar
    · subst hbx
      rw [Ctx.get_cons_self] at hb
      rw [hFp, Env.get_set_self] at hl'; cases hl'
      have hκ : κ = mt'.mode := by
        cases h : mt'.mode <;> rw [h] at hb <;> cases κ <;> simp [FCres.brw] at hb <;> rfl
      subst hκ
      exact ⟨L.length, p, Nat.le_refl _, by rw [hmode]; exact hpL'', ht₂⟩
    · rw [Ctx.get_cons_ne _ _ (Ne.symm hbx)] at hb
      rw [hFp, Env.get_set_ne _ _ hbx] at hl'
      obtain ⟨j, q, hj, h1, h2⟩ := hrootp κ b C l' hb hl'
      exact ⟨j, q, Nat.le_of_succ_le hj, h1, h2⟩
  let H : Loc → Prop := fun h => ∃ b C, Γ₀.get b = some (FCres.brw .mut C, true) ∧ Fp.get b = some (.ref h)
  have hRes0 : ∀ x, Res Γ₀ s₂ Fp G0 x → W x ∨ ∃ h, H h ∧ Foot s₂ h x := by
    rintro x (⟨y, C, z, l', hy, hl', hf⟩ | ⟨b, C, l', hb, _, hl', hf⟩)
    · left
      by_cases hyx : y = thisVar
      · subst hyx
        rw [hΓ₀, hΓeq, Ctx.get_cons_self] at hy
        cases h : mt'.mode <;> rw [h] at hy <;> simp [FCres.brw] at hy
      · have : OwnTree Γ₀ s₂ Fp y x := ⟨C, z, l', hy, hl', hf⟩
        rw [hΓ₀, hΓeq, hFp, ownTree_cons_ne hyx] at this
        exact hownp y x this
    · exact Or.inr ⟨l', ⟨b, C, hb, hl'⟩, hf⟩
  have hHloan : ∀ h, H h → ∃ j q, L.length ≤ j ∧ L''[j]? = some (.mut, q) ∧
      target s₂ E₁ (canon G q) = .ok h := by
    rintro h ⟨b, C, hb, hl'⟩; exact hroot4 .mut b C h hb hl'
  -- ein Loch liegt im Bereich des Aufrufers, den er ändern darf
  have hHmod : ∀ h, H h → ∀ x, Foot s₂ h x → Mod Γ' L'' s₂ E₁ G x := by
    intro h hH x hx
    obtain ⟨j, q, hj0, hj, hq⟩ := hHloan h hH
    obtain ⟨lb, hr, hreach⟩ := reach_of_target hq (fun l => hF₂.no_sh _ l)
    exact ⟨hF₂.writer_res (hF₂.writer_loan hj hq) ⟨lb, hr, Foot.trans ⟨_, hreach⟩ hx⟩,
      hF₂.hole_not_frz hlt hj0 hj hq hx⟩
  have hHocc : ∀ x, Occ Γ' s₂ E₁ G x → ¬ W x := fun x h1 h2 => hWd x h2 h1
  have hH : Holes P Γ' L'' s₂ E₁ G s₅ H (fun h => Foot s₅ h) := {
    keep := bo.keep
    writer := by
      intro h hH
      obtain ⟨j, q, _, hj, hq⟩ := hHloan h hH
      obtain ⟨lb, hr, hreach⟩ := reach_of_target hq (fun l => hF₂.no_sh _ l)
      exact ⟨_, hF₂.writer_loan hj hq, lb, hr, _, hreach⟩
    unch := by
      intro w hw hn
      refine bo.unch w (hF₂.occ_lt hw) (fun hr => ?_)
      rcases hRes0 w hr with h | ⟨h, hH, hf⟩
      · exact hHocc w hw h
      · exact hn h hH hf
    tree := by
      rintro h ⟨b, C', hb, hl'⟩ C F hO
      have hO5 := (bo.base .mut b C' h hb hl').1
      obtain ⟨c₂, fs₂, hc₂, hsub₂⟩ := hO.cell
      obtain ⟨c₅, fs₅, hc₅, _⟩ := hO5.cell
      rcases bo.keep.live h c₂ fs₂ none hc₂ with hd | ⟨fs₃, k₃, h₃⟩
      · rw [hd] at hc₅; cases hc₅
      · rw [h₃] at hc₅; cases hc₅
        exact hO5.retype h₃ hsub₂
    disjK := by
      rintro h ⟨b, C', hb, hl'⟩ x hx hocc'
      rcases (bo.base .mut b C' h hb hl').2 rfl x hx with hr | hr
      · rcases hRes0 x hr with h' | h'
        · exact absurd h' (hHocc x hocc')
        · exact h'
      · exact absurd (hF₂.occ_lt hocc') (Nat.not_lt.mpr hr)
    disjR := by
      rintro h h' ⟨b, C, hb, hl⟩ ⟨b', C', hb', hl'⟩ hne
      have hbb : b ≠ b' := by
        rintro rfl; rw [hl] at hl'; cases hl'; exact hne rfl
      exact bo.disj b b' C C' h h' hbb hb hb' hl hl'
    nest := by
      intro h h' hH hH' hne hf
      obtain ⟨j, q, hj0, hj, hq⟩ := hHloan h hH
      obtain ⟨j', q', hj0', hj', hq'⟩ := hHloan h' hH'
      have hjj : j ≠ j' := by
        rintro rfl; rw [hj] at hj'; cases hj'; rw [hq] at hq'; cases hq'; exact hne rfl
      exact hfl j j' .mut .mut q q' h h' hj0 hj0' hjj hj hj' (Or.inl rfl) hq hq' h' hf
        (Foot.self (hf.elim fun _ r => r.live_end))
    prot := by
      intro c o hc ho h hH hf
      obtain ⟨j, q, hj0, hj, hq⟩ := hHloan h hH
      exact hF₂.hole_prot hlt hj0 hj hq hc ho hf }
  -- der Schritt im Rahmen des Aufrufers
  have hincl : ∀ x, (Res Γ₀ s₂ Fp G0 x ∨ s₂.heap.size ≤ x) → Res Γ' s₂ E₁ G x ∨ W x ∨ s₂.heap.size ≤ x := by
    rintro x (hr | hr)
    · rcases hRes0 x hr with h | ⟨h, hH, hf⟩
      · exact Or.inr (Or.inl h)
      · exact Or.inl (hHmod h hH x hf).1
    · exact Or.inr (Or.inr hr)
  have hstep : ∀ Vr : LSet, (∀ x, Vr x → Res Γ₀ s₂ Fp G0 x ∨ s₂.heap.size ≤ x) →
      Step P Γ (L ++ [(mt.mode, p)]) s E G Γ' L'' s₅ E₁ Vr := by
    intro Vr hVr
    have hIn : StepIn P Γ' L'' s₂ E₁ G W Γ' L'' s₅ E₁ Vr := {
      frame := hH.frame hF₂
      unch := bo.unch.mono (fun x hr => by
        rcases hRes0 x hr with h | ⟨h, hH, hf⟩
        · exact Or.inr h
        · exact Or.inl (hHmod h hH x hf))
      incl := by
        rintro x (hr | hr)
        · rcases hH.res hF₂ hr with ⟨h1, _⟩ | ⟨h, ⟨b, C, hb, hl'⟩, hf⟩
          · exact Or.inl h1
          · exact hincl x ((bo.base .mut b C h hb hl').2 rfl x hf)
        · exact hincl x (hVr x hr)
      keep := bo.keep
      prot := fun c hc => hH.prot_tgt hF₂ hc
      envB := fun _ _ _ _ => rfl }
    exact Step.trans_in hstA hIn ⟨Lb, hL''⟩ has.ext hWd
  have hstep' : ∀ Vr : LSet, (∀ x, Vr x → Res Γ₀ s₂ Fp G0 x ∨ s₂.heap.size ≤ x) →
      Step P Γ L s E G Γ' (L ++ [(mt.mode, p)]) s₅ E₁ Vr := by
    intro Vr hVr
    have h := hstep Vr hVr
    rw [hL''] at h
    exact (h.dropL hF₁).unLoan
  have htgt : target s₅ E₁ (canon G p) = target s E (canon G p) := by
    rw [hH.prot_tgt hF₂ (Or.inl ⟨L.length, mt.mode, p, hpL'', rfl⟩), ht₂, htc]
  have hthisF : Fp.get thisVar = some (.ref l) := by rw [hFp, Env.get_set_self]
  refine ⟨rfl, rfl, ?_⟩
  by_cases hsto : mt.ret.storage = true
  · obtain ⟨V, hV, hVr, hVd⟩ := bo.val (by rw [hretT]; exact hsto)
    refine ⟨V, hstep' V hVr, htgt, fun _ => ⟨by rw [← hretT]; exact hV, ?_⟩, fun k0 c0 h => ?_⟩
    · intro x h1 h2
      rcases hH.occ hF₂ h2 with ⟨ho, hn⟩ | ⟨h, ⟨b, C, hb, hl'⟩, hf⟩
      · rcases hVr x h1 with hr | hr
        · rcases hRes0 x hr with h | ⟨h, hH, hf⟩
          · exact hHocc x ho h
          · exact hn h hH hf
        · exact absurd (hF₂.occ_lt ho) (Nat.not_lt.mpr hr)
      · exact hVd b C h hb hl' x h1 hf
    · rw [storage_brwKind hsto] at h; cases h
  · refine ⟨emp, hstep' emp (fun x h => h.elim), htgt, fun h => absurd h hsto, ?_⟩
    intro k0 c0 hk0
    obtain ⟨l0, lr, π, hl0, hv, hreach, hcl, hkm⟩ := bo.brw k0 c0 (by rw [hretT]; exact hk0)
    rw [hthisF] at hl0; cases hl0
    refine ⟨rfl, lr, π, hv, ?_, hcl, fun h => by rw [← hmode]; exact hkm h⟩
    have ht5 : target s₅ E₁ (canon G p) = .ok l := by rw [htgt]; exact htc
    exact target_app ht5 (fun l => (hH.frame hF₂).no_sh _ l) hreach

end

end FCres
