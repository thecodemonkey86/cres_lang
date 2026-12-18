import FCres.Proof.Frame

/-!
# Stufe B, Schreiben auf ein Feld

`replace(p.f, e)` setzt das Feld `f` von `ziel(p)` auf einen neuen Wert. Ist der Zugriff nach
`erlaubt_L(mut, p.f)` erlaubt und schreibbar, bleibt die Invariante des Rahmens erhalten; der
Baum der Basis tauscht den alten Teilbaum gegen den neuen, und kein Loan und kein Anker ändert sein
Ziel (Lemma 5.4 für diesen Schritt).
-/

namespace FCres

set_option linter.unusedSectionVars false
variable [Bolt]

open LSet

variable {P : Program} {Γ : Ctx} {L : Loans} {s : St} {E : Env} {G : Ghost}

/-- Das Ergebnis eines Schreibschritts an `o`. -/
structure WriteOut (P : Program) (Γ : Ctx) (L : Loans) (s : St) (E : Env) (G : Ghost) (V' : LSet)
    (S : Ty) (s' : St) (w : Val) (o : Loc) : Prop where
  frame : FrameOk P Γ L s' E G
  old : ∃ Fw, VT P s' w S Fw ∧ Disj Fw (Occ Γ s' E G) ∧ (∀ x, Fw x → Foot s o x ∧ x ≠ o) ∧
    (∀ x, Res Γ s' E G x → Res Γ s E G x ∨ V' x) ∧
    ∀ l₀ C₀ A, ObjT P s l₀ C₀ A → A o → Disj V' A → ObjT P s' l₀ C₀ (uni (dif A Fw) V')
  unch : ∀ x, x ≠ o → s'.cell x = s.cell x
  keep : Keep s s'
  prot : ∀ c, Prot L G c → target s' E c = target s E c

theorem keep_setCell {s : St} {o : Loc} {c : CName} {fs fs' : List (FName × Val)} {k : Option ShSt}
    (hc : s.cell o = some (.live c fs k)) : Keep s (s.setCell o (.live c fs' k)) :=
  Keep.setLive hc (fun e h => ⟨e, h, id⟩)

theorem Unsh.setCell {s : St} {o l : Loc} {c : CName} {fs fs' : List (FName × Val)} {k : Option ShSt}
    (hc : s.cell o = some (.live c fs k)) (hu : Unsh s l) : Unsh (s.setCell o (.live c fs' k)) l := by
  intro c' fs'' k' h
  by_cases hl : l = o
  · subst hl
    rw [St.cell_setCell_self (St.cell_lt hc)] at h; cases h
    exact hu c fs k hc
  · rw [St.cell_setCell_ne (Ne.symm hl)] at h; exact hu c' fs'' k' h

theorem ObjT.nodup {s : St} {o : Loc} {C : CName} {F : LSet} (h : ObjT P s o C F) {cd : CName}
    {fs : List (FName × Val)} {k : Option ShSt} (hc : s.cell o = some (.live cd fs k)) :
    (fs.map Prod.fst).Nodup := by
  cases h with
  | mk hc0 _ hn _ _ => rw [hc] at hc0; cases hc0; exact hn

/-- Der alte Teilbaum am Feld `f` von `o` und der neue Baum jedes Baums, der `o` enthält. -/
theorem setField_trees (hT : TableOk P) {o : Loc} {cd : CName} {fs : List (FName × Val)}
    {k : Option ShSt} (hcell : s.cell o = some (.live cd fs k)) {Co : CName} {Fo : LSet}
    (hOo : ObjT P s o Co Fo) {f : FName} {S : Ty} (hft' : P.fieldTy cd f = some S)
    {v' : Val} {V' : LSet} (hv' : VT P s v' S V') :
    ∃ w Fw, fs.find? (fun e => e.1 == f) = some (f, w) ∧ VT P s w S Fw ∧ Sub Fw (Foot s o) ∧ ¬ Fw o ∧
      ∀ l₀ C₀ A, ObjT P s l₀ C₀ A → A o → Disj V' A →
        ObjT P (s.setCell o (.live cd (FCres.setField fs f v') k)) l₀ C₀ (uni (dif A Fw) V') := by
  obtain ⟨w, Fw, hfind, hwv, hFw, hFwo⟩ : ∃ w Fw, fs.find? (fun e => e.1 == f) = some (f, w) ∧
      VT P s w S Fw ∧ Sub Fw (Foot s o) ∧ ¬ Fw o := by
    cases hOo with
    | mk hc0 _ hn hfo hl =>
      rw [hcell] at hc0; cases hc0
      obtain ⟨w, Fw, h1, h2, h3⟩ := FT.find_ty hfo (fieldTy_find hft')
      refine ⟨w, Fw, h1, h2, fun x hx => ?_, fun h => hl (h3 _ h)⟩
      exact (ObjT.foot (.mk hcell ‹_› hn hfo hl) x).mp (Or.inr (h3 x hx))
  refine ⟨w, Fw, hfind, hwv, hFw, hFwo, ?_⟩
  obtain ⟨s', hs'⟩ : ∃ s', s' = s.setCell o (.live cd (FCres.setField fs f v') k) := ⟨_, rfl⟩
  rw [← hs']
  have hne_o : ∀ x, x ≠ o → s'.cell x = s.cell x := fun x hx => by
    rw [hs']; exact St.cell_setCell_ne (Ne.symm hx)
  have hkeep : Keep s s' := by rw [hs']; exact keep_setCell hcell
  obtain ⟨R', hR'⟩ : ∃ R' : LSet, R' = uni (dif (Foot s o) Fw) V' := ⟨_, rfl⟩
  intro l₀ C₀ A hA hoA hVA
  have hhole : ∀ C F, ObjT P s o C F → ObjT P s' o C R' := by
    intro C F hOC
    have hFe : F = Foot s o := LSet.ext (hOC.foot)
    have hFo : Sub (Foot s o) A := fun x hx => (hA.foot x).mpr (Foot.trans ((hA.foot o).mp hoA) hx)
    have := hOC.setField hcell hfind hft' hwv hv' (fun x h1 h2 => hVA x h1 (hFo x ((hOC.foot x).mp h2)))
    rw [hFe, ← hs', ← hR'] at this; exact this
  have hh : HoleHyp P s s' l₀ C₀ A (· = o) (fun _ => R') := by
    refine ⟨hA, ?_, hkeep, ?_, ?_, ?_, ?_, ?_⟩
    · intro x ⟨_, hx⟩
      apply Sim.of_eq; apply hne_o
      intro hxo
      exact hx o rfl hoA (by rw [hxo]; exact Foot.self ⟨_, _, _, hcell⟩)
    · intro h hh _ C F hOC
      have hh' : h = o := hh
      rw [hh'] at hOC ⊢; exact hhole C F hOC
    · intro h hh _ hu
      have hh' : h = o := hh
      rw [hh']; rw [hs']; exact Unsh.setCell hcell (hh' ▸ hu)
    · intro h _ _ x hx hk
      rw [hR'] at hx
      rcases hx with ⟨h1, _⟩ | h1
      · exact hk.2 o rfl hoA h1
      · exact hVA x h1 hk.1
    · intro h h' hh hh' _ _ hne; exact absurd ((hh : h = o).trans (hh' : h' = o).symm) hne
    · intro h h' hh hh' _ _ hne; exact absurd ((hh : h = o).trans (hh' : h' = o).symm) hne
  have := hh.result
  have e : NewF s A (· = o) (fun _ => R') A = uni (dif A Fw) V' := by
    apply LSet.ext; intro x
    simp only [NewF, Kept, LSet.uni, LSet.dif, hR']
    constructor
    · rintro (⟨h1, h2⟩ | ⟨h, _, _, _, ⟨h3, h4⟩ | h3⟩)
      · exact Or.inl ⟨h1, fun h3 => h2 o rfl hoA (hFw x h3)⟩
      · exact Or.inl ⟨(hA.foot x).mpr (Foot.trans ((hA.foot o).mp hoA) h3), h4⟩
      · exact Or.inr h3
    · rintro (⟨h1, h2⟩ | h1)
      · by_cases h3 : Foot s o x
        · exact Or.inr ⟨o, rfl, hoA, hoA, Or.inl ⟨h3, h2⟩⟩
        · exact Or.inl ⟨h1, fun h hh _ hf => h3 (by rw [← (hh : h = o)]; exact hf)⟩
      · exact Or.inr ⟨o, rfl, hoA, hoA, Or.inr h1⟩
  rw [e] at this; exact this

/-- **Schreiben** über eine Basis (`own`-Variable oder `mut`-Parameter). Die Voraussetzung `hPW`
sagt, dass geschützte Orte unter `shared`-Wurzeln nicht im Bereich der Basis liegen (das sichern
die Sperren). -/
theorem FrameOk.write (hT : TableOk P) (hF : FrameOk P Γ L s E G) (hSL : ShOk P s E) {p : Place}
    {f : FName} {S : Ty} (hw : PlTy P Γ (.fld p f) S) (hwr : writable Γ (.fld p f) = true)
    (hal : allowed Γ L .mut (.fld p f) = true) {v' : Val} {V' : LSet} (hv' : VT P s v' S V')
    (hdis : Disj V' (Occ Γ s E G)) (hnsh : ∀ l, E.get (canon G p).root ≠ some (.sh l))
    (hPW : ∀ c, Prot L G c → ∀ l', E.get c.root = some (.sh l') →
      ∀ x, Foot s l' x → ¬ VFoot s E (canon G p).root x) :
    ∃ o cd fs k w, target s E p = .ok o ∧ s.cell o = some (.live cd fs k) ∧
      fieldVal fs f = .ok w ∧ fs.find? (fun e => e.1 == f) = some (f, w) ∧ (fs.map Prod.fst).Nodup ∧
      Res Γ s E G o ∧
      WriteOut P Γ L s E G V' S (s.setCell o (.live cd (FCres.setField fs f v') k)) w o := by
  cases hw with
  | O_Feld hp hcp hft =>
  rename_i τp cp
  obtain ⟨o, hres, cd, fs, k, hcell, hsub⟩ := hF.resolve hT hSL hp hcp
  have hres' := hres
  obtain ⟨ht, htc, hg, hin, lb, CB, FB, hrS, hO, hreach⟩ := hres'
  have hwp : writable Γ p = true := by unfold writable at hwr ⊢; exact hwr
  have hB : Writer Γ G (canon G p).root := by
    rcases hF.writer_of hres hwp with h | ⟨l, h⟩
    · exact h
    · exact absurd h (hnsh l)
  have hr : RootVal E (canon G p).root lb := by
    rcases hrS with h | h
    · exact h
    · exact absurd h (hnsh lb)
  obtain ⟨B, hBdef⟩ : ∃ B, B = (canon G p).root := ⟨_, rfl⟩
  rw [← hBdef] at hB hg hin hr hrS hPW
  -- das Objekt und sein Feld
  obtain ⟨Co, Fo, hOo, hFo⟩ := hO.subtree hreach
  have hft' := Program.fieldTy_sub hT hsub hft
  obtain ⟨w, Fw, hfind, hwv, hFw, hFwo, htrees⟩ := setField_trees hT hcell hOo hft' hv'
  refine ⟨o, cd, fs, k, w, ht, hcell, by simp [fieldVal, hfind], hfind, hOo.nodup hcell, ?_⟩
  obtain ⟨s', hs'⟩ : ∃ s', s' = s.setCell o (.live cd (FCres.setField fs f v') k) := ⟨_, rfl⟩
  rw [← hs'] at htrees ⊢
  have hlt : o < s.heap.size := St.cell_lt hcell
  have hne_o : ∀ x, x ≠ o → s'.cell x = s.cell x := fun x hx => by
    rw [hs']; exact St.cell_setCell_ne (Ne.symm hx)
  have hkeep : Keep s s' := by rw [hs']; exact keep_setCell hcell
  -- der Bereich der Basis
  have hFB : ∀ x, FB x ↔ Foot s lb x := hO.foot
  have hoB : VFoot s E B o := ⟨lb, hr, ⟨_, hreach⟩⟩
  have hoRes : Res Γ s E G o := hF.writer_res hB hoB
  have hV'B : ∀ x, V' x → ¬ VFoot s E B x := by
    intro x h1 h2
    exact hdis x h1 ((hF.occ_iff s x).mpr ⟨B, hin, hB.1, h2⟩)
  have htree : ∀ l₀ C₀ A, ObjT P s l₀ C₀ A → A o → (∀ x, V' x → ¬ A x) →
      ObjT P s' l₀ C₀ (uni (dif A Fw) V') := fun l₀ C₀ A hA hoA hVA =>
    htrees l₀ C₀ A hA hoA (fun x h1 h2 => hVA x h1 h2)
  -- Ziele geschützter Orte bleiben
  have hprot : ∀ c, Prot L G c → target s' E c = target s E c := by
    intro c hc
    obtain ⟨hcin, hcg, x, hx⟩ := hF.prot_base hc
    obtain ⟨lb', hr', hreach'⟩ := reach_of_targetS hx
    rw [hx, hs']
    refine target_setCell hcell (fun g hg => ownField_setField_ne hg) hr' hreach' ?_
    intro ρ hρ hpre
    rcases hr' with hr' | hr'
    case inr =>
      exact hPW c hc lb' hr' o ⟨ρ, hρ⟩ hoB
    by_cases hcB : c.root = B
    · rw [hcB] at hr'
      have := RootVal.det hr' hr; subst this
      have hρ' := hO.path_unique hρ hreach
      subst hρ'
      apply write_prot hF.loans hal hwr (by simp [Place.path]) hc
      refine ⟨by rw [canon_fld]; simp [Place.root, ← hBdef, hcB], ?_⟩
      rw [canon_fld]; simpa [Place.path] using hpre
    · exact hF.base_disj hB (Ne.symm hcB) hcg hcin o hoB ⟨lb', hr', ρ, hρ⟩
  -- die Bereiche der Basen im neuen Zustand
  have hvf : ∀ y, (Γ.get y).isSome → G y = none → ∀ x, VFoot s' E y x ↔
      (y = B ∧ ((VFoot s E B x ∧ ¬ Fw x) ∨ V' x)) ∨ (y ≠ B ∧ VFoot s E y x) := by
    intro y hy hgy x
    by_cases hyB : y = B
    · subst hyB
      constructor
      · rintro ⟨lb', hr', hx⟩
        have := RootVal.det hr' hr; rw [this] at hx
        have hn := htree lb CB FB hO ((hO.foot o).mpr ⟨_, hreach⟩)
          (fun x h1 h2 => hV'B x h1 ⟨lb, hr, (hO.foot x).mp h2⟩)
        rcases (hn.foot x).mpr hx with ⟨h1, h2⟩ | h1
        · exact Or.inl ⟨rfl, Or.inl ⟨⟨lb, hr, (hO.foot x).mp h1⟩, h2⟩⟩
        · exact Or.inl ⟨rfl, Or.inr h1⟩
      · rintro (⟨_, h⟩ | ⟨h, _⟩)
        · have hn := htree lb CB FB hO ((hO.foot o).mpr ⟨_, hreach⟩)
            (fun x h1 h2 => hV'B x h1 ⟨lb, hr, (hO.foot x).mp h2⟩)
          refine ⟨lb, hr, (hn.foot x).mp ?_⟩
          rcases h with ⟨⟨lb'', hr'', h1⟩, h2⟩ | h1
          · have := RootVal.det hr'' hr; rw [this] at h1
            exact Or.inl ⟨(hO.foot x).mpr h1, h2⟩
          · exact Or.inr h1
        · exact absurd rfl h
    · constructor
      · rintro ⟨lb', hr', hx⟩
        refine Or.inr ⟨hyB, lb', hr', ?_⟩
        obtain ⟨Cy, Fy, hOy⟩ := hF.root_tree hy hgy hr'
        have hoy : ¬ Fy o := fun h => hF.base_disj hB (Ne.symm hyB) hgy hy o hoB
          ⟨lb', hr', (hOy.foot o).mp h⟩
        have hOy' := hOy.frame (s' := s') (fun x hx => Sim.of_eq (hne_o x (fun e => hoy (e ▸ hx)))) hkeep
        exact (hOy.foot x).mp ((hOy'.foot x).mpr hx)
      · rintro (⟨h, _⟩ | ⟨_, lb', hr', hx⟩)
        · exact absurd h hyB
        · refine ⟨lb', hr', ?_⟩
          obtain ⟨Cy, Fy, hOy⟩ := hF.root_tree hy hgy hr'
          have hoy : ¬ Fy o := fun h => hF.base_disj hB (Ne.symm hyB) hgy hy o hoB
            ⟨lb', hr', (hOy.foot o).mp h⟩
          have hOy' := hOy.frame (s' := s') (fun x hx => Sim.of_eq (hne_o x (fun e => hoy (e ▸ hx)))) hkeep
          exact (hOy'.foot x).mp ((hOy.foot x).mpr hx)
  -- getrennte Bereiche im neuen Zustand
  have hdisj : ∀ y y', y ≠ y' → (Writer Γ G y ∨ Writer Γ G y') → (Γ.get y).isSome → G y = none →
      (Γ.get y').isSome → G y' = none → Disj (VFoot s' E y) (VFoot s' E y') := by
    have one : ∀ y y', y ≠ y' → Writer Γ G y → (Γ.get y).isSome → G y = none →
        (Γ.get y').isSome → G y' = none → Disj (VFoot s' E y) (VFoot s' E y') := by
      intro y y' hne hW hy hgy hy' hgy' x h1 h2
      rcases (hvf y hy hgy x).mp h1 with ⟨rfl, ⟨h1, _⟩ | h1⟩ | ⟨hyB, h1⟩ <;>
        rcases (hvf y' hy' hgy' x).mp h2 with ⟨rfl, ⟨h2, _⟩ | h2⟩ | ⟨hyB', h2⟩
      · exact hne rfl
      · exact hne rfl
      · exact hF.base_disj hB hyB'.symm hgy' hy' x h1 h2
      · exact hne rfl
      · exact hne rfl
      · exact hdis x h1 ((hF.occ_iff s x).mpr ⟨y', hy', hgy', h2⟩)
      · exact hF.base_disj hB hyB.symm hgy hy x h2 h1
      · exact hdis x h2 ((hF.occ_iff s x).mpr ⟨y, hy, hgy, h1⟩)
      · exact hF.base_disj hW hne hgy' hy' x h1 h2
    intro y y' hne hW hy hgy hy' hgy'
    rcases hW with hW | hW
    · exact one y y' hne hW hy hgy hy' hgy'
    · exact fun x h1 h2 => one y' y (Ne.symm hne) hW hy' hgy' hy hgy x h2 h1
  have hownW : ∀ y C z, Γ.get y = some (.own C, z) → Writer Γ G y ∧ (Γ.get y).isSome ∧ G y = none := by
    intro y C z hy
    have hg : G y = none := by
      cases h : G y with
      | none => rfl
      | some e => obtain ⟨κ, C', h'⟩ := hF.ghost y e h; rw [hy] at h'; cases κ <;> cases h'
    exact ⟨⟨hg, Or.inl ⟨C, z, hy⟩⟩, by simp [hy], hg⟩
  -- die Invariante im neuen Zustand
  have hframe : FrameOk P Γ L s' E G := by
    refine ⟨hF.nodup, ?_, hF.stale, hF.ghost, hF.loans, hF.ancIn, ?_, ?_, ?_, ?_⟩
    · intro x t z hx
      have hv := hF.vars x t z hx
      -- ein Baum an einer Basis im neuen Zustand
      have tree' : ∀ l C F, RootVal E x l → G x = none → ObjT P s l C F →
          ∃ F', ObjT P s' l C F' := by
        intro l C F hrx hgx hOx
        by_cases hxB : x = B
        · subst hxB
          have := RootVal.det hrx hr; subst this
          exact ⟨_, htree l C F hOx ((hOx.foot o).mpr ⟨_, hreach⟩)
            (fun y h1 h2 => hV'B y h1 ⟨l, hr, (hOx.foot y).mp h2⟩)⟩
        · have hoy : ¬ F o := fun h => hF.base_disj hB (Ne.symm hxB) hgx (by simp [hx]) o hoB
            ⟨l, hrx, (hOx.foot o).mp h⟩
          exact ⟨F, hOx.frame (fun y hy => Sim.of_eq (hne_o y (fun e => hoy (e ▸ hy)))) hkeep⟩
      cases t with
      | int => exact hv
      | own C =>
        obtain ⟨v, h1, h2⟩ := hv
        refine ⟨v, h1, ?_⟩
        rcases h2 with h2 | ⟨l, F, rfl, hOx, hun⟩
        · exact Or.inl h2
        · obtain ⟨F', h⟩ := tree' l C F (Or.inl h1) (hownW x C z hx).2.2 hOx
          exact Or.inr ⟨l, F', rfl, h, by rw [hs']; exact Unsh.setCell hcell hun⟩
      | ref C | mutb C =>
        obtain ⟨hz, l, h1, h2⟩ := hv
        refine ⟨hz, l, h1, ?_⟩
        cases hgx : G x with
        | none =>
          rw [hgx] at h2
          obtain ⟨F, hOx⟩ := h2
          exact tree' l _ F (Or.inr h1) hgx hOx
        | some e =>
          obtain ⟨i, a⟩ := e
          rw [hgx] at h2
          obtain ⟨ht', cl, fsl, kl, hcl, hsl⟩ := h2
          refine ⟨by rw [hprot a (Or.inr ⟨x, i, hgx⟩)]; exact ht', ?_⟩
          by_cases hlo : l = o
          · subst hlo
            rw [hcell] at hcl; cases hcl
            exact ⟨_, _, _, by rw [hs']; exact St.cell_setCell_self hlt, hsl⟩
          · exact ⟨cl, fsl, kl, by rw [hne_o l hlo]; exact hcl, hsl⟩
      | shared C =>
        obtain ⟨v, h1, h2⟩ := hv
        refine ⟨v, h1, ?_⟩
        rcases h2 with h2 | ⟨l, rfl, hst⟩
        · exact Or.inl h2
        · exact Or.inr ⟨l, rfl, hst.keep hkeep⟩
      | weak C =>
        obtain ⟨v, h1, h2⟩ := hv
        refine ⟨v, h1, ?_⟩
        rcases h2 with h2 | ⟨l, rfl, hst⟩
        · exact Or.inl h2
        · exact Or.inr ⟨l, rfl, hst.keep hkeep⟩
    · intro j κ q hj
      rw [hprot _ (Or.inl ⟨j, κ, q, hj, rfl⟩)]
      exact hF.loanOk j κ q hj
    · intro y y' hne x h1 h2
      obtain ⟨C, z, l, hy, _, _⟩ := id h1
      obtain ⟨C', z', l', hy', _, _⟩ := id h2
      rw [← hF.vfoot_own s' hy] at h1
      rw [← hF.vfoot_own s' hy'] at h2
      obtain ⟨hW, hin1, hg1⟩ := hownW y C z hy
      obtain ⟨_, hin2, hg2⟩ := hownW y' C' z' hy'
      exact hdisj y y' hne (Or.inl hW) hin1 hg1 hin2 hg2 x h1 h2
    · intro y b x h1 h2
      obtain ⟨C, z, l, hy, _, _⟩ := id h1
      rw [← hF.vfoot_own s' hy] at h1
      obtain ⟨hW, hin1, hg1⟩ := hownW y C z hy
      have hb : ∃ κ C', Γ.get b = some (brw κ C', true) ∧ G b = none ∧ VFoot s' E b x := by
        rcases h2 with h2 | h2 <;> obtain ⟨C', l', hb, hgb, _, _⟩ := id h2
        · exact ⟨.ro, C', hb, hgb, by rw [hF.vfoot_base s' hb hgb]; exact h2⟩
        · exact ⟨.mut, C', hb, hgb, by rw [hF.vfoot_base s' hb hgb]; exact h2⟩
      obtain ⟨κ, C', hb, hgb, h2⟩ := hb
      have hne : y ≠ b := by intro e; subst e; rw [hy] at hb; cases κ <;> cases hb
      exact hdisj y b hne (Or.inl hW) hin1 hg1 (by simp [hb]) hgb x h1 h2
    · intro b b' hne x h1 h2
      obtain ⟨C, l, hb, hgb, _, _⟩ := id h1
      rw [← hF.vfoot_base s' (κ := .mut) hb hgb] at h1
      have hb' : ∃ κ C', Γ.get b' = some (brw κ C', true) ∧ G b' = none ∧ VFoot s' E b' x := by
        rcases h2 with h2 | h2 <;> obtain ⟨C', l', hb', hgb', _, _⟩ := id h2
        · exact ⟨.ro, C', hb', hgb', by rw [hF.vfoot_base s' hb' hgb']; exact h2⟩
        · exact ⟨.mut, C', hb', hgb', by rw [hF.vfoot_base s' hb' hgb']; exact h2⟩
      obtain ⟨κ, C', hb', hgb', h2⟩ := hb'
      exact hdisj b b' hne (Or.inl ⟨hgb, Or.inr ⟨C, hb⟩⟩) (by simp [hb]) hgb (by simp [hb']) hgb' x h1 h2
  -- der alte Teilbaum
  have hFwB : ∀ x, Fw x → VFoot s E B x := fun x hx => ⟨lb, hr, Foot.trans ⟨_, hreach⟩ (hFw x hx)⟩
  refine ⟨hoRes, hframe, ⟨Fw, hwv.frame (fun x hx => Sim.of_eq (hne_o x (fun e => hFwo (e ▸ hx)))) hkeep,
    ?_, fun x hx => ⟨hFw x hx, fun e => hFwo (e ▸ hx)⟩, ?_, htrees⟩, hne_o, hkeep, hprot⟩
  · intro x h1 h2
    obtain ⟨y, hy, hgy, h2⟩ := (hframe.occ_iff s' x).mp h2
    rcases (hvf y hy hgy x).mp h2 with ⟨_, ⟨_, h3⟩ | h3⟩ | ⟨hyB, h3⟩
    · exact h3 h1
    · exact hV'B x h3 (hFwB x h1)
    · exact hF.base_disj hB (Ne.symm hyB) hgy hy x (hFwB x h1) h3
  · intro x h
    obtain ⟨y, hW, h⟩ := (hframe.res_iff s' x).mp h
    rcases (hvf y (by
        rcases hW.2 with ⟨C, z, h⟩ | ⟨C, h⟩ <;> simp [h]) hW.1 x).mp h with
      ⟨rfl, ⟨h1, _⟩ | h1⟩ | ⟨_, h1⟩
    · exact Or.inl (hF.writer_res hB h1)
    · exact Or.inr h1
    · exact Or.inl (hF.writer_res hW h1)

/-- **Schreiben** über eine `shared`-Wurzel: Der Bereich des `shared`-Objekts ist von allem
getrennt, was der Rahmen belegt (`hOcc`), und vom neuen Wert (`hV'`); geschützte Orte unter
anderen `shared`-Wurzeln liegen in anderen Bereichen (`hPW`). Das sichern die Sperren. -/
theorem FrameOk.writeSh (hT : TableOk P) (hF : FrameOk P Γ L s E G) (hSL : ShOk P s E) {p : Place}
    {f : FName} {S : Ty} (hw : PlTy P Γ (.fld p f) S) (hwr : writable Γ (.fld p f) = true)
    (hal : allowed Γ L .mut (.fld p f) = true) {v' : Val} {V' : LSet} (hv' : VT P s v' S V')
    {l : Loc} (hl : E.get (canon G p).root = some (.sh l))
    (hOcc : Disj (Foot s l) (Occ Γ s E G)) (hV' : Disj V' (Foot s l))
    (hPW : ∀ c, Prot L G c → ∀ l', E.get c.root = some (.sh l') → c.root ≠ (canon G p).root →
      Disj (Foot s l') (Foot s l)) :
    ∃ o cd fs k w, target s E p = .ok o ∧ s.cell o = some (.live cd fs k) ∧
      fieldVal fs f = .ok w ∧ fs.find? (fun e => e.1 == f) = some (f, w) ∧ (fs.map Prod.fst).Nodup ∧
      Foot s l o ∧
      WriteOut P Γ L s E G V' S (s.setCell o (.live cd (FCres.setField fs f v') k)) w o := by
  cases hw with
  | O_Feld hp hcp hft =>
  rename_i τp cp
  obtain ⟨o, hres, cd, fs, k, hcell, hsub⟩ := hF.resolve hT hSL hp hcp
  obtain ⟨ht, htc, hg, hin, lb, CB, FB, hrS, hO, hreach⟩ := hres
  have hlb : lb = l := RootValS.det hrS (Or.inr hl)
  subst hlb
  obtain ⟨Co, Fo, hOo, _⟩ := hO.subtree hreach
  have hft' := Program.fieldTy_sub hT hsub hft
  obtain ⟨w, Fw, hfind, hwv, hFw, hFwo, htrees⟩ := setField_trees hT hcell hOo hft' hv'
  have hoL : Foot s lb o := ⟨_, hreach⟩
  refine ⟨o, cd, fs, k, w, ht, hcell, by simp [fieldVal, hfind], hfind, hOo.nodup hcell, hoL, ?_⟩
  obtain ⟨s', hs'⟩ : ∃ s', s' = s.setCell o (.live cd (FCres.setField fs f v') k) := ⟨_, rfl⟩
  rw [← hs'] at htrees ⊢
  have hne_o : ∀ x, x ≠ o → s'.cell x = s.cell x := fun x hx => by
    rw [hs']; exact St.cell_setCell_ne (Ne.symm hx)
  have hkeep : Keep s s' := by rw [hs']; exact keep_setCell hcell
  have hoOcc : ¬ Occ Γ s E G o := fun h => hOcc o hoL h
  have hu : ∀ x, Occ Γ s E G x → Sim (s'.cell x) (s.cell x) := fun x hx =>
    Sim.of_eq (hne_o x (fun e => hoOcc (e ▸ hx)))
  have hprot : ∀ c, Prot L G c → target s' E c = target s E c := by
    intro c hc
    obtain ⟨hcin, hcg, x, hx⟩ := hF.prot_base hc
    obtain ⟨lb', hr', hreach'⟩ := reach_of_targetS hx
    rw [hx, hs']
    refine target_setCell hcell (fun g hg => ownField_setField_ne hg) hr' hreach' ?_
    intro ρ hρ hpre
    rcases hr' with hr' | hr'
    · exact hoOcc ((hF.occ_iff s o).mpr ⟨_, hcin, hcg, lb', hr', ρ, hρ⟩)
    · by_cases hcB : c.root = (canon G p).root
      · rw [hcB, hl] at hr'; cases hr'
        have hρ' := hO.path_unique hρ hreach
        subst hρ'
        apply write_prot hF.loans hal hwr (by simp [Place.path]) hc
        refine ⟨by rw [canon_fld]; simp [Place.root, hcB], ?_⟩
        rw [canon_fld]; simpa [Place.path] using hpre
      · exact hPW c hc lb' hr' hcB o ⟨ρ, hρ⟩ hoL
  obtain ⟨hframe, hocc, hres⟩ := hF.detach hkeep hu hprot
  refine ⟨hframe, ⟨Fw, hwv.frame (fun x hx => Sim.of_eq (hne_o x (fun e => hFwo (e ▸ hx)))) hkeep,
    ?_, fun x hx => ⟨hFw x hx, fun e => hFwo (e ▸ hx)⟩, ?_, htrees⟩, hne_o, hkeep, hprot⟩
  · rw [hocc]; intro x h1 h2; exact hOcc x (Foot.trans hoL (hFw x h1)) h2
  · intro x h; rw [hres] at h; exact Or.inl h

end FCres
