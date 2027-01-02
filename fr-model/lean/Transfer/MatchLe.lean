import Transfer.Mono

/-!
# Belegungen mit Platzhaltern: keine fehlt

`belowA_le`: Zählt eine Klasse für den Typ `x` unter `a`, dann auch für `a`, mit einer Belegung,
unter der die des geschlossenen Typs liegt. Das ist die Aussage, an der CRES-065 gescheitert ist.
-/

namespace Transfer

variable {P : Program} {G : CTy → Prop}

/-- Was als übertragbar gilt, gilt es auch mit und ohne `?` und für die Teile (R-16.7/l). -/
structure Parts (G : CTy → Prop) : Prop where
  null : ∀ {x y : CTy}, G x → y.strip = x.strip → G y
  part : ∀ {q : Bool} {c : Con} {ts : List CTy} {t : CTy}, G (.con q c ts) → c.structural = true → t ∈ ts → G t

theorem copyable_strip {x y : CTy} (h : y.strip = x.strip) (b : Empty → Bool) : copyable P b y = copyable P b x := by
  cases x with
  | leaf _ v => exact v.elim
  | con q c ts => cases y with
    | leaf _ v => exact v.elim
    | con q' c' ts' =>
      simp only [Ty.strip, Ty.con.injEq, true_and] at h
      obtain ⟨rfl, rfl⟩ := h
      simp [copyable]

theorem Holds.fits {k : Know} {y : CTy} {a : ATy} (hk : Holds P G k y) (h : Le P G y a) : fits P k a = true := by
  simp only [Transfer.fits, List.all_eq_true]
  intro p hp b hb
  obtain ⟨σ, hσ, hm⟩ := hk.ps p hp b hb
  refine meets_le h (fun u => ?_) hm
  by_cases e : u = p.name
  · subst e; rw [hσ]; simpa using h
  · simpa [e] using le_top _

/-- `y` oder `y?` unter `a`: Der Platzhalter kann dieser Typ sein. -/
theorem Holds.fitsQ {k : Know} {y : CTy} {a : ATy} {q : Bool} (hk : Holds P G k y) (h : Le P G (y.orq q) a)
    (hc : ∃ q' c as, a = .con q' c as) : fitsQ P q k a = true := by
  obtain ⟨q', c, as, rfl⟩ := hc
  cases q with
  | false => simpa [Transfer.fitsQ] using hk.fits (by simpa using h)
  | true =>
    have hn := le_isNull_con h
    simp only [Ty.isNull_orq, Bool.or_true] at hn
    subst hn
    simp only [Transfer.fitsQ, ite_true, Ty.isNull, Bool.true_and, Bool.or_eq_true]
    cases e : y.isNull with
    | true => left; rw [Ty.orq_of_null e] at h; exact hk.fits h
    | false =>
      right
      have := le_strip_con h
      rw [Ty.strip_orq, Ty.strip_of_not_null e] at this
      exact hk.fits this

/-- Ein nullbarer Typ, auf den alles passt, was über den Platzhalter bekannt ist. -/
theorem Holds.fitsNull {k : Know} {y : CTy} (hk : Holds P G k y) (h : y.isNull = true) :
    Transfer.fits P k (.leaf true {}) = true :=
  hk.fits (le_leaf.2 ⟨y, (Ty.orq_of_null h true).symm,
    fun _ h => absurd h List.not_mem_nil, fun h => by simp at h, fun h => by simp at h⟩)

theorem Holds.also (hG : Parts G) {k k' : Know} {y z : CTy} (h : Holds P G k y) (h' : Holds P G k' z)
    (e : y.strip = z.strip) : Holds P G (k.also k') y := by
  refine ⟨h.ps, fun hs => ?_, fun hc => ?_⟩
  · simp only [Know.also, Bool.or_eq_true] at hs
    exact hs.elim h.safe (fun hs => hG.null (h'.safe hs) e)
  · simp only [Know.also, Bool.or_eq_true] at hc
    exact hc.elim h.copy (fun hc => by rw [copyable_strip e]; exact h'.copy hc)

theorem Holds.join (hG : Parts G) {k k' : Know} {y : CTy} (h : Holds P G k y) (h' : Holds P G k' y) :
    Holds P G (k.join k') y := by
  have := h.also hG h' rfl
  refine ⟨fun p hp => ?_, this.safe, this.copy⟩
  simp only [Know.join, List.mem_append, List.mem_filter] at hp
  exact hp.elim (h.ps p) (fun hp => h'.ps p hp.1)

theorem meetLeaf_le (hG : Parts G) {x : CTy} {q q' : Bool} {k k' : Know} (h : Le P G x (.leaf q k))
    (h' : Le P G x (.leaf q' k')) : ∃ r, meetLeaf P q k q' k' = some r ∧ Le P G x r.1 := by
  obtain ⟨y, rfl, hy⟩ := le_leaf.1 h
  obtain ⟨z, e, hz⟩ := le_leaf.1 h'
  have hs : y.strip = z.strip := by simpa using congrArg Ty.strip e
  cases q <;> cases q' <;> simp only [meetLeaf]
  · simp only [Ty.orq_false] at e; subst e
    exact ⟨_, rfl, le_leaf.2 ⟨y, by simp, hy.join hG hz⟩⟩
  · have hn : y.isNull = true := by simpa using congrArg Ty.isNull e
    rw [ite_eq_left (hy.fitsNull hn)]
    exact ⟨_, rfl, le_leaf.2 ⟨y, by simp, hy.also hG hz hs⟩⟩
  · simp only [Ty.orq_false] at e
    have hn : z.isNull = true := by rw [← e]; simp
    rw [ite_eq_left (hz.fitsNull hn)]
    exact ⟨_, rfl, le_leaf.2 ⟨z, by simpa using e, hz.also hG hy hs.symm⟩⟩
  · exact ⟨_, rfl, le_leaf.2 ⟨y, rfl, hy.also hG hz hs⟩⟩

mutual
/-- Steht ein Typ an beiden Stellen, findet `meet`, was über ihn bekannt ist. -/
theorem meet_le (hG : Parts G) : ∀ {x : CTy} (a b : ATy), Le P G x a → Le P G x b →
    ∃ r, meet P a b = some r ∧ Le P G x r.1
  | x, .leaf q k, .leaf q' k', h, h' => by simpa only [meet] using meetLeaf_le hG h h'
  | x, .leaf q k, .con q' c ts, h, h' => by
    obtain ⟨y, rfl, hy⟩ := le_leaf.1 h
    simp only [meet, hy.fitsQ h' ⟨_, _, _, rfl⟩, ite_true]
    exact ⟨_, rfl, h'⟩
  | x, .con q' c ts, .leaf q k, h', h => by
    obtain ⟨y, rfl, hy⟩ := le_leaf.1 h
    simp only [meet, hy.fitsQ h' ⟨_, _, _, rfl⟩, ite_true]
    exact ⟨_, rfl, h'⟩
  | x, .con q c ts, .con q' c' ts', h, h' => by
    obtain ⟨xs, rfl, hl⟩ := le_con.1 h
    obtain ⟨rfl, rfl, hl'⟩ := le_con_con.1 h'
    obtain ⟨r, e, hr⟩ := meetL_le hG ts ts' hl hl'
    simp only [meet, and_self, ite_true, e, Option.map_some]
    exact ⟨_, rfl, by simpa using hr⟩
theorem meetL_le (hG : Parts G) : ∀ {xs : List CTy} (as bs : List ATy), LeL P G xs as → LeL P G xs bs →
    ∃ r, meetL P as bs = some r ∧ LeL P G xs r.1
  | [], [], [], _, _ => ⟨_, rfl, by simp⟩
  | x :: xs, a :: as, b :: bs, h, h' => by
    obtain ⟨⟨r, f⟩, e, hr⟩ := meet_le hG a b (leL_cons.1 h).1 (leL_cons.1 h').1
    obtain ⟨⟨rs, f'⟩, e', hr'⟩ := meetL_le hG as bs (leL_cons.1 h).2 (leL_cons.1 h').2
    simp only [meetL, e, e']
    exact ⟨_, rfl, leL_cons.2 ⟨hr, hr'⟩⟩
  | [], _ :: _, _, h, _ => by simp [LeL] at h
  | [], [], _ :: _, _, h => by simp [LeL] at h
  | _ :: _, [], _, h, _ => by simp [LeL] at h
  | _ :: _, _ :: _, [], _, h => by simp [LeL] at h
end

/-- Ist `v` oder `v?` ein Typ unter `a`, dann liegt `v` unter einem der Typen in `choicesA`. -/
theorem choicesA_le (hG : Parts G) {v : CTy} {q : Bool} {a : ATy} (h : Le P G (v.orq q) a) :
    ∃ b ∈ choicesA P q a, Le P G v b := by
  cases q with
  | false => exact ⟨a, by simp [choicesA], by simpa using h⟩
  | true =>
    cases a with
    | leaf q' k =>
      obtain ⟨y, e, hy⟩ := le_leaf.1 h
      have hs : v.strip = y.strip := by simpa using congrArg Ty.strip e
      -- der Typ ohne die Einschränkungen, für den Fall, dass `?` zu ihnen nicht passt
      have rest : y.isNull = true → v = y.strip →
          ∃ b ∈ (if fits P k (.leaf true {}) = true ∧ k.ps ≠ [] then [Ty.leaf false { k with ps := [] }] else [])
            ++ [Ty.leaf false k], Le P G v b := by
        intro hn hv
        have h0 : Holds P G { k with ps := [] } v :=
          ⟨fun _ h => absurd h List.not_mem_nil, fun hs' => hG.null (hy.safe hs') hs,
            fun hc => by rw [copyable_strip hs]; exact hy.copy hc⟩
        by_cases hp : k.ps = []
        · exact ⟨_, List.mem_append_right _ List.mem_cons_self, le_leaf.2 ⟨v, by simp, by rw [← hp] at h0; exact h0⟩⟩
        · exact ⟨.leaf false { k with ps := [] }, List.mem_append_left _ (by simp [hy.fitsNull hn, hp]), le_leaf.2 ⟨v, by simp, h0⟩⟩
      simp only [choicesA, ite_true]
      cases hn : y.isNull with
      | true =>
        -- `v` ist `y` oder `y` ohne `?`
        have first : ∀ {l : List ATy}, Ty.leaf false k ∈
            (if q' = true then [Ty.leaf false k, .leaf true k] else
              if fits P k (.leaf true {}) = true then [.leaf false k] else []) ++ l := by
          intro l
          cases q' <;> simp [hy.fitsNull hn]
        cases hv : v.isNull with
        | true =>
          have : v = y := by
            have := v.strip_orq_isNull; rw [hv, hs, ← hn, y.strip_orq_isNull] at this; exact this.symm
          exact ⟨_, first, le_leaf.2 ⟨v, by simp, by rw [this]; exact hy⟩⟩
        | false =>
          obtain ⟨b, hb, hl⟩ := rest hn (by rw [← hs, Ty.strip_of_not_null hv])
          rcases List.mem_append.1 hb with hb | hb
          · exact ⟨b, List.mem_append_right _ hb, hl⟩
          · simp only [List.mem_singleton] at hb; subst hb; exact ⟨_, first, hl⟩
      | false =>
        -- dann ist der Platzhalter selbst `y?`
        have hq : q' = true := by
          have := congrArg Ty.isNull e
          simpa [hn] using this
        subst hq
        refine ⟨.leaf v.isNull k, ?_, le_leaf.2 ⟨y, ?_, hy⟩⟩
        · cases v.isNull <;> simp
        · rw [← Ty.strip_of_not_null hn, ← hs, v.strip_orq_isNull]
    | con q' c as =>
      have hn := le_isNull_con h
      simp only [Ty.isNull_orq, Bool.or_true] at hn
      subst hn
      simp only [choicesA, ite_true]
      cases hv : v.isNull with
      | true => rw [Ty.orq_of_null hv] at h; exact ⟨_, by simp, h⟩
      | false =>
        have := le_strip_con h
        rw [Ty.strip_orq, Ty.strip_of_not_null hv] at this
        exact ⟨_, by simp, this⟩

/-- Die Belegung `σ` liegt unter der gefundenen. -/
def Fine (P : Program) (G : CTy → Prop) (σ : Name → CTy) (s : Asg Know) : Prop :=
  ∀ u a, s.lookup u = some a → Le P G (σ u) a

/-- `s'` belegt jeden Typ-Parameter, den `s` belegt. -/
def Covers (s s' : Asg Know) : Prop := ∀ u, (s.lookup u).isSome = true → (s'.lookup u).isSome = true

theorem fine_cons {σ : Name → CTy} {u : Name} {a : ATy} {s : Asg Know} (h : Fine P G σ s) (ha : Le P G (σ u) a) :
    Fine P G σ ((u, a) :: s) := fun v b hb => by
  by_cases e : v = u
  · subst e; rw [lookup_cons_self] at hb; cases hb; exact ha
  · rw [lookup_cons_ne e] at hb; exact h v b hb

theorem covers_cons (u : Name) (a : ATy) (s : Asg Know) : Covers s ((u, a) :: s) := fun v h => by
  by_cases e : v = u
  · subst e; rw [lookup_cons_self]; rfl
  · rw [lookup_cons_ne e]; exact h

theorem bindA_le (hG : Parts G) {σ : Name → CTy} {u : Name} {a : ATy} {r : Found} (hr : Fine P G σ r.s)
    (ha : Le P G (σ u) a) : ∃ r' ∈ bindA P u a r, Fine P G σ r'.s ∧ Covers r.s r'.s ∧ (r'.s.lookup u).isSome = true := by
  unfold bindA
  cases hl : r.s.lookup u with
  | none =>
    exact ⟨_, List.mem_cons_self, fine_cons hr ha, covers_cons _ _ _, by rw [lookup_cons_self]; rfl⟩
  | some b =>
    obtain ⟨⟨x, f⟩, e, hx⟩ := meet_le hG b a (hr u b hl) ha
    simp only [e]
    exact ⟨_, List.mem_cons_self, fine_cons hr hx, covers_cons _ _ _, by rw [lookup_cons_self]; rfl⟩

theorem part_le (hG : Parts G) {q : Bool} {c : Con} {xs : List CTy} {k : Know} {y : CTy} (hy : Holds P G k y)
    (hs : y.strip = (Ty.con q c xs).strip) : ∀ x ∈ xs, Le P G x (part k c) := by
  intro x hx
  refine le_leaf.2 ⟨x, by simp, fun _ h => absurd h List.not_mem_nil, fun h => ?_, fun h => ?_⟩
  · simp only [Bool.and_eq_true] at h
    exact hG.part (hG.null (hy.safe h.1) hs.symm) h.2 hx
  · simp only [Bool.and_eq_true, decide_eq_true_eq] at h
    obtain ⟨h, rfl⟩ := h
    have := hy.copy h
    rw [copyable_strip hs] at this
    simp only [copyable] at this
    have all : ∀ {ts : List CTy}, copyableL P Empty.elim ts = true → ∀ t ∈ ts, copyable P Empty.elim t = true := by
      intro ts
      induction ts with
      | nil => intro _ t ht; exact absurd ht List.not_mem_nil
      | cons t ts ih =>
        intro h s hs
        simp only [copyableL, Bool.and_eq_true] at h
        rcases List.mem_cons.1 hs with e | hs
        · rw [e]; exact h.1
        · exact ih h.2 s hs
    exact all this x hx

mutual
/-- Ist `h` mit `σ` ein Typ unter `a`, findet `matchA` eine Belegung, unter der `σ` liegt. -/
theorem matchA_le (hG : Parts G) (σ : Name → CTy) : ∀ (h : Ty Name) (a : ATy) (r : Found),
    Le P G (h.subst σ) a → Fine P G σ r.s →
    ∃ r' ∈ matchA P h a r, Fine P G σ r'.s ∧ Covers r.s r'.s ∧ ∀ u ∈ h.leaves, (r'.s.lookup u).isSome = true
  | .leaf q u, a, r, h, hr => by
    rw [Ty.subst_leaf] at h
    obtain ⟨b, hb, hl⟩ := choicesA_le hG h
    obtain ⟨r', h1, h2, h3, h4⟩ := bindA_le hG hr hl
    refine ⟨r', by simp only [matchA, List.mem_flatMap]; exact ⟨b, hb, h1⟩, h2, h3, fun v hv => ?_⟩
    simp only [Ty.leaves, List.mem_singleton] at hv; subst hv; exact h4
  | .con q c hs, .leaf q' k, r, h, hr => by
    obtain ⟨y, e, hy⟩ := le_leaf.1 h
    have hf : fitsQ P q' k ((Ty.con q c hs).subst (fun _ => top)) = true := by
      refine hy.fitsQ (G := G) ?_ ⟨q, c, _, by rw [Ty.subst_con]⟩
      rw [← e]; exact subst_le (fun _ => le_top _) _
    simp only [matchA, hf, ite_true]
    have hl : LeL P G (hs.map (Ty.subst σ)) (hs.map (fun _ => part k c)) := by
      refine leL_map (fun t ht => part_le hG (q := q) hy ?_ _ (List.mem_map_of_mem ht))
      rw [← Ty.subst_con, e, Ty.strip_orq]
    obtain ⟨r', h1, h2, h3, h4⟩ := matchAL_le hG σ hs _ { r with facts := .fix k.ps :: r.facts } hl hr
    exact ⟨r', h1, h2, h3, by simpa only [Ty.leaves] using h4⟩
  | .con q c hs, .con q' c' as, r, h, hr => by
    rw [Ty.subst_con] at h
    obtain ⟨rfl, rfl, hl⟩ := le_con_con.1 h
    simp only [matchA, and_self, ite_true]
    obtain ⟨r', h1, h2, h3, h4⟩ := matchAL_le hG σ hs as r hl hr
    exact ⟨r', h1, h2, h3, by simpa only [Ty.leaves] using h4⟩
theorem matchAL_le (hG : Parts G) (σ : Name → CTy) : ∀ (hs : List (Ty Name)) (as : List ATy) (r : Found),
    LeL P G (hs.map (Ty.subst σ)) as → Fine P G σ r.s →
    ∃ r' ∈ matchAL P hs as r, Fine P G σ r'.s ∧ Covers r.s r'.s ∧ ∀ u ∈ Ty.leavesL hs, (r'.s.lookup u).isSome = true
  | [], [], r, _, hr => ⟨r, by simp [matchAL], hr, fun _ h => h, by simp [Ty.leavesL]⟩
  | h :: hs, a :: as, r, hl, hr => by
    rw [List.map_cons, leL_cons] at hl
    obtain ⟨r₁, h1, h2, h3, h4⟩ := matchA_le hG σ h a r hl.1 hr
    obtain ⟨r₂, k1, k2, k3, k4⟩ := matchAL_le hG σ hs as r₁ hl.2 h2
    refine ⟨r₂, by simp only [matchAL, List.mem_flatMap]; exact ⟨r₁, h1, k1⟩, k2, fun u hu => k3 u (h3 u hu), fun u hu => ?_⟩
    simp only [Ty.leavesL, List.mem_append] at hu
    exact hu.elim (fun hu => k3 u (h4 u hu)) (k4 u)
  | [], _ :: _, _, h, _ => by simp [LeL] at h
  | _ :: _, [], _, h, _ => by simp [LeL] at h
end

/-! ## Was die Belegung sonst noch sagt -/

theorem weaken_le (fx : List Param) {x : CTy} {a : ATy} (h : Le P G x a) : Le P G x (weaken fx a) := by
  have key : ∀ {k : Know} {y : CTy}, Holds P G k y → Holds P G (k.weaken fx) y := by
    intro k y hk
    unfold Know.weaken
    split
    · exact ⟨hk.ps, fun h => by simp at h, hk.copy⟩
    · exact hk
  have all : ∀ (a : ATy) (x : CTy), Le P G x a → Le P G x (weaken fx a) := by
    intro a
    induction a using Ty.ind with
    | leaf q k =>
      intro x h
      obtain ⟨y, rfl, hy⟩ := le_leaf.1 h
      simp only [weaken, Ty.subst_leaf, Ty.orq, Bool.false_or]
      exact le_leaf.2 ⟨y, rfl, key hy⟩
    | con q c as ih =>
      intro x h
      obtain ⟨xs, rfl, hl⟩ := le_con.1 h
      simp only [weaken, Ty.subst_con]
      refine le_con_con.2 ⟨rfl, rfl, ?_⟩
      have list : ∀ (as : List ATy), (∀ a ∈ as, ∀ x, Le P G x a → Le P G x (weaken fx a)) → ∀ xs, LeL P G xs as →
          LeL P G xs (as.map (Ty.subst fun k => .leaf false (k.weaken fx))) := by
        intro as
        induction as with
        | nil => intro _ xs h; simpa using h
        | cons a as ih =>
          intro hall xs h
          cases xs with
          | nil => simp [LeL] at h
          | cons x xs =>
            rw [List.map_cons, leL_cons]
            rw [leL_cons] at h
            exact ⟨hall a List.mem_cons_self x h.1, ih (fun b hb => hall b (List.mem_cons_of_mem _ hb)) xs h.2⟩
      exact list as ih xs hl
  exact all a x h

theorem copyable_empty {x : CTy} (b b' : Empty → Bool) : copyable P b x = copyable P b' x := by
  rw [empty_fun b b']

theorem learn_le {p : Param} {x : CTy} (hp : Fits P p x) {a : ATy} (h : Le P G x a) : Le P G x (learn p a) := by
  cases a with
  | con q c as => exact h
  | leaf q k =>
    cases q with
    | true => exact h
    | false =>
      simp only [learn]
      split
      · exact h
      · obtain ⟨y, e, hy⟩ := le_leaf.1 h
        simp only [Ty.orq_false] at e
        refine le_leaf.2 ⟨y, by simpa using e, fun p' hp' => ?_, hy.safe, fun hc => ?_⟩
        · rcases List.mem_append.1 hp' with hp' | hp'
          · exact hy.ps p' hp'
          · simp only [List.mem_singleton] at hp'; subst hp'
            rw [← e]; exact hp
        · simp only [Bool.or_eq_true, decide_eq_true_eq] at hc
          rcases hc with hc | hc
          · exact hy.copy hc
          · obtain ⟨_, _, this⟩ := hp _ hc
            rw [e] at this
            rw [copyable_empty _ (fun _ => true)]; exact this

/-- Der Platzhalter für einen offenen Typ-Parameter steht für jeden erlaubten Typ. -/
theorem know_le {p : Param} {x : CTy} (hp : Fits P p x) (hs : Bound.transferable ∈ p.bounds → G x) :
    Le P G x (.leaf false p.know) := by
  refine le_leaf.2 ⟨_, by simp, fun p' hp' => ?_, fun h => hs (by simpa [Param.know] using h), fun h => ?_⟩
  · simp only [Param.know, List.mem_singleton] at hp'; subst hp'; exact hp
  · simp only [Param.know, decide_eq_true_eq] at h
    obtain ⟨_, _, this⟩ := hp _ h
    rw [copyable_empty _ (fun _ => true)]; exact this

theorem lookup_map {ps : List Param} (f : Param → Name × ATy) (hf : ∀ p, (f p).1 = p.name) (u : Name) :
    (∃ p ∈ ps, p.name = u ∧ (ps.map f).lookup u = some (f p).2) ∨ (ps.map f).lookup u = none := by
  induction ps with
  | nil => right; rfl
  | cons p ps ih =>
    by_cases e : u = p.name
    · left
      refine ⟨p, List.mem_cons_self, e.symm, ?_⟩
      have : f p = (u, (f p).2) := by rw [e, ← hf p]
      rw [List.map_cons, this, lookup_cons_self]
    · have : List.lookup u ((p :: ps).map f) = (ps.map f).lookup u := by
        have h : f p = (p.name, (f p).2) := by rw [← hf p]
        rw [List.map_cons, h, lookup_cons_ne e]
      rw [this]
      rcases ih with ⟨p', h1, h2, h3⟩ | h
      · exact .inl ⟨p', List.mem_cons_of_mem _ h1, h2, h3⟩
      · exact .inr h

theorem Allowed.fits {d : Decl} {h : Ty Name} {σ : Name → CTy} (ha : Allowed P d h σ) {p : Param} (hp : p ∈ d.params) :
    Fits P { p with owner := d.name } (σ p.name) := fun b hb =>
  let ⟨σ', h1, _, h3⟩ := ha p hp b hb
  ⟨σ', h1, h3⟩

/-- Die Belegung aller Typ-Parameter von `d`. -/
theorem assign_le {d : Decl} {h : Ty Name} {σ : Name → CTy} {r : Found} (hr : Fine P G σ r.s)
    (hc : ∀ u ∈ h.leaves, (r.s.lookup u).isSome = true) (ha : Allowed P d h σ)
    (hs : ∀ x ∈ assumed d h σ, G x) (u : Name) : Le P G (σ u) ((d.assign r).getA u) := by
  let f : Param → Name × ATy := fun p => (p.name, match r.s.lookup p.name with
      | some a => learn { p with owner := d.name } (weaken (fixed r.facts) a)
      | none => .leaf false (Param.know { p with owner := d.name }))
  have e : d.assign r = d.params.map f := rfl
  rw [e]; unfold Asg.getA
  rcases lookup_map (ps := d.params) f (fun _ => rfl) u with ⟨p, h1, h2, h3⟩ | h3
  · rw [h3, Option.getD_some]
    subst h2
    simp only [f]
    cases hl : r.s.lookup p.name with
    | some a =>
      exact learn_le (p := { p with owner := d.name }) (ha.fits h1) (weaken_le _ (hr _ _ hl))
    | none =>
      refine know_le (p := { p with owner := d.name }) (ha.fits h1) (fun ht => hs _ ?_)
      simp only [assumed, Decl.free, List.mem_map, List.mem_filter, decide_eq_true_eq]
      refine ⟨p, ⟨⟨h1, ?_⟩, ht⟩, rfl⟩
      simp only [Bool.not_eq_true', decide_eq_false_iff_not]
      intro hm
      have := hc _ hm
      rw [hl] at this; cases this
  · rw [h3]; exact le_top _

theorem allows_le {d : Decl} {h : Ty Name} {σ : Name → CTy} {f : Name → ATy} (hf : ∀ u, Le P G (σ u) (f u))
    (ha : Allowed P d h σ) : d.allows P h f = true := by
  simp only [Decl.allows, List.all_eq_true]
  intro p hp b hb
  obtain ⟨σ', h1, h2, hm⟩ := ha p hp b hb
  refine meets_le (hf _) (fun u => ?_) hm
  split
  · rename_i hu
    rcases hu with rfl | hu
    · rw [h1]; exact hf _
    · rw [h2 u hu]; exact hf u
  · exact le_top _

/-- **Keine Belegung fehlt**: Macht `σ` aus dem Typ `h` über `d` einen Typ unter `a` und erfüllt
die Einschränkungen von `d`, dann ist `σ` ein Sonderfall einer Belegung in der Liste. Für Typen, die
`h` offen lässt und die nach Annahme übertragbar sind, sagt die Liste nicht mehr als das. -/
theorem match_complete (hG : Parts G) {d : Decl} {h : Ty Name} {σ : Name → CTy} {a : ATy}
    (hl : Le P G (h.subst σ) a) (ha : Allowed P d h σ) (hs : ∀ x ∈ assumed d h σ, G x) :
    ∃ s ∈ d.matches P h a, ∀ u, Le P G (σ u) (s.getA u) := by
  obtain ⟨r, h1, h2, _, h4⟩ := matchA_le hG σ h a {} hl (fun u a h => by simp at h)
  have hf := assign_le h2 h4 ha hs
  refine ⟨d.assign r, ?_, hf⟩
  simp only [Decl.matches, List.mem_filter, List.mem_map]
  exact ⟨⟨r, h1, rfl⟩, allows_le hf ha⟩

/-- Jede Klasse, die für den geschlossenen Typ zählt, zählt für den mit Platzhaltern. -/
theorem belowA_le (hG : Parts G) {d : Decl} {h : Ty Name} {σ : Name → CTy} {a : ATy} {s : CTy} (hd : d ∈ P)
    (hh : h ∈ P.supers d.me) (hl : Le P G (h.subst σ) a) (ha : Allowed P d h σ) (hs : ∀ x ∈ assumed d h σ, G x)
    (hm : s ∈ P.fields (d.me.subst σ)) : ∃ s' ∈ belowA P a, Le P G s s' := by
  obtain ⟨r, h1, hf⟩ := match_complete hG hl ha hs
  have hme : Le P G (d.me.subst σ) (d.me.subst r.getA) := subst_le hf _
  have hme' : Le P G (d.me.subst σ) (.con false (.cls d.name)
      ((d.params.map (fun p => .leaf false p.name)).map (Ty.subst r.getA))) := by
    simpa only [Decl.me, Ty.subst_con] using hme
  obtain ⟨s', k1, k2⟩ := fields_le hme' s hm
  refine ⟨s', ?_, k2⟩
  simp only [belowA, List.mem_flatMap]
  exact ⟨d, hd, h, hh, r, h1, by simpa only [Decl.me, Ty.subst_con] using k1⟩

end Transfer
