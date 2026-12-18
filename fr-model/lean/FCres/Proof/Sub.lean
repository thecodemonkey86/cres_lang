import FCres.Proof.Args

/-!
# Stufe C, Teilrahmen

Weniger Variablen, weniger verfügbar: Die Invariante bleibt, belegt ist weniger. Damit enden
Blöcke (die deklarierten Variablen fallen weg) und Zweige (`⊔`). Dazu: eingefrorene Bereiche und
schreibende Basen.
-/

namespace FCres

set_option linter.unusedSectionVars false
variable [Bolt]

open LSet

variable {P : Program} {Γ : Ctx} {L : Loans} {s : St} {E : Env} {G : Ghost} {o : Outer}

/-- `Γ''` ist ein Teil von `Γ'`: gleiche Typen, nicht mehr verfügbar, Borrows bleiben `●`. -/
structure SubCtx (Γ' Γ'' : Ctx) : Prop where
  ty : ∀ y t z, Γ''.get y = some (t, z) → ∃ z', Γ'.get y = some (t, z') ∧ (z = true → z' = true)
  brw : ∀ y κ C z, Γ''.get y = some (FCres.brw κ C, z) → z = true
  nodup : (Γ''.map Prod.fst).Nodup

theorem VarOk.mono_z {x : Var} {t : Ty} {z z' : Bool} (hv : VarOk P s E G x t z')
    (hz : z = true → z' = true) (hb : ∀ κ C, t = brw κ C → z = true) : VarOk P s E G x t z := by
  cases t with
  | int =>
    obtain ⟨v, h1, h2⟩ := hv
    refine ⟨v, h1, ?_⟩
    rcases h2 with ⟨h2, h3⟩ | h2
    · cases z with
      | false => exact Or.inl ⟨h2, rfl⟩
      | true => rw [hz rfl] at h3; cases h3
    · exact Or.inr h2
  | own C =>
    obtain ⟨v, h1, h2⟩ := hv
    refine ⟨v, h1, ?_⟩
    rcases h2 with ⟨h2, h3⟩ | h2
    · cases z with
      | false => exact Or.inl ⟨h2, rfl⟩
      | true => rw [hz rfl] at h3; cases h3
    · exact Or.inr h2
  | ref C => exact ⟨hb .ro C rfl, hv.2⟩
  | mutb C => exact ⟨hb .mut C rfl, hv.2⟩
  | shared C =>
    obtain ⟨v, h1, h2⟩ := hv
    refine ⟨v, h1, ?_⟩
    rcases h2 with ⟨h2, h3⟩ | h2
    · cases z with
      | false => exact Or.inl ⟨h2, rfl⟩
      | true => rw [hz rfl] at h3; cases h3
    · exact Or.inr h2
  | weak C =>
    obtain ⟨v, h1, h2⟩ := hv
    refine ⟨v, h1, ?_⟩
    rcases h2 with ⟨h2, h3⟩ | h2
    · cases z with
      | false => exact Or.inl ⟨h2, rfl⟩
      | true => rw [hz rfl] at h3; cases h3
    · exact Or.inr h2

theorem SubCtx.rootTy {Γ' Γ'' : Ctx} (hs : SubCtx Γ' Γ'') {x : Var} (hx : (Γ''.get x).isSome) :
    Γ''.rootTy x = Γ'.rootTy x := by
  obtain ⟨⟨t, z⟩, h⟩ := Option.isSome_iff_exists.mp hx
  obtain ⟨z', h', _⟩ := hs.ty x t z h
  simp [Ctx.rootTy, h, h']

theorem LoanStruct.sub {Γ' Γ'' : Ctx} (hS : LoanStruct Γ' L G) (hs : SubCtx Γ' Γ'')
    (hgh : ∀ y e, G y = some e → (Γ''.get y).isSome)
    (hroots : ∀ (j : Nat) (κ : Kind) (q : Place), L[j]? = some (κ, q) → (Γ''.get q.root).isSome) : LoanStruct Γ'' L G where
  hold y i a hy := by
    obtain ⟨κ, q, π, κy, C, h1, h2, h3, h4⟩ := hS.hold y i a hy
    refine ⟨κ, q, π, κy, C, h1, h2, ?_, h4⟩
    obtain ⟨⟨t, z⟩, h⟩ := Option.isSome_iff_exists.mp (hgh y _ hy)
    obtain ⟨z', h', _⟩ := hs.ty y t z h
    rw [h3] at h'; cases h'
    rw [h, hs.brw y κy C z h]
  base := hS.base
  inj := hS.inj
  mutW j q hj := by
    have := hS.mutW j q hj
    unfold writable at this ⊢
    rw [hs.rootTy (hroots j _ q hj)]; exact this
  roots := hroots
  pair := hS.pair

/-- Die Wurzel des kanonischen Orts liegt im Teil. -/
theorem canon_root_in {Γ'' : Ctx} (hanc : ∀ y i a, G y = some (i, a) → (Γ''.get a.root).isSome)
    {q : Place} (hq : (Γ''.get q.root).isSome) : (Γ''.get (canon G q).root).isSome := by
  rw [canon_root]
  cases hg : G q.root with
  | none => rw [anc_none hg]; exact hq
  | some e => obtain ⟨i, a⟩ := e; rw [anc_some hg]; exact hanc _ i a hg

theorem FrameOk.sub {Γ' Γ'' : Ctx} {E'' : Env} (hF : FrameOk P Γ' L s E G) (hs : SubCtx Γ' Γ'')
    (hE : ∀ y, (Γ''.get y).isSome → E''.get y = E.get y)
    (hst : ∀ y v, Γ''.get y = none → E''.get y = some v → v.weak)
    (hgh : ∀ y e, G y = some e → (Γ''.get y).isSome)
    (hanc : ∀ y i a, G y = some (i, a) → (Γ''.get a.root).isSome)
    (hroots : ∀ (j : Nat) (κ : Kind) (q : Place), L[j]? = some (κ, q) → (Γ''.get q.root).isSome) :
    FrameOk P Γ'' L s E'' G ∧ (∀ w, Occ Γ'' s E'' G w → Occ Γ' s E G w) ∧
      (∀ w, Res Γ'' s E'' G w → Res Γ' s E G w) ∧
      (∀ c, (Γ''.get (canon G c).root).isSome → target s E'' (canon G c) = target s E (canon G c)) := by
  have hown : ∀ y w, OwnTree Γ'' s E'' y w → OwnTree Γ' s E y w := by
    rintro y w ⟨C, z, l, h1, h2, h3⟩
    obtain ⟨z', h', _⟩ := hs.ty y _ z h1
    exact ⟨C, z', l, h', by rw [← hE y (by simp [h1])]; exact h2, h3⟩
  have hbase : ∀ κ b w, BaseReg Γ'' s E'' G κ b w → BaseReg Γ' s E G κ b w := by
    rintro κ b w ⟨C, l, h1, hg, h2, h3⟩
    obtain ⟨z', h', hz⟩ := hs.ty b _ true h1
    exact ⟨C, l, by rw [h', hz rfl], hg, by rw [← hE b (by simp [h1])]; exact h2, h3⟩
  have hany : ∀ b w, AnyBase Γ'' s E'' G b w → AnyBase Γ' s E G b w := by
    rintro b w (h | h)
    · exact Or.inl (hbase _ b w h)
    · exact Or.inr (hbase _ b w h)
  have htc : ∀ c, (Γ''.get c.root).isSome → target s E'' c = target s E c :=
    fun c hc => target_congr (hE _ hc)
  refine ⟨⟨hs.nodup, ?_, hst, ?_, hF.loans.sub hs hgh hroots, hanc, ?_, ?_, ?_, ?_⟩, ?_, ?_,
    fun c hc => htc _ hc⟩
  · intro y t z hy
    obtain ⟨z', h', hz⟩ := hs.ty y t z hy
    refine ((hF.vars y t z' h').congr (hE y (by simp [hy])) ?_).mono_z hz ?_
    · intro i a ha; exact htc a (hanc y i a ha)
    · intro κ C ht; subst ht; exact hs.brw y κ C z hy
  · intro y e he
    obtain ⟨κ, C, h⟩ := hF.ghost y e he
    obtain ⟨⟨t, z⟩, h''⟩ := Option.isSome_iff_exists.mp (hgh y e he)
    obtain ⟨z', h', _⟩ := hs.ty y t z h''
    rw [h] at h'; cases h'
    exact ⟨κ, C, by rw [h'', hs.brw y κ C z h'']⟩
  · intro j κ q hj
    rw [htc _ (canon_root_in hanc (hroots j κ q hj))]
    exact hF.loanOk j κ q hj
  · intro y y' hne w h1 h2; exact hF.disjOwn y y' hne w (hown y w h1) (hown y' w h2)
  · intro y b w h1 h2; exact hF.disjOB y b w (hown y w h1) (hany b w h2)
  · intro b b' hne w h1 h2; exact hF.disjMB b b' hne w (hbase _ b w h1) (hany b' w h2)
  · rintro w (⟨y, h⟩ | ⟨κ, b, h⟩)
    · exact Or.inl ⟨y, hown y w h⟩
    · exact Or.inr ⟨κ, b, hbase κ b w h⟩
  · rintro w (⟨y, h⟩ | ⟨b, h⟩)
    · exact Or.inl ⟨y, hown y w h⟩
    · exact Or.inr ⟨b, hbase _ b w h⟩

theorem FrameC.sub {Γ' Γ'' : Ctx} {E'' : Env} (hC : FrameC Γ' L s E G o) (hs : SubCtx Γ' Γ'')
    (hE : ∀ y, (Γ''.get y).isSome → E''.get y = E.get y) (hnd : (E''.map Prod.fst).Nodup) :
    FrameC Γ'' L s E'' G o :=
  ⟨hnd, fun y C z l hy he => by
      obtain ⟨z', h', _⟩ := hs.ty y _ z hy
      exact hC.own y C z' l h' (by rw [← hE y (by simp [hy])]; exact he),
    fun y κ C z lb hg hy he => by
      obtain ⟨z', h', _⟩ := hs.ty y _ z hy
      exact hC.base y κ C z' lb hg h' (by rw [← hE y (by simp [hy])]; exact he),
    hC.opin, fun y κ C z lb hg hy he hb => by
      obtain ⟨z', h', _⟩ := hs.ty y _ z hy
      exact hC.bfree y κ C z' lb hg h' (by rw [← hE y (by simp [hy])]; exact he) hb⟩

theorem Weaker.subCtx {Γ Γ' : Ctx} (hw : Weaker Γ Γ') (hn : (Γ.map Prod.fst).Nodup)
    (hb : ∀ y κ C z, Γ.get y = some (FCres.brw κ C, z) → z = true) : SubCtx Γ Γ' where
  ty := hw.ty
  brw y κ C z h := by
    obtain ⟨z₀, h0, _⟩ := hw.ty y _ z h
    have := hw.brw y κ C (by rw [h0, hb y κ C z₀ h0])
    rw [h] at this; cases this; rfl
  nodup := by rw [hw.keys]; exact hn

theorem FrameOk.brw_avail (hF : FrameOk P Γ L s E G) : ∀ y κ C z, Γ.get y = some (FCres.brw κ C, z) → z = true := by
  intro y κ C z h
  have := hF.vars y _ z h
  cases κ
  · exact this.1
  · exact this.1

/-- Ein Schritt in einen schwächeren Rahmen. -/
theorem Step.weaken {Γ₁ Γ₂ : Ctx} {L' : Loans} {s' : St} {E' : Env} {V : LSet}
    (h : Step P Γ L s E G o Γ₁ L' s' E' V) (hw : Weaker Γ₁ Γ₂) : Step P Γ L s E G o Γ₂ L' s' E' V := by
  obtain ⟨hF', hres, _⟩ := h.frame.weaken hw
  exact { h with
    frame := hF'
    frameC := h.frameC.weaken hw
    incl := fun x hx => h.incl x (by rw [hres] at hx; exact hx) }

/-! ## Frz und Schreiber -/

/-- Liegt kein geschützter Ort auf einer schreibenden Basis, ist ihr Bereich nicht eingefroren. -/
theorem FrameOk.frz_disj (hF : FrameOk P Γ L s E G) (hC : FrameC Γ L s E G o) {W : Loc → Nat}
    (hH : HeapC P L s E o W) {B : Var} (hB : Writer Γ G B)
    (hp : ∀ c, Prot L G c → c.root ≠ B) : Disj (VFoot s E B) (Frz L G s E) := by
  rintro w h1 ⟨j, q, o', hj, ht, hf⟩
  obtain ⟨hinq, hgq⟩ := hF.canon_base (hF.loans.roots j _ q hj)
  obtain ⟨lq, hrq, hreachq⟩ := reach_of_targetS ht
  rcases hrq with hrq | hrq
  · exact hF.base_disj hB (Ne.symm (hp _ (Or.inl ⟨j, .ro, q, hj, rfl⟩))) hgq hinq w h1
      ⟨lq, hrq, Foot.trans ⟨_, hreachq⟩ hf⟩
  · obtain ⟨κ', hκ, _⟩ := hF.loans.loan_locked hj hrq
    exact hC.writer_locked hF hH hB hκ (Foot.trans ⟨_, hreachq⟩ hf) h1

end FCres
