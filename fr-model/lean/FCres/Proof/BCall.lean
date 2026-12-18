import FCres.Proof.CallSpec

/-!
# Stufe B, `upgrade` und `borrow x = p.m(…)`

Ohne `share` gibt es keinen `weak`-Wert in einem getypten Rahmen: `upgrade` kommt nie vor. Der
Borrow-Aufruf ist ein Aufruf, dessen Ergebnis wie bei `borrow` an `x` gebunden wird, mit dem Loan
des Empfängers als Halter.
-/

namespace FCres

set_option linter.unusedSectionVars false
variable [Bolt]

open LSet

variable {P : Program} {Γ : Ctx} {L : Loans} {s : St} {E : Env} {G : Ghost}

section
variable (hWT : WellTyped P)
include hWT

theorem spec_upgrade {n : Nat} {ln : Nat} {x : Var} {p : Place} {b₁ b₂ : Block} {Γ' : Ctx}
    (hty : StmtTy P Γ L (.upgrade ln x p b₁ b₂) Γ') (hF : FrameOk P Γ L s E G) :
    (evalS P (n + 1) s E (.upgrade ln x p b₁ b₂)).Safe (fun r => Step P Γ L s E G Γ' L r.1 r.2 emp) := by
  cases hty with
  | R_5_18_upgrade hp _ _ _ _ =>
  obtain ⟨v, _, hok⟩ := hF.readVal hWT.table hp
  exact hok.elim

theorem spec_bcall {n : Nat} (ih : AllSpec P n) {ln : Nat} {x : Var} {p : Place} {m : MName}
    {as : Args} {b : Block} {Γ' : Ctx}
    (hty : StmtTy P Γ L (.bcall ln x p m as b) Γ')
    (hns : (Stmt.bcall ln x p m as b).noSh = true) (hF : FrameOk P Γ L s E G) :
    (evalS P (n + 1) s E (.bcall ln x p m as b)).Safe (fun r => Step P Γ L s E G Γ' L r.1 r.2 emp) := by
  cases hty with
  | @R_5_24_bcall _ _ _ _ _ _ _ _ τ c mt k c' Γ₁ L' Γ'' hp hc hm hbk ha hw has hx hb =>
  simp only [Stmt.noSh, Bool.and_eq_true] at hns
  simp only [evalS, Out.bind_def]
  refine Out.Safe.seqB (ih.call _ _ _ _ _ _ _ _ _ _ _ _ _ hp hc hm ha hw has hns.1 hF) ?_
  rintro ⟨v, s₁, E₁, h₀, hs⟩ ⟨rfl, rfl, V, hst, _, _, hret⟩
  simp only at hst hret ⊢
  obtain ⟨rfl, l, π, rfl, ht, hcell, hkm⟩ := hret k c' hbk
  simp only [unlockAll_nil, Out.bind]
  have hx' : Γ₁.get x = none := by simpa [Ctx.fresh] using hx
  have hF₁ := hst.frame
  have hlt : ∀ y j b, G y = some (j, b) → j < L.length := hF.ghost_lt
  have hpL : (L ++ [(mt.mode, p)])[L.length]? = some (mt.mode, p) := by simp
  have hFb := hF₁.pushBorrow hx' (κy := k) (C := c') (π := π) hpL hlt hkm ht hcell
  refine Out.Safe.seqB (ih.b _ _ _ _ _ _ _ hb hns.2 hFb) ?_
  rintro ⟨s₂, E₂⟩ hsb
  simp only [unlockAll_nil]
  have hFL : FrameOk P Γ₁ L s₁ E₁ G := hF₁.dropLoans hlt
  have hroot : (Γ₁.get p.root).isSome := by
    obtain ⟨⟨t, z⟩, h⟩ := Option.isSome_iff_exists.mp hp.root_some
    obtain ⟨z', h'⟩ := has.ext.old _ t z h
    simp [h']
  have h2 := hsb.popBorrow hFL hx' hroot
  have h1 := hst.dropL hF
  exact (Step.trans h1 h2 ⟨[], by simp⟩ has.ext).monoV (fun _ h => h.elim)

end

end FCres
