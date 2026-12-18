import FCres.Proof.Holes

/-!
# Stufe C, die Loans eines laufenden Aufrufs

Die Loans ab `L0` gehören zum laufenden Aufruf: der Empfänger und die Borrow-Argumente. Kein
Geist zeigt auf sie. Darum ist ein `mut`-Loan unter ihnen mit jedem anderen Loan unvergleichbar,
außer er liegt unter dessen Borrow-Variablen; sein Bereich (ein Loch) ist von den anderen
Bereichen getrennt, enthält keine `ro`-Bereiche und kein geschütztes Ziel unter sich. Liegt das
Ziel unter einer `shared`-Wurzel, hält der Loan deren Sperre.
-/

namespace FCres

set_option linter.unusedSectionVars false
variable [Bolt]

open LSet

variable {P : Program} {Γ : Ctx} {L : Loans} {s : St} {E : Env} {G : Ghost}

theorem writable_root {Γ : Ctx} {p : Place} : writable Γ p = writable Γ (.var p.root) := by
  unfold writable; rfl

/-- Eine Halterkette von einer schreibbaren Wurzel bleibt schreibbar. -/
theorem LoanStruct.under_writable (hS : LoanStruct Γ L G) {y z : Var} (h : Under G L y z) :
    writable Γ (.var y) = true → writable Γ (.var z) = true := by
  induction h with
  | refl => exact id
  | @up y z i a κ q hy hi _ ih =>
    intro hw
    obtain ⟨κ', q', π, κy, C, hi', _, hty, hm, _⟩ := hS.hold y i a hy
    rw [hi] at hi'; cases hi'
    have hκy : κy = .mut := by
      cases κy with
      | ro => simp [writable, Ctx.rootTy, Place.root, hty, brw] at hw
      | «mut» => rfl
    have := hS.mutW i q (by rw [hi, hm hκy])
    rw [writable_root] at this
    exact ih this

theorem inChain_lt {L0 : Nat} (hlt : ∀ y j b, G y = some (j, b) → j < L0) {y : Var} {j : Nat}
    (h : InChain G L y j) : j < L0 := by
  obtain ⟨z, a, _, hz⟩ := h
  exact hlt z j a hz

/-- Der Ort eines `mut`-Loans gehört einer Basis, die schreiben darf, oder einer `shared`-Wurzel. -/
theorem FrameOk.writer_loan (hF : FrameOk P Γ L s E G) {j : Nat} {q : Place}
    (hj : L[j]? = some (.mut, q)) {o : Loc} (ho : target s E (canon G q) = .ok o) :
    Writer Γ G (canon G q).root ∨ ∃ l, E.get (canon G q).root = some (.sh l) := by
  have hwc := hF.loans.writable_canon (L.length + 1) q (hF.loans.bound q) (hF.loans.mutW j q hj)
  obtain ⟨hin, hg⟩ := hF.canon_base (hF.loans.roots j _ q hj)
  obtain ⟨lb, hr, _⟩ := reach_of_targetS ho
  rcases hr with hr | hr
  case inr => exact Or.inr ⟨lb, hr⟩
  left
  refine ⟨hg, ?_⟩
  obtain ⟨⟨t, z⟩, ht⟩ := Option.isSome_iff_exists.mp hin
  have hv := hF.vars _ t z ht
  cases t with
  | int =>
    obtain ⟨v, h3, h4⟩ := hv
    rcases hr with hr | hr <;> rw [hr] at h3 <;> cases h3 <;>
      rcases h4 with ⟨h4, _⟩ | ⟨_, h4⟩ <;> cases h4
  | own C => exact Or.inl ⟨C, z, ht⟩
  | ref C => simp [writable, Ctx.rootTy, ht] at hwc
  | mutb C => obtain ⟨rfl, _⟩ := hv; exact Or.inr ⟨C, ht⟩
  | shared C =>
    obtain ⟨v, h3, h4⟩ := hv
    rcases hr with hr | hr <;> rw [hr] at h3 <;> cases h3 <;>
      rcases h4 with ⟨h4, _⟩ | ⟨_, h4, _⟩ <;> cases h4
  | weak C =>
    obtain ⟨v, h3, h4⟩ := hv
    rcases hr with hr | hr <;> rw [hr] at h3 <;> cases h3 <;>
      rcases h4 with ⟨h4, _⟩ | ⟨_, h4, _⟩ <;> cases h4

/-- Hat die Wurzel eines Orts einen `shared`-Wert, gibt es einen Loan mit dieser Wurzel. -/
def LitLk (L : Loans) (E : Env) (c : Place) : Prop :=
  ∀ l, E.get c.root = some (.sh l) → ∃ (j : Nat) (κ : Kind) (q : Place), L[j]? = some (κ, q) ∧ q.root = c.root

theorem LoanStruct.litLk_loan (hS : LoanStruct Γ L G) {j : Nat} {κ : Kind} {q : Place}
    (hj : L[j]? = some (κ, q)) : LitLk L E (canon G q) := by
  intro l _
  obtain ⟨j', κ', q', h1, h2, _⟩ := hS.litRoot hj
  exact ⟨j', κ', q', h1, h2⟩

theorem LoanStruct.litLk_prot (hS : LoanStruct Γ L G) {c : Place} (hc : Prot L G c) : LitLk L E c := by
  intro l _
  exact hS.prot_lit hc

/-- Schneiden sich der Bereich eines `mut`-Loans und der Bereich eines Orts mit Basiswurzel,
haben beide dieselbe Wurzel und liegen in einem Baum. -/
theorem FrameOk.meetS {o : Outer} (hF : FrameOk P Γ L s E G) (hC : FrameC Γ L s E G o)
    {W : Loc → Nat} (hH : HeapC P L s E o W) {j : Nat} {q : Place} (hj : L[j]? = some (.mut, q))
    {c' : Place} (hin' : (Γ.get c'.root).isSome) (hg' : G c'.root = none) (hlk' : LitLk L E c')
    {o₁ o' x : Loc} (ho : target s E (canon G q) = .ok o₁) (ho' : target s E c' = .ok o')
    (hx : Foot s o₁ x) (hx' : Foot s o' x) :
    (canon G q).root = c'.root ∧ ∃ lb CB FB, RootValS E (canon G q).root lb ∧ ObjT P s lb CB FB ∧
      Reach s lb (canon G q).path o₁ ∧ Reach s lb c'.path o' := by
  have hHs : HeapOk P s o.Z _ (locksOf L E ++ o.H) := hH
  obtain ⟨hin, hg⟩ := hF.canon_base (hF.loans.roots j _ q hj)
  obtain ⟨lb, hr, hreach⟩ := reach_of_targetS ho
  obtain ⟨lb', hr', hreach'⟩ := reach_of_targetS ho'
  by_cases hroot : (canon G q).root = c'.root
  · rw [← hroot] at hr'
    have := RootValS.det hr hr'; subst this
    obtain ⟨CB, FB, hO⟩ := hF.root_treeS (HeapC.shOk hH) hin hg hr
    exact ⟨hroot, lb, CB, FB, hr, hO, hreach, hreach'⟩
  · exfalso
    have hxa : Foot s lb x := Foot.trans ⟨_, hreach⟩ hx
    have hxb : Foot s lb' x := Foot.trans ⟨_, hreach'⟩ hx'
    have hsh : ∀ l, E.get (canon G q).root = some (.sh l) → False := by
      intro l hl
      have hrl : lb = l := RootValS.det hr (Or.inr hl)
      rw [hrl] at hxa
      obtain ⟨κ₁, hκ₁, hm₁⟩ := hF.loans.loan_locked hj hl
      rw [hm₁ rfl] at hκ₁
      rcases hr' with hr' | hr'
      · exact hC.rootVal_locked hF hH hin' hg' hr' hκ₁ hxa hxb
      · have ha := hHs.held _ (List.mem_append_left _ hκ₁)
        have ha' : Active s o.Z lb' := HeapOk.active_of_sh hH (by have := cntE_pos hr'; omega)
        have e : lb' = l := Classical.byContradiction (fun hne => hHs.disj lb' l hne ha' ha x hxb hxa)
        rw [e] at hr'
        obtain ⟨j₁, κ₁', q₁, hj₁, hr₁, _, hm₁'⟩ := hF.loans.litRoot hj
        obtain ⟨j₂, κ₂, q₂, hj₂, hr₂⟩ := hlk' l hr'
        have hne : j₂ ≠ j₁ := by
          rintro rfl; rw [hj₁] at hj₂; cases hj₂; exact hroot (hr₁.symm.trans hr₂)
        obtain ⟨_, c, fs, r, b, hcl⟩ := ha
        exact two_loans (hHs.agree l c fs (r + 1) b hcl) hj₁ hj₂ hne (by rw [hr₁]; exact hl)
          (by rw [hr₂]; exact hr') (Or.inl (hm₁' rfl))
    rcases hr with hr | hr
    case inr => exact hsh lb hr
    have hW : Writer Γ G (canon G q).root :=
      (hF.writer_loan hj ho).resolve_right (fun ⟨l, hl⟩ => hsh l hl)
    rcases hr' with hr' | hr'
    · exact hF.base_disj hW hroot hg' hin' x ⟨lb, hr, hxa⟩ ⟨lb', hr', hxb⟩
    · obtain ⟨j₂, κ₂, q₂, hj₂, hr₂⟩ := hlk' lb' hr'
      exact hC.writer_locked hF hH hW (mem_locksOf.mpr ⟨j₂, q₂, hj₂, by rw [hr₂]; exact hr'⟩) hxb
        ⟨lb, hr, hxa⟩

theorem FrameOk.meetS_comp {o : Outer} (hF : FrameOk P Γ L s E G) (hC : FrameC Γ L s E G o)
    {W : Loc → Nat} (hH : HeapC P L s E o W) {j : Nat} {q : Place} (hj : L[j]? = some (.mut, q))
    {c' : Place} (hin' : (Γ.get c'.root).isSome) (hg' : G c'.root = none) (hlk' : LitLk L E c')
    {o₁ o' x : Loc} (ho : target s E (canon G q) = .ok o₁) (ho' : target s E c' = .ok o')
    (hx : Foot s o₁ x) (hx' : Foot s o' x) : Comp (canon G q) c' := by
  obtain ⟨hroot, lb, CB, FB, _, hO, h1, h2⟩ := hF.meetS hC hH hj hin' hg' hlk' ho ho' hx hx'
  rcases hO.overlap_prefix h1 h2 hx hx' with h | h
  · exact Or.inl ⟨hroot, h⟩
  · exact Or.inr ⟨hroot.symm, h⟩

/-- Unter dem Ziel eines `mut`-Loans liegt das Ziel einer Basis des Rahmens nur, wenn es dieses
Ziel ist. -/
theorem FrameOk.hole_base {o : Outer} (hF : FrameOk P Γ L s E G) (hC : FrameC Γ L s E G o)
    {W : Loc → Nat} (hH : HeapC P L s E o W) {j : Nat} {q : Place} (hj : L[j]? = some (.mut, q))
    {h : Loc} (ho : target s E (canon G q) = .ok h) {b : Var} {κ : Kind} {C : CName} {lb : Loc}
    (hgb : G b = none) (hb : Γ.get b = some (brw κ C, true)) (he : E.get b = some (.ref lb))
    (hf : Foot s h lb) : h = lb := by
  have hlive : LiveAt s lb := (hf.elim fun _ r => r.live_end)
  have ho' : target s E (.var b) = .ok lb := target_of_rootVal (Or.inr he) (.nil hlive)
  have hlk : LitLk L E (.var b) := by
    intro l hl; simp only [Place.root] at hl; rw [he] at hl; cases hl
  obtain ⟨hroot, lb₀, CB, FB, hr, hO, h1, _⟩ :=
    hF.meetS hC hH hj (c' := .var b) (by simp [Place.root, hb]) hgb hlk ho ho' hf (Foot.self hlive)
  have e : lb₀ = lb := RootValS.det hr (by rw [hroot]; exact Or.inl (Or.inr he))
  subst e
  exact hO.acyc ⟨_, h1⟩ hf

section
variable {L0 : Nat} {o : Outer} (hF : FrameOk P Γ L s E G) (hC : FrameC Γ L s E G o) {W : Loc → Nat}
  (hH : HeapC P L s E o W) (hlt : ∀ y j b, G y = some (j, b) → j < L0)
include hF hC hH hlt

/-- Die Loans des Aufrufs: Ist einer `mut`, sind ihre Bereiche getrennt. -/
theorem FrameOk.flight_disj : ∀ (j j' : Nat) (κ κ' : Kind) (q q' : Place) (o o' : Loc),
    L0 ≤ j → L0 ≤ j' → j ≠ j' → L[j]? = some (κ, q) → L[j']? = some (κ', q') →
    (κ = .mut ∨ κ' = .mut) → target s E (canon G q) = .ok o → target s E (canon G q') = .ok o' →
    Disj (Foot s o) (Foot s o') := by
  intro j j' κ κ' q q' o o' hj hj' hne h1 h2 hm ho ho' x hx hx'
  have hc : ∀ (j j' : Nat) (q q' : Place) (κ' : Kind) (o o' : Loc), L0 ≤ j → L0 ≤ j' → j ≠ j' →
      L[j]? = some (.mut, q) → L[j']? = some (κ', q') → target s E (canon G q) = .ok o →
      target s E (canon G q') = .ok o' → Foot s o x → Foot s o' x → False := by
    intro j j' q q' κ' o o' hj hj' hne h1 h2 ho ho' hx hx'
    obtain ⟨hin', hg'⟩ := hF.canon_base (hF.loans.roots j' _ q' h2)
    have hcomp := hF.meetS_comp hC hH h1 hin' hg' (hF.loans.litLk_loan h2) ho ho' hx hx'
    rcases hF.loans.pair j j' _ q _ q' hne h1 h2 hcomp with ⟨h, _⟩ | h | h
    · cases h
    · exact absurd (inChain_lt hlt h) (Nat.not_lt.mpr hj')
    · exact absurd (inChain_lt hlt h) (Nat.not_lt.mpr hj)
  rcases hm with rfl | rfl
  · exact hc j j' q q' κ' o o' hj hj' hne h1 h2 ho ho' hx hx'
  · exact hc j' j q' q κ o' o hj' hj (Ne.symm hne) h2 h1 ho' ho hx' hx

/-- Ein Loch enthält keinen `ro`-Bereich. -/
theorem FrameOk.hole_not_frz {j : Nat} {q : Place} (hj0 : L0 ≤ j) (hj : L[j]? = some (.mut, q))
    {h : Loc} (ho : target s E (canon G q) = .ok h) {w : Loc} (hw : Foot s h w) : ¬ Frz L G s E w := by
  rintro ⟨i, qi, oi, hi, hoi, hf⟩
  have hne : j ≠ i := by rintro rfl; rw [hj] at hi; cases hi
  by_cases hi0 : L0 ≤ i
  · exact hF.flight_disj hC hH hlt j i .mut .ro q qi h oi hj0 hi0 hne hj hi (Or.inl rfl) ho hoi w hw hf
  · obtain ⟨hin', hg'⟩ := hF.canon_base (hF.loans.roots i _ qi hi)
    have hcomp := hF.meetS_comp hC hH hj hin' hg' (hF.loans.litLk_loan hi) ho hoi hw hf
    rcases hF.loans.pair j i _ q _ qi hne hj hi hcomp with ⟨h, _⟩ | h | h
    · cases h
    rotate_left
    · exact absurd (inChain_lt hlt h) (Nat.not_lt.mpr hj0)
    · -- die Kette über `ref`
      obtain ⟨z, a, hu, hz⟩ := h
      obtain ⟨κ, q', π, κy, C, hi', _, hty, hm, _⟩ := hF.loans.hold z i a hz
      rw [hi] at hi'; cases hi'
      have hwq : writable Γ (.var q.root) = true := by
        rw [← writable_root]; exact hF.loans.mutW j q hj
      have hwz := hF.loans.under_writable hu hwq
      cases κy with
      | ro => simp [writable, Ctx.rootTy, Place.root, hty, brw] at hwz
      | «mut» => cases hm rfl

/-- Unter einem Loch liegt kein geschütztes Ziel außer dem Loch selbst. -/
theorem FrameOk.hole_prot {j : Nat} {q : Place} (hj0 : L0 ≤ j) (hj : L[j]? = some (.mut, q))
    {h : Loc} (ho : target s E (canon G q) = .ok h) {c : Place} (hc : Prot L G c) {o : Loc}
    (hoc : target s E c = .ok o) (hf : Foot s h o) : h = o := by
  obtain ⟨hin', hg', _⟩ := hF.prot_base hc
  obtain ⟨hroot, lb, CB, FB, _, hO, h1, h2⟩ :=
    hF.meetS hC hH hj hin' hg' (hF.loans.litLk_prot hc) ho hoc hf (Foot.self (hf.elim fun _ r => r.live_end))
  obtain ⟨ρ, hρ⟩ := hf
  have hpath : c.path = (canon G q).path ++ ρ := hO.path_unique h2 (h1.append hρ)
  have hpre : Pre (canon G q) c := ⟨hroot, ⟨ρ, hpath.symm⟩⟩
  -- ist auch `c` unter `canon q`, sind die Wege gleich
  have fin : Pre c (canon G q) → h = o := by
    intro hback
    have := Pre.antisymm hpre hback
    rw [this] at ho
    rw [ho] at hoc; cases hoc; rfl
  rcases hc with ⟨i, κ, qi, hi, rfl⟩ | ⟨y, i, hy⟩
  · by_cases hij : i = j
    · subst hij; rw [hj] at hi; cases hi; exact fin (Pre.refl _)
    by_cases hi0 : L0 ≤ i
    · exact absurd (hF.flight_disj hC hH hlt j i .mut κ q qi h o hj0 hi0 (Ne.symm hij) hj hi (Or.inl rfl)
        ho hoc o ⟨ρ, hρ⟩ (Foot.self hρ.live_end)) id
    · rcases hF.loans.pair j i _ q _ qi (Ne.symm hij) hj hi (Or.inl hpre) with ⟨h, _⟩ | h | h
      · cases h
      · exact fin ((InChain.canon_pre hF.loans h hi).trans (by
          rw [canon]; exact Pre.app _ _))
      · exact absurd (inChain_lt hlt h) (Nat.not_lt.mpr hj0)
  · obtain ⟨κ, qi, π, κy, C, hi, ha, _⟩ := hF.loans.hold y i c hy
    have hi0 : i < L0 := hlt y i c hy
    have hij : j ≠ i := by omega
    have hpi : Pre (canon G qi) c := by rw [ha]; exact Pre.app _ _
    have hcomp : Comp (canon G q) (canon G qi) := Pre.total hpre hpi
    rcases hF.loans.pair j i _ q _ qi hij hj hi hcomp with ⟨h, _⟩ | h | h
    · cases h
    rotate_left
    · exact absurd (inChain_lt hlt h) (Nat.not_lt.mpr hj0)
    · obtain ⟨z, a, hu, hz⟩ := h
      have := hF.loans.inj z y i a c hz hy; subst this
      rw [hz] at hy; cases hy
      have h3 := hu.anc_pre hF.loans
      rw [anc_some hz] at h3
      exact fin (h3.trans (by rw [canon]; exact Pre.app _ _))

end

end FCres
