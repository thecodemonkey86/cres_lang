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

/-- Das Ergebnis eines Schreibschritts. -/
structure WriteOut (P : Program) (Γ : Ctx) (L : Loans) (s : St) (E : Env) (G : Ghost) (V' : LSet)
    (S : Ty) (s' : St) (w : Val) : Prop where
  frame : FrameOk P Γ L s' E G
  old : ∃ Fw, VT P s' w S Fw ∧ Disj Fw (Occ Γ s' E G) ∧
    ∀ x, Res Γ s' E G x ∨ Fw x → Res Γ s E G x ∨ V' x
  unch : ∀ x, ¬ Res Γ s E G x → s'.cell x = s.cell x
  keep : Keep s s'
  prot : ∀ c, Prot L G c → target s' E c = target s E c

theorem keep_setCell {s : St} {o : Loc} {c : CName} {fs fs' : List (FName × Val)} {k k' : Option ShSt}
    (hc : s.cell o = some (.live c fs k)) : Keep s (s.setCell o (.live c fs' k')) := by
  refine ⟨by simp, fun l c' fs'' k'' h => ?_, fun l h => ?_⟩
  · by_cases hl : l = o
    · subst hl; rw [hc] at h; cases h
      exact Or.inr ⟨fs', k', St.cell_setCell_self (St.cell_lt hc)⟩
    · exact Or.inr ⟨fs'', k'', by rw [St.cell_setCell_ne (Ne.symm hl)]; exact h⟩
  · by_cases hl : l = o
    · subst hl; rw [hc] at h; cases h
    · rw [St.cell_setCell_ne (Ne.symm hl)]; exact h

/-- **Schreiben.** -/
theorem FrameOk.write (hT : TableOk P) (hF : FrameOk P Γ L s E G) {p : Place} {f : FName}
    {S : Ty} (hw : PlTy P Γ (.fld p f) S) (hwr : writable Γ (.fld p f) = true)
    (hal : allowed Γ L .mut (.fld p f) = true) {v' : Val} {V' : LSet} (hv' : VT P s v' S V')
    (hdis : Disj V' (Occ Γ s E G)) :
    ∃ o cd fs w, target s E p = .ok o ∧ s.cell o = some (.live cd fs none) ∧
      fieldVal fs f = .ok w ∧
      WriteOut P Γ L s E G V' S (s.setCell o (.live cd (FCres.setField fs f v') none)) w := by
  cases hw with
  | O_Feld hp hcp hft =>
  rename_i τp cp
  obtain ⟨o, hres, cd, fs, hcell, hsub⟩ := hF.resolve hT hp hcp
  have hres' := hres
  obtain ⟨ht, htc, hg, hin, lb, CB, FB, hr, hO, hreach⟩ := hres'
  have hwp : writable Γ p = true := by unfold writable at hwr ⊢; exact hwr
  have hB := hF.writer_of hres hwp
  obtain ⟨B, hBdef⟩ : ∃ B, B = (canon G p).root := ⟨_, rfl⟩
  rw [← hBdef] at hB hg hin hr
  -- das Objekt und sein Feld
  obtain ⟨Co, Fo, hOo, hFo⟩ := hO.subtree hreach
  have hft' := Program.fieldTy_sub hT hsub hft
  obtain ⟨w, Fw, hfind, hwv, hFw⟩ : ∃ w Fw, fs.find? (fun e => e.1 == f) = some (f, w) ∧
      VT P s w S Fw ∧ Sub Fw (Foot s o) ∧ ¬ Fw o := by
    cases hOo with
    | mk hc0 _ hn hfo hl =>
      rw [hcell] at hc0; cases hc0
      obtain ⟨w, Fw, h1, h2, h3⟩ := FT.find_ty hfo (fieldTy_find hft')
      refine ⟨w, Fw, h1, h2, fun x hx => ?_, fun h => hl (h3 _ h)⟩
      exact (ObjT.foot (.mk hcell ‹_› hn hfo hl) x).mp (Or.inr (h3 x hx))
  obtain ⟨hFw, hFwo⟩ := hFw
  refine ⟨o, cd, fs, w, ht, hcell, by simp [fieldVal, hfind], ?_⟩
  obtain ⟨s', hs'⟩ : ∃ s', s' = s.setCell o (.live cd (FCres.setField fs f v') none) := ⟨_, rfl⟩
  rw [← hs']
  have hlt : o < s.heap.size := St.cell_lt hcell
  have hne_o : ∀ x, x ≠ o → s'.cell x = s.cell x := fun x hx => by
    rw [hs']; exact St.cell_setCell_ne (Ne.symm hx)
  -- der Bereich der Basis
  have hFB : ∀ x, FB x ↔ Foot s lb x := hO.foot
  have hoB : VFoot s E B o := ⟨lb, hr, ⟨_, hreach⟩⟩
  have hoRes : Res Γ s E G o := hF.writer_res hB hoB
  have hV'B : ∀ x, V' x → ¬ VFoot s E B x := by
    intro x h1 h2
    exact hdis x h1 ((hF.occ_iff s x).mpr ⟨B, hin, hB.1, h2⟩)
  -- neuer Teilbaum an o
  obtain ⟨R', hR'⟩ : ∃ R' : LSet, R' = uni (dif (Foot s o) Fw) V' := ⟨_, rfl⟩
  have hhole : ∀ C F, ObjT P s o C F → ObjT P s' o C R' := by
    intro C F hOC
    have hFe : F = Foot s o := LSet.ext (hOC.foot)
    have := hOC.setField hcell hfind hft' hwv hv' (fun x h1 h2 => hV'B x h1
      ⟨lb, hr, Foot.trans ⟨_, hreach⟩ ((hOC.foot x).mp h2)⟩)
    rw [hFe, ← hs', ← hR'] at this; exact this
  -- jeder Baum, der o enthält, wird neu getypt
  have htree : ∀ l₀ C₀ A, ObjT P s l₀ C₀ A → A o → (∀ x, V' x → ¬ A x) →
      ObjT P s' l₀ C₀ (uni (dif A Fw) V') := by
    intro l₀ C₀ A hA hoA hVA
    have hh : HoleHyp P s s' l₀ C₀ A (· = o) (fun _ => R') := by
      refine ⟨hA, ?_, ?_, ?_, ?_, ?_⟩
      · intro x ⟨_, hx⟩
        apply hne_o
        intro hxo
        exact hx o rfl hoA (by rw [hxo]; exact Foot.self ⟨_, _, _, hcell⟩)
      · intro h hh _ C F hOC
        have hh' : h = o := hh
        rw [hh'] at hOC ⊢; exact hhole C F hOC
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
  -- Ziele geschützter Orte bleiben
  have hprot : ∀ c, Prot L G c → target s' E c = target s E c := by
    intro c hc
    obtain ⟨hcin, hcg, x, hx⟩ := hF.prot_base hc
    obtain ⟨lb', hr', hreach'⟩ := reach_of_target hx (fun l => hF.no_sh _ l)
    rw [hx, hs']
    refine target_setCell hcell (fun g hg => ownField_setField_ne hg) hr' hreach' ?_
    intro ρ hρ hpre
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
        have hOy' := hOy.frame (s' := s') (fun x hx => hne_o x (fun e => hoy (e ▸ hx)))
        exact (hOy.foot x).mp ((hOy'.foot x).mpr hx)
      · rintro (⟨h, _⟩ | ⟨_, lb', hr', hx⟩)
        · exact absurd h hyB
        · refine ⟨lb', hr', ?_⟩
          obtain ⟨Cy, Fy, hOy⟩ := hF.root_tree hy hgy hr'
          have hoy : ¬ Fy o := fun h => hF.base_disj hB (Ne.symm hyB) hgy hy o hoB
            ⟨lb', hr', (hOy.foot o).mp h⟩
          have hOy' := hOy.frame (s' := s') (fun x hx => hne_o x (fun e => hoy (e ▸ hx)))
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
          exact ⟨F, hOx.frame (fun y hy => hne_o y (fun e => hoy (e ▸ hy)))⟩
      cases t with
      | int => exact hv
      | own C =>
        obtain ⟨v, h1, h2⟩ := hv
        refine ⟨v, h1, ?_⟩
        rcases h2 with h2 | ⟨l, F, rfl, hOx⟩
        · exact Or.inl h2
        · obtain ⟨F', h⟩ := tree' l C F (Or.inl h1) (hownW x C z hx).2.2 hOx
          exact Or.inr ⟨l, F', rfl, h⟩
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
          obtain ⟨ht', cl, fsl, hcl, hsl⟩ := h2
          refine ⟨by rw [hprot a (Or.inr ⟨x, i, hgx⟩)]; exact ht', ?_⟩
          by_cases hlo : l = o
          · subst hlo
            rw [hcell] at hcl; cases hcl
            exact ⟨_, _, by rw [hs']; exact St.cell_setCell_self hlt, hsl⟩
          · exact ⟨cl, fsl, by rw [hne_o l hlo]; exact hcl, hsl⟩
      | shared => exact hv.elim
      | weak => exact hv.elim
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
  refine ⟨hframe, ⟨Fw, hwv.frame (fun x hx => hne_o x (fun e => hFwo (e ▸ hx))), ?_, ?_⟩, ?_,
    by rw [hs']; exact keep_setCell hcell, hprot⟩
  · intro x h1 h2
    obtain ⟨y, hy, hgy, h2⟩ := (hframe.occ_iff s' x).mp h2
    rcases (hvf y hy hgy x).mp h2 with ⟨_, ⟨_, h3⟩ | h3⟩ | ⟨hyB, h3⟩
    · exact h3 h1
    · exact hV'B x h3 (hFwB x h1)
    · exact hF.base_disj hB (Ne.symm hyB) hgy hy x (hFwB x h1) h3
  · rintro x (h | h)
    · obtain ⟨y, hW, h⟩ := (hframe.res_iff s' x).mp h
      rcases (hvf y (by
          rcases hW.2 with ⟨C, z, h⟩ | ⟨C, h⟩ <;> simp [h]) hW.1 x).mp h with
        ⟨rfl, ⟨h1, _⟩ | h1⟩ | ⟨_, h1⟩
      · exact Or.inl (hF.writer_res hB h1)
      · exact Or.inr h1
      · exact Or.inl (hF.writer_res hW h1)
    · exact Or.inl (hF.writer_res hB (hFwB x h))
  · intro x hx
    apply hne_o
    rintro rfl
    exact hx hoRes

end FCres
