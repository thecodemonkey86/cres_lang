import FCres.Proof.Callee

/-!
# Stufe C, Löcher im Rahmen des Aufrufers

Ein Aufruf ändert im Rahmen des Aufrufers nur die Teilbäume unter den Zielen der `mut`-Argumente
(den Löchern `H`); dort hängen danach neue getypte Bäume `R h`. Außerhalb der Löcher bleiben der
Rahmen und die gesperrten Bereiche bis auf Zähler und Sperrzustand (`Sim`). Ein Loch liegt unter
einer schreibenden Basis oder in einem Bereich, den der Rahmen `mut` sperrt. Unter diesen
Bedingungen gilt die Invariante des Aufrufers wieder, und seine Bereiche sind die alten ohne die
Löcher und die neuen Teilbäume.
-/

namespace FCres

set_option linter.unusedSectionVars false
variable [Bolt]

open LSet

variable {P : Program} {Γ : Ctx} {L : Loans} {s : St} {E : Env} {G : Ghost} {o : Outer}

/-- Ein Bereich, den der Rahmen `mut` sperrt, trifft keinen Baum einer Wurzel des Rahmens. -/
theorem FrameC.rootVal_locked {o : Outer} (hF : FrameOk P Γ L s E G) (hC : FrameC Γ L s E G o)
    {W : Loc → Nat} (hH : HeapC P L s E o W) {B : Var} (hin : (Γ.get B).isSome) (hg : G B = none)
    {lb : Loc} (hr : RootVal E B lb) {l : Loc} (hl : (l, Kind.mut) ∈ locksOf L E) {x : Loc}
    (hx : Foot s l x) (hxb : Foot s lb x) : False := by
  have hHs : HeapOk P s o.Z _ (locksOf L E ++ o.H) := hH
  have ha : Active s o.Z l := hHs.held _ (List.mem_append_left _ hl)
  obtain ⟨⟨t, z⟩, hty⟩ := Option.isSome_iff_exists.mp hin
  have hv := hF.vars B t z hty
  have hbase : ∀ κ C, Γ.get B = some (brw κ C, true) → E.get B = some (.ref lb) → False := by
    intro κ C hty' he
    rcases hC.base B κ C true lb hg hty' he with h | ⟨m, κ', hma, hm, hin', _⟩
    · exact h x hxb (Or.inl ⟨l, ha, hx⟩)
    · have e : m = l := Classical.byContradiction (fun hne =>
        hHs.disj m l hne hma ha x (Foot.trans hm hxb) hx)
      rw [e] at hin'
      obtain ⟨_, c, fs, r, b, hcl⟩ := ha
      exact agree_two_mem (hHs.agree l c fs (r + 1) b hcl) hl hin' (Or.inl rfl)
  cases t with
  | int =>
    obtain ⟨v, h3, h4⟩ := hv
    rcases hr with hr | hr <;> rw [hr] at h3 <;> cases h3 <;>
      rcases h4 with ⟨h4, _⟩ | ⟨_, h4⟩ <;> cases h4
  | own C =>
    obtain ⟨v, h1, h2⟩ := hv
    rcases hr with hr | hr
    · exact hC.own B C z lb hty hr x hxb (Or.inl ⟨l, ha, hx⟩)
    · rw [hr] at h1; cases h1
      rcases h2 with ⟨h, _⟩ | ⟨_, _, h, _⟩ <;> cases h
  | ref C | mutb C =>
    obtain ⟨rfl, l', h1, _⟩ := hv
    rcases hr with hr | hr
    · rw [hr] at h1; cases h1
    · first
        | exact hbase .ro C hty hr
        | exact hbase .mut C hty hr
  | shared C =>
    obtain ⟨v, h3, h4⟩ := hv
    rcases hr with hr | hr <;> rw [hr] at h3 <;> cases h3 <;>
      rcases h4 with ⟨h4, _⟩ | ⟨_, h4, _⟩ <;> cases h4
  | weak C =>
    obtain ⟨v, h3, h4⟩ := hv
    rcases hr with hr | hr <;> rw [hr] at h3 <;> cases h3 <;>
      rcases h4 with ⟨h4, _⟩ | ⟨_, h4, _⟩ <;> cases h4

/-- Die Bedingungen an einen Aufruf, von außen gesehen. -/
structure Holes (P : Program) (Γ : Ctx) (L : Loans) (s : St) (E : Env) (G : Ghost) (o : Outer)
    (s' : St) (H : Loc → Prop) (R : Loc → LSet) : Prop where
  keep : Keep s s'
  writer : ∀ h, H h → (∃ B, Writer Γ G B ∧ VFoot s E B h) ∨
    ∃ l, (l, Kind.mut) ∈ locksOf L E ∧ Foot s l h
  unch : ∀ w, (Occ Γ s E G w ∨ ∃ l κ, (l, κ) ∈ locksOf L E ++ o.H ∧ Foot s l w) →
    (∀ h, H h → ¬ Foot s h w) → Sim (s'.cell w) (s.cell w)
  tree : ∀ h, H h → ∀ C F, ObjT P s h C F → ObjT P s' h C (R h)
  unsh : ∀ h, H h → Unsh s h → Unsh s' h
  disjK : ∀ h, H h → ∀ x, R h x → Occ Γ s E G x → ∃ h', H h' ∧ Foot s h' x
  disjR : ∀ h h', H h → H h' → h ≠ h' → Disj (R h) (R h')
  nest : ∀ h h', H h → H h' → h ≠ h' → ¬ Foot s h h'
  prot : ∀ c o, Prot L G c → target s E c = .ok o → ∀ h, H h → Foot s h o → h = o

section
variable {s' : St} {H : Loc → Prop} {R : Loc → LSet} {W : Loc → Nat}

theorem rootVal_occ (hF : FrameOk P Γ L s E G) {y : Var} {lb : Loc} (hy : (Γ.get y).isSome)
    (hg : G y = none) (hr : RootVal E y lb) {x : Loc} (hx : Foot s lb x) : Occ Γ s E G x :=
  (hF.occ_iff s x).mpr ⟨y, hy, hg, lb, hr, hx⟩

/-- Ein Loch über einem Objekt im Bereich einer Wurzel liegt selbst in diesem Bereich. -/
theorem Holes.under (hh : Holes P Γ L s E G o s' H R) (hF : FrameOk P Γ L s E G)
    (hC : FrameC Γ L s E G o) (hHc : HeapC P L s E o W) {y : Var} {lb : Loc}
    (hy : (Γ.get y).isSome) (hg : G y = none) (hr : RootVal E y lb) {x h : Loc}
    (hx : Foot s lb x) (hH : H h) (hf : Foot s h x) : Foot s lb h := by
  rcases hh.writer h hH with ⟨B, hB, lB, hrB, hBh⟩ | ⟨l, hl, hlh⟩
  · by_cases hyB : B = y
    · subst hyB; rw [hr.det hrB]; exact hBh
    · exact absurd (hF.base_disj hB hyB hg hy x ⟨lB, hrB, hBh.trans hf⟩ ⟨lb, hr, hx⟩) id
  · exact (hC.rootVal_locked hF hHc hy hg hr hl (hlh.trans hf) hx).elim

theorem Holes.kept (hh : Holes P Γ L s E G o s' H R) (hF : FrameOk P Γ L s E G)
    (hC : FrameC Γ L s E G o) (hHc : HeapC P L s E o W) {y : Var} {lb : Loc}
    (hy : (Γ.get y).isSome) (hg : G y = none) (hr : RootVal E y lb) {x : Loc}
    {C : CName} {F : LSet} (hO : ObjT P s lb C F) (hk : Kept s F H F x) : ∀ h, H h → ¬ Foot s h x := by
  intro h hH hf
  exact hk.2 h hH ((hO.foot h).mpr (hh.under hF hC hHc hy hg hr ((hO.foot x).mp hk.1) hH hf)) hf

theorem Holes.holeHyp (hh : Holes P Γ L s E G o s' H R) (hF : FrameOk P Γ L s E G)
    (hC : FrameC Γ L s E G o) (hHc : HeapC P L s E o W) {y : Var} {lb : Loc}
    (hy : (Γ.get y).isSome) (hg : G y = none) (hr : RootVal E y lb) {C : CName} {F : LSet}
    (hO : ObjT P s lb C F) : HoleHyp P s s' lb C F H R where
  tree := hO
  unch x hk := hh.unch x (Or.inl (rootVal_occ hF hy hg hr ((hO.foot x).mp hk.1)))
    (hh.kept hF hC hHc hy hg hr hO hk)
  keep := hh.keep
  hole h hH _ C F hO' := hh.tree h hH C F hO'
  unsh h hH _ hu := hh.unsh h hH hu
  disjK h hH _ x h1 h2 := by
    obtain ⟨h', hH', hf⟩ := hh.disjK h hH x h1 (rootVal_occ hF hy hg hr ((hO.foot x).mp h2.1))
    exact hh.kept hF hC hHc hy hg hr hO h2 h' hH' hf
  disjR h h' hH hH' _ _ hne := hh.disjR h h' hH hH' hne
  nest h h' hH hH' _ _ hne := hh.nest h h' hH hH' hne

/-- Der neue Bereich einer Wurzel. -/
theorem Holes.foot (hh : Holes P Γ L s E G o s' H R) (hF : FrameOk P Γ L s E G)
    (hC : FrameC Γ L s E G o) (hHc : HeapC P L s E o W) {y : Var} {lb : Loc}
    (hy : (Γ.get y).isSome) (hg : G y = none) (hr : RootVal E y lb) {x : Loc} (hx : Foot s' lb x) :
    (Foot s lb x ∧ ∀ h, H h → ¬ Foot s h x) ∨ ∃ h, H h ∧ Foot s lb h ∧ R h x := by
  obtain ⟨C, F, hO⟩ := hF.root_tree hy hg hr
  have hN := (hh.holeHyp hF hC hHc hy hg hr hO).result
  rcases (hN.foot x).mpr hx with hk | ⟨h, hH, hA, _, hR⟩
  · exact Or.inl ⟨(hO.foot x).mp hk.1, hh.kept hF hC hHc hy hg hr hO hk⟩
  · exact Or.inr ⟨h, hH, (hO.foot h).mp hA, hR⟩

theorem Holes.disj (hh : Holes P Γ L s E G o s' H R) (hF : FrameOk P Γ L s E G)
    (hC : FrameC Γ L s E G o) (hHc : HeapC P L s E o W) {y y' : Var}
    {lb lb' : Loc} (hy : (Γ.get y).isSome) (hg : G y = none) (hr : RootVal E y lb)
    (hy' : (Γ.get y').isSome) (hg' : G y' = none) (hr' : RootVal E y' lb')
    (hd : Disj (Foot s lb) (Foot s lb')) : Disj (Foot s' lb) (Foot s' lb') := by
  intro x h1 h2
  rcases hh.foot hF hC hHc hy hg hr h1 with ⟨a1, a2⟩ | ⟨h, hH, hA, hR⟩ <;>
    rcases hh.foot hF hC hHc hy' hg' hr' h2 with ⟨b1, b2⟩ | ⟨h', hH', hA', hR'⟩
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

/-- Die Zellen im Bereich der Wurzel eines geschützten Orts bleiben außerhalb der Löcher. -/
theorem Holes.prot_unch (hh : Holes P Γ L s E G o s' H R) (hF : FrameOk P Γ L s E G)
    {c : Place} (hc : Prot L G c) {lb : Loc} (hr : RootValS E c.root lb) {y : Loc} (hy : Foot s lb y)
    (hn : ∀ h, H h → ¬ Foot s h y) : Sim (s'.cell y) (s.cell y) := by
  obtain ⟨hin, hg, _⟩ := hF.prot_base hc
  refine hh.unch y ?_ hn
  rcases hr with hr | hr
  · exact Or.inl (rootVal_occ hF hin hg hr hy)
  · obtain ⟨κ, hκ⟩ := hF.loans.prot_locked hc hr
    exact Or.inr ⟨lb, κ, List.mem_append_left _ hκ, hy⟩

/-- Die Ziele geschützter Orte: Der Weg dorthin bleibt. -/
theorem Holes.prot_tgt (hh : Holes P Γ L s E G o s' H R) (hF : FrameOk P Γ L s E G)
    (hC : FrameC Γ L s E G o) (hHc : HeapC P L s E o W) {c : Place}
    (hc : Prot L G c) : target s' E c = target s E c := by
  obtain ⟨hin, hg, o₁, ho⟩ := hF.prot_base hc
  obtain ⟨lb, hr, hreach⟩ := reach_of_targetS ho
  obtain ⟨CB, FB, hO⟩ := hF.root_treeS (HeapC.shOk hHc) hin hg hr
  rw [ho]
  apply target_of_rootValS hr
  refine hreach.stable (fun ρ y hpre hne hρ => ?_) ?_
  · refine hh.prot_unch hF hc hr ⟨ρ, hρ⟩ (fun h hH hf => ?_)
    obtain ⟨τ, hτ⟩ := hpre
    rw [← hτ] at hreach
    obtain ⟨m, h1, h2⟩ := Reach.split hreach
    have := h1.det hρ; subst this
    have hho : h = o₁ := hh.prot c o₁ hc ho h hH (hf.trans ⟨τ, h2⟩)
    subst hho
    obtain ⟨σ, hσ⟩ := hf
    have hu := hO.path_unique (hreach.append hσ) hρ
    have hl := congrArg List.length hu
    simp only [List.length_append] at hl
    have : τ ≠ [] := by rintro rfl; exact hne (by rw [← hτ, List.append_nil])
    have : 0 < τ.length := List.length_pos_iff.mpr this
    omega
  · by_cases hu : ∃ h, H h ∧ Foot s h o₁
    · obtain ⟨h, hH, hf⟩ := hu
      have := hh.prot c o₁ hc ho h hH hf; subst this
      obtain ⟨C', F', hO', _⟩ := hO.subtree hreach
      exact (hh.tree h hH C' F' hO').liveAt (hh.tree h hH C' F' hO').mem
    · exact hreach.live_end.sim (hh.prot_unch hF hc hr ⟨_, hreach⟩ (fun h hH hf => hu ⟨h, hH, hf⟩))

/-- Das Objekt am Ziel eines geschützten Orts lebt weiter, mit seiner Klasse. -/
theorem Holes.live_tgt (hh : Holes P Γ L s E G o s' H R) (hF : FrameOk P Γ L s E G)
    (hC : FrameC Γ L s E G o) (hHc : HeapC P L s E o W) {c : Place}
    (hc : Prot L G c) {o₁ : Loc} (ho : target s E c = .ok o₁) {cl : CName} {fs : List (FName × Val)}
    {k : Option ShSt} (hcl : s.cell o₁ = some (.live cl fs k)) :
    ∃ fs' k', s'.cell o₁ = some (.live cl fs' k') := by
  obtain ⟨hin, hg, _⟩ := hF.prot_base hc
  obtain ⟨lb, hr, hreach⟩ := reach_of_targetS ho
  obtain ⟨CB, FB, hO⟩ := hF.root_treeS (HeapC.shOk hHc) hin hg hr
  by_cases hu : ∃ h, H h ∧ Foot s h o₁
  · obtain ⟨h, hH, hf⟩ := hu
    have := hh.prot c o₁ hc ho h hH hf; subst this
    obtain ⟨C', F', hO', _⟩ := hO.subtree hreach
    obtain ⟨c'', fs'', k'', h''⟩ := (hh.tree h hH C' F' hO').live h (hh.tree h hH C' F' hO').mem
    rcases hh.keep.live h cl fs k hcl with hd | ⟨fs₃, k₃, h₃⟩
    · rw [hd] at h''; cases h''
    · exact ⟨_, _, h₃⟩
  · obtain ⟨k', h', _⟩ := Sim.lv (by
      have := hh.prot_unch hF hc hr ⟨_, hreach⟩ (fun h hH hf => hu ⟨h, hH, hf⟩)
      rw [hcl] at this; exact this)
    exact ⟨fs, k', h'⟩

/-- Die Wurzel eines Baums des Rahmens bleibt ohne Zähler. -/
theorem Holes.unsh_root (hh : Holes P Γ L s E G o s' H R) (hF : FrameOk P Γ L s E G)
    (hC : FrameC Γ L s E G o) (hHc : HeapC P L s E o W) {y : Var} {lb : Loc}
    (hy : (Γ.get y).isSome) (hg : G y = none) (hr : RootVal E y lb) (hu : Unsh s lb) : Unsh s' lb := by
  obtain ⟨C, F, hO⟩ := hF.root_tree hy hg hr
  have hl : Foot s lb lb := Foot.self (hO.liveAt hO.mem)
  by_cases hin : ∃ h, H h ∧ Foot s h lb
  · obtain ⟨h, hH', hf⟩ := hin
    have h1 := hh.under hF hC hHc hy hg hr hl hH' hf
    have e := hO.acyc h1 hf
    subst e; exact hh.unsh h hH' hu
  · exact hu.sim (hh.unch lb (Or.inl (rootVal_occ hF hy hg hr hl)) (fun h hH hf => hin ⟨h, hH, hf⟩))

theorem Holes.frame (hh : Holes P Γ L s E G o s' H R) (hF : FrameOk P Γ L s E G)
    (hC : FrameC Γ L s E G o) (hHc : HeapC P L s E o W) :
    FrameOk P Γ L s' E G := by
  have hdisjV : ∀ y y', (Γ.get y).isSome → G y = none → (Γ.get y').isSome → G y' = none →
      Disj (VFoot s E y) (VFoot s E y') → Disj (VFoot s' E y) (VFoot s' E y') := by
    rintro y y' hy hg hy' hg' hd x ⟨lb, hr, h1⟩ ⟨lb', hr', h2⟩
    exact hh.disj hF hC hHc hy hg hr hy' hg' hr'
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
      rcases h2 with h2 | ⟨l, F, rfl, hO, hu⟩
      · exact Or.inl h2
      · exact Or.inr ⟨l, _, rfl, (hh.holeHyp hF hC hHc hxs (hF.ghost_ne hx rfl) (Or.inl h1) hO).result,
          hh.unsh_root hF hC hHc hxs (hF.ghost_ne hx rfl) (Or.inl h1) hu⟩
    | ref C | mutb C =>
      obtain ⟨hz, l, h1, h2⟩ := hvx
      refine ⟨hz, l, h1, ?_⟩
      cases hg : G x with
      | none =>
        rw [hg] at h2
        obtain ⟨F, hO⟩ := h2
        exact ⟨_, (hh.holeHyp hF hC hHc hxs hg (Or.inr h1) hO).result⟩
      | some e =>
        obtain ⟨i, a⟩ := e
        rw [hg] at h2
        obtain ⟨ht, cl, fsl, kl, hcl, hsl⟩ := h2
        have hp : Prot L G a := Or.inr ⟨x, i, hg⟩
        obtain ⟨fs', k', h'⟩ := hh.live_tgt hF hC hHc hp ht hcl
        exact ⟨by rw [hh.prot_tgt hF hC hHc hp]; exact ht, cl, fs', k', h', hsl⟩
    | shared C =>
      obtain ⟨v, h1, h2⟩ := hvx
      exact ⟨v, h1, h2.imp_right (fun ⟨l, e, ht⟩ => ⟨l, e, ht.keep hh.keep⟩)⟩
    | weak C =>
      obtain ⟨v, h1, h2⟩ := hvx
      exact ⟨v, h1, h2.imp_right (fun ⟨l, e, ht⟩ => ⟨l, e, ht.keep hh.keep⟩)⟩
  · intro j κ q hj
    rw [hh.prot_tgt hF hC hHc (Or.inl ⟨j, κ, q, hj, rfl⟩)]; exact hF.loanOk j κ q hj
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
theorem Holes.occ (hh : Holes P Γ L s E G o s' H R) (hF : FrameOk P Γ L s E G)
    (hC : FrameC Γ L s E G o) (hHc : HeapC P L s E o W) {x : Loc}
    (hx : Occ Γ s' E G x) : (Occ Γ s E G x ∧ ∀ h, H h → ¬ Foot s h x) ∨ ∃ h, H h ∧ R h x := by
  obtain ⟨y, hy, hg, lb, hr, hf⟩ := (hF.occ_iff s' x).mp hx
  rcases hh.foot hF hC hHc hy hg hr hf with ⟨a, b⟩ | ⟨h, hH, _, hR⟩
  · exact Or.inl ⟨rootVal_occ hF hy hg hr a, b⟩
  · exact Or.inr ⟨h, hH, hR⟩

theorem Holes.res (hh : Holes P Γ L s E G o s' H R) (hF : FrameOk P Γ L s E G)
    (hC : FrameC Γ L s E G o) (hHc : HeapC P L s E o W) {x : Loc}
    (hx : Res Γ s' E G x) : (Res Γ s E G x ∧ ∀ h, H h → ¬ Foot s h x) ∨ ∃ h, H h ∧ R h x := by
  obtain ⟨y, hW, lb, hr, hf⟩ := (hF.res_iff s' x).mp hx
  have hy : (Γ.get y).isSome := by
    rcases hW.2 with ⟨C, z, h⟩ | ⟨C, h⟩ <;> simp [h]
  rcases hh.foot hF hC hHc hy hW.1 hr hf with ⟨a, b⟩ | ⟨h, hH, _, hR⟩
  · exact Or.inl ⟨hF.writer_res hW ⟨lb, hr, a⟩, b⟩
  · exact Or.inr ⟨h, hH, hR⟩

end

/-! ## Die Bedingungen an Bereiche danach -/

section
variable {s' : St} {H : Loc → Prop} {R : Loc → LSet} {W : Loc → Nat} {A : LSet}

/-- Ein Baum des Rahmens, getrennt von allen Bereichen, bleibt es. -/
theorem Holes.disj_foreign (hh : Holes P Γ L s E G o s' H R) (hF : FrameOk P Γ L s E G)
    (hC : FrameC Γ L s E G o) (hHc : HeapC P L s E o W) (hA : Disj A (Occ Γ s E G))
    (hRg : ∀ x, Regs s' o.Z x → Regs s o.Z x ∨ A x ∨ (∃ h, H h ∧ Foot s h x) ∨ s.heap.size ≤ x)
    (hR : ∀ h, H h → Disj (Foot s h) (Foreign s o.Z) → Disj (R h) (Foreign s' o.Z))
    {y : Var} {lb : Loc} (hy : (Γ.get y).isSome) (hg : G y = none) (hr : RootVal E y lb)
    (hd : Disj (Foot s lb) (Foreign s o.Z)) : Disj (Foot s' lb) (Foreign s' o.Z) := by
  intro x hx hf
  rcases hh.foot hF hC hHc hy hg hr hx with ⟨h1, h2⟩ | ⟨h, hH, hA', hR'⟩
  · rcases hf with hf | hf
    · rcases hRg x hf with h | h | ⟨h, hH, hfh⟩ | h
      · exact hd x h1 (Or.inl h)
      · exact hA x h (rootVal_occ hF hy hg hr h1)
      · exact h2 h hH hfh
      · obtain ⟨π, r⟩ := h1; obtain ⟨c, fs, k, hc⟩ := r.live_end
        exact absurd (St.cell_lt hc) (Nat.not_lt.mpr h)
    · exact hd x h1 (Or.inr hf)
  · exact hR h hH (fun w hw hw' => hd w (Foot.trans hA' hw) hw') x hR' hf

/-- Die Bedingungen des Rahmens an Bereiche und Sperren gelten danach wieder. -/
theorem Holes.frameC (hh : Holes P Γ L s E G o s' H R) (hF : FrameOk P Γ L s E G)
    (hC : FrameC Γ L s E G o) (hHc : HeapC P L s E o W) (hA : Disj A (Occ Γ s E G))
    (hRg : ∀ x, Regs s' o.Z x → Regs s o.Z x ∨ A x ∨ (∃ h, H h ∧ Foot s h x) ∨ s.heap.size ≤ x)
    (hR : ∀ h, H h → Disj (Foot s h) (Foreign s o.Z) → Disj (R h) (Foreign s' o.Z))
    {W' : Loc → Nat} (hH' : HeapOk P s' o.Z W' (locksOf L E ++ o.H))
    (hbase : ∀ h, H h → ∀ b κ C lb, G b = none → Γ.get b = some (brw κ C, true) →
      E.get b = some (.ref lb) → Foot s h lb → h = lb) :
    FrameC Γ L s' E G o := by
  have hHs : HeapOk P s o.Z _ (locksOf L E ++ o.H) := hHc
  have hF' := hh.frame hF hC hHc
  refine ⟨hC.envNd, fun y C z l hy he => ?_, fun y κ C z lb hg hy he => ?_, hC.opin,
    fun y κ C z lb hg hy he hb => ?_⟩
  · exact hh.disj_foreign hF hC hHc hA hRg hR (by simp [hy]) (hF.ghost_ne hy rfl) (Or.inl he)
      (hC.own y C z l hy he)
  · have hz : z = true := by cases κ <;> exact (hF.vars y _ z hy).1
    subst hz
    rcases hC.base y κ C true lb hg hy he with h | ⟨m, κ', ha, hm, hin, hk⟩
    · exact Or.inl (hh.disj_foreign hF hC hHc hA hRg hR (by simp [hy]) hg (Or.inr he) h)
    · right
      refine ⟨m, κ', hH'.held _ (List.mem_append_right _ hin), ?_, hin, hk⟩
      obtain ⟨c, fs, k, Fm, _, hOm⟩ := hHs.tree m ha
      obtain ⟨CB, FB, hOb⟩ := hF.root_tree (by simp [hy]) hg (Or.inr he)
      have hlive : LiveAt s' lb := by
        have hv := hF'.vars y _ true hy
        have hR' : RefOk P s' E G y C := by cases κ <;> exact hv.2
        obtain ⟨l', h1, hR''⟩ := hR'
        rw [he] at h1; cases h1
        rw [hg] at hR''
        obtain ⟨F', hO'⟩ := hR''
        exact hO'.liveAt hO'.mem
      obtain ⟨π, hπ⟩ := hm
      refine ⟨π, hπ.stable (fun ρ y' hpre hne hρ => ?_) hlive⟩
      refine hh.unch y' (Or.inr ⟨m, κ', List.mem_append_right _ hin, ⟨ρ, hρ⟩⟩) (fun h hH hf => ?_)
      obtain ⟨τ, hτ⟩ := hpre
      rw [← hτ] at hπ
      obtain ⟨m', h1, h2⟩ := Reach.split hπ
      have := h1.det hρ; subst this
      have e := hbase h hH y κ C lb hg hy he (hf.trans ⟨τ, h2⟩)
      subst e
      have e' := hOb.acyc hf ⟨τ, h2⟩
      subst e'
      have hu := hOm.path_unique hπ (hρ.append (.nil h2.live_end))
      rw [List.append_nil] at hu
      exact hne (by rw [← hτ, hu])
  · exact hh.disj_foreign hF hC hHc hA hRg hR (by simp [hy]) hg (Or.inr he) (hC.bfree y κ C z lb hg hy he hb)

/-- Die ungesperrten Bereiche danach. -/
theorem Holes.free_back (hh : Holes P Γ L s E G o s' H R)
    (hRg : ∀ x, Regs s' o.Z x → Regs s o.Z x ∨ A x ∨ (∃ h, H h ∧ Foot s h x) ∨ s.heap.size ≤ x)
    {W' : Loc → Nat} (hH' : HeapOk P s' o.Z W' (locksOf L E ++ o.H)) {x : Loc}
    (hx : Free s' o.Z o.H x) :
    Free s o.Z o.H x ∨ A x ∨ (∃ h, H h ∧ Foot s h x) ∨ s.heap.size ≤ x := by
  obtain ⟨l, hal, hnl, hlx⟩ := hx
  rcases hRg x ⟨l, hal, hlx⟩ with ⟨m, ham, hmx⟩ | h | h | h
  · by_cases hm : ∀ κ, (m, κ) ∉ o.H
    · exact Or.inl ⟨m, ham, hm, hmx⟩
    by_cases hho : ∃ h, H h ∧ Foot s h x
    · exact Or.inr (Or.inr (Or.inl hho))
    exfalso
    obtain ⟨κ, hκ⟩ : ∃ κ, (m, κ) ∈ o.H :=
      Classical.byContradiction (fun hc => hm (fun κ h => hc ⟨κ, h⟩))
    obtain ⟨π, hπ⟩ := hmx
    have hlive : LiveAt s' x := (hlx.elim fun _ r => r.live_end)
    have h5 : Reach s' m π x := hπ.stable (fun ρ y hpre _ hρ => by
      refine hh.unch y (Or.inr ⟨m, κ, List.mem_append_right _ hκ, ⟨ρ, hρ⟩⟩) (fun h hH hf => ?_)
      obtain ⟨τ, hτ⟩ := hpre
      rw [← hτ] at hπ
      obtain ⟨m', h1, h2⟩ := Reach.split hπ
      have := h1.det hρ; subst this
      exact hho ⟨h, hH, hf.trans ⟨τ, h2⟩⟩) hlive
    have ham' := hH'.held _ (List.mem_append_right _ hκ)
    have hne : l ≠ m := fun e => hnl κ (e ▸ hκ)
    exact hH'.disj l m hne hal ham' x hlx ⟨π, h5⟩
  · exact Or.inr (Or.inl h)
  · exact Or.inr (Or.inr (Or.inl h))
  · exact Or.inr (Or.inr (Or.inr h))

end

end FCres
