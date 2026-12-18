import FCres.Proof.Stmts

/-!
# Stufe C, Borrow-Variablen

Eine Borrow-Variable `x` mit Halter `i` und Anker `a` kommt in den Geist (`G.upd`) und geht am Ende
des Blocks wieder; dazwischen gilt die Invariante im größeren Rahmen. Über eine `shared`-Wurzel
sperrt der Block die Zelle und gibt sie am Ende frei.
-/

namespace FCres

set_option linter.unusedSectionVars false
variable [Bolt]

open LSet

variable {P : Program} {Γ : Ctx} {L : Loans} {s : St} {E : Env} {G : Ghost} {o : Outer}

def Ghost.upd (G : Ghost) (x : Var) (e : Nat × Place) : Ghost := fun y => if y = x then some e else G y

@[simp] theorem Ghost.upd_self (G : Ghost) (x : Var) (e : Nat × Place) : G.upd x e x = some e := by
  simp [Ghost.upd]

theorem Ghost.upd_ne (G : Ghost) {x y : Var} (e : Nat × Place) (h : y ≠ x) : G.upd x e y = G y := by
  simp [Ghost.upd, h]

theorem canon_upd {x : Var} {e : Nat × Place} {q : Place} (h : q.root ≠ x) :
    canon (G.upd x e) q = canon G q := by
  simp only [canon, anc, Ghost.upd_ne _ _ h]

theorem Under.upd {L : Loans} {x : Var} {e : Nat × Place} (hgx : G x = none) :
    ∀ {y z : Var}, Under G L y z → Under (G.upd x e) L y z
  | _, _, .refl _ => .refl _
  | y, _, .up hy hi hu => by
    have hne : y ≠ x := by rintro rfl; rw [hgx] at hy; cases hy
    exact .up (by rw [Ghost.upd_ne G e hne]; exact hy) hi (hu.upd hgx)

theorem InChain.upd {L : Loans} {x : Var} {e : Nat × Place} (hgx : G x = none) {y : Var} {j : Nat}
    (h : InChain G L y j) : InChain (G.upd x e) L y j := by
  obtain ⟨z, a, hu, hz⟩ := h
  have hne : z ≠ x := by rintro rfl; rw [hgx] at hz; cases hz
  exact ⟨z, a, hu.upd hgx, by rw [Ghost.upd_ne G e hne]; exact hz⟩

theorem Under.ofUpd {L : Loans} {x : Var} {e : Nat × Place}
    (hroots : ∀ (j : Nat) (κ : Kind) (q : Place), L[j]? = some (κ, q) → q.root ≠ x) :
    ∀ {y z : Var}, Under (G.upd x e) L y z → y ≠ x → Under G L y z ∧ z ≠ x
  | _, _, .refl _, hy => ⟨.refl _, hy⟩
  | _, _, .up h1 hi hu, hy => by
    obtain ⟨h2, h3⟩ := hu.ofUpd hroots (hroots _ _ _ hi)
    rw [Ghost.upd_ne G e hy] at h1
    exact ⟨.up h1 hi h2, h3⟩

theorem InChain.ofUpd {L : Loans} {x : Var} {e : Nat × Place}
    (hroots : ∀ (j : Nat) (κ : Kind) (q : Place), L[j]? = some (κ, q) → q.root ≠ x) {y : Var} {j : Nat}
    (h : InChain (G.upd x e) L y j) (hy : y ≠ x) : InChain G L y j := by
  obtain ⟨z, a, hu, hz⟩ := h
  obtain ⟨hu', hzx⟩ := hu.ofUpd hroots hy
  rw [Ghost.upd_ne G e hzx] at hz
  exact ⟨z, a, hu', hz⟩

theorem writable_cons_ne {Γ : Ctx} {x : Var} {e : Ty × Bool} {q : Place} (h : q.root ≠ x) :
    writable ((x, e) :: Γ) q = writable Γ q := by
  simp only [writable, Ctx.rootTy, Ctx.get_cons_ne _ _ (Ne.symm h)]

theorem LoanStruct.ghostAdd {L' : Loans} (hS : LoanStruct Γ L' G) {x : Var} (hx : Γ.get x = none)
    (hgx : G x = none) {i : Nat} {κ κy : Kind} {q : Place} {π : List FName} {C : CName}
    (hi : L'[i]? = some (κ, q)) (hlt : ∀ y j b, G y = some (j, b) → j < i)
    (hm : κy = .mut → κ = .mut) (hcb : G (canon G q).root = none) (hcr : (canon G q).root ≠ x)
    (hanc : ∀ y i a, G y = some (i, a) → a.root ≠ x) :
    LoanStruct ((x, brw κy C, true) :: Γ) L' (G.upd x (i, (canon G q).app π)) := by
  have hr : ∀ (j : Nat) (κ : Kind) (q : Place), L'[j]? = some (κ, q) → q.root ≠ x := by
    intro j κ q hj h
    have := hS.roots j κ q hj; rw [h, hx] at this; cases this
  refine ⟨?_, ?_, ?_, ?_, ?_, ?_⟩
  · intro y i' a hy
    by_cases hyx : y = x
    · subst hyx
      simp only [Ghost.upd_self, Option.some.injEq, Prod.mk.injEq] at hy
      obtain ⟨rfl, rfl⟩ := hy
      refine ⟨κ, q, π, κy, C, hi, by rw [canon_upd (hr _ _ _ hi)], Ctx.get_cons_self _ _ _, hm, ?_⟩
      intro j b hb
      rw [Ghost.upd_ne _ _ (hr _ _ _ hi)] at hb
      exact hlt _ j b hb
    · rw [Ghost.upd_ne _ _ hyx] at hy
      obtain ⟨κ', q', π', κy', C', h1, h2, h3, h4, h5⟩ := hS.hold y i' a hy
      refine ⟨κ', q', π', κy', C', h1, by rw [canon_upd (hr _ _ _ h1)]; exact h2,
        by rw [Ctx.get_cons_ne _ _ (Ne.symm hyx)]; exact h3, h4, ?_⟩
      intro j b hb
      rw [Ghost.upd_ne _ _ (hr _ _ _ h1)] at hb
      exact h5 j b hb
  · intro y i' a hy
    by_cases hyx : y = x
    · subst hyx
      simp only [Ghost.upd_self, Option.some.injEq, Prod.mk.injEq] at hy
      obtain ⟨rfl, rfl⟩ := hy
      rw [Place.root_app, Ghost.upd_ne _ _ hcr]; exact hcb
    · rw [Ghost.upd_ne _ _ hyx] at hy
      rw [Ghost.upd_ne _ _ (hanc y i' a hy)]
      exact hS.base y i' a hy
  · intro y y' i' a a' hy hy'
    by_cases hyx : y = x <;> by_cases hyx' : y' = x
    · rw [hyx, hyx']
    · subst hyx
      simp only [Ghost.upd_self, Option.some.injEq, Prod.mk.injEq] at hy
      rw [Ghost.upd_ne _ _ hyx', ← hy.1] at hy'
      exact absurd (hlt _ _ _ hy') (Nat.lt_irrefl _)
    · subst hyx'
      simp only [Ghost.upd_self, Option.some.injEq, Prod.mk.injEq] at hy'
      rw [Ghost.upd_ne _ _ hyx, ← hy'.1] at hy
      exact absurd (hlt _ _ _ hy) (Nat.lt_irrefl _)
    · rw [Ghost.upd_ne _ _ hyx] at hy; rw [Ghost.upd_ne _ _ hyx'] at hy'
      exact hS.inj y y' i' a a' hy hy'
  · intro j q' hj
    rw [writable_cons_ne (hr _ _ _ hj)]; exact hS.mutW j q' hj
  · intro j κ' q' hj
    rw [Ctx.get_cons_ne _ _ (Ne.symm (hr _ _ _ hj))]; exact hS.roots j κ' q' hj
  · intro i' j κi qi κj qj hij hi' hj' hc
    rw [canon_upd (hr _ _ _ hi'), canon_upd (hr _ _ _ hj')] at hc
    rcases hS.pair i' j κi qi κj qj hij hi' hj' hc with h | h | h
    · exact Or.inl h
    · exact Or.inr (Or.inl (h.upd hgx))
    · exact Or.inr (Or.inr (h.upd hgx))

theorem LoanStruct.ghostDel {L' : Loans} {Γ₁ : Ctx} {x : Var} {t : Ty} {z : Bool} {e : Nat × Place}
    (hS : LoanStruct ((x, t, z) :: Γ₁) L' (G.upd x e)) (hgx : G x = none)
    (hroots : ∀ (j : Nat) (κ : Kind) (q : Place), L'[j]? = some (κ, q) → q.root ≠ x)
    (hanc : ∀ y i a, G y = some (i, a) → a.root ≠ x) : LoanStruct Γ₁ L' G := by
  have hyx : ∀ y i a, G y = some (i, a) → y ≠ x := by
    intro y i a h h'; rw [h', hgx] at h; cases h
  refine ⟨?_, ?_, ?_, ?_, ?_, ?_⟩
  · intro y i a hy
    obtain ⟨κ, q, π, κy, C, h1, h2, h3, h4, h5⟩ :=
      hS.hold y i a (by rw [Ghost.upd_ne _ _ (hyx y i a hy)]; exact hy)
    refine ⟨κ, q, π, κy, C, h1, by rw [← canon_upd (hroots _ _ _ h1)]; exact h2,
      by rw [Ctx.get_cons_ne _ _ (Ne.symm (hyx y i a hy))] at h3; exact h3, h4, ?_⟩
    intro j b hb
    exact h5 j b (by rw [Ghost.upd_ne _ _ (hroots _ _ _ h1)]; exact hb)
  · intro y i a hy
    have := hS.base y i a (by rw [Ghost.upd_ne _ _ (hyx y i a hy)]; exact hy)
    rw [Ghost.upd_ne _ _ (hanc y i a hy)] at this; exact this
  · intro y y' i a a' hy hy'
    exact hS.inj y y' i a a' (by rw [Ghost.upd_ne _ _ (hyx y i a hy)]; exact hy)
      (by rw [Ghost.upd_ne _ _ (hyx y' i a' hy')]; exact hy')
  · intro j q hj
    have := hS.mutW j q hj
    rw [writable_cons_ne (hroots _ _ _ hj)] at this; exact this
  · intro j κ q hj
    have := hS.roots j κ q hj
    rw [Ctx.get_cons_ne _ _ (Ne.symm (hroots _ _ _ hj))] at this; exact this
  · intro i j κi qi κj qj hij hi hj hc
    rw [← canon_upd (x := x) (e := e) (hroots _ _ _ hi), ← canon_upd (x := x) (e := e) (hroots _ _ _ hj)] at hc
    rcases hS.pair i j κi qi κj qj hij hi hj hc with h | h | h
    · exact Or.inl h
    · exact Or.inr (Or.inl (h.ofUpd hroots (hroots _ _ _ hi)))
    · exact Or.inr (Or.inr (h.ofUpd hroots (hroots _ _ _ hj)))

theorem VarOk.congrG {G' : Ghost} {y : Var} {t : Ty} {z : Bool} (hv : VarOk P s E G y t z)
    (h : G' y = G y) : VarOk P s E G' y t z := by
  cases t with
  | ref C =>
    obtain ⟨hz, l, h1, h2⟩ := hv
    exact ⟨hz, l, h1, by rw [h]; exact h2⟩
  | mutb C =>
    obtain ⟨hz, l, h1, h2⟩ := hv
    exact ⟨hz, l, h1, by rw [h]; exact h2⟩
  | _ => exact hv

/-- Eine neue Borrow-Variable mit Halter `i` und Anker unter dem Ort des Halters. -/
theorem FrameOk.pushBorrow {L' : Loans} (hF : FrameOk P Γ L' s E G) {x : Var} (hx : Γ.get x = none)
    {i : Nat} {κ κy : Kind} {q : Place} {π : List FName} {C : CName}
    (hi : L'[i]? = some (κ, q)) (hlt : ∀ y j b, G y = some (j, b) → j < i)
    (hm : κy = .mut → κ = .mut) {l : Loc} (ht : target s E ((canon G q).app π) = .ok l)
    (hcell : ∃ cd fs sk, s.cell l = some (.live cd fs sk) ∧ P.sub cd C = true) :
    FrameOk P ((x, brw κy C, true) :: Γ) L' s (E.set x (.ref l)) (G.upd x (i, (canon G q).app π)) := by
  have hgx : G x = none := by
    cases h : G x with
    | none => rfl
    | some e => obtain ⟨κ, C, h'⟩ := hF.ghost x e h; rw [hx] at h'; cases h'
  obtain ⟨hcin, hcb⟩ := hF.canon_base (hF.loans.roots i κ q hi)
  have hcr : (canon G q).root ≠ x := by intro h; rw [h, hx] at hcin; cases hcin
  have hinx : ∀ y, (Γ.get y).isSome → y ≠ x := by intro y hy h; rw [h, hx] at hy; cases hy
  have hΓ : ∀ y, y ≠ x → Ctx.get ((x, brw κy C, true) :: Γ) y = Γ.get y :=
    fun y h => Ctx.get_cons_ne _ _ (Ne.symm h)
  have hE : ∀ y, y ≠ x → (E.set x (.ref l)).get y = E.get y := fun y h => Env.get_set_ne _ _ h
  have hown : ∀ y w, OwnTree ((x, brw κy C, true) :: Γ) s (E.set x (.ref l)) y w → OwnTree Γ s E y w := by
    rintro y w ⟨C', z, l', h1, h2, h3⟩
    by_cases hyx : y = x
    · subst hyx; rw [Ctx.get_cons_self] at h1; cases κy <;> simp [brw] at h1
    · rw [hΓ y hyx] at h1; rw [hE y hyx] at h2; exact ⟨C', z, l', h1, h2, h3⟩
  have hbase : ∀ κ' b w, BaseReg ((x, brw κy C, true) :: Γ) s (E.set x (.ref l))
      (G.upd x (i, (canon G q).app π)) κ' b w → BaseReg Γ s E G κ' b w := by
    rintro κ' b w ⟨C', l', h1, hg, h2, h3⟩
    by_cases hbx : b = x
    · subst hbx; simp at hg
    · rw [hΓ b hbx] at h1; rw [hE b hbx] at h2; rw [Ghost.upd_ne _ _ hbx] at hg
      exact ⟨C', l', h1, hg, h2, h3⟩
  have hany : ∀ b w, AnyBase ((x, brw κy C, true) :: Γ) s (E.set x (.ref l))
      (G.upd x (i, (canon G q).app π)) b w → AnyBase Γ s E G b w := by
    rintro b w (h | h)
    · exact Or.inl (hbase _ b w h)
    · exact Or.inr (hbase _ b w h)
  refine ⟨?_, ?_, ?_, ?_, hF.loans.ghostAdd hx hgx hi hlt hm hcb hcr
    (fun y i a h => hinx _ (hF.ancIn y i a h)), ?_, ?_, ?_, ?_, ?_⟩
  · simp only [List.map_cons, List.nodup_cons]
    refine ⟨fun h => ?_, hF.nodup⟩
    have := (Ctx.get_isSome_iff Γ x).mpr h; rw [hx] at this; cases this
  · intro y t z hy
    by_cases hyx : y = x
    · subst hyx
      rw [Ctx.get_cons_self] at hy; cases hy
      obtain ⟨cd, fs, sk, hc, hs⟩ := hcell
      have hr : RefOk P s (E.set y (.ref l)) (G.upd y (i, (canon G q).app π)) y C :=
        ⟨l, Env.get_set_self _ _ _, by
          simp only [Ghost.upd_self]
          exact ⟨by rw [target_set_ne (by rw [Place.root_app]; exact hcr)]; exact ht, cd, fs, sk, hc, hs⟩⟩
      cases κy
      · exact ⟨rfl, hr⟩
      · exact ⟨rfl, hr⟩
    · rw [hΓ y hyx] at hy
      refine ((hF.vars y t z hy).congrG (Ghost.upd_ne _ _ hyx)).congr (hE y hyx) ?_
      intro i' a ha
      rw [Ghost.upd_ne _ _ hyx] at ha
      exact target_set_ne (hinx _ (hF.ancIn y i' a ha))
  · intro y v hy hv
    have hyx : y ≠ x := by rintro rfl; rw [Ctx.get_cons_self] at hy; cases hy
    rw [hΓ y hyx] at hy; rw [hE y hyx] at hv
    exact hF.stale y v hy hv
  · intro y e he
    by_cases hyx : y = x
    · subst hyx; exact ⟨κy, C, Ctx.get_cons_self _ _ _⟩
    · rw [Ghost.upd_ne _ _ hyx] at he
      rw [hΓ y hyx]; exact hF.ghost y e he
  · intro y i' a ha
    by_cases hyx : y = x
    · subst hyx
      simp only [Ghost.upd_self, Option.some.injEq, Prod.mk.injEq] at ha
      obtain ⟨rfl, rfl⟩ := ha
      rw [Place.root_app, hΓ _ hcr]; exact hcin
    · rw [Ghost.upd_ne _ _ hyx] at ha
      have := hF.ancIn y i' a ha
      rw [hΓ _ (hinx _ this)]; exact this
  · intro j κ' q' hj
    have hq := hF.loans.roots j κ' q' hj
    obtain ⟨hcin', _⟩ := hF.canon_base hq
    rw [canon_upd (hinx _ hq), target_set_ne (hinx _ hcin')]
    exact hF.loanOk j κ' q' hj
  · intro y y' hne w h1 h2; exact hF.disjOwn y y' hne w (hown y w h1) (hown y' w h2)
  · intro y b w h1 h2; exact hF.disjOB y b w (hown y w h1) (hany b w h2)
  · intro b b' hne w h1 h2; exact hF.disjMB b b' hne w (hbase _ b w h1) (hany b' w h2)

/-- Die Borrow-Variable `x` geht. -/
theorem FrameOk.popBorrow {L' : Loans} {Γ₁ : Ctx} {x : Var} {t : Ty} {z : Bool} {e : Nat × Place}
    (hF : FrameOk P ((x, t, z) :: Γ₁) L' s E (G.upd x e)) (hx1 : Γ₁.get x = none) (hgx : G x = none)
    (ht : ∃ κ C, t = brw κ C)
    (hroots : ∀ (j : Nat) (κ : Kind) (q : Place), L'[j]? = some (κ, q) → q.root ≠ x)
    (hanc : ∀ y i a, G y = some (i, a) → a.root ≠ x) :
    FrameOk P Γ₁ L' s E G ∧ (∀ w, Res Γ₁ s E G w → Res ((x, t, z) :: Γ₁) s E (G.upd x e) w) ∧
      (∀ w, Occ Γ₁ s E G w → Occ ((x, t, z) :: Γ₁) s E (G.upd x e) w) := by
  have hinx : ∀ y, (Γ₁.get y).isSome → y ≠ x := by intro y hy h; rw [h, hx1] at hy; cases hy
  have hΓ : ∀ y, y ≠ x → Ctx.get ((x, t, z) :: Γ₁) y = Γ₁.get y :=
    fun y h => Ctx.get_cons_ne _ _ (Ne.symm h)
  have hyx : ∀ y i a, G y = some (i, a) → y ≠ x := by
    intro y i a h h'; rw [h', hgx] at h; cases h
  have hown : ∀ y w, OwnTree Γ₁ s E y w → OwnTree ((x, t, z) :: Γ₁) s E y w := by
    rintro y w ⟨C', z', l', h1, h2, h3⟩
    exact ⟨C', z', l', by rw [hΓ y (hinx y (by simp [h1]))]; exact h1, h2, h3⟩
  have hbase : ∀ κ' b w, BaseReg Γ₁ s E G κ' b w → BaseReg ((x, t, z) :: Γ₁) s E (G.upd x e) κ' b w := by
    rintro κ' b w ⟨C', l', h1, hg, h2, h3⟩
    have hb := hinx b (by simp [h1])
    exact ⟨C', l', by rw [hΓ b hb]; exact h1, by rw [Ghost.upd_ne _ _ hb]; exact hg, h2, h3⟩
  have hany : ∀ b w, AnyBase Γ₁ s E G b w → AnyBase ((x, t, z) :: Γ₁) s E (G.upd x e) b w := by
    rintro b w (h | h)
    · exact Or.inl (hbase _ b w h)
    · exact Or.inr (hbase _ b w h)
  refine ⟨⟨?_, ?_, ?_, ?_, hF.loans.ghostDel hgx hroots hanc, ?_, ?_, ?_, ?_, ?_⟩, ?_, ?_⟩
  · have := hF.nodup; simp only [List.map_cons, List.nodup_cons] at this; exact this.2
  · intro y t' z' hy
    have hy' := hinx y (by simp [hy])
    have := hF.vars y t' z' (by rw [hΓ y hy']; exact hy)
    exact this.congrG (Ghost.upd_ne _ _ hy').symm
  · intro y v hy hv
    by_cases h : y = x
    · subst h
      obtain ⟨κ, C, rfl⟩ := ht
      have := hF.vars y _ z (Ctx.get_cons_self _ _ _)
      cases κ <;> (obtain ⟨_, l, h1, _⟩ := this; rw [h1] at hv; cases hv; trivial)
    · exact hF.stale y v (by rw [hΓ y h]; exact hy) hv
  · intro y e' he
    have := hF.ghost y e' (by rw [Ghost.upd_ne _ _ (hyx y e'.1 e'.2 he)]; exact he)
    rw [hΓ y (hyx y e'.1 e'.2 he)] at this; exact this
  · intro y i a ha
    have := hF.ancIn y i a (by rw [Ghost.upd_ne _ _ (hyx y i a ha)]; exact ha)
    rw [hΓ _ (hanc y i a ha)] at this; exact this
  · intro j κ q hj
    have := hF.loanOk j κ q hj
    rw [canon_upd (hroots _ _ _ hj)] at this; exact this
  · intro y y' hne w h1 h2; exact hF.disjOwn y y' hne w (hown y w h1) (hown y' w h2)
  · intro y b w h1 h2; exact hF.disjOB y b w (hown y w h1) (hany b w h2)
  · intro b b' hne w h1 h2; exact hF.disjMB b b' hne w (hbase _ b w h1) (hany b' w h2)
  · rintro w (⟨y, h⟩ | ⟨b, h⟩)
    · exact Or.inl ⟨y, hown y w h⟩
    · exact Or.inr ⟨b, hbase _ b w h⟩
  · rintro w (⟨y, h⟩ | ⟨κ, b, h⟩)
    · exact Or.inl ⟨y, hown y w h⟩
    · exact Or.inr ⟨κ, b, hbase κ b w h⟩

theorem res_pushBorrow {x : Var} (hx : Γ.get x = none) {κy : Kind} {C : CName} {l : Loc}
    {e : Nat × Place} {w : Loc}
    (h : Res ((x, brw κy C, true) :: Γ) s (E.set x (.ref l)) (G.upd x e) w) : Res Γ s E G w := by
  rcases h with ⟨y, C', z, l', h1, h2, h3⟩ | ⟨b, C', l', h1, hg, h2, h3⟩
  · by_cases hyx : y = x
    · subst hyx; rw [Ctx.get_cons_self] at h1; cases κy <;> simp [brw] at h1
    · rw [Ctx.get_cons_ne _ _ (Ne.symm hyx)] at h1; rw [Env.get_set_ne _ _ hyx] at h2
      exact Or.inl ⟨y, C', z, l', h1, h2, h3⟩
  · by_cases hbx : b = x
    · subst hbx; simp at hg
    · rw [Ctx.get_cons_ne _ _ (Ne.symm hbx)] at h1; rw [Env.get_set_ne _ _ hbx] at h2
      rw [Ghost.upd_ne _ _ hbx] at hg
      exact Or.inr ⟨b, C', l', h1, hg, h2, h3⟩

theorem restrict_cons (x : Var) (e : Ty × Bool) (Γ Γ' : Ctx) :
    Ctx.restrict ((x, e) :: Γ) Γ' = (x, e.1, Γ'.avail x) :: Γ.restrict Γ' := rfl

theorem FrameC.pushBorrow (hC : FrameC Γ L s E G o) {x : Var} {κy : Kind} {C : CName} {l : Loc}
    {e : Nat × Place} {L' : Loans} :
    FrameC ((x, brw κy C, true) :: Γ) L' s (E.set x (.ref l)) (G.upd x e) o := by
  refine ⟨envNd_set hC.envNd x _, fun y C' z l' hy he => ?_, fun y κ C' z lb hg hy he => ?_, hC.opin,
    fun y κ C' z lb hg hy he hb => ?_⟩
  · by_cases hyx : y = x
    · subst hyx; rw [Ctx.get_cons_self] at hy; cases κy <;> simp [brw] at hy
    · rw [Ctx.get_cons_ne _ _ (Ne.symm hyx)] at hy; rw [Env.get_set_ne _ _ hyx] at he
      exact hC.own y C' z l' hy he
  · by_cases hyx : y = x
    · subst hyx; simp at hg
    · rw [Ctx.get_cons_ne _ _ (Ne.symm hyx)] at hy; rw [Env.get_set_ne _ _ hyx] at he
      rw [Ghost.upd_ne _ _ hyx] at hg
      exact hC.base y κ C' z lb hg hy he
  · by_cases hyx : y = x
    · subst hyx; simp at hg
    · rw [Ctx.get_cons_ne _ _ (Ne.symm hyx)] at hy; rw [Env.get_set_ne _ _ hyx] at he
      rw [Ghost.upd_ne _ _ hyx] at hg
      exact hC.bfree y κ C' z lb hg hy he hb

theorem FrameC.popVar {Γ₁ : Ctx} {x : Var} {t : Ty} {z : Bool} {e : Nat × Place} {L' : Loans}
    (hC : FrameC ((x, t, z) :: Γ₁) L' s E (G.upd x e) o) (hx1 : Γ₁.get x = none) :
    FrameC Γ₁ L s E G o := by
  have hinx : ∀ y, (Γ₁.get y).isSome → y ≠ x := by intro y hy h; rw [h, hx1] at hy; cases hy
  refine ⟨hC.envNd, fun y C z' l hy he => ?_, fun y κ C z' lb hg hy he => ?_, hC.opin,
    fun y κ C z' lb hg hy he hb => ?_⟩
  · have hyx := hinx y (by simp [hy])
    exact hC.own y C z' l (by rw [Ctx.get_cons_ne _ _ (Ne.symm hyx)]; exact hy) he
  · have hyx := hinx y (by simp [hy])
    exact hC.base y κ C z' lb (by rw [Ghost.upd_ne _ _ hyx]; exact hg)
      (by rw [Ctx.get_cons_ne _ _ (Ne.symm hyx)]; exact hy) he
  · have hyx := hinx y (by simp [hy])
    exact hC.bfree y κ C z' lb (by rw [Ghost.upd_ne _ _ hyx]; exact hg)
      (by rw [Ctx.get_cons_ne _ _ (Ne.symm hyx)]; exact hy) he hb

/-- Am Ende eines Borrow-Blocks: zurück in den Rahmen ohne `x` und ohne den Loan. -/
theorem Step.popBorrow (hF : FrameOk P Γ L s E G) {x : Var} (hx : Γ.get x = none) {κy κ : Kind}
    {C : CName} {q : Place} (hq : (Γ.get q.root).isSome) {l : Loc} {e : Nat × Place} {Γ' : Ctx}
    {s₂ : St} {E₂ : Env} {V : LSet}
    (hs : Step P ((x, brw κy C, true) :: Γ) (L ++ [(κ, q)]) s (E.set x (.ref l)) (G.upd x e) o
      (Ctx.restrict ((x, brw κy C, true) :: Γ) Γ') (L ++ [(κ, q)]) s₂ E₂ V) :
    Step P Γ L s E G o (Γ.restrict Γ') L s₂ E₂ V := by
  have hgx : G x = none := by
    cases h : G x with
    | none => rfl
    | some e => obtain ⟨κ, C, h'⟩ := hF.ghost x e h; rw [hx] at h'; cases h'
  have hinx : ∀ y, (Γ.get y).isSome → y ≠ x := by intro y hy h; rw [h, hx] at hy; cases hy
  have hroots : ∀ (j : Nat) (κ' : Kind) (q' : Place), (L ++ [(κ, q)])[j]? = some (κ', q') → q'.root ≠ x := by
    intro j κ' q' hj
    rcases getElem?_snoc hj with ⟨_, h⟩ | ⟨_, h⟩
    · exact hinx _ (hF.loans.roots j κ' q' h)
    · cases h; exact hinx _ hq
  have hanc : ∀ y i a, G y = some (i, a) → a.root ≠ x := fun y i a h => hinx _ (hF.ancIn y i a h)
  have hfr := hs.frame
  rw [restrict_cons] at hfr
  have hx1 : (Γ.restrict Γ').get x = none := by rw [Ctx.get_restrict, hx]; rfl
  obtain ⟨hF₁, hres₁, _⟩ := hfr.popBorrow hx1 hgx ⟨κy, C, rfl⟩ hroots hanc
  have hcr := hs.frameC
  rw [restrict_cons] at hcr
  have hfrz : ∀ w, Frz L G s E w → Frz (L ++ [(κ, q)]) (G.upd x e) s (E.set x (.ref l)) w := by
    rintro w ⟨j, q', o, hj, ht, hf⟩
    have hq' := hF.loans.roots j .ro q' hj
    refine ⟨j, q', o, by rw [List.getElem?_append_left (List.getElem?_eq_some_iff.mp hj).1]; exact hj,
      ?_, hf⟩
    rw [canon_upd (hinx _ hq'), target_set_ne (hinx _ (hF.canon_base hq').1)]; exact ht
  have hprot : ∀ c, Prot L G c → Prot (L ++ [(κ, q)]) (G.upd x e) c := by
    rintro c (⟨j, κ', q', hj, rfl⟩ | ⟨y, i, hy⟩)
    · left
      exact ⟨j, κ', q', by rw [List.getElem?_append_left (List.getElem?_eq_some_iff.mp hj).1]; exact hj,
        (canon_upd (hinx _ (hF.loans.roots j κ' q' hj))).symm⟩
    · right
      have hyx : y ≠ x := by rintro rfl; rw [hgx] at hy; cases hy
      exact ⟨y, i, by rw [Ghost.upd_ne _ _ hyx]; exact hy⟩
  have hres : ∀ w, Res ((x, brw κy C, true) :: Γ) s (E.set x (.ref l)) (G.upd x e) w → Res Γ s E G w :=
    fun w h => res_pushBorrow hx h
  refine ⟨hF₁.dropLoans hF.ghost_lt, hcr.popVar hx1, ?_, ?_, ?_, ?_, hs.keep, ?_, ?_, ?_, ?_⟩
  · intro w hw hn
    exact hs.unch w hw (fun ⟨h1, h2⟩ => hn ⟨h1.imp_left (hres w), fun h => h2 (hfrz w h)⟩)
  · intro w hw
    rcases hw with hw | hw
    · have := hres₁ w hw
      rw [← restrict_cons] at this
      rcases hs.incl w (Or.inl this) with h | h
      · exact Or.inl (hres w h)
      · exact Or.inr h
    · rcases hs.incl w (Or.inr hw) with h | h
      · exact Or.inl (hres w h)
      · exact Or.inr h
  · intro w hw
    rcases hs.regs w hw with h | h | h
    · exact Or.inl h
    · exact Or.inr (Or.inl (hres w h))
    · exact Or.inr (Or.inr h)
  · intro w hw
    rcases hs.free w hw with h | h | h
    · exact Or.inl h
    · exact Or.inr (Or.inl (hres w h))
    · exact Or.inr (Or.inr h)
  · intro c hc
    rw [hs.prot c (hprot c hc)]
    exact target_set_ne (hinx _ (hF.prot_base hc).1)
  · intro y κ' C' hy
    have hyx := hinx y (by simp [hy])
    rw [hs.envB y κ' C' (by rw [Ctx.get_cons_ne _ _ (Ne.symm hyx)]; exact hy), Env.get_set_ne _ _ hyx]
  · intro j κ' q' hj
    have hj' : (L ++ [(κ, q)])[j]? = some (κ', q') := by
      rw [List.getElem?_append_left (List.getElem?_eq_some_iff.mp hj).1]; exact hj
    rw [hs.lroots j κ' q' hj', Env.get_set_ne _ _ (hroots j κ' q' hj')]
  · intro b κ' C' lb hg hb he hu
    have hbx := hinx b (by simp [hb])
    exact hs.bk b κ' C' lb (by rw [Ghost.upd_ne _ _ hbx]; exact hg)
      (by rw [Ctx.get_cons_ne _ _ (Ne.symm hbx)]; exact hb) (by rw [Env.get_set_ne _ _ hbx]; exact he) hu

/-- Die Sperre eines Borrow-Blocks am Ende freigeben. -/
theorem unlock_endS {Γ₂ : Ctx} {L₀ : Loans} {s₂ : St} {E₂ : Env} {E₀ : Env} (hF : FrameOk P Γ₂ L s₂ E₂ G)
    (hC : FrameC Γ₂ L s₂ E₂ G o) (hH : HeapC P (L ++ L₀) s₂ E₂ o (fun _ => 0))
    (hl : locksOf L₀ E₂ = locksOf L₀ E₀) :
    (FCres.unlockAll s₂ (locksOf L₀ E₀)).Safe (fun s₃ =>
      Step P Γ₂ L s₂ E₂ G o Γ₂ L s₃ E₂ emp ∧ HeapC P L s₃ E₂ o (fun _ => 0) ∧
      ∀ x, Sim (s₃.cell x) (s₂.cell x)) := by
  have h := hH
  unfold HeapC at h
  rw [locksOf_append, hl] at h
  have hH' : HeapOk P s₂ o.Z (fun l => o.X l + cntE E₂ l + 0) (locksOf L₀ E₀ ++ (locksOf L E₂ ++ o.H)) := by
    refine h.congr_H (fun l => ?_) (fun l => ?_) (fun h hh => ⟨h.2, ?_⟩)
    · simp only [rcnt_append]; omega
    · simp only [wcnt_append]; omega
    · simp only [List.mem_append] at hh ⊢
      rcases hh with hh | hh | hh <;> simp [hh]
  obtain ⟨s₃, hu, hH₃, hsim, hact, hk⟩ := HeapOk.unlockAll _ _ hH'
  rw [hu]
  exact ⟨(Step.ofSim hF hC hsim hact hk).1, hH₃, hsim⟩

theorem unlock_end {Γ₂ : Ctx} {L₀ : Loans} {s₂ : St} {E₂ : Env} {E₀ : Env} (hF : FrameOk P Γ₂ L s₂ E₂ G)
    (hC : FrameC Γ₂ L s₂ E₂ G o) (hH : HeapC P (L ++ L₀) s₂ E₂ o (fun _ => 0))
    (hl : locksOf L₀ E₂ = locksOf L₀ E₀) :
    (FCres.unlockAll s₂ (locksOf L₀ E₀)).Safe (fun s₃ =>
      Step P Γ₂ L s₂ E₂ G o Γ₂ L s₃ E₂ emp ∧ HeapC P L s₃ E₂ o (fun _ => 0)) :=
  (unlock_endS hF hC hH hl).mono (fun _ h => ⟨h.1, h.2.1⟩)

section
variable (hWT : WellTyped P)
include hWT

theorem spec_borrow {n : Nat} (ih : AllSpec P n) {ln : Nat} {x : Var} {k : Kind} {p : Place}
    {b : Block} {Γ' : Ctx} (hty : StmtTy P Γ L (.borrow ln x k p b) Γ')
    (hns : ShOkE (Stmt.borrow ln x k p b).noSh) (hF : FrameOk P Γ L s E G) (hC : FrameC Γ L s E G o)
    (hH : HeapC P L s E o (fun _ => 0)) :
    (evalS P (n + 1) s E (.borrow ln x k p b)).Safe (SPost P Γ L s E G o Γ') := by
  cases hty with
  | R_5_17_borrow hp hc ha hw hx hb =>
  rename_i τ c Γb
  have hT := hWT.table
  have hx' : Γ.get x = none := by simpa [Ctx.fresh] using hx
  simp only [evalS, Out.bind_def]
  refine Out.Safe.seqB (lock_step hF hC hH p k) ?_
  rintro ⟨s₁, hl⟩ ⟨hst, hH₁, hl0⟩
  simp only at hl0; subst hl0
  have hF₀ := hst.frame
  obtain ⟨t, hres, cd, fs, sk, hcell, hcd⟩ := hF₀.resolve hT (HeapC.shOk hH₁) hp hc
  obtain ⟨ht, htc, _⟩ := hres
  simp only [ht, Out.bind]
  have hinx : ∀ y, (Γ.get y).isSome → y ≠ x := by intro y hy h; rw [h, hx'] at hy; cases hy
  have hlitx : ∀ (j : Nat) (κ : Kind) (q : Place), (L ++ [(k, p)])[j]? = some (κ, q) → q.root ≠ x := by
    intro j κ q hj
    rcases getElem?_snoc hj with ⟨_, h⟩ | ⟨_, h⟩
    · exact hinx _ (hF.loans.roots j κ q h)
    · cases h; exact hinx _ hp.root_some
  have hF₁ := (hF₀.addLoan ha hw hp.root_some htc).pushBorrow hx' (κy := k) (C := c) (π := [])
    (i := L.length) (κ := k) (q := p) (by simp) (fun y j b h => hF₀.ghost_lt y j b h) id
    (by rw [Place.app_nil]; exact htc) ⟨cd, fs, sk, hcell, hcd⟩
  have hC₁ : FrameC ((x, brw k c, true) :: Γ) (L ++ [(k, p)]) s₁ (E.set x (.ref t))
      (G.upd x (L.length, (canon G p).app [])) o := hst.frameC.pushBorrow
  have hH₁' : HeapC P (L ++ [(k, p)]) s₁ (E.set x (.ref t)) o (fun _ => 0) := by
    show HeapOk P s₁ o.Z _ (locksOf (L ++ [(k, p)]) (E.set x (.ref t)) ++ o.H)
    rw [locksOf_congr (fun j κ q hj => Env.get_set_ne _ _ (hlitx j κ q hj))]
    refine HeapOk.congr_T hH₁ (fun m => ?_)
    have h1 := cntE_set hst.frameC.envNd x (.ref t) m
    have h0 : shc m ((E.get x).getD .bot) = 0 := by
      cases he : E.get x with
      | none => rfl
      | some w =>
        have := hF₀.stale x w hx' he
        cases w <;> simp [Val.weak, shc] at this ⊢
    rw [h0] at h1
    simp only [shc] at h1 ⊢
    omega
  refine Out.Safe.seqB (ih.b _ _ _ _ _ _ _ _ hb hns hF₁ hC₁ hH₁') ?_
  rintro ⟨s₂, E₂⟩ ⟨hs, hH₂⟩
  have hpop := hs.popBorrow hF₀ hx' hp.root_some
  have hroot : E₂.get p.root = E.get p.root := by
    rw [hs.lroots L.length k p (by simp), Env.get_set_ne _ _ (hlitx L.length k p (by simp))]
  refine Out.Safe.seqB (unlock_end (E₀ := E) hpop.frame hpop.frameC hH₂ (locksOf_congr (fun j κ q hj => by
    cases j with
    | zero => simp at hj; obtain ⟨_, rfl⟩ := hj; exact hroot
    | succ j => simp at hj))) ?_
  rintro s₃ ⟨hst3, hH₃⟩
  exact ⟨((hst.trans hpop ⟨[], by simp⟩ (Ext.refl Γ)).trans hst3 ⟨[], by simp⟩
    (ext_restrict (hb.ext.availB_cons hx))).monoV (fun _ h => h.elim), hH₃⟩

end

end FCres
