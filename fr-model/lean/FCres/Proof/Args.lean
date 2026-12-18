import FCres.Proof.Expr

/-!
# Stufe B, Argumente und Loans

Einen Loan anhängen (`erlaubt_L` und `allowed_canon`), Schritte unter mehr Loans, die Argumente
eines Aufrufs (`SpecA`), `return e` (`SpecRet`) und `SpecE` im Ganzen.
-/

namespace FCres

set_option linter.unusedSectionVars false
variable [Bolt]

open LSet

variable {P : Program} {Γ : Ctx} {L : Loans} {s : St} {E : Env} {G : Ghost}

/-! ## Loans anhängen -/

theorem PlTy.root_some {Γ : Ctx} : ∀ {p : Place} {τ : Ty}, PlTy P Γ p τ → (Γ.get p.root).isSome
  | .var _, _, .O_Var hx => by simp [Place.root, hx]
  | .fld _ _, _, .O_Feld hp _ _ => by simpa [Place.root] using hp.root_some

theorem Under.append {L Lb : Loans} {y z : Var} (h : Under G L y z) : Under G (L ++ Lb) y z := by
  induction h with
  | refl => exact .refl _
  | up hy hi _ ih =>
    exact .up hy (by rw [List.getElem?_append_left (List.getElem?_eq_some_iff.mp hi).1]; exact hi) ih

theorem InChain.append {L Lb : Loans} {y : Var} {j : Nat} (h : InChain G L y j) :
    InChain G (L ++ Lb) y j := by
  obtain ⟨z, a, hu, hz⟩ := h; exact ⟨z, a, hu.append, hz⟩

theorem getElem?_snoc {α : Type} {L : List α} {x : α} {j : Nat} {y : α} (h : (L ++ [x])[j]? = some y) :
    (j < L.length ∧ L[j]? = some y) ∨ (j = L.length ∧ y = x) := by
  by_cases hj : j < L.length
  · left; rw [List.getElem?_append_left hj] at h; exact ⟨hj, h⟩
  · right
    have hlt := (List.getElem?_eq_some_iff.mp h).1
    simp at hlt
    have : j = L.length := by omega
    subst this
    simp at h; exact ⟨rfl, h.symm⟩

theorem LoanStruct.addLoan (hS : LoanStruct Γ L G) {k : Kind} {q : Place}
    (hG : ∀ y i a, G y = some (i, a) → i < L.length) (ha : allowed Γ L k q = true)
    (hw : k = .mut → writable Γ q = true) (hq : (Γ.get q.root).isSome) :
    LoanStruct Γ (L ++ [(k, q)]) G where
  hold y i a hy := by
    obtain ⟨κ, q', π, κy, C, h1, h2⟩ := hS.hold y i a hy
    exact ⟨κ, q', π, κy, C, by rw [List.getElem?_append_left (hG y i a hy)]; exact h1, h2⟩
  base := hS.base
  inj := hS.inj
  mutW j q' hj := by
    rcases getElem?_snoc hj with ⟨_, h⟩ | ⟨_, h⟩
    · exact hS.mutW j q' h
    · cases h; exact hw rfl
  roots j κ q' hj := by
    rcases getElem?_snoc hj with ⟨_, h⟩ | ⟨_, h⟩
    · exact hS.roots j κ q' h
    · cases h; exact hq
  pair i j κi qi κj qj hij hi hj hc := by
    rcases getElem?_snoc hi with ⟨_, hi'⟩ | ⟨rfl, hi'⟩ <;>
      rcases getElem?_snoc hj with ⟨_, hj'⟩ | ⟨rfl, hj'⟩
    · rcases hS.pair i j κi qi κj qj hij hi' hj' hc with h | h | h
      · exact Or.inl h
      · exact Or.inr (Or.inl h.append)
      · exact Or.inr (Or.inr h.append)
    · cases hj'
      rcases allowed_canon hS ha hw hi' hc.symm with ⟨h1, h2⟩ | h
      · exact Or.inl ⟨h2, h1⟩
      · exact Or.inr (Or.inr h.append)
    · cases hi'
      rcases allowed_canon hS ha hw hj' hc with ⟨h1, h2⟩ | h
      · exact Or.inl ⟨h1, h2⟩
      · exact Or.inr (Or.inl h.append)
    · exact absurd rfl hij

theorem FrameOk.addLoan (hF : FrameOk P Γ L s E G) {k : Kind} {q : Place}
    (ha : allowed Γ L k q = true) (hw : k = .mut → writable Γ q = true) (hq : (Γ.get q.root).isSome)
    {o : Loc} (ht : target s E (canon G q) = .ok o) : FrameOk P Γ (L ++ [(k, q)]) s E G :=
  { hF with
    loans := hF.loans.addLoan hF.ghost_lt ha hw hq
    loanOk := fun j κ q' hj => by
      rcases getElem?_snoc hj with ⟨_, h⟩ | ⟨_, h⟩
      · exact hF.loanOk j κ q' h
      · cases h; exact ⟨o, ht⟩ }

theorem Prot.append {Lb : Loans} {c : Place} (h : Prot L G c) : Prot (L ++ Lb) G c :=
  prot_prefix ⟨Lb, rfl⟩ h

/-- Ein Schritt unter mehr Loans ist ein Schritt unter weniger: Er ändert weniger. -/
theorem Step.unLoan {Lx : Loans} {Γ' : Ctx} {L' : Loans} {s' : St} {E' : Env} {V : LSet}
    (h : Step P Γ (L ++ Lx) s E G Γ' L' s' E' V) : Step P Γ L s E G Γ' L' s' E' V :=
  { h with
    unch := fun x hx hn => h.unch x hx (fun ⟨h1, h2⟩ => hn ⟨h1, fun h3 => h2 (frz_prefix ⟨Lx, rfl⟩ h3)⟩)
    prot := fun c hc => h.prot c hc.append }

/-- Ein Ziel mit Basis im Rahmen ist ein lebendes Objekt ohne `shared`-Zustand. -/
theorem FrameOk.target_live (hF : FrameOk P Γ L s E G) {c : Place} (hin : (Γ.get c.root).isSome)
    (hg : G c.root = none) {o : Loc} (ht : target s E c = .ok o) :
    ∃ cd fs, s.cell o = some (.live cd fs none) := by
  obtain ⟨lb, hr, hreach⟩ := reach_of_target ht (fun l => hF.no_sh _ l)
  obtain ⟨CB, FB, hO⟩ := hF.root_tree hin hg hr
  exact hO.live o ((hO.foot o).mpr ⟨_, hreach⟩)

theorem FrameOk.prot_live (hF : FrameOk P Γ L s E G) {c : Place} (hc : Prot L G c) {o : Loc}
    (ht : target s E c = .ok o) : ∃ cd fs, s.cell o = some (.live cd fs none) := by
  obtain ⟨hin, hg, _⟩ := hF.prot_base hc
  exact hF.target_live hin hg ht

/-- Die Klasse eines geschützten Ziels bleibt über einen Schritt. -/
theorem Step.prot_cell {Γ' : Ctx} {L' : Loans} {s' : St} {E' : Env} {V : LSet}
    (h : Step P Γ L s E G Γ' L' s' E' V) (hL : ∃ Lb, L' = L ++ Lb) {c : Place} (hc : Prot L G c)
    {o : Loc} (ht : target s E c = .ok o) {cd : CName} {fs : List (FName × Val)}
    (hcell : s.cell o = some (.live cd fs none)) :
    target s' E' c = .ok o ∧ ∃ fs', s'.cell o = some (.live cd fs' none) := by
  have ht' : target s' E' c = .ok o := by rw [h.prot c hc, ht]
  obtain ⟨cd', fs', hc'⟩ := h.frame.prot_live (prot_prefix hL hc) ht'
  refine ⟨ht', fs', ?_⟩
  rcases h.keep.live o cd fs none hcell with h1 | ⟨fs'', k'', h1⟩
  · rw [hc'] at h1; cases h1
  · rw [hc'] at h1; cases h1; exact hc'

theorem ArgVals.prefix_loans {s₁ : St} {E₁ : Env} : ∀ {Ts : List Ty} {vs : List Val} {Lb : Loans} {W : LSet},
    ArgVals P s₁ E₁ G Ts vs Lb W → vs.length = Ts.length
  | _, _, _, _, .nil => rfl
  | _, _, _, _, .val _ _ rest => by simp [rest.prefix_loans]
  | _, _, _, _, .brw _ _ _ rest => by simp [rest.prefix_loans]

section
variable (hWT : WellTyped P) (hNS : NoShare P)
include hWT

theorem spec_e_succ {n : Nat} (ih : AllSpec P n) : SpecE P (n + 1) := by
  intro Γ L e S Γ' s E G hty hns hF
  cases e with
  | num => exact spec_e_num hty hF
  | copy => exact spec_e_copy hWT hty hF
  | move => exact spec_e_move hty hF
  | new => exact spec_e_new hWT ih hty hns hF
  | share => simp [Expr.noSh] at hns
  | demote => exact spec_e_demote ih hty hns hF
  | replace => exact spec_e_replace hWT ih hty hns hF
  | call => exact spec_e_call ih hty hns hF
  | bin => exact spec_e_bin ih hty hns hF

omit hWT in
theorem spec_ret_succ {n : Nat} (ih : AllSpec P n) : SpecRet P (n + 1) := by
  intro Γ L e S Γ' s E G hty hns hF
  exact ih.e Γ L e S Γ' s E G hty hns hF

theorem spec_a_succ {n : Nat} (ih : AllSpec P n) : SpecA P (n + 1) := by
  intro Γ L as Ts Γ' L' s E G hty hns hF
  have hT := hWT.table
  cases hty with
  | nil =>
    exact ⟨[], emp, by simp, rfl, .nil, fun _ h _ => h, (Step.refl hF).monoV (fun _ h => h)⟩
  | R_5_8_val he hsub has =>
    rename_i e S₀ T Ts₀ Γ₁ as₀
    simp only [Args.noSh, Arg.noSh, Bool.and_eq_true] at hns
    simp only [evalArgs, Out.bind_def]
    refine Out.Safe.seqB (ih.e _ _ _ _ _ _ _ _ he hns.1 hF) ?_
    rintro ⟨v, s₁, E₁⟩ ⟨V, h₁, hv, hd⟩
    refine Out.Safe.seqB (ih.a _ _ _ _ _ _ _ _ _ has hns.2 h₁.frame) ?_
    rintro ⟨vs, s₂, E₂, hs⟩ ⟨Lb, W, hL, hhs, hav, hdW, h₂⟩
    obtain ⟨hv₂, hd₂, hVW⟩ := h₂.carry h₁.frame has.ext hv hd
    refine ⟨Lb, uni V W, hL, hhs, .val (hv₂.sub hT hsub) hVW hav, ?_, h₁.trans h₂ ⟨[], by simp⟩ he.ext⟩
    intro x h1 h2
    rcases h1 with h1 | h1
    · exact hd₂ x h1 h2
    · exact hdW x h1 h2
  | R_5_9_brw hp hc ha hw hsub has =>
    rename_i ln k q τ c T as₀ Ts₀
    simp only [evalArgs, Out.bind_def, hF.lockPl_ok, Out.bind]
    obtain ⟨o, hres, cd, fs, hcell, hcd⟩ := hF.resolve hT hp hc
    obtain ⟨ht, htc, _⟩ := hres
    simp only [ht]
    have hF' := hF.addLoan ha hw hp.root_some htc
    refine Out.Safe.seqB (ih.a _ _ _ _ _ _ _ _ _ has hns hF') ?_
    rintro ⟨vs, s₂, E₂, hs⟩ ⟨Lb, W, hL, hhs, hav, hdW, h₂⟩
    have hpr : Prot (L ++ [(k, q)]) G (canon G q) :=
      Or.inl ⟨L.length, k, q, by simp, rfl⟩
    obtain ⟨ht₂, fs₂, hc₂⟩ := h₂.prot_cell ⟨Lb, hL⟩ hpr htc
      (by obtain ⟨cd', fs', h⟩ := hF'.prot_live hpr htc; rw [hcell] at h; cases h; exact hcell)
    refine ⟨(k, q) :: Lb, W, by simp [hL], by simp only at hhs ⊢; simp [hhs], .brw hsub ht₂ ⟨cd, fs₂, hc₂, hcd⟩ hav, hdW,
      h₂.unLoan⟩

end

end FCres
