import FCres.Proof.Tree

/-!
# Stufe B, Loans und kanonische Orte

Jede Borrow-Variable `y` eines Rahmens hat im Geist `G` ihren Halter (den Index des Loans in `L`,
der sie trägt) und ihren Anker: einen Ort, der von einer Basisvariablen ausgeht (einer
`own`-Variablen oder einem Parameter vom Typ `ref C` oder `mut C`) und dasselbe Objekt bezeichnet.
`canon G p` ersetzt die Wurzel von `p` durch ihren Anker. Zwei kanonische Orte mit derselben Basis
bezeichnen genau dann sich überschneidende Teilbäume, wenn einer Präfix des anderen ist.

Kernsatz ist `allowed_canon`: Erlaubt `erlaubt_L(κ, w)` den Zugriff, dann überschneidet sich
`canon w` mit keinem Loan, außer beide sind `ro` oder der Zugriff geht über den Borrow dieses
Loans selbst.
-/

namespace FCres

set_option linter.unusedSectionVars false
variable [Bolt]

/-- Halter und Anker der Borrow-Variablen eines Rahmens. -/
abbrev Ghost := Var → Option (Nat × Place)

/-- Der Anker einer Variablen; bei Basisvariablen die Variable selbst. -/
def anc (G : Ghost) (x : Var) : Place :=
  match G x with
  | some (_, a) => a
  | none => .var x

/-- `canon(p)`: die Wurzel durch ihren Anker ersetzt. -/
def canon (G : Ghost) (p : Place) : Place := (anc G p.root).app p.path

/-- Zwei Orte sind vergleichbar, wenn einer Präfix des anderen ist. -/
def Comp (a b : Place) : Prop := Pre a b ∨ Pre b a

/-- `Under y z`: Die Halterkette von `y` führt über `z` (oder `y = z`). -/
inductive Under (G : Ghost) (L : Loans) : Var → Var → Prop
  | refl (y : Var) : Under G L y y
  | up {y z : Var} {i : Nat} {a : Place} {κ : Kind} {q : Place} :
      G y = some (i, a) → L[i]? = some (κ, q) → Under G L q.root z → Under G L y z

/-- Die Halterkette von `y` enthält den Loan `j`. -/
def InChain (G : Ghost) (L : Loans) (y : Var) (j : Nat) : Prop :=
  ∃ z a, Under G L y z ∧ G z = some (j, a)

/-- Die statische Struktur der Loans eines Rahmens. -/
structure LoanStruct (Γ : Ctx) (L : Loans) (G : Ghost) : Prop where
  /-- Eine Borrow-Variable: ihr Halter, ihr Anker unter dem Ort des Halters, ihr Typ. -/
  hold : ∀ y i a, G y = some (i, a) → ∃ (κ : Kind) (q : Place) (π : List FName) (κy : Kind)
    (C : CName), L[i]? = some (κ, q) ∧
    a = (canon G q).app π ∧ Γ.get y = some (brw κy C, true) ∧ (κy = .mut → κ = .mut) ∧
    (∀ j b, G q.root = some (j, b) → j < i)
  /-- Anker beginnen bei einer Basisvariablen. -/
  base : ∀ y i a, G y = some (i, a) → G a.root = none
  /-- Jeder Loan hat höchstens eine Borrow-Variable. -/
  inj : ∀ y y' i a a', G y = some (i, a) → G y' = some (i, a') → y = y'
  /-- `mut`-Loans liegen auf schreibbaren Orten. -/
  mutW : ∀ (j : Nat) (q : Place), L[j]? = some (.mut, q) → writable Γ q = true
  /-- Die Wurzeln der Loans sind im Rahmen. -/
  roots : ∀ (j : Nat) (κ : Kind) (q : Place), L[j]? = some (κ, q) → (Γ.get q.root).isSome
  /-- Paare von Loans: vergleichbar nur, wenn beide `ro` sind oder einer unter dem anderen. -/
  pair : ∀ (i j : Nat) (κi : Kind) (qi : Place) (κj : Kind) (qj : Place), i ≠ j → L[i]? = some (κi, qi) → L[j]? = some (κj, qj) →
    Comp (canon G qi) (canon G qj) →
    (κi = .ro ∧ κj = .ro) ∨ InChain G L qi.root j ∨ InChain G L qj.root i

/-! ## Orte -/

theorem canon_root (G : Ghost) (p : Place) : (canon G p).root = (anc G p.root).root := by
  simp [canon]

theorem canon_path (G : Ghost) (p : Place) : (canon G p).path = (anc G p.root).path ++ p.path := by
  simp [canon]

theorem anc_none {G : Ghost} {x : Var} (h : G x = none) : anc G x = .var x := by
  simp [anc, h]

theorem anc_some {G : Ghost} {x : Var} {i : Nat} {a : Place} (h : G x = some (i, a)) :
    anc G x = a := by
  simp [anc, h]

theorem Pre.of_app {a : Place} {π ρ : List FName} (h : Pre (a.app π) (a.app ρ)) : π <+: ρ := by
  have h2 := h.2
  simp only [Place.path_app] at h2
  exact (List.prefix_append_right_inj _).mp h2

theorem Comp.app {a : Place} {π ρ : List FName} (h : Comp (a.app π) (a.app ρ)) :
    π <+: ρ ∨ ρ <+: π := by
  rcases h with h | h
  · exact Or.inl (Pre.of_app h)
  · exact Or.inr (Pre.of_app h)

/-- Vergleichbare kanonische Orte mit derselben Wurzel: Die Orte selbst überschneiden sich. -/
theorem overlap_of_comp {Γ : Ctx} {G : Ghost} {w q : Place} (hr : w.root = q.root)
    (h : Comp (canon G w) (canon G q)) : overlap Γ w q = true := by
  unfold canon at h
  rw [hr] at h
  rcases Comp.app h with h1 | h1
  · have : w.pre q = true := (Place.pre_iff w q).mpr ⟨hr, h1⟩
    simp [overlap, hr, this]
  · have : q.pre w = true := (Place.pre_iff q w).mpr ⟨hr.symm, h1⟩
    simp [overlap, hr, this]

theorem Comp.symm {a b : Place} (h : Comp a b) : Comp b a := Or.symm h

/-- Ist `c ⊑ b` und `a` mit `b` vergleichbar, dann ist `a` mit `c` vergleichbar oder `c ⊑ a`. -/
theorem Comp.of_pre {a b c : Place} (hcb : Pre c b) (hab : Comp a b) : Comp a c := by
  rcases hab with h | h
  · exact Pre.total h hcb
  · exact Or.inr (hcb.trans h)

/-- Aus `allowed` für einen einzelnen Loan. -/
theorem allowed_get {Γ : Ctx} {L : Loans} {κ : Kind} {w : Place} (h : allowed Γ L κ w = true)
    {j : Nat} {κj : Kind} {qj : Place} (hj : L[j]? = some (κj, qj)) (ho : overlap Γ w qj = true) :
    κ = .ro ∧ κj = .ro := by
  unfold allowed at h
  have hm : (κj, qj) ∈ L := List.mem_of_getElem? hj
  have := List.all_eq_true.mp h _ hm
  simp only [ho, Bool.not_true, Bool.false_or, Bool.and_eq_true, beq_iff_eq] at this
  exact this

/-! ## Halterketten -/

theorem Under.trans {G : Ghost} {L : Loans} {x y z : Var} (h₁ : Under G L x y)
    (h₂ : Under G L y z) : Under G L x z := by
  induction h₁ with
  | refl => exact h₂
  | up h1 h2 _ ih => exact .up h1 h2 (ih h₂)

theorem Under.of_none {G : Ghost} {L : Loans} {y z : Var} (hy : G y = none)
    (h : Under G L y z) : z = y := by
  cases h with
  | refl => rfl
  | up h1 => rw [hy] at h1; cases h1

theorem InChain.up {G : Ghost} {L : Loans} {y : Var} {i : Nat} {a : Place} {κ : Kind} {q : Place}
    {j : Nat} (hy : G y = some (i, a)) (hi : L[i]? = some (κ, q)) (h : InChain G L q.root j) :
    InChain G L y j := by
  obtain ⟨z, b, h1, h2⟩ := h
  exact ⟨z, b, .up hy hi h1, h2⟩

theorem InChain.here {G : Ghost} {L : Loans} {y : Var} {j : Nat} {a : Place}
    (hy : G y = some (j, a)) : InChain G L y j := ⟨y, a, .refl y, hy⟩

/-- Der Anker einer Variablen liegt unter dem Anker jeder Variablen ihrer Halterkette. -/
theorem Under.anc_pre {Γ : Ctx} {L : Loans} {G : Ghost} (hS : LoanStruct Γ L G) {y z : Var}
    (h : Under G L y z) : Pre (anc G z) (anc G y) := by
  induction h with
  | refl => exact Pre.refl _
  | @up y z i a κ q hy hi _ ih =>
    obtain ⟨κ', q', π, κy, C, hi', ha, _⟩ := hS.hold y i a hy
    rw [hi] at hi'; cases hi'
    rw [anc_some hy, ha]
    refine ih.trans ?_
    unfold canon
    exact (Pre.app _ _).trans (Pre.app _ _)

/-- Der Ort eines Loans der Kette liegt unter dem Anker. -/
theorem InChain.canon_pre {Γ : Ctx} {L : Loans} {G : Ghost} (hS : LoanStruct Γ L G) {y : Var}
    {j : Nat} (h : InChain G L y j) {κ : Kind} {q : Place} (hj : L[j]? = some (κ, q)) :
    Pre (canon G q) (anc G y) := by
  obtain ⟨z, a, hu, hz⟩ := h
  obtain ⟨κ', q', π, _, _, hj', ha, _⟩ := hS.hold z j a hz
  rw [hj] at hj'; cases hj'
  refine Pre.trans ?_ (hu.anc_pre hS)
  rw [anc_some hz, ha]
  exact Pre.app _ _

/-- Unter einem `ro`-Loan gibt es nur `ro`: Die Variable hat den Typ `ref C`. -/
theorem InChain.ro_ref {Γ : Ctx} {L : Loans} {G : Ghost} (hS : LoanStruct Γ L G) {y : Var}
    {k : Nat} (h : InChain G L y k) {q : Place} (hk : L[k]? = some (.ro, q)) :
    ∃ C, Γ.get y = some (.ref C, true) := by
  obtain ⟨z, a, hu, hz⟩ := h
  induction hu with
  | refl =>
    obtain ⟨κ', q', π, κy, C, hk', _, hg, hm, _⟩ := hS.hold _ k a hz
    rw [hk] at hk'; cases hk'
    cases κy with
    | ro => exact ⟨C, hg⟩
    | «mut» => cases hm rfl
  | @up y z' i b κ q' hy hi _ ih =>
    obtain ⟨C, hC⟩ := ih hz
    -- Der Loan `i` liegt auf der `ref`-Variablen `q'.root`, ist also `ro`.
    cases κ with
    | «mut» =>
      have := hS.mutW i q' hi
      simp [writable, Ctx.rootTy, hC] at this
    | ro =>
      obtain ⟨κ', q'', π, κy, C', hi', _, hg, hm, _⟩ := hS.hold y i b hy
      rw [hi] at hi'; cases hi'
      cases κy with
      | ro => exact ⟨C', hg⟩
      | «mut» => cases hm rfl

/-- Ein Loan auf einer `ref`-Variablen ist `ro`. -/
theorem LoanStruct.ro_of_ref {Γ : Ctx} {L : Loans} {G : Ghost} (hS : LoanStruct Γ L G) {j : Nat}
    {κ : Kind} {q : Place} (hj : L[j]? = some (κ, q)) {C : CName} {z : Bool}
    (hr : Γ.get q.root = some (.ref C, z)) : κ = .ro := by
  cases κ with
  | ro => rfl
  | «mut» =>
    have := hS.mutW j q hj
    simp [writable, Ctx.rootTy, hr] at this

/-- Von einem Ort, dessen Wurzel eine Borrow-Variable ist, zu einem Loan der Kette, der auf der
Basis seines kanonischen Orts liegt. -/
theorem LoanStruct.desc {Γ : Ctx} {L : Loans} {G : Ghost} (hS : LoanStruct Γ L G) :
    ∀ (n : Nat) (q : Place), (∀ i a, G q.root = some (i, a) → i < n) →
    q.root ≠ (canon G q).root →
    ∃ k κk qk, L[k]? = some (κk, qk) ∧ qk.root = (canon G q).root ∧ InChain G L q.root k ∧
      Pre (canon G qk) (canon G q)
  | 0, q, hn, hne => by
    cases hg : G q.root with
    | none => simp [canon_root, anc_none hg, Place.root] at hne
    | some e => exact absurd (hn e.1 e.2 hg) (Nat.not_lt_zero _)
  | n + 1, q, hn, hne => by
    cases hg : G q.root with
    | none => simp [canon_root, anc_none hg, Place.root] at hne
    | some e =>
      obtain ⟨i, a⟩ := e
      obtain ⟨κ, h, π, _, _, hi, ha, _, _, hlt⟩ := hS.hold q.root i a hg
      have hcq : canon G q = ((canon G h).app π).app q.path := by
        show (anc G q.root).app q.path = _
        rw [anc_some hg, ha]
      have hroot : (canon G q).root = (canon G h).root := by rw [hcq]; simp
      have hpre : Pre (canon G h) (canon G q) := by rw [hcq]; exact (Pre.app _ _).trans (Pre.app _ _)
      by_cases he : h.root = (canon G h).root
      · exact ⟨i, κ, h, hi, by rw [hroot, ← he], InChain.here hg, hpre⟩
      · obtain ⟨k, κk, qk, hk, h1, h2, h3⟩ :=
          LoanStruct.desc hS n h (fun j b hj => by
            have := hlt j b hj; have := hn i a hg; omega) he
        exact ⟨k, κk, qk, hk, by rw [h1, hroot], h2.up hg hi, h3.trans hpre⟩

/-- Führt die Kette von `y` über den Halter `i` der Variablen `z ≠ y`, dann liegt in ihr ein Loan
auf `z`. -/
theorem LoanStruct.desc_var {Γ : Ctx} {L : Loans} {G : Ghost} (hS : LoanStruct Γ L G) {z : Var}
    {i : Nat} {az : Place} (hz : G z = some (i, az)) :
    ∀ {y w : Var}, Under G L y w → ∀ {aw : Place}, G w = some (i, aw) → ∀ (q : Place), q.root = y →
    y ≠ z → ∃ k κk qk, L[k]? = some (κk, qk) ∧ qk.root = z ∧ InChain G L y k ∧
      Pre (canon G qk) (canon G q)
  | _, _, .refl y, aw, hw, q, hq, hne => by
    exact absurd (hS.inj y z i aw az hw hz) hne
  | _, _, @Under.up _ _ y w' j a κ h hy hj hu, aw, hw, q, hq, hne => by
    obtain ⟨κ', h', π, _, _, hj', ha, _⟩ := hS.hold y j a hy
    rw [hj] at hj'; cases hj'
    have hpre : Pre (canon G h) (canon G q) := by
      show Pre _ ((anc G q.root).app q.path)
      rw [hq, anc_some hy, ha]
      exact (Pre.app _ _).trans (Pre.app _ _)
    by_cases he : h.root = z
    · exact ⟨j, κ, h, hj, he, InChain.here hy, hpre⟩
    · obtain ⟨k, κk, qk, hk, h1, h2, h3⟩ := LoanStruct.desc_var hS hz hu hw h rfl he
      exact ⟨k, κk, qk, hk, h1, h2.up hy hj, h3.trans hpre⟩

/-- Die Halter-Indizes der Wurzel eines Loans. -/
theorem LoanStruct.bound {Γ : Ctx} {L : Loans} {G : Ghost} (hS : LoanStruct Γ L G) (q : Place) :
    ∀ i a, G q.root = some (i, a) → i < L.length + 1 := by
  intro i a h
  obtain ⟨κ, h', π, _, _, hi, _⟩ := hS.hold q.root i a h
  have := (List.getElem?_eq_some_iff.mp hi).1
  omega

/-! ## Der Kernsatz -/

/-- **Erlaubter Zugriff, kanonisch.** Erlaubt `erlaubt_L(κ, w)` den Zugriff (und ist er bei `mut`
schreibbar), dann ist `canon w` mit dem Ort eines Loans `j` nur vergleichbar, wenn beide `ro`
sind oder `j` in der Halterkette der Wurzel von `w` liegt. -/
theorem allowed_canon {Γ : Ctx} {L : Loans} {G : Ghost} (hS : LoanStruct Γ L G) {κ : Kind}
    {w : Place} (ha : allowed Γ L κ w = true) (hw : κ = .mut → writable Γ w = true)
    {j : Nat} {κj : Kind} {qj : Place} (hj : L[j]? = some (κj, qj))
    (hc : Comp (canon G w) (canon G qj)) :
    (κ = .ro ∧ κj = .ro) ∨ InChain G L w.root j := by
  -- Fall A: gleiche Wurzel
  by_cases hr : w.root = qj.root
  · exact Or.inl (allowed_get ha hj (overlap_of_comp hr hc))
  -- Hilfsschluss: ein Loan `k` auf der Wurzel von `w` unter dem Ort von `j` in dessen Kette
  have key : ∀ k κk qk, L[k]? = some (κk, qk) → qk.root = w.root → InChain G L qj.root k →
      Pre (canon G qk) (canon G qj) → κ = .ro ∧ κj = .ro := by
    intro k κk qk hk h1 h2 h3
    have hc' : Comp (canon G w) (canon G qk) := Comp.of_pre h3 hc
    obtain ⟨h4, h5⟩ := allowed_get ha hk (overlap_of_comp h1.symm hc')
    subst h5
    obtain ⟨C, hC⟩ := h2.ro_ref hS hk
    exact ⟨h4, hS.ro_of_ref hj hC⟩
  cases hg : G w.root with
  | none =>
    -- Fall B: `w` beginnt bei einer Basisvariablen.
    have hbase : (canon G w).root = w.root := by simp [canon_root, anc_none hg, Place.root]
    have hsame : (canon G qj).root = w.root := by
      rcases hc with h | h
      · rw [← h.1, hbase]
      · rw [h.1, hbase]
    have hne : qj.root ≠ (canon G qj).root := by rw [hsame]; exact Ne.symm hr
    obtain ⟨k, κk, qk, hk, h1, h2, h3⟩ :=
      hS.desc (L.length + 1) qj (hS.bound qj) hne
    exact Or.inl (key k κk qk hk (by rw [h1, hsame]) h2 h3)
  | some e =>
    -- Fall C: `w` beginnt bei einer Borrow-Variablen mit Halter `i`.
    obtain ⟨i, a⟩ := e
    obtain ⟨κi, hi_q, π, κy, C, hi, ha', hty, hm, _⟩ := hS.hold w.root i a hg
    by_cases hij : i = j
    · subst hij; exact Or.inr (InChain.here hg)
    have hpre : Pre (canon G hi_q) (canon G w) := by
      simp only [canon]; rw [anc_some hg, ha']
      exact (Pre.app _ _).trans (Pre.app _ _)
    have hc2 : Comp (canon G hi_q) (canon G qj) := (Comp.of_pre hpre hc.symm).symm
    rcases hS.pair i j κi hi_q κj qj hij hi hj hc2 with ⟨h1, h2⟩ | h1 | h1
    · -- beide `ro`: `w.root` hat den Typ `ref C`
      subst h1; subst h2
      cases κy with
      | «mut» => cases hm rfl
      | ro =>
        refine Or.inl ⟨?_, rfl⟩
        cases κ with
        | ro => rfl
        | «mut» =>
          have := hw rfl
          simp [writable, Ctx.rootTy, hty, brw] at this
    · exact Or.inr (h1.up hg hi)
    · obtain ⟨z, b, hu, hz⟩ := h1
      obtain ⟨k, κk, qk, hk, h2, h3, h4⟩ :=
        hS.desc_var hg hu hz qj rfl (Ne.symm hr)
      exact Or.inl (key k κk qk hk h2 h3 h4)

/-! ## Folgerungen für Schreiben, Verschieben und Aufrufe -/

/-- Geschützte kanonische Orte: die Orte der Loans und die Anker. -/
def Prot (L : Loans) (G : Ghost) (c : Place) : Prop :=
  (∃ (j : Nat) (κ : Kind) (q : Place), L[j]? = some (κ, q) ∧ c = canon G q) ∨
    (∃ (y : Var) (i : Nat), G y = some (i, c))

theorem Pre.length_le {a b : Place} (h : Pre a b) : a.path.length ≤ b.path.length :=
  h.2.length_le

/-- Schreiben auf `p.f`: Kein geschützter Ort liegt unter `canon(p.f)`. -/
theorem write_prot {Γ : Ctx} {L : Loans} {G : Ghost} (hS : LoanStruct Γ L G) {w : Place}
    (ha : allowed Γ L .mut w = true) (hw : writable Γ w = true) (hne : w.path ≠ [])
    {c : Place} (hc : Prot L G c) : ¬ Pre (canon G w) c := by
  intro hp
  have hlen : (anc G w.root).path.length < (canon G w).path.length := by
    rw [canon_path]; simp only [List.length_append]
    have := List.length_pos_iff.mpr hne; omega
  rcases hc with ⟨j, κ, q, hj, rfl⟩ | ⟨y, i, hy⟩
  · rcases allowed_canon hS ha (fun _ => hw) hj (Or.inl hp) with ⟨h, _⟩ | h
    · cases h
    · have := (h.canon_pre hS hj).length_le
      have := hp.length_le
      omega
  · obtain ⟨κ, q, π, _, _, hi, hc, _⟩ := hS.hold y i c hy
    have hq : Pre (canon G q) c := by rw [hc]; exact Pre.app _ _
    rcases allowed_canon hS ha (fun _ => hw) hi (Pre.total hp hq) with ⟨h, _⟩ | h
    · cases h
    · obtain ⟨z, b, hu, hz⟩ := h
      have hyz := hS.inj y z i c b hy hz
      subst hyz
      have h1 := hu.anc_pre hS
      rw [anc_some hy] at h1
      have := h1.length_le
      have := hp.length_le
      omega

/-- Verschieben oder Zuweisen einer Basisvariablen `x`: Kein geschützter Ort beginnt bei `x`. -/
theorem move_prot {Γ : Ctx} {L : Loans} {G : Ghost} (hS : LoanStruct Γ L G) {x : Var}
    (ha : allowed Γ L .mut (.var x) = true) (hw : writable Γ (.var x) = true) (hg : G x = none)
    {c : Place} (hc : Prot L G c) : c.root ≠ x := by
  intro hr
  have key : ∀ (j : Nat) (κ : Kind) (q : Place), L[j]? = some (κ, q) → (canon G q).root ≠ x := by
    intro j κ q hj hq
    have hp : Pre (canon G (.var x)) (canon G q) := by
      refine ⟨?_, ?_⟩
      · simp [canon_root, Place.root, anc_none hg, hq]
      · simp [canon_path, Place.root, Place.path, anc_none hg]
    rcases allowed_canon hS ha (fun _ => hw) hj (Or.inl hp) with ⟨h, _⟩ | ⟨z, b, hu, hz⟩
    · cases h
    · simp only [Place.root] at hu
      rw [hu.of_none hg, hg] at hz; cases hz
  rcases hc with ⟨j, κ, q, hj, rfl⟩ | ⟨y, i, hy⟩
  · exact key j κ q hj hr
  · obtain ⟨κ, q, π, _, _, hi, hc, _⟩ := hS.hold y i c hy
    apply key i κ q hi
    rw [hc] at hr; simpa using hr

end FCres
