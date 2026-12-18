import FCres.Proof.Call

/-!
# Stufe C, der Aufruf

`SpecCall`: Der Empfänger wird gesperrt (als Loan), die Argumente ausgewertet, der Rahmen der
aufgerufenen Methode gebaut und ihr Rumpf ausgeführt. Der Rahmen der aufgerufenen Methode sieht
die `sh`-Werte und Sperren des Aufrufers als äußeren Anteil (`Outer.callee`). Im Rahmen des
Aufrufers ändern sich nur die Teilbäume unter den `mut`-Argumenten (Löcher), die übergebenen
Werte und die ungesperrten Bereiche.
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
    {π : List FName} (hr : Reach s l π o) : target s E (c.app π) = .ok o := by
  obtain ⟨lb, hrv, hreach⟩ := reach_of_targetS ht
  apply target_of_rootValS (by rw [Place.root_app]; exact hrv)
  rw [Place.path_app]; exact hreach.append hr

/-- Der äußere Anteil der aufgerufenen Methode: die Sperren und `sh`-Werte des Aufrufers kommen
hinzu; Basen in gesperrten Bereichen sind die, deren Bereich einen Bereich trifft. -/
def Outer.callee (o : Outer) (s : St) (E : Env) (L : Loans) : Outer :=
  ⟨o.Z, fun l => o.X l + cntE E l, locksOf L E ++ o.H, fun h => ¬ Disj (Foot s h) (Foreign s o.Z)⟩

theorem cntE_callee {l : Loc} {names : List Var} {vs : List Val} (h : names.length = vs.length) (m : Loc) :
    cntE ((thisVar, .ref l) :: names.zip vs) m = lcnt m vs := by
  have : (names.zip vs).map Prod.snd = vs := List.map_snd_zip (by omega)
  simp only [cntE, List.map_cons, this, lcnt, shc]
  omega

/-- Eine schreibende Sperre in `A` schließt jede Sperre desselben Objekts in `B` aus. -/
theorem HeapOk.mut_excl {s : St} {Z : Loc → Bool} {T : Loc → Nat} {A B : List Held}
    (hH : HeapOk P s Z T (A ++ B)) {l : Loc} (hA : (l, Kind.mut) ∈ A) {κ : Kind} (hB : (l, κ) ∈ B) :
    False := by
  obtain ⟨_, c, fs, r, b, hc⟩ := hH.held _ (List.mem_append_left _ hA)
  have hag := hH.agree _ c fs (r + 1) b hc
  obtain ⟨h1, h2⟩ := agree_mut_only hag (List.mem_append_left _ hA)
  have h3 := wcnt_pos_of_mut hA
  have h4 := cnt_pos_of_mem hB
  simp only [rcnt_append, wcnt_append] at h1 h2
  omega

/-- Das Ziel eines Loans: getrennt von allen Bereichen oder in einem gesperrten Bereich. -/
theorem FrameOk.loan_region {o : Outer} (hF : FrameOk P Γ L s E G) (hC : FrameC Γ L s E G o)
    {W : Loc → Nat} (hH : HeapC P L s E o W) {j : Nat} {κ : Kind} {q : Place}
    (hj : L[j]? = some (κ, q)) {h : Loc} (ho : target s E (canon G q) = .ok h) :
    Disj (Foot s h) (Foreign s o.Z) ∨ ∃ m κ', Active s o.Z m ∧ Foot s m h ∧
      (m, κ') ∈ locksOf L E ++ o.H ∧ (κ = .mut → κ' = .mut) := by
  have hHs : HeapOk P s o.Z _ (locksOf L E ++ o.H) := hH
  obtain ⟨hin, hg⟩ := hF.canon_base (hF.loans.roots j κ q hj)
  obtain ⟨lb, hr, hreach⟩ := reach_of_targetS ho
  have hsub : ∀ x, Foot s h x → Foot s lb x := fun x hx => Foot.trans ⟨_, hreach⟩ hx
  rcases hr with hr | hr
  · obtain ⟨⟨t, z⟩, hty⟩ := Option.isSome_iff_exists.mp hin
    have hv := hF.vars _ t z hty
    cases t with
    | int =>
      obtain ⟨v, h3, h4⟩ := hv
      rcases hr with hr | hr <;> rw [hr] at h3 <;> cases h3 <;>
        rcases h4 with ⟨h4, _⟩ | ⟨_, h4⟩ <;> cases h4
    | own C =>
      obtain ⟨v, h1, h2⟩ := hv
      rcases hr with hr | hr
      · exact Or.inl (fun x hx hf => hC.own _ C z lb hty hr x (hsub x hx) hf)
      · rw [hr] at h1; cases h1
        rcases h2 with ⟨h, _⟩ | ⟨_, _, h, _⟩ <;> cases h
    | ref C =>
      obtain ⟨rfl, l', h1, _⟩ := hv
      rcases hr with hr | hr
      · rw [hr] at h1; cases h1
      rcases hC.base _ .ro C true lb hg hty hr with hd | ⟨m, κ', ha, hm, hin', _⟩
      · exact Or.inl (fun x hx hf => hd x (hsub x hx) hf)
      · refine Or.inr ⟨m, κ', ha, Foot.trans hm ⟨_, hreach⟩, List.mem_append_right _ hin', fun hκ => ?_⟩
        subst hκ
        have hwc := hF.loans.writable_canon (L.length + 1) q (hF.loans.bound q) (hF.loans.mutW j q hj)
        simp [writable, Ctx.rootTy, hty] at hwc
    | mutb C =>
      obtain ⟨rfl, l', h1, _⟩ := hv
      rcases hr with hr | hr
      · rw [hr] at h1; cases h1
      rcases hC.base _ .mut C true lb hg hty hr with hd | ⟨m, κ', ha, hm, hin', hk⟩
      · exact Or.inl (fun x hx hf => hd x (hsub x hx) hf)
      · exact Or.inr ⟨m, κ', ha, Foot.trans hm ⟨_, hreach⟩, List.mem_append_right _ hin',
          fun _ => hk rfl⟩
    | shared C =>
      obtain ⟨v, h3, h4⟩ := hv
      rcases hr with hr | hr <;> rw [hr] at h3 <;> cases h3 <;>
        rcases h4 with ⟨h4, _⟩ | ⟨_, h4, _⟩ <;> cases h4
    | weak C =>
      obtain ⟨v, h3, h4⟩ := hv
      rcases hr with hr | hr <;> rw [hr] at h3 <;> cases h3 <;>
        rcases h4 with ⟨h4, _⟩ | ⟨_, h4, _⟩ <;> cases h4
  · right
    obtain ⟨κ₁, hκ₁, hm₁⟩ := hF.loans.loan_locked hj hr
    exact ⟨lb, κ₁, hHs.held _ (List.mem_append_left _ hκ₁), ⟨_, hreach⟩,
      List.mem_append_left _ hκ₁, hm₁⟩

section
variable (hWT : WellTyped P) (hNS : Bolt.allowed ∨ NoShare P)
include hWT hNS

theorem spec_call_succ {n : Nat} (ih : AllSpec P n) : SpecCall P (n + 1) := by
  intro Γ L p m as τ c mt Γ' L'' s E G o hp hc hm ha hw has hns hF hC hH
  have hT := hWT.table
  have hR : Overrides P := fun k hk => (hWT.classes k hk).R_5_22_override
  simp only [evalCall, Out.bind_def]
  obtain ⟨l, hres, cd, fs, sk, hcell, hcd⟩ := hF.resolve hT (HeapC.shOk hH) hp hc
  obtain ⟨ht, htc, _⟩ := hres
  simp only [Out.bind, ht, liveCell_ok hcell]
  obtain ⟨mt', k, hm', hsig, hkc, hmem⟩ := dispatch hT hR cd c mt hm hcd
  simp only [hm']
  have hmode : mt'.mode = mt.mode := congrArg (fun x => x.2.2) hsig
  have hpar : mt'.params.map Prod.fst = mt.params.map Prod.fst := congrArg (fun x => x.2.1) hsig
  have hretT : mt'.ret = mt.ret := congrArg Prod.fst hsig
  rw [hmode]
  refine Out.Safe.seqB (lock_stepS hF hC hH p mt.mode) ?_
  rintro ⟨s₁, h₀⟩ ⟨hst0, hH₁, hl0, hsim0⟩
  simp only at hst0 hH₁ hl0 hsim0 ⊢
  have htc₁ : target s₁ E (canon G p) = .ok l := target_same htc (fun _ _ w _ => hsim0 w)
  have hF₁ := hst0.frame.addLoan ha hw hp.root_some htc₁
  refine Out.Safe.seqB (ih.a _ _ _ _ _ _ _ _ _ _ has hns hF₁ (hst0.frameC.reL _) hH₁) ?_
  rintro ⟨vs, s₂, E₁, hs⟩ ⟨Lb, W, hL'', hhs, hav, hWd, hWF, hstA, hH₂⟩
  simp only at hhs hav hWd hWF hstA hH₂ ⊢
  have hF₂ := hstA.frame
  have hC₂ := hstA.frameC
  have hHs₂ : HeapOk P s₂ o.Z (fun l => o.X l + cntE E₁ l + lcnt l vs) (locksOf L'' E₁ ++ o.H) := hH₂
  have hlt : ∀ y j b, G y = some (j, b) → j < L.length := hF.ghost_lt
  -- die Methode
  have hkP : k ∈ P.classes := Program.chain_mem_classes hT hkc
  have hmo := (hWT.classes k hkP).methods mt' hmem
  have hbn : ShOkE mt'.body.noSh := hNS.elim Or.inl (fun h => Or.inr (h.methods k hkP mt' hmem).1)
  have hrn : ShOkE mt'.retE.noSh := hNS.elim Or.inl (fun h => Or.inr (h.methods k hkP mt' hmem).2)
  have hnames : mt'.namesOk := by cases hmo <;> assumption
  have hlenv : mt'.params.length = vs.length := by
    rw [hav.length_eq, ← hpar, List.length_map]
  rw [if_pos hlenv]
  -- das Ziel des Empfängers bleibt
  have hpL : (L ++ [(mt.mode, p)])[L.length]? = some (mt.mode, p) := by simp
  have hpL'' : L''[L.length]? = some (mt.mode, p) := by
    rw [hL'', List.getElem?_append_left (by simp)]; exact hpL
  have ht₂ : target s₂ E₁ (canon G p) = .ok l := by
    rw [hstA.prot _ (Or.inl ⟨L.length, mt.mode, p, hpL, rfl⟩)]; exact htc₁
  have hfl := hF₂.flight_disj (L0 := L.length) hC₂ hH₂ hlt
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
  obtain ⟨hFp, hownp, hbasep, hrootp⟩ := ArgVals.callee hT hF₂ hHs₂ hWd hWF hfl (L.length + 1) hav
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
  obtain ⟨hocc, Co, Fo, hOo⟩ := hF₂.loanFoot hHs₂ hpL'' ht₂
  obtain ⟨c₂, fs₂, k₂, hc₂, _⟩ := hOo.cell
  have hcl₂ : c₂ = cd := by
    rcases (hst0.keep.trans hstA.keep).live l cd fs sk hcell with hd | ⟨fs₃, k₃, h₃⟩
    · rw [hd] at hc₂; cases hc₂
    · rw [h₃] at hc₂; cases hc₂; rfl
  subst hcl₂
  have hOk : ObjT P s₂ l k.name Fo := hOo.retype hc₂ (Program.sub_of_chain hkc)
  obtain ⟨Fp, hFp_def⟩ : ∃ Fp, Fp = Env.set ((mt'.params.map Prod.snd).zip vs) thisVar (.ref l) :=
    ⟨_, rfl⟩
  obtain ⟨Γ₀, hΓ₀⟩ : ∃ Γ₀, Γ₀ = mt'.ctx0 k.name := ⟨_, rfl⟩
  have hFp0 : FrameOk P Γ₀ [] s₂ Fp G0 := by
    rw [hΓ₀, hΓeq, hFp_def]
    refine hFp.pushNone hxg ?_ ?_
    · have hR : RefOk P s₂ (Env.set ((mt'.params.map Prod.snd).zip vs) thisVar (.ref l)) G0 thisVar k.name :=
        ⟨l, Env.get_set_self _ _ _, by simp only [G0]; exact ⟨Fo, hOk⟩⟩
      cases mt'.mode <;> exact ⟨rfl, hR⟩
    · intro w hw
      have hl : Foot s₂ l w := by
        obtain ⟨lb, hr, hf⟩ := hw
        rcases hr with hr | hr <;> rw [Env.get_set_self] at hr <;> cases hr
        exact hf
      refine ⟨fun y hy => (hocc w hl).elim (hWd w (hownp y w hy)) (fun h => hWF w (hownp y w hy) (Or.inl h)),
        fun b hb => ?_, fun hnr b hb => ?_⟩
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
  -- die Basen des Rumpfs und ihre Loans
  have hroot4 : ∀ (κ : Kind) (b : Var) (C : CName) (l' : Loc), Γ₀.get b = some (FCres.brw κ C, true) →
      Fp.get b = some (.ref l') → ∃ j q, L.length ≤ j ∧ L''[j]? = some (κ, q) ∧
        target s₂ E₁ (canon G q) = .ok l' := by
    intro κ b C l' hb hl'
    rw [hΓ₀, hΓeq] at hb
    by_cases hbx : b = thisVar
    · subst hbx
      rw [Ctx.get_cons_self] at hb
      rw [hFp_def, Env.get_set_self] at hl'; cases hl'
      have hκ : κ = mt'.mode := by
        cases h : mt'.mode <;> rw [h] at hb <;> cases κ <;> simp [FCres.brw] at hb <;> rfl
      subst hκ
      exact ⟨L.length, p, Nat.le_refl _, by rw [hmode]; exact hpL'', ht₂⟩
    · rw [Ctx.get_cons_ne _ _ (Ne.symm hbx)] at hb
      rw [hFp_def, Env.get_set_ne _ _ hbx] at hl'
      obtain ⟨j, q, hj, h1, h2⟩ := hrootp κ b C l' hb hl'
      exact ⟨j, q, Nat.le_of_succ_le hj, h1, h2⟩
  -- der Rahmen der aufgerufenen Methode: Bereiche und Sperren
  obtain ⟨o', ho'⟩ : ∃ o', o' = o.callee s₂ E₁ L'' := ⟨_, rfl⟩
  have hCp0 : FrameC Γ₀ [] s₂ Fp G0 o' := by
    subst ho'
    refine ⟨?_, fun y C z l' hy he => ?_, fun y κ C z lb hg hy he => ?_, ?_,
      fun y κ C z lb hg hy he hb => ?_⟩
    · rw [hFp_def, ← hFeq]
      simp only [List.map_cons]
      rw [List.map_fst_zip (by rw [List.length_map]; omega)]
      exact List.nodup_cons.mpr ⟨hnd1, hnd⟩
    · by_cases hyx : y = thisVar
      · subst hyx
        rw [hΓ₀, hΓeq, Ctx.get_cons_self] at hy
        cases h : mt'.mode <;> rw [h] at hy <;> simp [FCres.brw] at hy
      · intro w hw hf
        have : OwnTree Γ₀ s₂ Fp y w := ⟨C, z, l', hy, he, hw⟩
        rw [hΓ₀, hΓeq, hFp_def, ownTree_cons_ne hyx] at this
        exact hWF w (hownp y w this) hf
    · have hz : z = true := by cases κ <;> exact (hFp0.vars y _ z hy).1
      subst hz
      obtain ⟨j, q, _, hj, hq⟩ := hroot4 κ y C lb hy he
      exact hF₂.loan_region hC₂ hH₂ hj hq
    · intro h hh
      rcases List.mem_append.mp hh with hh | hh
      · obtain ⟨j, q, _, hq⟩ := mem_locksOf.mp hh
        have := cntE_pos hq
        show 0 < o.X h.1 + cntE E₁ h.1
        omega
      · have := hC.opin h hh
        show 0 < o.X h.1 + cntE E₁ h.1
        omega
    · exact Classical.byContradiction (fun hc => hb hc)
  have hHp0 : HeapC P [] s₂ Fp o' (fun _ => 0) := by
    subst ho'
    show HeapOk P s₂ o.Z (fun m => (o.X m + cntE E₁ m) + cntE Fp m + 0) ([] ++ (locksOf L'' E₁ ++ o.H))
    rw [List.nil_append]
    refine hHs₂.congr_T (fun m => ?_)
    rw [hFp_def, ← hFeq, cntE_callee (by rw [List.length_map]; omega)]
    omega
  rw [hFeq, ← hFp_def]
  refine spec_body hWT ih hmo hbn hrn (hΓ₀ ▸ hFp0) (hΓ₀ ▸ hCp0) hHp0
    (fun v s₅ => Out.ok (v, s₅, E₁, h₀, hs)) ?_
  intro v s₅ bo
  rw [← hΓ₀] at bo
  subst ho'
  -- die Löcher: die `mut`-Basen der aufgerufenen Methode
  let H : Loc → Prop := fun h => ∃ b C, Γ₀.get b = some (FCres.brw .mut C, true) ∧ Fp.get b = some (.ref h)
  have hRes0 : ∀ x, Res Γ₀ s₂ Fp G0 x → W x ∨ ∃ h, H h ∧ Foot s₂ h x := by
    rintro x (⟨y, C, z, l', hy, hl', hf⟩ | ⟨b, C, l', hb, _, hl', hf⟩)
    · left
      by_cases hyx : y = thisVar
      · subst hyx
        rw [hΓ₀, hΓeq, Ctx.get_cons_self] at hy
        cases h : mt'.mode <;> rw [h] at hy <;> simp [FCres.brw] at hy
      · have : OwnTree Γ₀ s₂ Fp y x := ⟨C, z, l', hy, hl', hf⟩
        rw [hΓ₀, hΓeq, hFp_def, ownTree_cons_ne hyx] at this
        exact hownp y x this
    · exact Or.inr ⟨l', ⟨b, C, hb, hl'⟩, hf⟩
  have hHloan : ∀ h, H h → ∃ j q, L.length ≤ j ∧ L''[j]? = some (.mut, q) ∧
      target s₂ E₁ (canon G q) = .ok h := by
    rintro h ⟨b, C, hb, hl'⟩; exact hroot4 .mut b C h hb hl'
  -- ein Loch liegt unter einer schreibbaren Basis oder in einem schreibend gesperrten Bereich
  have hHw : ∀ h, H h → (∃ B, Writer Γ' G B ∧ VFoot s₂ E₁ B h) ∨
      ∃ l', (l', Kind.mut) ∈ locksOf L'' E₁ ∧ Foot s₂ l' h := by
    intro h hHh
    obtain ⟨j, q, _, hj, hq⟩ := hHloan h hHh
    obtain ⟨lb, hr, hreach⟩ := reach_of_targetS hq
    rcases hr with hr | hr
    · rcases hF₂.writer_loan hj hq with hw | ⟨l', hl'⟩
      · exact Or.inl ⟨_, hw, lb, hr, _, hreach⟩
      · rcases hr with hr | hr <;> rw [hr] at hl' <;> cases hl'
    · obtain ⟨κ', hκ', hm⟩ := hF₂.loans.loan_locked hj hr
      have := hm rfl; subst this
      exact Or.inr ⟨lb, hκ', _, hreach⟩
  have hHmod : ∀ h, H h → ∀ x, Foot s₂ h x → Mod Γ' L'' s₂ E₁ G o x := by
    intro h hHh x hx
    obtain ⟨j, q, hj0, hj, hq⟩ := hHloan h hHh
    refine ⟨?_, hF₂.hole_not_frz hC₂ hH₂ hlt hj0 hj hq hx⟩
    rcases hHw h hHh with ⟨B, hB, lb, hr, hf⟩ | ⟨l', hl', hf⟩
    · exact Or.inl (hF₂.writer_res hB ⟨lb, hr, Foot.trans hf hx⟩)
    · exact Or.inr ⟨l', hHs₂.held _ (List.mem_append_left _ hl'),
        fun κ hκ => hHs₂.mut_excl hl' hκ, Foot.trans hf hx⟩
  have hh : Holes P Γ' L'' s₂ E₁ G o s₅ H (fun h => Foot s₅ h) := {
    keep := bo.keep
    writer := hHw
    unch := by
      intro w hw hn
      have hlt₂ : w < s₂.heap.size := by
        rcases hw with hw | ⟨l', κ, hl', hf⟩
        · exact hF₂.occ_lt hw
        · obtain ⟨π, r⟩ := hf; obtain ⟨c', fs', k', h'⟩ := r.live_end; exact St.cell_lt h'
      have hnW : ¬ W w := by
        rcases hw with hw | ⟨l', κ, hl', hf⟩
        · exact fun h => hWd w h hw
        · exact fun h => hWF w h (Or.inl ⟨l', hHs₂.held _ hl', hf⟩)
      refine bo.unch w hlt₂ ?_
      rintro (hr | hr)
      · rcases hRes0 w hr with h | ⟨h, hHh, hf⟩
        · exact hnW h
        · exact hn h hHh hf
      · rcases hw with hw | ⟨l', κ, hl', hf⟩
        · exact hC₂.occ_not_free hF₂ hHs₂ hw (Free.sub_mono hr)
        · exact hHs₂.locked_not_free hl' hf hr
    tree := by
      rintro h ⟨b, C', hb, hl'⟩ C F hO
      have hO5 := (bo.base .mut b C' h hb hl').1
      obtain ⟨c₆, fs₆, k₆, hc₆, hsub₆⟩ := hO.cell
      obtain ⟨c₇, fs₇, k₇, hc₇, _⟩ := hO5.cell
      rcases bo.keep.live h c₆ fs₆ k₆ hc₆ with hd | ⟨fs₃, k₃, h₃⟩
      · rw [hd] at hc₇; cases hc₇
      · rw [h₃] at hc₇; cases hc₇
        exact hO5.retype h₃ hsub₆
    unsh := by
      rintro h ⟨b, C', hb, hl'⟩ hu
      exact (bo.base .mut b C' h hb hl').2.2.2 hu
    disjK := by
      rintro h ⟨b, C', hb, hl'⟩ x hx hocc'
      rcases (bo.base .mut b C' h hb hl').2.1 rfl x hx with hr | hr | hr
      · rcases hRes0 x hr with h' | h'
        · exact absurd hocc' (fun ho => hWd x h' ho)
        · exact h'
      · exact absurd (Free.sub_mono hr) (hC₂.occ_not_free hF₂ hHs₂ hocc')
      · exact absurd (hF₂.occ_lt hocc') (Nat.not_lt.mpr hr)
    disjR := by
      rintro h h' ⟨b, C, hb, hl⟩ ⟨b', C', hb', hl'⟩ hne
      have hbb : b ≠ b' := by
        rintro rfl; rw [hl] at hl'; cases hl'; exact hne rfl
      exact bo.disj b b' C C' h h' hbb hb hb' hl hl'
    nest := by
      intro h h' hHh hHh' hne hf
      obtain ⟨j, q, hj0, hj, hq⟩ := hHloan h hHh
      obtain ⟨j', q', hj0', hj', hq'⟩ := hHloan h' hHh'
      have hjj : j ≠ j' := by
        rintro rfl; rw [hj] at hj'; cases hj'; rw [hq] at hq'; cases hq'; exact hne rfl
      exact hfl j j' .mut .mut q q' h h' hj0 hj0' hjj hj hj' (Or.inl rfl) hq hq' h' hf
        (Foot.self (hf.elim fun _ r => r.live_end))
    prot := by
      intro c o₁ hc ho h hHh hf
      obtain ⟨j, q, hj0, hj, hq⟩ := hHloan h hHh
      exact hF₂.hole_prot hC₂ hH₂ hlt hj0 hj hq hc ho hf }
  -- die Bereiche danach
  have hRg : ∀ x, Regs s₅ o.Z x → Regs s₂ o.Z x ∨ W x ∨ (∃ h, H h ∧ Foot s₂ h x) ∨ s₂.heap.size ≤ x := by
    intro x hx
    rcases bo.regs x hx with h | h | h
    · exact Or.inl h
    · rcases hRes0 x h with h | h
      · exact Or.inr (Or.inl h)
      · exact Or.inr (Or.inr (Or.inl h))
    · exact Or.inr (Or.inr (Or.inr h))
  have hH' : HeapOk P s₅ o.Z (fun m => o.X m + cntE E₁ m + shc m v) (locksOf L'' E₁ ++ o.H) := bo.heap
  have hC₅ : FrameC Γ' L'' s₅ E₁ G o := by
    refine hh.frameC hF₂ hC₂ hH₂ hWd hRg ?_ hH' ?_
    · rintro h ⟨b, C', hb, hl'⟩ hd
      exact (bo.base .mut b C' h hb hl').2.2.1 (fun hn => hn hd)
    · intro h hHh b κ C lb hgb hb he hf
      obtain ⟨j, q, _, hj, hq⟩ := hHloan h hHh
      exact hF₂.hole_base hC₂ hH₂ hj hq hgb hb he hf
  -- der Schritt im Rahmen des Aufrufers
  have hincl : ∀ x, (Res Γ₀ s₂ Fp G0 x ∨ Free s₂ o.Z (locksOf L'' E₁ ++ o.H) x ∨ s₂.heap.size ≤ x) →
      Res Γ' s₂ E₁ G x ∨ Free s₂ o.Z o.H x ∨ W x ∨ s₂.heap.size ≤ x := by
    rintro x (hr | hr | hr)
    · rcases hRes0 x hr with h | ⟨h, hHh, hf⟩
      · exact Or.inr (Or.inr (Or.inl h))
      · rcases (hHmod h hHh x hf).1 with h | h
        · exact Or.inl h
        · exact Or.inr (Or.inl h)
    · exact Or.inr (Or.inl (Free.sub_mono hr))
    · exact Or.inr (Or.inr (Or.inr hr))
  have hstep : ∀ Vr : LSet,
      (∀ x, Vr x → Res Γ₀ s₂ Fp G0 x ∨ Free s₂ o.Z (locksOf L'' E₁ ++ o.H) x ∨ s₂.heap.size ≤ x) →
      Step P Γ (L ++ [(mt.mode, p)]) s₁ E G o Γ' L'' s₅ E₁ Vr := by
    intro Vr hVr
    have hIn : StepIn P Γ' L'' s₂ E₁ G o W Γ' L'' s₅ E₁ Vr := {
      frame := hh.frame hF₂ hC₂ hH₂
      frameC := hC₅
      unch := Unch.mono bo.unch (fun x hr => by
        rcases hr with hr | hr
        · rcases hRes0 x hr with h | ⟨h, hHh, hf⟩
          · exact Or.inr h
          · exact Or.inl (hHmod h hHh x hf)
        · exact Or.inl ⟨Or.inr (Free.sub_mono hr), fun hz => hF₂.frz_not_free hC₂ hHs₂ hz hr⟩)
      incl := by
        rintro x (hr | hr)
        · rcases hh.res hF₂ hC₂ hH₂ hr with ⟨h1, _⟩ | ⟨h, ⟨b, C, hb, hl'⟩, hf⟩
          · exact Or.inl h1
          · exact hincl x ((bo.base .mut b C h hb hl').2.1 rfl x hf)
        · exact hincl x (hVr x hr)
      regs := by
        intro x hx
        rcases hRg x hx with h | h | ⟨h, hHh, hf⟩ | h
        · exact Or.inl h
        · exact Or.inr (Or.inr (Or.inl h))
        · rcases (hHmod h hHh x hf).1 with h | h
          · exact Or.inr (Or.inl h)
          · exact Or.inl h.regs
        · exact Or.inr (Or.inr (Or.inr h))
      free := by
        intro x hx
        rcases hh.free_back hRg hH' hx with h | h | ⟨h, hHh, hf⟩ | h
        · exact Or.inl h
        · exact Or.inr (Or.inr (Or.inl h))
        · rcases (hHmod h hHh x hf).1 with h | h
          · exact Or.inr (Or.inl h)
          · exact Or.inl h
        · exact Or.inr (Or.inr (Or.inr h))
      keep := bo.keep
      prot := fun c hc => hh.prot_tgt hF₂ hC₂ hH₂ hc
      envB := fun _ _ _ _ => rfl
      lroots := fun _ _ _ _ => rfl
      bk := by
        intro b κ C lb hgb hb he hu
        by_cases hx : ∃ h, H h ∧ Foot s₂ h lb
        · obtain ⟨h, hHh, hf⟩ := hx
          obtain ⟨j, q, _, hj, hq⟩ := hHloan h hHh
          have e := hF₂.hole_base hC₂ hH₂ hj hq hgb hb he hf
          subst e
          obtain ⟨b', C', hb', hl'⟩ := hHh
          exact (bo.base .mut b' C' h hb' hl').2.2.2 hu
        · exact hu.sim (hh.unch lb (Or.inl (hF₂.base_occ hgb hb he)) (fun h hHh hf => hx ⟨h, hHh, hf⟩)) }
    exact Step.trans_in hstA hIn ⟨Lb, hL''⟩ has.ext (Disj.not_frz hF₂ hH₂ hWd hWF)
  have hstep' : ∀ Vr : LSet,
      (∀ x, Vr x → Res Γ₀ s₂ Fp G0 x ∨ Free s₂ o.Z (locksOf L'' E₁ ++ o.H) x ∨ s₂.heap.size ≤ x) →
      Step P Γ L s E G o Γ' (L ++ [(mt.mode, p)]) s₅ E₁ Vr := by
    intro Vr hVr
    have h := hstep Vr hVr
    rw [hL''] at h
    exact (Step.trans hst0 (h.dropL hF₁).unLoan ⟨[], (List.append_nil _).symm⟩ (Ext.refl Γ)).monoV
      (fun x hx => Or.inr hx)
  have htgt : target s₅ E₁ (canon G p) = target s E (canon G p) := by
    rw [hh.prot_tgt hF₂ hC₂ hH₂ (Or.inl ⟨L.length, mt.mode, p, hpL'', rfl⟩), ht₂, htc]
  have hthisF : Fp.get thisVar = some (.ref l) := by rw [hFp_def, Env.get_set_self]
  have hlk : locksOf [(mt.mode, p)] E₁ = locksOf [(mt.mode, p)] E := by
    apply locksOf_congr
    intro j κ q hj
    cases j with
    | succ j => simp at hj
    | zero =>
      simp only [List.getElem?_cons_zero, Option.some.injEq, Prod.mk.injEq] at hj
      obtain ⟨h1, h2⟩ := hj
      subst h1; subst h2
      exact hstA.lroots L.length _ _ hpL
  have hH'' : HeapOk P s₅ o.Z (fun m => o.X m + cntE E₁ m + shc m v)
      (locksOf (L ++ [(mt.mode, p)] ++ Lb) E₁ ++ o.H) := by rw [← hL'']; exact hH'
  refine ⟨Lb, hL'', by rw [hlk]; exact hl0, hhs, fun j κ q hj => hstA.lroots j κ q hj, ?_⟩
  by_cases hsto : mt.ret.storage = true
  · obtain ⟨V, hV, hVr, hVd, hVF⟩ := bo.val (by rw [hretT]; exact hsto)
    refine ⟨V, hstep' V hVr, hH'', htgt, fun _ => ⟨by rw [← hretT]; exact hV, ?_, hVF⟩, fun k0 c0 h => ?_⟩
    · intro x h1 h2
      rcases hh.occ hF₂ hC₂ hH₂ h2 with ⟨ho, hn⟩ | ⟨h, ⟨b, C, hb, hl'⟩, hf⟩
      · rcases hVr x h1 with hr | hr | hr
        · rcases hRes0 x hr with h | ⟨h, hHh, hf⟩
          · exact hWd x h ho
          · exact hn h hHh hf
        · exact hC₂.occ_not_free hF₂ hHs₂ ho (Free.sub_mono hr)
        · exact absurd (hF₂.occ_lt ho) (Nat.not_lt.mpr hr)
      · exact hVd b C h hb hl' x h1 hf
    · rw [storage_brwKind hsto] at h; cases h
  · refine ⟨emp, hstep' emp (fun x h => h.elim), hH'', htgt, fun h => absurd h hsto, ?_⟩
    intro k0 c0 hk0
    obtain ⟨l0, lr, π, hl0', hv, hreach, hcl, hkm⟩ := bo.brw k0 c0 (by rw [hretT]; exact hk0)
    rw [hthisF] at hl0'; cases hl0'
    refine ⟨rfl, lr, π, hv, ?_, hcl, fun h => by rw [← hmode]; exact hkm h⟩
    have ht5 : target s₅ E₁ (canon G p) = .ok l := by rw [htgt]; exact htc
    exact target_app ht5 hreach

end

end FCres
