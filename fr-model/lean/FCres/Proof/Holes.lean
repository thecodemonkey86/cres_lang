import FCres.Proof.Callee

/-!
# Stufe B, Löcher im Rahmen des Aufrufers

Ein Aufruf ändert im Rahmen des Aufrufers nur die Teilbäume unter den Zielen der `mut`-Argumente
(den Löchern `H`); dort hängen danach neue getypte Bäume `R h`. Unter diesen Bedingungen gilt die
Invariante des Aufrufers wieder, und seine Bereiche sind die alten ohne die Löcher und die neuen
Teilbäume.
-/

namespace FCres

set_option linter.unusedSectionVars false
variable [Bolt]

open LSet

variable {P : Program} {Γ : Ctx} {L : Loans} {s : St} {E : Env} {G : Ghost}

/-- Die Bedingungen an einen Aufruf, von außen gesehen. -/
structure Holes (P : Program) (Γ : Ctx) (L : Loans) (s : St) (E : Env) (G : Ghost) (s' : St)
    (H : Loc → Prop) (R : Loc → LSet) : Prop where
  keep : Keep s s'
  writer : ∀ h, H h → ∃ B, Writer Γ G B ∧ VFoot s E B h
  unch : ∀ w, Occ Γ s E G w → (∀ h, H h → ¬ Foot s h w) → s'.cell w = s.cell w
  tree : ∀ h, H h → ∀ C F, ObjT P s h C F → ObjT P s' h C (R h)
  disjK : ∀ h, H h → ∀ x, R h x → Occ Γ s E G x → ∃ h', H h' ∧ Foot s h' x
  disjR : ∀ h h', H h → H h' → h ≠ h' → Disj (R h) (R h')
  nest : ∀ h h', H h → H h' → h ≠ h' → ¬ Foot s h h'
  prot : ∀ c o, Prot L G c → target s E c = .ok o → ∀ h, H h → Foot s h o → h = o

section
variable {s' : St} {H : Loc → Prop} {R : Loc → LSet}

theorem rootVal_occ (hF : FrameOk P Γ L s E G) {y : Var} {lb : Loc} (hy : (Γ.get y).isSome)
    (hg : G y = none) (hr : RootVal E y lb) {x : Loc} (hx : Foot s lb x) : Occ Γ s E G x :=
  (hF.occ_iff s x).mpr ⟨y, hy, hg, lb, hr, hx⟩

/-- Ein Loch über einem Objekt im Bereich einer Wurzel liegt selbst in diesem Bereich. -/
theorem Holes.under (hh : Holes P Γ L s E G s' H R) (hF : FrameOk P Γ L s E G) {y : Var} {lb : Loc}
    (hy : (Γ.get y).isSome) (hg : G y = none) (hr : RootVal E y lb) {x h : Loc}
    (hx : Foot s lb x) (hH : H h) (hf : Foot s h x) : Foot s lb h := by
  obtain ⟨B, hB, lB, hrB, hBh⟩ := hh.writer h hH
  by_cases hyB : B = y
  · subst hyB; rw [hr.det hrB]; exact hBh
  · exact absurd (hF.base_disj hB hyB hg hy x ⟨lB, hrB, hBh.trans hf⟩ ⟨lb, hr, hx⟩) id

theorem Holes.kept (hh : Holes P Γ L s E G s' H R) (hF : FrameOk P Γ L s E G) {y : Var} {lb : Loc}
    (hy : (Γ.get y).isSome) (hg : G y = none) (hr : RootVal E y lb) {x : Loc}
    {C : CName} {F : LSet} (hO : ObjT P s lb C F) (hk : Kept s F H F x) : ∀ h, H h → ¬ Foot s h x := by
  intro h hH hf
  exact hk.2 h hH ((hO.foot h).mpr (hh.under hF hy hg hr ((hO.foot x).mp hk.1) hH hf)) hf

theorem Holes.holeHyp (hh : Holes P Γ L s E G s' H R) (hF : FrameOk P Γ L s E G) {y : Var} {lb : Loc}
    (hy : (Γ.get y).isSome) (hg : G y = none) (hr : RootVal E y lb) {C : CName} {F : LSet}
    (hO : ObjT P s lb C F) : HoleHyp P s s' lb C F H R where
  tree := hO
  unch x hk := hh.unch x (rootVal_occ hF hy hg hr ((hO.foot x).mp hk.1)) (hh.kept hF hy hg hr hO hk)
  hole h hH _ C F hO' := hh.tree h hH C F hO'
  disjK h hH _ x h1 h2 := by
    obtain ⟨h', hH', hf⟩ := hh.disjK h hH x h1 (rootVal_occ hF hy hg hr ((hO.foot x).mp h2.1))
    exact hh.kept hF hy hg hr hO h2 h' hH' hf
  disjR h h' hH hH' _ _ hne := hh.disjR h h' hH hH' hne
  nest h h' hH hH' _ _ hne := hh.nest h h' hH hH' hne

/-- Der neue Bereich einer Wurzel. -/
theorem Holes.foot (hh : Holes P Γ L s E G s' H R) (hF : FrameOk P Γ L s E G) {y : Var} {lb : Loc}
    (hy : (Γ.get y).isSome) (hg : G y = none) (hr : RootVal E y lb) {x : Loc} (hx : Foot s' lb x) :
    (Foot s lb x ∧ ∀ h, H h → ¬ Foot s h x) ∨ ∃ h, H h ∧ Foot s lb h ∧ R h x := by
  obtain ⟨C, F, hO⟩ := hF.root_tree hy hg hr
  have hN := (hh.holeHyp hF hy hg hr hO).result
  rcases (hN.foot x).mpr hx with hk | ⟨h, hH, hA, _, hR⟩
  · exact Or.inl ⟨(hO.foot x).mp hk.1, hh.kept hF hy hg hr hO hk⟩
  · exact Or.inr ⟨h, hH, (hO.foot h).mp hA, hR⟩

theorem Holes.disj (hh : Holes P Γ L s E G s' H R) (hF : FrameOk P Γ L s E G) {y y' : Var}
    {lb lb' : Loc} (hy : (Γ.get y).isSome) (hg : G y = none) (hr : RootVal E y lb)
    (hy' : (Γ.get y').isSome) (hg' : G y' = none) (hr' : RootVal E y' lb')
    (hd : Disj (Foot s lb) (Foot s lb')) : Disj (Foot s' lb) (Foot s' lb') := by
  intro x h1 h2
  rcases hh.foot hF hy hg hr h1 with ⟨a1, a2⟩ | ⟨h, hH, hA, hR⟩ <;>
    rcases hh.foot hF hy' hg' hr' h2 with ⟨b1, b2⟩ | ⟨h', hH', hA', hR'⟩
  · exact hd x a1 b1
  · obtain ⟨h'', hH'', hf⟩ := hh.disjK h' hH' x hR' (rootVal_occ hF hy hg hr a1)
    exact a2 h'' hH'' hf
  · obtain ⟨h'', hH'', hf⟩ := hh.disjK h hH x hR (rootVal_occ hF hy' hg' hr' b1)
    exact b2 h'' hH'' hf
  · by_cases he : h = h'
    · subst he
      obtain ⟨c, fs, k, hc⟩ := (hA.elim fun _ r => r.live_end)
      exact hd h hA hA'
    · exact hh.disjR h h' hH hH' he x hR hR'

/-- Die Ziele geschützter Orte: Der Weg dorthin bleibt. -/
theorem Holes.prot_tgt (hh : Holes P Γ L s E G s' H R) (hF : FrameOk P Γ L s E G) {c : Place}
    (hc : Prot L G c) : target s' E c = target s E c := by
  obtain ⟨hin, hg, o, ho⟩ := hF.prot_base hc
  obtain ⟨lb, hr, hreach⟩ := reach_of_target ho (fun l => hF.no_sh _ l)
  obtain ⟨CB, FB, hO⟩ := hF.root_tree hin hg hr
  rw [ho]
  apply target_of_rootVal hr
  refine hreach.stable (fun ρ y hpre hne hρ => ?_) ?_
  · refine hh.unch y (rootVal_occ hF hin hg hr ⟨ρ, hρ⟩) (fun h hH hf => ?_)
    obtain ⟨τ, hτ⟩ := hpre
    rw [← hτ] at hreach
    obtain ⟨m, h1, h2⟩ := Reach.split hreach
    have := h1.det hρ; subst this
    have hho : h = o := hh.prot c o hc ho h hH (hf.trans ⟨τ, h2⟩)
    subst hho
    obtain ⟨σ, hσ⟩ := hf
    have hu := hO.path_unique (hreach.append hσ) hρ
    have hl := congrArg List.length hu
    simp only [List.length_append] at hl
    have : τ ≠ [] := by rintro rfl; exact hne (by rw [← hτ, List.append_nil])
    have : 0 < τ.length := List.length_pos_iff.mpr this
    omega
  · by_cases hu : ∃ h, H h ∧ Foot s h o
    · obtain ⟨h, hH, hf⟩ := hu
      have := hh.prot c o hc ho h hH hf; subst this
      obtain ⟨C', F', hO', _⟩ := hO.subtree hreach
      exact (hh.tree h hH C' F' hO').liveAt (hh.tree h hH C' F' hO').mem
    · have := hh.unch o (rootVal_occ hF hin hg hr ⟨_, hreach⟩) (fun h hH hf => hu ⟨h, hH, hf⟩)
      obtain ⟨c', fs, k, hc'⟩ := hreach.live_end
      exact ⟨c', fs, k, by rw [this]; exact hc'⟩

/-- Das Objekt am Ziel eines geschützten Orts lebt weiter, mit seiner Klasse. -/
theorem Holes.live_tgt (hh : Holes P Γ L s E G s' H R) (hF : FrameOk P Γ L s E G) {c : Place}
    (hc : Prot L G c) {o : Loc} (ho : target s E c = .ok o) {cl : CName} {fs : List (FName × Val)}
    (hcl : s.cell o = some (.live cl fs none)) : ∃ fs', s'.cell o = some (.live cl fs' none) := by
  obtain ⟨hin, hg, _⟩ := hF.prot_base hc
  obtain ⟨lb, hr, hreach⟩ := reach_of_target ho (fun l => hF.no_sh _ l)
  obtain ⟨CB, FB, hO⟩ := hF.root_tree hin hg hr
  by_cases hu : ∃ h, H h ∧ Foot s h o
  · obtain ⟨h, hH, hf⟩ := hu
    have := hh.prot c o hc ho h hH hf; subst this
    obtain ⟨C', F', hO', _⟩ := hO.subtree hreach
    obtain ⟨c'', fs'', h''⟩ := (hh.tree h hH C' F' hO').live h (hh.tree h hH C' F' hO').mem
    rcases hh.keep.live h cl fs none hcl with hd | ⟨fs₃, k₃, h₃⟩
    · rw [hd] at h''; cases h''
    · rw [h₃] at h''; cases h''; exact ⟨_, h₃⟩
  · refine ⟨fs, ?_⟩
    rw [hh.unch o (rootVal_occ hF hin hg hr ⟨_, hreach⟩) (fun h hH hf => hu ⟨h, hH, hf⟩)]
    exact hcl

theorem Holes.frame (hh : Holes P Γ L s E G s' H R) (hF : FrameOk P Γ L s E G) :
    FrameOk P Γ L s' E G := by
  have hdisjV : ∀ y y', (Γ.get y).isSome → G y = none → (Γ.get y').isSome → G y' = none →
      Disj (VFoot s E y) (VFoot s E y') → Disj (VFoot s' E y) (VFoot s' E y') := by
    rintro y y' hy hg hy' hg' hd x ⟨lb, hr, h1⟩ ⟨lb', hr', h2⟩
    exact hh.disj hF hy hg hr hy' hg' hr'
      (fun w a b => hd w ⟨lb, hr, a⟩ ⟨lb', hr', b⟩) x h1 h2
  refine ⟨hF.nodup, ?_, hF.stale, hF.ghost, hF.loans, hF.ancIn, ?_, ?_, ?_, ?_⟩
  · intro x t z hx
    have hvx := hF.vars x t z hx
    have hxs : (Γ.get x).isSome := by simp [hx]
    cases t with
    | int => exact hvx
    | own C =>
      obtain ⟨v, h1, h2⟩ := hvx
      refine ⟨v, h1, ?_⟩
      rcases h2 with h2 | ⟨l, F, rfl, hO⟩
      · exact Or.inl h2
      · exact Or.inr ⟨l, _, rfl, (hh.holeHyp hF hxs (hF.ghost_ne hx rfl) (Or.inl h1) hO).result⟩
    | ref C | mutb C =>
      obtain ⟨hz, l, h1, h2⟩ := hvx
      refine ⟨hz, l, h1, ?_⟩
      cases hg : G x with
      | none =>
        rw [hg] at h2
        obtain ⟨F, hO⟩ := h2
        exact ⟨_, (hh.holeHyp hF hxs hg (Or.inr h1) hO).result⟩
      | some e =>
        obtain ⟨i, a⟩ := e
        rw [hg] at h2
        obtain ⟨ht, cl, fsl, hcl, hsl⟩ := h2
        have hp : Prot L G a := Or.inr ⟨x, i, hg⟩
        obtain ⟨fs', h'⟩ := hh.live_tgt hF hp ht hcl
        exact ⟨by rw [hh.prot_tgt hF hp]; exact ht, cl, fs', h', hsl⟩
    | shared C => exact hvx
    | weak C => exact hvx
  · intro j κ q hj
    rw [hh.prot_tgt hF (Or.inl ⟨j, κ, q, hj, rfl⟩)]; exact hF.loanOk j κ q hj
  · intro y y' hne x h1 h2
    obtain ⟨C, z, l, hy, _, _⟩ := id h1
    obtain ⟨C', z', l', hy', _, _⟩ := id h2
    rw [← hF.vfoot_own s' hy] at h1; rw [← hF.vfoot_own s' hy'] at h2
    refine hdisjV y y' (by simp [hy]) (hF.ghost_ne hy rfl) (by simp [hy']) (hF.ghost_ne hy' rfl) ?_ x h1 h2
    rw [hF.vfoot_own s hy, hF.vfoot_own s hy']; exact hF.disjOwn y y' hne
  · intro y b x h1 h2
    obtain ⟨C, z, l, hy, _, _⟩ := id h1
    rw [← hF.vfoot_own s' hy] at h1
    have hb : ∀ κ C', Γ.get b = some (brw κ C', true) → G b = none →
        Disj (VFoot s E y) (VFoot s E b) := by
      intro κ C' hb hgb w a c
      rw [hF.vfoot_own s hy] at a
      rw [hF.vfoot_base s hb hgb] at c
      cases κ
      · exact hF.disjOB y b w a (Or.inl c)
      · exact hF.disjOB y b w a (Or.inr c)
    rcases h2 with h2 | h2 <;> obtain ⟨C', l', hb', hgb, _⟩ := id h2 <;>
      rw [← hF.vfoot_base s' hb' hgb] at h2 <;>
      exact hdisjV y b (by simp [hy]) (hF.ghost_ne hy rfl) (by simp [hb']) hgb (hb _ _ hb' hgb) x h1 h2
  · intro b b' hne x h1 h2
    obtain ⟨C, l, hb, hgb, _⟩ := id h1
    rw [← hF.vfoot_base s' hb hgb] at h1
    have hd : ∀ κ C', Γ.get b' = some (brw κ C', true) → G b' = none →
        Disj (VFoot s E b) (VFoot s E b') := by
      intro κ C' hb'' hgb' w a c
      rw [hF.vfoot_base s hb hgb] at a
      rw [hF.vfoot_base s hb'' hgb'] at c
      cases κ
      · exact hF.disjMB b b' hne w a (Or.inl c)
      · exact hF.disjMB b b' hne w a (Or.inr c)
    rcases h2 with h2 | h2 <;> obtain ⟨C', l', hb', hgb', _⟩ := id h2 <;>
      rw [← hF.vfoot_base s' hb' hgb'] at h2 <;>
      exact hdisjV b b' (by simp [hb]) hgb (by simp [hb']) hgb' (hd _ _ hb' hgb') x h1 h2

/-- Die neuen Bereiche: die alten ohne die Löcher und die neuen Teilbäume. -/
theorem Holes.occ (hh : Holes P Γ L s E G s' H R) (hF : FrameOk P Γ L s E G) {x : Loc}
    (hx : Occ Γ s' E G x) : (Occ Γ s E G x ∧ ∀ h, H h → ¬ Foot s h x) ∨ ∃ h, H h ∧ R h x := by
  obtain ⟨y, hy, hg, lb, hr, hf⟩ := (hF.occ_iff s' x).mp hx
  rcases hh.foot hF hy hg hr hf with ⟨a, b⟩ | ⟨h, hH, _, hR⟩
  · exact Or.inl ⟨rootVal_occ hF hy hg hr a, b⟩
  · exact Or.inr ⟨h, hH, hR⟩

theorem Holes.res (hh : Holes P Γ L s E G s' H R) (hF : FrameOk P Γ L s E G) {x : Loc}
    (hx : Res Γ s' E G x) : (Res Γ s E G x ∧ ∀ h, H h → ¬ Foot s h x) ∨ ∃ h, H h ∧ R h x := by
  obtain ⟨y, hW, lb, hr, hf⟩ := (hF.res_iff s' x).mp hx
  have hy : (Γ.get y).isSome := by
    rcases hW.2 with ⟨C, z, h⟩ | ⟨C, h⟩ <;> simp [h]
  rcases hh.foot hF hy hW.1 hr hf with ⟨a, b⟩ | ⟨h, hH, _, hR⟩
  · exact Or.inl ⟨hF.writer_res hW ⟨lb, hr, a⟩, b⟩
  · exact Or.inr ⟨h, hH, hR⟩

end

end FCres
