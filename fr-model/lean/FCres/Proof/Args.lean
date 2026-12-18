import FCres.Proof.Expr

/-!
# Stufe C, Argumente und Loans

Einen Loan anhängen (`erlaubt_L` und `allowed_canon`), Schritte unter mehr Loans, die Argumente
eines Aufrufs (`SpecA`), `return e` (`SpecRet`) und `SpecE` im Ganzen. Ein Borrow-Argument über
eine `shared`-Wurzel sperrt die Zelle; Werte, die schon ausgewertet sind, zählen während der
übrigen Argumente im äußeren Anteil (`Outer.addX`).
-/

namespace FCres

set_option linter.unusedSectionVars false
variable [Bolt]

open LSet

variable {P : Program} {Γ : Ctx} {L : Loans} {s : St} {E : Env} {G : Ghost} {o : Outer}

/-! ## Zwischenwerte im äußeren Anteil -/

def Outer.addX (o : Outer) (Y : Loc → Nat) : Outer := { o with X := fun l => o.X l + Y l }

theorem FrameC.addX (h : FrameC Γ L s E G o) (Y : Loc → Nat) : FrameC Γ L s E G (o.addX Y) :=
  ⟨h.envNd, h.own, h.base, fun h' hh => by
    have := h.opin h' hh; show 0 < o.X h'.1 + Y h'.1; omega, h.bfree⟩

theorem FrameC.ofX {Y : Loc → Nat} (h : FrameC Γ L s E G (o.addX Y)) (hop : ∀ h ∈ o.H, 0 < o.X h.1) :
    FrameC Γ L s E G o :=
  ⟨h.envNd, h.own, h.base, hop, h.bfree⟩

theorem Step.ofX {Y : Loc → Nat} {Γ' : Ctx} {L' : Loans} {s' : St} {E' : Env} {V : LSet}
    (h : Step P Γ L s E G (o.addX Y) Γ' L' s' E' V) (hop : ∀ h ∈ o.H, 0 < o.X h.1) :
    Step P Γ L s E G o Γ' L' s' E' V :=
  { h with frameC := h.frameC.ofX hop }

theorem HeapC.toX {Y : Loc → Nat} (h : HeapC P L s E o Y) : HeapC P L s E (o.addX Y) (fun _ => 0) :=
  HeapOk.congr_T h (fun l => by simp only [Outer.addX]; omega)

theorem HeapC.ofX {Y W : Loc → Nat} (h : HeapC P L s E (o.addX Y) W) :
    HeapC P L s E o (fun l => Y l + W l) :=
  HeapOk.congr_T h (fun l => by simp only [Outer.addX]; omega)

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
    (h : Step P Γ (L ++ Lx) s E G o Γ' L' s' E' V) : Step P Γ L s E G o Γ' L' s' E' V :=
  { h with
    unch := fun x hx hn => h.unch x hx (fun ⟨h1, h2⟩ => hn ⟨h1, fun h3 => h2 (frz_prefix ⟨Lx, rfl⟩ h3)⟩)
    prot := fun c hc => h.prot c hc.append
    lroots := fun j κ q hj => h.lroots j κ q
      (by rw [List.getElem?_append_left (List.getElem?_eq_some_iff.mp hj).1]; exact hj) }

/-- Ein Ziel ist ein lebendes Objekt. -/
theorem target_liveAt {c : Place} {t : Loc} (ht : target s E c = .ok t) :
    ∃ cd fs k, s.cell t = some (.live cd fs k) := by
  obtain ⟨l, _, hr⟩ := reach_of_targetS ht
  exact hr.live_end

/-- Die Klasse eines geschützten Ziels bleibt über einen Schritt. -/
theorem Step.prot_cell {Γ' : Ctx} {L' : Loans} {s' : St} {E' : Env} {V : LSet}
    (h : Step P Γ L s E G o Γ' L' s' E' V) {c : Place} (hc : Prot L G c)
    {t : Loc} (ht : target s E c = .ok t) {cd : CName} {fs : List (FName × Val)} {k : Option ShSt}
    (hcell : s.cell t = some (.live cd fs k)) :
    target s' E' c = .ok t ∧ ∃ fs' k', s'.cell t = some (.live cd fs' k') := by
  have ht' : target s' E' c = .ok t := by rw [h.prot c hc, ht]
  obtain ⟨cd', fs', k', hc'⟩ := target_liveAt ht'
  refine ⟨ht', ?_⟩
  rcases h.keep.live t cd fs k hcell with h1 | h1
  · rw [hc'] at h1; cases h1
  · exact h1

theorem ArgVals.prefix_loans {s₁ : St} {E₁ : Env} : ∀ {Ts : List Ty} {vs : List Val} {Lb : Loans} {W : LSet},
    ArgVals P s₁ E₁ G Ts vs Lb W → vs.length = Ts.length
  | _, _, _, _, .nil => rfl
  | _, _, _, _, .val _ _ rest => by simp [rest.prefix_loans]
  | _, _, _, _, .brw _ _ _ rest => by simp [rest.prefix_loans]

/-- Ein Borrow-Argument sperrt die `shared`-Wurzel seines Orts; die Zellen bleiben bis auf den
Sperrzustand. -/
theorem lock_stepS (hF : FrameOk P Γ L s E G) (hC : FrameC Γ L s E G o)
    (hH : HeapC P L s E o (fun _ => 0)) (q : Place) (k : Kind) :
    (lockPl s E q k).Safe (fun r => Step P Γ L s E G o Γ L r.1 E emp ∧
      HeapC P (L ++ [(k, q)]) r.1 E o (fun _ => 0) ∧ r.2 = locksOf [(k, q)] E ∧
      ∀ x, Sim (r.1.cell x) (s.cell x)) := by
  have hHs : HeapOk P s o.Z _ (locksOf L E ++ o.H) := hH
  rcases lockPl_cases (E := E) hHs (fun l => by omega) q k with
    ⟨hsr, hlk⟩ | ⟨l, c, fs, rc, b, hsr, hc, hz, hok, hlk⟩ | ⟨hlk, hb⟩
  · rw [hlk]
    have hq : locksOf [(k, q)] E = [] := by
      simp only [locksOf, List.filterMap_cons, List.filterMap_nil, lockOf]
      unfold sharedRoot at hsr
      revert hsr
      cases E.get q.root with
      | none => simp
      | some v => cases v <;> simp
    refine ⟨Step.refl hF hC, ?_, hq.symm, fun x => Sim.refl _⟩
    show HeapOk P s o.Z _ (locksOf (L ++ [(k, q)]) E ++ o.H)
    rw [locksOf_append, hq, List.append_nil]; exact hH
  · rw [hlk]
    have hq : locksOf [(k, q)] E = [(l, k)] := by
      simp only [locksOf, List.filterMap_cons, List.filterMap_nil, lockOf]
      unfold sharedRoot at hsr
      revert hsr
      cases E.get q.root with
      | none => simp
      | some v => cases v <;> simp
    obtain ⟨hsim, hact, hkeep⟩ := lock_sim (b' := b.acquire k) hc
    refine ⟨(Step.ofSim hF hC hsim (hact o.Z) hkeep).1, ?_, hq.symm, hsim⟩
    show HeapOk P _ o.Z _ (locksOf (L ++ [(k, q)]) E ++ o.H)
    rw [locksOf_append, hq, List.append_assoc]
    exact HeapOk.acquire (A := locksOf L E) (B := o.H) hHs hc hz hok
  · rw [hlk]; exact hb

/-- Ein Borrow-Argument sperrt die `shared`-Wurzel seines Orts. -/
theorem lock_step (hF : FrameOk P Γ L s E G) (hC : FrameC Γ L s E G o)
    (hH : HeapC P L s E o (fun _ => 0)) (q : Place) (k : Kind) :
    (lockPl s E q k).Safe (fun r => Step P Γ L s E G o Γ L r.1 E emp ∧
      HeapC P (L ++ [(k, q)]) r.1 E o (fun _ => 0) ∧ r.2 = locksOf [(k, q)] E) :=
  (lock_stepS hF hC hH q k).mono (fun _ h => ⟨h.1, h.2.1, h.2.2.1⟩)

section
variable (hWT : WellTyped P)
include hWT

theorem spec_e_succ {n : Nat} (ih : AllSpec P n) : SpecE P (n + 1) := by
  intro Γ L e S Γ' s E G o hty hns hF hC hH
  cases e with
  | num => exact spec_e_num hty hF hC hH
  | copy => exact spec_e_copy hWT hty hF hC hH
  | move => exact spec_e_move hty hF hC hH
  | new => exact spec_e_new hWT ih hty hns hF hC hH
  | share => exact spec_e_share hWT ih hty hns hF hC hH
  | demote => exact spec_e_demote ih hty hns hF hC hH
  | replace => exact spec_e_replace hWT ih hty hns hF hC hH
  | call => exact spec_e_call ih hty hns hF hC hH
  | bin => exact spec_e_bin ih hty hns hF hC hH

omit hWT in
theorem spec_ret_succ {n : Nat} (ih : AllSpec P n) : SpecRet P (n + 1) := by
  intro Γ L e S Γ' s E G o hty hns hF hC hH
  exact ih.e Γ L e S Γ' s E G o hty hns hF hC hH

theorem spec_a_succ {n : Nat} (ih : AllSpec P n) : SpecA P (n + 1) := by
  intro Γ L as Ts Γ' L' s E G o hty hns hF hC hH
  have hT := hWT.table
  cases hty with
  | nil =>
    exact ⟨[], emp, by simp, rfl, .nil, fun _ h _ => h, fun _ h _ => h, Step.refl hF hC,
      hH.ofZero (fun _ => by simp [lcnt])⟩
  | R_5_8_val he hsub has =>
    rename_i e S₀ T Ts₀ Γ₁ as₀
    have hns' := hns
    simp only [Args.noSh, Arg.noSh] at hns'
    obtain ⟨hn1, hn2⟩ := ShOkE.and hns'
    simp only [evalArgs, Out.bind_def]
    refine Out.Safe.seqB (ih.e _ _ _ _ _ _ _ _ _ he hn1 hF hC hH) ?_
    rintro ⟨v, s₁, E₁⟩ ⟨V, h₁, hH₁, hv, hd, hdF⟩
    refine Out.Safe.seqB (ih.a _ _ _ _ _ _ _ _ _ (o.addX (fun l => shc l v)) has hn2 h₁.frame
      (h₁.frameC.addX _) hH₁.toX) ?_
    rintro ⟨vs, s₂, E₂, hs⟩ ⟨Lb, W, hL, hhs, hav, hdW, hdWF, h₂, hH₂⟩
    have h₂' := h₂.ofX hC.opin
    obtain ⟨hv₂, hd₂, hVW, hdF₂⟩ := h₂'.carry h₁.frame h₁.frameC hH₁ has.ext hv hd hdF
    refine ⟨Lb, uni V W, hL, hhs, .val (hv₂.sub hT hsub) hVW hav, ?_, ?_,
      h₁.trans h₂' ⟨[], by simp⟩ he.ext, ?_⟩
    · intro x h1 h2
      rcases h1 with h1 | h1
      · exact hd₂ x h1 h2
      · exact hdW x h1 h2
    · intro x h1 h2
      rcases h1 with h1 | h1
      · exact hdF₂ x h1 h2
      · exact hdWF x h1 h2
    · exact HeapOk.congr_T hH₂.ofX (fun l => by simp only [lcnt] <;> omega)
  | R_5_9_brw hp hc ha hw hsub has =>
    rename_i ln k q τ c T as₀ Ts₀
    simp only [evalArgs, Out.bind_def]
    refine Out.Safe.seqB (lock_step hF hC hH q k) ?_
    rintro ⟨s₁, hl⟩ ⟨hst, hH₁, hl0⟩
    simp only at hl0; subst hl0
    obtain ⟨t, hres, cd, fs, kk, hcell, hcd⟩ := hst.frame.resolve hT (HeapC.shOk hH₁) hp hc
    obtain ⟨ht, htc, _⟩ := hres
    simp only [ht, Out.bind]
    have hF' := hst.frame.addLoan ha hw hp.root_some htc
    refine Out.Safe.seqB (ih.a _ _ _ _ _ _ _ _ _ _ has hns hF' (hst.frameC.reL _) hH₁) ?_
    rintro ⟨vs, s₂, E₂, hs⟩ ⟨Lb, W, hL, hhs, hav, hdW, hdWF, h₂, hH₂⟩
    have hpr : Prot (L ++ [(k, q)]) G (canon G q) :=
      Or.inl ⟨L.length, k, q, by simp, rfl⟩
    obtain ⟨ht₂, fs₂, k₂, hc₂⟩ := h₂.prot_cell hpr htc hcell
    have hroot : E₂.get q.root = E.get q.root := h₂.lroots L.length k q (by simp)
    refine ⟨(k, q) :: Lb, W, by simp [hL], ?_, .brw hsub ht₂ ⟨cd, fs₂, k₂, hc₂, hcd⟩ hav, hdW, hdWF,
      (hst.trans h₂.unLoan ⟨[], by simp⟩ (Ext.refl _)).monoV (fun x hx => Or.inr hx), ?_⟩
    · simp only at hhs ⊢
      rw [hhs, show (k, q) :: Lb = [(k, q)] ++ Lb from rfl, locksOf_append]
      congr 1
      exact (locksOf_congr (fun j κ q' hj => by
        cases j with
        | zero => simp at hj; obtain ⟨_, rfl⟩ := hj; exact hroot
        | succ j => simp at hj)).symm
    · exact HeapOk.congr_T hH₂ (fun l => by simp [lcnt, shc])

end

end FCres
