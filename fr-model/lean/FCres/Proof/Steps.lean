import FCres.Proof.Ops

/-!
# Stufe B, Schritte

Bereiche der Basen bleiben, wenn ihre Objekte bleiben; abgetrennte Bäume freigeben;
Verfügbarkeiten abschwächen; Schritte verketten und Zwischenwerte durch einen Schritt tragen.
-/

namespace FCres

set_option linter.unusedSectionVars false
variable [Bolt]

open LSet

variable {P : Program} {Γ : Ctx} {L : Loans} {s : St} {E : Env} {G : Ghost} {o : Outer}

/-- Die Objekte eines Bereichs einer Basis liegen im Heap. -/
theorem FrameOk.vfoot_lt (hF : FrameOk P Γ L s E G) {y : Var} (hy : (Γ.get y).isSome)
    (hg : G y = none) {w : Loc} (hw : VFoot s E y w) : w < s.heap.size := by
  obtain ⟨lb, hr, hf⟩ := hw
  obtain ⟨C, F, hO⟩ := hF.root_tree hy hg hr
  exact hO.lt ((hO.foot w).mpr hf)

theorem FrameOk.occ_lt (hF : FrameOk P Γ L s E G) {w : Loc} (hw : Occ Γ s E G w) :
    w < s.heap.size := by
  obtain ⟨y, hy, hg, h⟩ := (hF.occ_iff s w).mp hw
  exact hF.vfoot_lt hy hg h

/-- Ein Bereich einer `ro`-Basis liegt nicht in den Ressourcen. -/
theorem FrameOk.ro_not_res (hF : FrameOk P Γ L s E G) {b : Var} {C : CName}
    (hb : Γ.get b = some (.ref C, true)) (hg : G b = none) {w : Loc} (hw : VFoot s E b w) :
    ¬ Res Γ s E G w := by
  have hw' : BaseReg Γ s E G .ro b w := by rw [← hF.vfoot_base s (κ := .ro) hb hg]; exact hw
  rintro (⟨y, hy⟩ | ⟨b', hb'⟩)
  · exact hF.disjOB y b w hy (Or.inl hw')
  · by_cases hbb : b' = b
    · subst hbb
      obtain ⟨C', l, h1, _⟩ := hb'
      rw [hb] at h1; cases h1
    · exact hF.disjMB b' b hbb w hb' (Or.inl hw')

/-! ## Bereiche des Rahmens und des Heaps -/

theorem Res.closed {y z : Loc} (hy : Res Γ s E G y) (hz : Foot s y z) : Res Γ s E G z := by
  rcases hy with ⟨x, C, zz, l, h1, h2, h3⟩ | ⟨b, C, l, h1, hg, h2, h3⟩
  · exact Or.inl ⟨x, C, zz, l, h1, h2, h3.trans hz⟩
  · exact Or.inr ⟨b, C, l, h1, hg, h2, h3.trans hz⟩

theorem FrameC.reL (h : FrameC Γ L s E G o) (L' : Loans) : FrameC Γ L' s E G o :=
  ⟨h.envNd, h.own, h.base, h.opin, h.bfree⟩

theorem HeapC.sub {W : Loc → Nat} (_ : HeapC P L s E o W) : ∀ h ∈ o.H, h ∈ locksOf L E ++ o.H :=
  fun _ hh => List.mem_append_right _ hh

/-- Der Bereich einer Basis liegt in keinem ungesperrten Bereich. -/
theorem FrameC.base_not_free (hC : FrameC Γ L s E G o) {T : Loc → Nat} {H : List Held}
    (hH : HeapOk P s o.Z T H) {y : Var} {κ : Kind} {C : CName} {lb : Loc} (hg : G y = none)
    (hy : Γ.get y = some (brw κ C, true)) (he : E.get y = some (.ref lb)) {w : Loc}
    (hw : Foot s lb w) : ¬ Free s o.Z o.H w := by
  rintro ⟨m, ha, hun, hm⟩
  rcases hC.base y κ C true lb hg hy he with h | ⟨l, κ', hl, hlb, hin, _⟩
  · exact h w hw (Or.inl ⟨m, ha, hm⟩)
  · have hne : m ≠ l := fun e => hun κ' (e ▸ hin)
    exact hH.disj m l hne ha hl w hm (hlb.trans hw)

/-- Belegtes liegt in keinem ungesperrten Bereich. -/
theorem FrameC.occ_not_free (hC : FrameC Γ L s E G o) (hF : FrameOk P Γ L s E G) {T : Loc → Nat}
    {H : List Held} (hH : HeapOk P s o.Z T H) {w : Loc} (hw : Occ Γ s E G w) : ¬ Free s o.Z o.H w := by
  obtain ⟨y, hy, hg, lb, hr, hf⟩ := (hF.occ_iff s w).mp hw
  obtain ⟨⟨t, z⟩, ht⟩ := Option.isSome_iff_exists.mp hy
  have hv := hF.vars y t z ht
  cases t with
  | int =>
    obtain ⟨v, h1, h2⟩ := hv
    rcases hr with hr | hr <;> rw [hr] at h1 <;> cases h1 <;>
      rcases h2 with ⟨h2, _⟩ | ⟨n, h2⟩ <;> cases h2
  | own C =>
    rcases hr with hr | hr
    · exact fun h => hC.own y C z lb ht hr w hf (Or.inl h.regs)
    · obtain ⟨v, h1, h2⟩ := hv; rw [hr] at h1; cases h1
      rcases h2 with ⟨h2, _⟩ | ⟨l, F, h2, _⟩ <;> cases h2
  | ref C =>
    obtain ⟨rfl, l, h1, _⟩ := hv
    rcases hr with hr | hr <;> rw [hr] at h1 <;> cases h1
    exact hC.base_not_free hH (κ := .ro) hg ht hr hf
  | mutb C =>
    obtain ⟨rfl, l, h1, _⟩ := hv
    rcases hr with hr | hr <;> rw [hr] at h1 <;> cases h1
    exact hC.base_not_free hH (κ := .mut) hg ht hr hf
  | shared C => exact (hF.not_rootVal hr ht ⟨rfl, by simp⟩).elim
  | weak C => exact (hF.not_rootVal hr ht ⟨rfl, by simp⟩).elim

/-- Die Bereiche der `ro`-Loans sind belegt oder Bereiche aktiver `shared`-Zellen. -/
theorem FrameOk.frz_sub (hF : FrameOk P Γ L s E G) {W : Loc → Nat} (hH : HeapC P L s E o W)
    {w : Loc} (hw : Frz L G s E w) : Occ Γ s E G w ∨ Regs s o.Z w := by
  obtain ⟨j, q, o', hj, ht, hf⟩ := hw
  obtain ⟨hin, hg, _⟩ := hF.prot_base (Or.inl ⟨j, .ro, q, hj, rfl⟩)
  obtain ⟨lb, hr, hreach⟩ := reach_of_targetS ht
  rcases hr with hr | hr
  · exact Or.inl ((hF.occ_iff s w).mpr ⟨_, hin, hg, lb, hr, Foot.trans ⟨_, hreach⟩ hf⟩)
  · have hpos : 0 < o.X lb + cntE E lb + W lb := by have := cntE_pos hr; omega
    exact Or.inr ⟨lb, HeapOk.active_of_sh hH hpos, Foot.trans ⟨_, hreach⟩ hf⟩

theorem Disj.not_frz {V : LSet} (hF : FrameOk P Γ L s E G) {W : Loc → Nat} (hH : HeapC P L s E o W)
    (hO : Disj V (Occ Γ s E G)) (hR : Disj V (Foreign s o.Z)) : ∀ x, V x → ¬ Frz L G s E x := by
  intro x hx hz
  rcases hF.frz_sub hH hz with h | h
  · exact hO x hx h
  · exact hR x hx (Or.inl h)

/-! ## Verfügbarkeiten abschwächen -/

/-- Gleiche Variablen und Typen, weniger verfügbar, Borrow-Variablen bleiben verfügbar. -/
structure Weaker (Γ Γ' : Ctx) : Prop where
  keys : Γ'.map Prod.fst = Γ.map Prod.fst
  ty : ∀ x t z', Γ'.get x = some (t, z') → ∃ z, Γ.get x = some (t, z) ∧ (z' = true → z = true)
  brw : ∀ x κ C, Γ.get x = some (brw κ C, true) → Γ'.get x = some (brw κ C, true)

theorem Weaker.ext {Γ Γ' : Ctx} (h : Weaker Γ Γ') : Ext Γ Γ' [] where
  old x t z hx := by
    have : (Γ'.get x).isSome := by
      rw [Ctx.get_isSome_iff, h.keys, ← Ctx.get_isSome_iff]; simp [hx]
    obtain ⟨⟨t', z'⟩, h'⟩ := Option.isSome_iff_exists.mp this
    obtain ⟨z₀, h1, _⟩ := h.ty x t' z' h'
    rw [hx] at h1; cases h1
    exact ⟨z', h'⟩
  brw := h.brw
  new x hx := by
    have : (Γ'.get x).isSome = false := by
      cases h' : (Γ'.get x).isSome
      · rfl
      · rw [Ctx.get_isSome_iff, h.keys, ← Ctx.get_isSome_iff] at h'; simp [hx] at h'
    simp [this]
  newTy x hx t z h' := by
    obtain ⟨z₀, h1, _⟩ := h.ty x t z h'; rw [hx] at h1; cases h1
  fresh x hx := by cases hx
  nodup hn := by rw [h.keys]; exact hn

theorem FrameOk.weaken (hF : FrameOk P Γ L s E G) {Γ' : Ctx} (hw : Weaker Γ Γ') :
    FrameOk P Γ' L s E G ∧ Res Γ' s E G = Res Γ s E G ∧ Occ Γ' s E G = Occ Γ s E G := by
  have hown : ∀ y, OwnTree Γ' s E y = OwnTree Γ s E y := by
    intro y; funext w; apply propext
    constructor
    · rintro ⟨C, z, l, h1, h2, h3⟩
      obtain ⟨z₀, h, _⟩ := hw.ty y _ z h1
      exact ⟨C, z₀, l, h, h2, h3⟩
    · rintro ⟨C, z, l, h1, h2, h3⟩
      obtain ⟨z', h⟩ := hw.ext.old y _ z h1
      exact ⟨C, z', l, h, h2, h3⟩
  have hbase : ∀ κ b, BaseReg Γ' s E G κ b = BaseReg Γ s E G κ b := by
    intro κ b; funext w; apply propext
    constructor
    · rintro ⟨C, l, h1, h2⟩
      obtain ⟨z₀, h, hz⟩ := hw.ty b _ true h1
      exact ⟨C, l, by rw [h, hz rfl], h2⟩
    · rintro ⟨C, l, h1, h2⟩
      exact ⟨C, l, hw.brw b κ C h1, h2⟩
  have hres : Res Γ' s E G = Res Γ s E G := by
    funext w; simp only [Res, hown, hbase]
  have hocc : Occ Γ' s E G = Occ Γ s E G := by
    funext w; simp only [Occ, hown, hbase]
  refine ⟨⟨by rw [hw.keys]; exact hF.nodup, ?_, ?_, ?_, hF.loans.ext hw.ext, ?_, hF.loanOk, ?_, ?_, ?_⟩,
    hres, hocc⟩
  · intro x t z' hx
    obtain ⟨z, h, hz⟩ := hw.ty x t z' hx
    have hv := hF.vars x t z h
    cases t with
    | int =>
      obtain ⟨v, h1, h2⟩ := hv
      refine ⟨v, h1, ?_⟩
      rcases h2 with ⟨h2, h3⟩ | h2
      · cases z' with
        | false => exact Or.inl ⟨h2, rfl⟩
        | true => rw [hz rfl] at h3; cases h3
      · exact Or.inr h2
    | own C =>
      obtain ⟨v, h1, h2⟩ := hv
      refine ⟨v, h1, ?_⟩
      rcases h2 with ⟨h2, h3⟩ | h2
      · cases z' with
        | false => exact Or.inl ⟨h2, rfl⟩
        | true => rw [hz rfl] at h3; cases h3
      · exact Or.inr h2
    | ref C =>
      obtain ⟨hz', hr⟩ := hv
      subst hz'
      have := hw.brw x .ro C h; rw [hx] at this; cases this
      exact ⟨rfl, hr⟩
    | mutb C =>
      obtain ⟨hz', hr⟩ := hv
      subst hz'
      have := hw.brw x .mut C h; rw [hx] at this; cases this
      exact ⟨rfl, hr⟩
    | shared C | weak C =>
      obtain ⟨v, h1, h2⟩ := hv
      refine ⟨v, h1, ?_⟩
      rcases h2 with ⟨h2, h3⟩ | h2
      · cases z' with
        | false => exact Or.inl ⟨h2, rfl⟩
        | true => rw [hz rfl] at h3; cases h3
      · exact Or.inr h2
  · intro x v hx hv
    have : Γ.get x = none := by
      cases h : Γ.get x with
      | none => rfl
      | some e =>
        obtain ⟨t, z⟩ := e
        obtain ⟨z', h'⟩ := hw.ext.old x t z h
        rw [hx] at h'; cases h'
    exact hF.stale x v this hv
  · intro x e he
    obtain ⟨κ, C, h⟩ := hF.ghost x e he
    exact ⟨κ, C, hw.brw x κ C h⟩
  · intro y i a h
    obtain ⟨⟨t, z⟩, ht⟩ := Option.isSome_iff_exists.mp (hF.ancIn y i a h)
    obtain ⟨z', h'⟩ := hw.ext.old _ t z ht
    simp [h']
  · intro y y' hne; rw [hown y, hown y']; exact hF.disjOwn y y' hne
  · intro y b; simp only [AnyBase, hown y, hbase]; exact hF.disjOB y b
  · intro b b' hne; simp only [AnyBase, hbase]; exact hF.disjMB b b' hne

theorem FrameC.weaken (hC : FrameC Γ L s E G o) {Γ' : Ctx} (hw : Weaker Γ Γ') :
    FrameC Γ' L s E G o := by
  refine ⟨hC.envNd, fun y C z l hy he => ?_, fun y κ C z lb hg hy he => ?_, hC.opin,
    fun y κ C z lb hg hy he hb => ?_⟩
  · obtain ⟨z₀, h, _⟩ := hw.ty y _ z hy
    exact hC.own y C z₀ l h he
  · obtain ⟨z₀, h, _⟩ := hw.ty y _ z hy
    exact hC.base y κ C z₀ lb hg h he
  · obtain ⟨z₀, h, _⟩ := hw.ty y _ z hy
    exact hC.bfree y κ C z₀ lb hg h he hb

/-! ## Schritte verketten -/

theorem Step.refl (hF : FrameOk P Γ L s E G) (hC : FrameC Γ L s E G o) :
    Step P Γ L s E G o Γ L s E emp :=
  ⟨hF, hC, fun _ _ _ => Sim.refl _, fun x h => by rcases h with h | h; exact Or.inl h; exact h.elim,
    fun _ h => Or.inl h, fun _ h => Or.inl h, Keep.refl s, fun _ _ => rfl, fun _ _ _ _ => rfl, fun _ _ _ _ => rfl,
    fun _ _ _ _ _ _ _ h => h⟩

theorem Step.monoV {Γ' : Ctx} {L' : Loans} {s' : St} {E' : Env} {V V' : LSet}
    (h : Step P Γ L s E G o Γ' L' s' E' V) (hV : ∀ x, V' x → V x) :
    Step P Γ L s E G o Γ' L' s' E' V' :=
  { h with incl := fun x hx => h.incl x (hx.imp id (hV x)) }

theorem prot_prefix {L₁ : Loans} (hL : ∃ Lb, L₁ = L ++ Lb) {c : Place} (hc : Prot L G c) :
    Prot L₁ G c := by
  obtain ⟨Lb, rfl⟩ := hL
  rcases hc with ⟨j, κ, q, hj, rfl⟩ | h
  · left
    have hlt : j < L.length := (List.getElem?_eq_some_iff.mp hj).1
    exact ⟨j, κ, q, by rw [List.getElem?_append_left hlt]; exact hj, rfl⟩
  · exact Or.inr h

/-- Ein Objekt in einem `ro`-Bereich bleibt in ihm. -/
theorem frz_carry {s₁ : St} {E₁ : Env} (hu : Unch s s₁ (Mod Γ L s E G o))
    (hp : ∀ c, Prot L G c → target s₁ E₁ c = target s E c) {x : Loc} (hx : Frz L G s E x) :
    Frz L G s₁ E₁ x := by
  obtain ⟨j, q, o', hj, ht, π, hr⟩ := hx
  refine ⟨j, q, o', hj, by rw [hp _ (Or.inl ⟨j, .ro, q, hj, rfl⟩)]; exact ht, π, ?_⟩
  have hfz : ∀ y, Foot s o' y → Sim (s₁.cell y) (s.cell y) := by
    intro y hy
    obtain ⟨c, fs, k, hc⟩ := (hy.choose_spec).live_end
    exact hu y (St.cell_lt hc) (fun h => h.2 ⟨j, q, o', hj, ht, hy⟩)
  exact foot_same' hfz hr

theorem frz_prefix {L₁ : Loans} (hL : ∃ Lb, L₁ = L ++ Lb) {x : Loc} (hx : Frz L G s E x) :
    Frz L₁ G s E x := by
  obtain ⟨Lb, rfl⟩ := hL
  obtain ⟨j, q, o, hj, h⟩ := hx
  have hlt : j < L.length := (List.getElem?_eq_some_iff.mp hj).1
  exact ⟨j, q, o, by rw [List.getElem?_append_left hlt]; exact hj, h⟩

/-- Was nach einem Schritt in `Res`, `Free` oder neu ist, war es vorher. -/
theorem Step.back {Γ₁ : Ctx} {L₁ : Loans} {s₁ : St} {E₁ : Env} {V₁ : LSet}
    (h₁ : Step P Γ L s E G o Γ₁ L₁ s₁ E₁ V₁) {x : Loc}
    (h : Res Γ₁ s₁ E₁ G x ∨ Free s₁ o.Z o.H x ∨ s₁.heap.size ≤ x) :
    Res Γ s E G x ∨ Free s o.Z o.H x ∨ s.heap.size ≤ x := by
  rcases h with h | h | h
  · exact h₁.incl x (Or.inl h)
  · rcases h₁.free x h with h | h | h
    · exact Or.inr (Or.inl h)
    · exact Or.inl h
    · exact Or.inr (Or.inr h)
  · exact Or.inr (Or.inr (Nat.le_trans h₁.keep.size h))

theorem Step.trans {Γ₁ Γ₂ : Ctx} {L₁ L₂ : Loans} {s₁ s₂ : St} {E₁ E₂ : Env} {V₁ V₂ : LSet}
    {D : List Var} (h₁ : Step P Γ L s E G o Γ₁ L₁ s₁ E₁ V₁)
    (h₂ : Step P Γ₁ L₁ s₁ E₁ G o Γ₂ L₂ s₂ E₂ V₂)
    (hL : ∃ Lb, L₁ = L ++ Lb) (hx : Ext Γ Γ₁ D) : Step P Γ L s E G o Γ₂ L₂ s₂ E₂ (uni V₁ V₂) where
  frame := h₂.frame
  frameC := h₂.frameC
  unch := by
    intro x hlt hn
    refine Sim.trans (h₂.unch x (Nat.lt_of_lt_of_le hlt h₁.keep.size) ?_) (h₁.unch x hlt hn)
    rintro ⟨hr, hf⟩
    by_cases hr0 : Res Γ s E G x ∨ Free s o.Z o.H x
    · have : Frz L G s E x := Classical.byContradiction (fun hc => hn ⟨hr0, hc⟩)
      exact hf (frz_prefix hL (frz_carry h₁.unch h₁.prot this))
    · rcases h₁.back (x := x) (hr.elim Or.inl (fun h => Or.inr (Or.inl h))) with h | h | h
      · exact hr0 (Or.inl h)
      · exact hr0 (Or.inr h)
      · omega
  incl := by
    intro x hx
    rcases hx with hx | hx | hx
    · exact h₁.back (h₂.incl x (Or.inl hx))
    · exact h₁.incl x (Or.inr hx)
    · exact h₁.back (h₂.incl x (Or.inr hx))
  regs := by
    intro x hx
    rcases h₂.regs x hx with h | h | h
    · exact h₁.regs x h
    · rcases h₁.incl x (Or.inl h) with h | h | h
      · exact Or.inr (Or.inl h)
      · exact Or.inl h.regs
      · exact Or.inr (Or.inr h)
    · exact Or.inr (Or.inr (Nat.le_trans h₁.keep.size h))
  free := by
    intro x hx
    rcases h₂.free x hx with h | h | h
    · exact h₁.free x h
    · rcases h₁.incl x (Or.inl h) with h | h | h
      · exact Or.inr (Or.inl h)
      · exact Or.inl h
      · exact Or.inr (Or.inr h)
    · exact Or.inr (Or.inr (Nat.le_trans h₁.keep.size h))
  keep := h₁.keep.trans h₂.keep
  prot c hc := by rw [h₂.prot c (prot_prefix hL hc), h₁.prot c hc]
  envB x κ C hxb := by rw [h₂.envB x κ C (hx.brw x κ C hxb), h₁.envB x κ C hxb]
  lroots j κ q hj := by
    obtain ⟨Lb, rfl⟩ := hL
    rw [h₂.lroots j κ q (by rw [List.getElem?_append_left (List.getElem?_eq_some_iff.mp hj).1]; exact hj),
      h₁.lroots j κ q hj]
  bk b κ C lb hg hb he hu := h₂.bk b κ C lb hg (hx.brw b κ C hb)
    (by rw [h₁.envB b κ C hb]; exact he) (h₁.bk b κ C lb hg hb he hu)

theorem VFoot.congr {s : St} {E E' : Env} {y : Var} (h : E.get y = E'.get y) :
    VFoot s E y = VFoot s E' y := by
  funext w; simp only [VFoot, RootVal, h]

/-- Was nach einem Schritt belegt ist, war vorher belegt, lag in einem ungesperrten Bereich oder ist
neu. -/
theorem Step.occ {Γ' : Ctx} {L' : Loans} {s' : St} {E' : Env} {V : LSet} {D : List Var}
    (hs : Step P Γ L s E G o Γ' L' s' E' V) (hF : FrameOk P Γ L s E G) (hC : FrameC Γ L s E G o)
    {W : Loc → Nat} (hH : HeapC P L s E o W) (hx : Ext Γ Γ' D) {w : Loc}
    (hw : Occ Γ' s' E' G w) : Occ Γ s E G w ∨ Free s o.Z o.H w ∨ s.heap.size ≤ w := by
  obtain ⟨y, hy, hg, hv⟩ := (hs.frame.occ_iff s' w).mp hw
  obtain ⟨⟨t, z⟩, ht⟩ := Option.isSome_iff_exists.mp hy
  have hvar := hs.frame.vars y t z ht
  have viaRes : Writer Γ' G y → Occ Γ s E G w ∨ Free s o.Z o.H w ∨ s.heap.size ≤ w := by
    intro hW
    rcases hs.incl w (Or.inl (hs.frame.writer_res hW hv)) with h | h | h
    · exact Or.inl (hF.res_occ h)
    · exact Or.inr (Or.inl h)
    · exact Or.inr (Or.inr h)
  cases t with
  | int =>
    obtain ⟨lb, hr, _⟩ := hv
    obtain ⟨v, h1, h2⟩ := hvar
    rcases hr with hr | hr <;> rw [hr] at h1 <;> cases h1 <;>
      rcases h2 with ⟨h2, _⟩ | ⟨n, h2⟩ <;> cases h2
  | own C => exact viaRes ⟨hg, Or.inl ⟨C, z, ht⟩⟩
  | mutb C =>
    obtain ⟨rfl, _⟩ := hvar
    exact viaRes ⟨hg, Or.inr ⟨C, ht⟩⟩
  | ref C =>
    obtain ⟨rfl, _⟩ := hvar
    have hold : ∃ z₀, Γ.get y = some (.ref C, z₀) := by
      cases h0 : Γ.get y with
      | none => have := hx.newTy y h0 _ _ ht; simp [Ty.storage] at this
      | some e =>
        obtain ⟨t₀, z₀⟩ := e
        obtain ⟨z', h'⟩ := hx.old y t₀ z₀ h0
        rw [ht] at h'; cases h'; exact ⟨z₀, rfl⟩
    obtain ⟨z₀, h0⟩ := hold
    have hz : z₀ = true := (hF.vars y _ z₀ h0).1
    subst hz
    have he := hs.envB y .ro C (by simpa [brw] using h0)
    rw [VFoot.congr he] at hv
    rw [hF.vfoot_same (by simp [h0]) hg (fun x hx' => hs.unch x (hF.vfoot_lt (by simp [h0]) hg hx')
      (fun h => h.1.elim (hF.ro_not_res h0 hg hx') (fun hfr => by
        obtain ⟨lb, hr, hf⟩ := hx'
        obtain ⟨_, l, h1, _⟩ := hF.vars y _ true h0
        rcases hr with hr | hr <;> rw [hr] at h1 <;> cases h1
        exact hC.base_not_free hH (κ := .ro) hg (by simpa [brw] using h0) hr hf hfr))) hs.keep] at hv
    exact Or.inl ((hF.occ_iff s w).mpr ⟨y, by simp [h0], hg, hv⟩)
  | shared C => exact (hs.frame.not_rootVal hv.choose_spec.1 ht ⟨rfl, by simp⟩).elim
  | weak C => exact (hs.frame.not_rootVal hv.choose_spec.1 ht ⟨rfl, by simp⟩).elim

/-- Ein Zwischenwert außerhalb des Rahmens bleibt durch einen Schritt erhalten. -/
theorem Step.carry {Γ' : Ctx} {L' : Loans} {s' : St} {E' : Env} {V' : LSet} {D : List Var}
    (hs : Step P Γ L s E G o Γ' L' s' E' V') (hF : FrameOk P Γ L s E G) (hC : FrameC Γ L s E G o)
    {W : Loc → Nat} (hH : HeapC P L s E o W) (hx : Ext Γ Γ' D)
    {v : Val} {t : Ty} {V : LSet} (hv : VT P s v t V) (hd : Disj V (Occ Γ s E G))
    (hdf : Disj V (Foreign s o.Z)) :
    VT P s' v t V ∧ Disj V (Occ Γ' s' E' G) ∧ Disj V V' ∧ Disj V (Foreign s' o.Z) := by
  refine ⟨hv.frame (fun l hl => hs.unch l (hv.lt hl) (fun h => h.1.elim
    (fun h => hd l hl (hF.res_occ h)) (fun h => hdf l hl (Or.inl h.regs)))) hs.keep, ?_, ?_, ?_⟩
  · intro w h1 h2
    rcases hs.occ hF hC hH hx h2 with h | h | h
    · exact hd w h1 h
    · exact hdf w h1 (Or.inl h.regs)
    · exact absurd (hv.lt h1) (Nat.not_lt.mpr h)
  · intro w h1 h2
    rcases hs.incl w (Or.inr h2) with h | h | h
    · exact hd w h1 (hF.res_occ h)
    · exact hdf w h1 (Or.inl h.regs)
    · exact absurd (hv.lt h1) (Nat.not_lt.mpr h)
  · rintro w h1 (h2 | h2)
    · rcases hs.regs w h2 with h | h | h
      · exact hdf w h1 (Or.inl h)
      · exact hd w h1 (hF.res_occ h)
      · exact absurd (hv.lt h1) (Nat.not_lt.mpr h)
    · exact hdf w h1 (Or.inr h2)

/-! ## Schritte mit Eingangswerten -/

/-- Wie `Step`, aber Ressourcen und Ergebnis dürfen auch aus `V₀` kommen (Werte, die der Schritt
übernimmt). -/
structure StepIn (P : Program) (Γ : Ctx) (L : Loans) (s : St) (E : Env) (G : Ghost) (o : Outer)
    (V₀ : LSet) (Γ' : Ctx) (L' : Loans) (s' : St) (E' : Env) (V : LSet) : Prop where
  frame : FrameOk P Γ' L' s' E' G
  frameC : FrameC Γ' L' s' E' G o
  unch : Unch s s' (fun x => Mod Γ L s E G o x ∨ V₀ x)
  incl : ∀ x, Res Γ' s' E' G x ∨ V x → Res Γ s E G x ∨ Free s o.Z o.H x ∨ V₀ x ∨ s.heap.size ≤ x
  regs : ∀ x, Regs s' o.Z x → Regs s o.Z x ∨ Res Γ s E G x ∨ V₀ x ∨ s.heap.size ≤ x
  free : ∀ x, Free s' o.Z o.H x → Free s o.Z o.H x ∨ Res Γ s E G x ∨ V₀ x ∨ s.heap.size ≤ x
  keep : Keep s s'
  prot : ∀ c, Prot L G c → target s' E' c = target s E c
  envB : ∀ x κ C, Γ.get x = some (brw κ C, true) → E'.get x = E.get x
  lroots : ∀ (j : Nat) (κ : Kind) (q : Place), L[j]? = some (κ, q) → E'.get q.root = E.get q.root
  bk : ∀ b κ C lb, G b = none → Γ.get b = some (brw κ C, true) → E.get b = some (.ref lb) →
    Unsh s lb → Unsh s' lb

theorem Step.trans_in {Γ₁ Γ₂ : Ctx} {L₁ L₂ : Loans} {s₁ s₂ : St} {E₁ E₂ : Env} {V₁ V₂ : LSet}
    {D : List Var} (h₁ : Step P Γ L s E G o Γ₁ L₁ s₁ E₁ V₁)
    (h₂ : StepIn P Γ₁ L₁ s₁ E₁ G o V₁ Γ₂ L₂ s₂ E₂ V₂)
    (hL : ∃ Lb, L₁ = L ++ Lb) (hx : Ext Γ Γ₁ D) (hd : ∀ x, V₁ x → ¬ Frz L₁ G s₁ E₁ x) :
    Step P Γ L s E G o Γ₂ L₂ s₂ E₂ V₂ where
  frame := h₂.frame
  frameC := h₂.frameC
  unch := by
    intro x hlt hn
    refine Sim.trans (h₂.unch x (Nat.lt_of_lt_of_le hlt h₁.keep.size) ?_) (h₁.unch x hlt hn)
    have hfrz : ¬ (Res Γ s E G x ∨ Free s o.Z o.H x) ∨ Frz L₁ G s₁ E₁ x := by
      by_cases hr0 : Res Γ s E G x ∨ Free s o.Z o.H x
      · have : Frz L G s E x := Classical.byContradiction (fun hc => hn ⟨hr0, hc⟩)
        exact Or.inr (frz_prefix hL (frz_carry h₁.unch h₁.prot this))
      · exact Or.inl hr0
    have hb : Res Γ s E G x ∨ Free s o.Z o.H x ∨ s.heap.size ≤ x → ¬ (Res Γ s E G x ∨ Free s o.Z o.H x) →
        False := by
      rintro (h | h | h) hr0
      · exact hr0 (Or.inl h)
      · exact hr0 (Or.inr h)
      · omega
    rintro (⟨hr, hf⟩ | hv)
    · rcases hfrz with hr0 | hfz
      · exact hb (h₁.back (hr.elim Or.inl (fun h => Or.inr (Or.inl h)))) hr0
      · exact hf hfz
    · rcases hfrz with hr0 | hfz
      · exact hb (h₁.incl x (Or.inr hv)) hr0
      · exact hd x hv hfz
  incl := by
    intro x hx
    rcases h₂.incl x hx with h | h | h | h
    · exact h₁.incl x (Or.inl h)
    · exact h₁.back (Or.inr (Or.inl h))
    · exact h₁.incl x (Or.inr h)
    · exact Or.inr (Or.inr (Nat.le_trans h₁.keep.size h))
  regs := by
    intro x hx
    have viaI : Res Γ s E G x ∨ Free s o.Z o.H x ∨ s.heap.size ≤ x →
        Regs s o.Z x ∨ Res Γ s E G x ∨ s.heap.size ≤ x := by
      rintro (h | h | h)
      · exact Or.inr (Or.inl h)
      · exact Or.inl h.regs
      · exact Or.inr (Or.inr h)
    rcases h₂.regs x hx with h | h | h | h
    · exact h₁.regs x h
    · exact viaI (h₁.incl x (Or.inl h))
    · exact viaI (h₁.incl x (Or.inr h))
    · exact Or.inr (Or.inr (Nat.le_trans h₁.keep.size h))
  free := by
    intro x hx
    have viaI : Res Γ s E G x ∨ Free s o.Z o.H x ∨ s.heap.size ≤ x →
        Free s o.Z o.H x ∨ Res Γ s E G x ∨ s.heap.size ≤ x := by
      rintro (h | h | h)
      · exact Or.inr (Or.inl h)
      · exact Or.inl h
      · exact Or.inr (Or.inr h)
    rcases h₂.free x hx with h | h | h | h
    · exact h₁.free x h
    · exact viaI (h₁.incl x (Or.inl h))
    · exact viaI (h₁.incl x (Or.inr h))
    · exact Or.inr (Or.inr (Nat.le_trans h₁.keep.size h))
  keep := h₁.keep.trans h₂.keep
  prot c hc := by rw [h₂.prot c (prot_prefix hL hc), h₁.prot c hc]
  envB x κ C hxb := by rw [h₂.envB x κ C (hx.brw x κ C hxb), h₁.envB x κ C hxb]
  lroots j κ q hj := by
    obtain ⟨Lb, rfl⟩ := hL
    rw [h₂.lroots j κ q (by rw [List.getElem?_append_left (List.getElem?_eq_some_iff.mp hj).1]; exact hj),
      h₁.lroots j κ q hj]
  bk b κ C lb hg hb he hu := h₂.bk b κ C lb hg (hx.brw b κ C hb)
    (by rw [h₁.envB b κ C hb]; exact he) (h₁.bk b κ C lb hg hb he hu)

theorem Step.toIn {Γ' : Ctx} {L' : Loans} {s' : St} {E' : Env} {V V₀ : LSet}
    (h : Step P Γ L s E G o Γ' L' s' E' V) : StepIn P Γ L s E G o V₀ Γ' L' s' E' V :=
  ⟨h.frame, h.frameC, fun x hx hn => h.unch x hx (fun h => hn (Or.inl h)),
    fun x hx => (h.incl x hx).elim Or.inl (fun h => h.elim (fun h => Or.inr (Or.inl h))
      (fun h => Or.inr (Or.inr (Or.inr h)))),
    fun x hx => (h.regs x hx).elim Or.inl (fun h => h.elim (fun h => Or.inr (Or.inl h))
      (fun h => Or.inr (Or.inr (Or.inr h)))),
    fun x hx => (h.free x hx).elim Or.inl (fun h => h.elim (fun h => Or.inr (Or.inl h))
      (fun h => Or.inr (Or.inr (Or.inr h)))),
    h.keep, h.prot, h.envB, h.lroots, h.bk⟩

/-! ## Eine neue Zelle -/

theorem keep_push (s : St) (c : Cell) : Keep s { s with heap := s.heap.push c } := by
  refine ⟨by simp, fun l c' fs k h => Or.inr ⟨fs, k, ?_⟩, fun l h => ?_, fun l c' fs e h => Or.inr ⟨fs, e, ?_⟩,
    fun l c' fs b h => Or.inr ⟨fs, b, ?_⟩⟩ <;>
  · rw [St.cell_push, if_neg (Nat.ne_of_lt (St.cell_lt h))]; exact h

/-! ## Loans abräumen -/

theorem Under.restrict {L Lb : Loans} (hG : ∀ y i a, G y = some (i, a) → i < L.length) {y z : Var}
    (h : Under G (L ++ Lb) y z) : Under G L y z := by
  induction h with
  | refl => exact .refl _
  | up hy hi _ ih =>
    exact .up hy (by rw [List.getElem?_append_left (hG _ _ _ hy)] at hi; exact hi) ih

theorem LoanStruct.restrict {Lb : Loans} (hS : LoanStruct Γ (L ++ Lb) G)
    (hG : ∀ y i a, G y = some (i, a) → i < L.length) : LoanStruct Γ L G where
  hold y i a hy := by
    obtain ⟨κ, q, π, κy, C, h1, h2⟩ := hS.hold y i a hy
    exact ⟨κ, q, π, κy, C, by rw [List.getElem?_append_left (hG y i a hy)] at h1; exact h1, h2⟩
  base := hS.base
  inj := hS.inj
  mutW j q hj := hS.mutW j q (by
    rw [List.getElem?_append_left (List.getElem?_eq_some_iff.mp hj).1]; exact hj)
  roots j κ q hj := hS.roots j κ q (by
    rw [List.getElem?_append_left (List.getElem?_eq_some_iff.mp hj).1]; exact hj)
  pair i j κi qi κj qj hij hi hj hc := by
    have hi' : (L ++ Lb)[i]? = some (κi, qi) := by
      rw [List.getElem?_append_left (List.getElem?_eq_some_iff.mp hi).1]; exact hi
    have hj' : (L ++ Lb)[j]? = some (κj, qj) := by
      rw [List.getElem?_append_left (List.getElem?_eq_some_iff.mp hj).1]; exact hj
    rcases hS.pair i j κi qi κj qj hij hi' hj' hc with h | ⟨z, a, hu, hz⟩ | ⟨z, a, hu, hz⟩
    · exact Or.inl h
    · exact Or.inr (Or.inl ⟨z, a, hu.restrict hG, hz⟩)
    · exact Or.inr (Or.inr ⟨z, a, hu.restrict hG, hz⟩)

theorem FrameOk.dropLoans {Lb : Loans} (hF : FrameOk P Γ (L ++ Lb) s E G)
    (hG : ∀ y i a, G y = some (i, a) → i < L.length) : FrameOk P Γ L s E G :=
  { hF with
    loans := hF.loans.restrict hG
    loanOk := fun j κ q hj => hF.loanOk j κ q (by
      rw [List.getElem?_append_left (List.getElem?_eq_some_iff.mp hj).1]; exact hj) }

theorem FrameOk.ghost_lt (hF : FrameOk P Γ L s E G) : ∀ y i a, G y = some (i, a) → i < L.length := by
  intro y i a hy
  obtain ⟨κ, q, _, _, _, h1, _⟩ := hF.loans.hold y i a hy
  exact (List.getElem?_eq_some_iff.mp h1).1

theorem Step.dropL {Γ' : Ctx} {Lb : Loans} {s' : St} {E' : Env} {V : LSet}
    (h : Step P Γ L s E G o Γ' (L ++ Lb) s' E' V) (hF : FrameOk P Γ L s E G) :
    Step P Γ L s E G o Γ' L s' E' V :=
  { h with frame := h.frame.dropLoans hF.ghost_lt, frameC := h.frameC.reL L }

/-! ## Änderungen nur an Zählern und Sperren -/

theorem regs_iff_of {s' : St} {Z : Loc → Bool} (hsim : ∀ x, Sim (s'.cell x) (s.cell x))
    (hact : ∀ m, Active s' Z m ↔ Active s Z m) (x : Loc) : Regs s' Z x ↔ Regs s Z x := by
  have hfoot := foot_allSim hsim
  constructor
  · rintro ⟨m, ha, hx⟩; exact ⟨m, (hact m).mp ha, by rw [← hfoot]; exact hx⟩
  · rintro ⟨m, ha, hx⟩; exact ⟨m, (hact m).mpr ha, by rw [hfoot]; exact hx⟩

theorem free_iff_of {s' : St} {Z : Loc → Bool} {H : List Held} (hsim : ∀ x, Sim (s'.cell x) (s.cell x))
    (hact : ∀ m, Active s' Z m ↔ Active s Z m) (x : Loc) : Free s' Z H x ↔ Free s Z H x := by
  have hfoot := foot_allSim hsim
  constructor
  · rintro ⟨m, ha, hu, hx⟩; exact ⟨m, (hact m).mp ha, hu, by rw [← hfoot]; exact hx⟩
  · rintro ⟨m, ha, hu, hx⟩; exact ⟨m, (hact m).mpr ha, hu, by rw [hfoot]; exact hx⟩

theorem foreign_iff_of {s' : St} {Z : Loc → Bool} (hsim : ∀ x, Sim (s'.cell x) (s.cell x))
    (hact : ∀ m, Active s' Z m ↔ Active s Z m) (x : Loc) : Foreign s' Z x ↔ Foreign s Z x := by
  unfold Foreign; rw [regs_iff_of hsim hact]

/-- Ändern sich nur Zähler und Sperren und bleiben die aktiven Zellen, ist das ein Schritt. -/
theorem Step.ofSim (hF : FrameOk P Γ L s E G) (hC : FrameC Γ L s E G o) {s' : St}
    (hsim : ∀ x, Sim (s'.cell x) (s.cell x)) (hact : ∀ m, Active s' o.Z m ↔ Active s o.Z m)
    (hk : Keep s s') :
    Step P Γ L s E G o Γ L s' E emp ∧ Occ Γ s' E G = Occ Γ s E G := by
  have hfoot := foot_allSim hsim
  obtain ⟨hF', hocc, hres⟩ := hF.detach hk (fun w _ => hsim w)
    (hF.prot_same (fun w _ => hsim w) (fun _ _ _ _ w _ => hsim w))
  have hC' : FrameC Γ L s' E G o := by
    refine ⟨hC.envNd, fun y C z l hy he w hw hf => ?_, fun y κ C z lb hg hy he => ?_, hC.opin,
      fun y κ C z lb hg hy he hb w hw hf => ?_⟩
    · rw [hfoot] at hw; rw [foreign_iff_of hsim hact] at hf
      exact hC.own y C z l hy he w hw hf
    · rcases hC.base y κ C z lb hg hy he with h | ⟨l, κ', ha, hl, hin, hm⟩
      · left; intro w hw hf
        rw [hfoot] at hw; rw [foreign_iff_of hsim hact] at hf; exact h w hw hf
      · right; exact ⟨l, κ', (hact l).mpr ha, by rw [hfoot]; exact hl, hin, hm⟩
    · rw [hfoot] at hw; rw [foreign_iff_of hsim hact] at hf
      exact hC.bfree y κ C z lb hg hy he hb w hw hf
  refine ⟨⟨hF', hC', fun x _ _ => hsim x, fun x h => ?_, fun x h => Or.inl ((regs_iff_of hsim hact x).mp h),
    fun x h => Or.inl ((free_iff_of hsim hact x).mp h), hk,
    hF.prot_same (fun w _ => hsim w) (fun _ _ _ _ w _ => hsim w), fun _ _ _ _ => rfl, fun _ _ _ _ => rfl,
    fun b κ C lb _ _ _ hu => hu.sim (hsim lb)⟩, hocc⟩
  rcases h with h | h
  · rw [hres] at h; exact Or.inl h
  · exact h.elim

/-! ## Prüfungen und Sperren über `shared`-Wurzeln -/

theorem checkAccess_cases {Z : Loc → Bool} {T : Loc → Nat} {H : List Held} (hH : HeapOk P s Z T H)
    (hT : ∀ l, cntE E l ≤ T l) (p : Place) (k : Kind) :
    checkAccess s E p k = .ok () ∨ (checkAccess s E p k = .bErr ∧ Bolt.allowed) := by
  unfold checkAccess
  cases hr : sharedRoot E p with
  | none => left; rfl
  | some l =>
    have hl : E.get p.root = some (.sh l) := by
      unfold sharedRoot at hr; split at hr <;> simp_all
    have hpos : 0 < T l := Nat.lt_of_lt_of_le (cntE_pos hl) (hT l)
    obtain ⟨_, c, fs, rc, b, hc⟩ := hH.shared_of_sh hpos
    simp only [Out.bind_def, liveCell_ok hc, Out.bind]
    by_cases hk : lockOk k b = true
    · left; simp [hk]
    · right; exact ⟨by simp [hk], hH.bolt hc⟩

theorem Out.Safe.check {β : Type} {x : Out Unit} {f : Unit → Out β} {Q : β → Prop}
    (h : x = .ok () ∨ (x = .bErr ∧ Bolt.allowed)) (hf : (f ()).Safe Q) : (x >>= f).Safe Q := by
  rcases h with h | ⟨h, hb⟩
  · rw [h]; exact hf
  · rw [h]; exact hb

/-- Ein Lesezugriff vor einem Wert: `readPl`. -/
theorem readPl_cases {Z : Loc → Bool} {T : Loc → Nat} {H : List Held} (hH : HeapOk P s Z T H)
    (hT : ∀ l, cntE E l ≤ T l) (p : Place) {Q : Val → Prop} (hv : (FCres.value s E p).Safe Q) :
    (FCres.readPl s E p).Safe Q := by
  unfold FCres.readPl
  split
  · exact hv
  · exact Out.Safe.check (checkAccess_cases hH hT p .ro) hv

/-- Sperren in umgekehrter Reihenfolge aufheben. -/
theorem HeapOk.unlockAll {Z : Loc → Bool} {T : Loc → Nat} :
    ∀ {s : St} (hs R : List Held), HeapOk P s Z T (hs ++ R) →
    ∃ s', FCres.unlockAll s hs = .ok s' ∧ HeapOk P s' Z T R ∧ (∀ x, Sim (s'.cell x) (s.cell x)) ∧
      (∀ m, Active s' Z m ↔ Active s Z m) ∧ Keep s s'
  | s, [], R, hH => ⟨s, rfl, hH, fun _ => Sim.refl _, fun _ => Iff.rfl, Keep.refl s⟩
  | s, h :: hs, R, hH => by
    have hH' : HeapOk P s Z T (hs ++ h :: R) := by
      refine hH.congr_H (fun l => ?_) (fun l => ?_) (fun h' hh => ⟨h'.2, ?_⟩)
      · simp only [rcnt_append, rcnt_cons, List.cons_append]; omega
      · simp only [wcnt_append, wcnt_cons, List.cons_append]; omega
      · simp only [List.mem_append, List.mem_cons, List.cons_append] at hh ⊢
        rcases hh with hh | hh | hh
        · exact Or.inr (Or.inl hh)
        · exact Or.inl hh
        · exact Or.inr (Or.inr hh)
    obtain ⟨s₁, h1, hH₁, hsim₁, hact₁, hk₁⟩ := HeapOk.unlockAll hs (h :: R) hH'
    have ha := hH₁.held h (List.mem_cons_self ..)
    obtain ⟨hz, c, fs, rc, b, hc⟩ := ha
    have hag := hH₁.agree _ c fs _ b hc
    rw [rcnt_cons, wcnt_cons] at hag
    simp only [if_true] at hag
    have hag2 : Agree b (rcnt R h.1 + isRo h.2) (wcnt R h.1 + isMut h.2) := by
      rw [Nat.add_comm (rcnt R h.1), Nat.add_comm (wcnt R h.1)]; exact hag
    obtain ⟨b', hrel, hag'⟩ := agree_release hag2
    have hlt := St.cell_lt hc
    refine ⟨s₁.setCell h.1 (.live c fs (some ⟨rc + 1, b'⟩)), ?_, ?_, ?_, ?_, ?_⟩
    · simp only [FCres.unlockAll, Out.bind_def, h1, Out.bind, unlock1, liveCell_ok hc, hrel]
    · refine hH₁.setLock hc (fun m hm => ?_) hag' (fun h' hh => hH₁.held h' (List.mem_cons_of_mem _ hh))
      have : h.1 ≠ m := Ne.symm hm
      simp [rcnt_cons, wcnt_cons, this]
    · intro x
      refine Sim.trans ?_ (hsim₁ x)
      by_cases e : x = h.1
      · subst e; rw [St.cell_setCell_self hlt, hc]; exact Sim.setSh
      · rw [St.cell_setCell_ne (Ne.symm e)]; exact Sim.refl _
    · intro m
      rw [← hact₁ m]
      by_cases e : m = h.1
      · subst e
        constructor
        · rintro ⟨hz', c', fs', r, b'', hm⟩
          rw [St.cell_setCell_self hlt] at hm; cases hm; exact ⟨hz', c, fs, rc, b, hc⟩
        · rintro ⟨hz', c', fs', r, b'', hm⟩
          rw [hc] at hm; cases hm; exact ⟨hz', c, fs, rc, b', St.cell_setCell_self hlt⟩
      · simp only [Active, St.cell_setCell_ne (Ne.symm e)]
    · exact hk₁.trans (Keep.setLive hc (fun e he => by cases he; exact ⟨⟨rc + 1, b'⟩, rfl, id⟩))

/-- Eine Sperre setzen. -/
theorem lockPl_cases {Z : Loc → Bool} {T : Loc → Nat} {H : List Held} (hH : HeapOk P s Z T H)
    (hT : ∀ l, cntE E l ≤ T l) (p : Place) (k : Kind) :
    (sharedRoot E p = none ∧ lockPl s E p k = .ok (s, [])) ∨
    (∃ l c fs rc b, sharedRoot E p = some l ∧ s.cell l = some (.live c fs (some ⟨rc + 1, b⟩)) ∧
      Z l = false ∧ lockOk k b = true ∧
      lockPl s E p k = .ok (s.setCell l (.live c fs (some ⟨rc + 1, b.acquire k⟩)), [(l, k)])) ∨
    (lockPl s E p k = .bErr ∧ Bolt.allowed) := by
  unfold lockPl
  cases hr : sharedRoot E p with
  | none => left; exact ⟨rfl, rfl⟩
  | some l =>
    have hl : E.get p.root = some (.sh l) := by
      unfold sharedRoot at hr; split at hr <;> simp_all
    have hpos : 0 < T l := Nat.lt_of_lt_of_le (cntE_pos hl) (hT l)
    obtain ⟨hz, c, fs, rc, b, hc⟩ := hH.shared_of_sh hpos
    simp only [Out.bind_def, liveCell_ok hc, Out.bind]
    by_cases hk : lockOk k b = true
    · right; left; exact ⟨l, c, fs, rc, b, rfl, hc, hz, hk, by simp [hk]⟩
    · right; right; exact ⟨by simp [hk], hH.bolt hc⟩

/-- Die Invariante nach dem Setzen einer Sperre `(l, k)` an beliebiger Stelle der Liste. -/
theorem HeapOk.acquire {Z : Loc → Bool} {T : Loc → Nat} {A B : List Held} (hH : HeapOk P s Z T (A ++ B))
    {l : Loc} {c : CName} {fs : List (FName × Val)} {rc : Nat} {b : Lock} {k : Kind}
    (hc : s.cell l = some (.live c fs (some ⟨rc + 1, b⟩))) (hz : Z l = false) (hok : lockOk k b = true) :
    HeapOk P (s.setCell l (.live c fs (some ⟨rc + 1, b.acquire k⟩))) Z T (A ++ (l, k) :: B) := by
  refine hH.setLock hc (fun m hm => ?_) ?_ (fun h hh => ?_)
  · have : l ≠ m := Ne.symm hm
    simp [rcnt_append, wcnt_append, rcnt_cons, wcnt_cons, this]
  · have := agree_acquire hok (hH.agree l c fs _ b hc)
    simp only [rcnt_append, wcnt_append, rcnt_cons, wcnt_cons, if_true] at this ⊢
    rw [show rcnt A l + (isRo k + rcnt B l) = rcnt A l + rcnt B l + isRo k by omega,
      show wcnt A l + (isMut k + wcnt B l) = wcnt A l + wcnt B l + isMut k by omega]
    exact this
  · simp only [List.mem_append, List.mem_cons] at hh
    rcases hh with hh | rfl | hh
    · exact hH.held h (List.mem_append_left _ hh)
    · exact ⟨hz, c, fs, rc, b, hc⟩
    · exact hH.held h (List.mem_append_right _ hh)

theorem lock_sim {l : Loc} {c : CName} {fs : List (FName × Val)} {rc : Nat} {b b' : Lock}
    (hc : s.cell l = some (.live c fs (some ⟨rc + 1, b⟩))) :
    (∀ x, Sim ((s.setCell l (.live c fs (some ⟨rc + 1, b'⟩))).cell x) (s.cell x)) ∧
    (∀ (Z : Loc → Bool) m, Active (s.setCell l (.live c fs (some ⟨rc + 1, b'⟩))) Z m ↔ Active s Z m) ∧
    Keep s (s.setCell l (.live c fs (some ⟨rc + 1, b'⟩))) := by
  have hlt := St.cell_lt hc
  refine ⟨fun x => ?_, fun Z m => ?_, Keep.setLive hc (fun e he => by cases he; exact ⟨_, rfl, id⟩)⟩
  · by_cases e : x = l
    · subst e; rw [St.cell_setCell_self hlt, hc]; exact Sim.setSh
    · rw [St.cell_setCell_ne (Ne.symm e)]; exact Sim.refl _
  · by_cases e : m = l
    · subst e
      constructor
      · rintro ⟨hz', c', fs', r, b'', hm⟩
        rw [St.cell_setCell_self hlt] at hm; cases hm; exact ⟨hz', c, fs, rc, b, hc⟩
      · rintro ⟨hz', c', fs', r, b'', hm⟩
        rw [hc] at hm; cases hm; exact ⟨hz', c, fs, rc, b', St.cell_setCell_self hlt⟩
    · simp only [Active, St.cell_setCell_ne (Ne.symm e)]

/-! ## Wörtliche Wurzeln der Loans -/

theorem mode_up {κ κy κ' : Kind} {C : CName} {q : Place} (hS : LoanStruct Γ L G) {j : Nat}
    (hq : L[j]? = some (κ, q)) (h3 : Γ.get q.root = some (brw κy C, true)) (h4 : κy = .mut → κ' = .mut) :
    κ = .mut → κ' = .mut := by
  intro hk; subst hk
  have hw := hS.mutW j q hq
  apply h4
  cases κy
  · simp [writable, Ctx.rootTy, h3, brw] at hw
  · rfl

theorem LoanStruct.litRoot_aux (hS : LoanStruct Γ L G) : ∀ (n i : Nat) (κ : Kind) (q : Place), i < n →
    L[i]? = some (κ, q) → (∀ j b, G q.root = some (j, b) → j < i) →
    ∃ (j : Nat) (κ' : Kind) (q' : Place), L[j]? = some (κ', q') ∧ q'.root = (canon G q).root ∧
      G q'.root = none ∧ (κ = .mut → κ' = .mut)
  | 0, _, _, _, h, _, _ => absurd h (Nat.not_lt_zero _)
  | n + 1, i, κ, q, hi, hq, hb => by
    cases hg : G q.root with
    | none => exact ⟨i, κ, q, hq, by simp [canon_root, anc_none hg, Place.root], hg, id⟩
    | some e =>
      obtain ⟨i', a'⟩ := e
      have hlt := hb i' a' hg
      obtain ⟨κ', q', π, κy, C, h1, h2, h3, h4, h5⟩ := hS.hold q.root i' a' hg
      obtain ⟨j, κ'', q'', hj, hr, hgn, hm⟩ := LoanStruct.litRoot_aux hS n i' κ' q' (by omega) h1 h5
      refine ⟨j, κ'', q'', hj, ?_, hgn, fun hk => hm (mode_up hS hq h3 h4 hk)⟩
      rw [hr, canon_root (p := q), anc_some hg, h2, Place.root_app]

/-- Jeder Loan hat einen Loan mit derselben (kanonischen) Wurzel als wörtlicher Wurzel, der
mindestens so stark ist. -/
theorem LoanStruct.litRoot (hS : LoanStruct Γ L G) {j : Nat} {κ : Kind} {q : Place}
    (hq : L[j]? = some (κ, q)) :
    ∃ (j' : Nat) (κ' : Kind) (q' : Place), L[j']? = some (κ', q') ∧ q'.root = (canon G q).root ∧
      G q'.root = none ∧ (κ = .mut → κ' = .mut) := by
  cases hg : G q.root with
  | none => exact ⟨j, κ, q, hq, by simp [canon_root, anc_none hg, Place.root], hg, id⟩
  | some e =>
    obtain ⟨i, a⟩ := e
    obtain ⟨κ', q', π, κy, C, h1, h2, h3, h4, h5⟩ := hS.hold q.root i a hg
    obtain ⟨j', κ'', q'', hj, hr, hgn, hm⟩ := hS.litRoot_aux (i + 1) i κ' q' (by omega) h1 h5
    refine ⟨j', κ'', q'', hj, ?_, hgn, fun hk => hm (mode_up hS hq h3 h4 hk)⟩
    rw [hr, canon_root (p := q), anc_some hg, h2, Place.root_app]

theorem LoanStruct.prot_lit (hS : LoanStruct Γ L G) {c : Place} (hc : Prot L G c) :
    ∃ (j : Nat) (κ : Kind) (q : Place), L[j]? = some (κ, q) ∧ q.root = c.root := by
  rcases hc with ⟨j, κ, q, hj, rfl⟩ | ⟨y, i, hy⟩
  · obtain ⟨j', κ', q', h1, h2, _⟩ := hS.litRoot hj
    exact ⟨j', κ', q', h1, h2⟩
  · obtain ⟨κ', q', π, κy, C, h1, h2, h3, h4, h5⟩ := hS.hold y i c hy
    obtain ⟨j', κ'', q'', hj, hr, _⟩ := hS.litRoot_aux (i + 1) i κ' q' (by omega) h1 h5
    exact ⟨j', κ'', q'', hj, by rw [hr, h2, Place.root_app]⟩

/-- Ein geschützter Ort mit `shared`-Wurzel ist gesperrt. -/
theorem LoanStruct.prot_locked (hS : LoanStruct Γ L G) {c : Place} (hc : Prot L G c) {l : Loc}
    (hl : E.get c.root = some (.sh l)) : ∃ κ, (l, κ) ∈ locksOf L E := by
  obtain ⟨j, κ, q, hj, hr⟩ := hS.prot_lit hc
  exact ⟨κ, mem_locksOf.mpr ⟨j, q, hj, by rw [hr]; exact hl⟩⟩

/-- Ein Loan mit kanonischer `shared`-Wurzel hält eine mindestens so starke Sperre. -/
theorem LoanStruct.loan_locked (hS : LoanStruct Γ L G) {j : Nat} {κ : Kind} {q : Place}
    (hq : L[j]? = some (κ, q)) {l : Loc} (hl : E.get (canon G q).root = some (.sh l)) :
    ∃ κ', (l, κ') ∈ locksOf L E ∧ (κ = .mut → κ' = .mut) := by
  obtain ⟨j', κ', q', h1, h2, _, hm⟩ := hS.litRoot hq
  exact ⟨κ', mem_locksOf.mpr ⟨j', q', h1, by rw [h2]; exact hl⟩, hm⟩

/-! ## Freigaben im Rahmen -/

theorem Free.sub_mono {s : St} {Z : Loc → Bool} {A B : List Held} {x : Loc} (h : Free s Z (A ++ B) x) :
    Free s Z B x := Free.mono (fun h hh => List.mem_append_right _ hh) h

/-- Ein gesperrter Bereich liegt in keinem ungesperrten. -/
theorem HeapOk.locked_not_free {Z : Loc → Bool} {T : Loc → Nat} {H : List Held}
    (hH : HeapOk P s Z T H) {l : Loc} {κ : Kind} (hl : (l, κ) ∈ H) {w : Loc} (hw : Foot s l w) :
    ¬ Free s Z H w := by
  rintro ⟨m, ha, hun, hm⟩
  have hne : m ≠ l := fun e => hun κ (e ▸ hl)
  exact hH.disj m l hne ha (hH.held _ hl) w hm hw

/-- Die `ro`-Bereiche liegen in keinem ungesperrten Bereich. -/
theorem FrameOk.frz_not_free (hF : FrameOk P Γ L s E G) (hC : FrameC Γ L s E G o) {W : Loc → Nat}
    (hH : HeapOk P s o.Z W (locksOf L E ++ o.H)) {w : Loc} (hw : Frz L G s E w) : ¬ Free s o.Z (locksOf L E ++ o.H) w := by
  obtain ⟨j, q, o', hj, ht, hf⟩ := hw
  obtain ⟨hin, hg, _⟩ := hF.prot_base (Or.inl ⟨j, .ro, q, hj, rfl⟩)
  obtain ⟨lb, hr, hreach⟩ := reach_of_targetS ht
  rcases hr with hr | hr
  · intro h
    exact hC.occ_not_free hF hH ((hF.occ_iff s w).mpr ⟨_, hin, hg, lb, hr, Foot.trans ⟨_, hreach⟩ hf⟩)
      h.sub_mono
  · obtain ⟨κ', hκ, _⟩ := hF.loans.loan_locked hj hr
    exact HeapOk.locked_not_free hH (List.mem_append_left _ hκ) (Foot.trans ⟨_, hreach⟩ hf)

theorem FrameOk.base_occ (hF : FrameOk P Γ L s E G) {b : Var} {κ : Kind} {C : CName} {lb : Loc}
    (hg : G b = none) (hb : Γ.get b = some (brw κ C, true)) (he : E.get b = some (.ref lb)) :
    Occ Γ s E G lb := by
  have hv := hF.vars b _ true hb
  have hlive : LiveAt s lb := by
    cases κ <;> simp only [brw, VarOk, RefOk, hg] at hv <;> obtain ⟨_, l, h1, F, hO⟩ := hv <;>
      rw [he] at h1 <;> cases h1 <;> exact hO.liveAt hO.mem
  exact Or.inr ⟨κ, b, C, lb, hb, hg, he, Foot.self hlive⟩

/-- Ein Schritt, der nur in `A` und in ungesperrten Bereichen ändert (eine Freigabe). -/
theorem StepIn.ofPost (hF : FrameOk P Γ L s E G) (hC : FrameC Γ L s E G o) {W : Loc → Nat}
    (hH : HeapOk P s o.Z W (locksOf L E ++ o.H)) {s' : St} {A : LSet} {T' : Loc → Nat} (hk : Keep s s')
    (hu : Unch s s' (uni A (Free s o.Z (locksOf L E ++ o.H))))
    (hAO : Disj A (Occ Γ s E G)) (hAR : Disj A (Regs s o.Z)) (hAc : ∀ y z, A y → Foot s y z → A z)
    (hregs : ∀ x, Regs s' o.Z x → Regs s o.Z x ∨ A x ∨ s.heap.size ≤ x)
    (hH' : HeapOk P s' o.Z T' (locksOf L E ++ o.H)) :
    StepIn P Γ L s E G o A Γ L s' E emp ∧ Occ Γ s' E G = Occ Γ s E G := by
  have hHs : HeapOk P s o.Z _ (locksOf L E ++ o.H) := hH
  have hOcc : ∀ w, Occ Γ s E G w → Sim (s'.cell w) (s.cell w) := by
    intro w hw
    refine hu w (hF.occ_lt hw) ?_
    rintro (h | h)
    · exact hAO w h hw
    · exact hC.occ_not_free hF hH hw h.sub_mono
  have hlock : ∀ l κ, (l, κ) ∈ locksOf L E ++ o.H → ∀ w, Foot s l w → Sim (s'.cell w) (s.cell w) := by
    intro l κ hl w hw
    have ha := hHs.held _ hl
    obtain ⟨_, c, fs, r, b, hc⟩ := ha
    have hlt : w < s.heap.size := by
      obtain ⟨π, r'⟩ := hw; obtain ⟨c', fs', k', h'⟩ := r'.live_end; exact St.cell_lt h'
    refine hu w hlt ?_
    rintro (h | h)
    · exact hAR w h ⟨l, hHs.held _ hl, hw⟩
    · exact hHs.locked_not_free hl hw h
  have hprot := hF.prot_same hOcc (fun c hc l hl w hw => by
    obtain ⟨κ, hκ⟩ := hF.loans.prot_locked hc hl
    exact hlock l κ (List.mem_append_left _ hκ) w hw)
  obtain ⟨hF', hocc, hres⟩ := hF.detach hk hOcc hprot
  have hfootL : ∀ l κ, (l, κ) ∈ locksOf L E ++ o.H → Foot s' l = Foot s l := by
    intro l κ hl
    obtain ⟨c, fs, k, F, _, hO⟩ := hHs.tree l (hHs.held _ hl)
    exact foot_same hO (fun w hw => hlock l κ hl w ((hO.foot w).mp hw)) hk
  have hfootR : ∀ y lb, (Γ.get y).isSome → G y = none → RootVal E y lb → Foot s' lb = Foot s lb := by
    intro y lb hy hg hr
    obtain ⟨C, F, hO⟩ := hF.root_tree hy hg hr
    exact foot_same hO (fun w hw => hOcc w ((hF.occ_iff s w).mpr ⟨y, hy, hg, lb, hr, (hO.foot w).mp hw⟩)) hk
  have hfresh : ∀ l w, Foot s l w → ¬ s.heap.size ≤ w := by
    intro l w hw h
    obtain ⟨π, r⟩ := hw; obtain ⟨c', fs', k', h'⟩ := r.live_end
    exact absurd (St.cell_lt h') (Nat.not_lt.mpr h)
  have hC' : FrameC Γ L s' E G o := by
    refine ⟨hC.envNd, fun y C z l hy he => ?_, fun y κ C z lb hg hy he => ?_, hC.opin,
      fun y κ C z lb hg hy he hb => ?_⟩
    · have hyS : (Γ.get y).isSome := by simp [hy]
      have hgy := hF.ghost_ne hy rfl
      rw [hfootR y l hyS hgy (Or.inl he)]
      rintro w hw (h | h)
      · rcases hregs w h with h | h | h
        · exact hC.own y C z l hy he w hw (Or.inl h)
        · exact hAO w h (Or.inl ⟨y, C, z, l, hy, he, hw⟩)
        · exact hfresh l w hw h
      · exact hC.own y C z l hy he w hw (Or.inr h)
    · have hyS : (Γ.get y).isSome := by simp [hy]
      have hz : z = true := by cases κ <;> exact (hF.vars y _ z hy).1
      subst hz
      rw [hfootR y lb hyS hg (Or.inr he)]
      rcases hC.base y κ C true lb hg hy he with h | ⟨l, κ', ha, hl, hin, hm⟩
      · left
        rintro w hw (h' | h')
        · rcases hregs w h' with h' | h' | h'
          · exact h w hw (Or.inl h')
          · exact hAO w h' (Or.inr ⟨κ, y, C, lb, hy, hg, he, hw⟩)
          · exact hfresh lb w hw h'
        · exact h w hw (Or.inr h')
      · right
        have hin' : (l, κ') ∈ locksOf L E ++ o.H := List.mem_append_right _ hin
        exact ⟨l, κ', hH'.held _ hin', by rw [hfootL l κ' hin']; exact hl, hin, hm⟩
    · have hyS : (Γ.get y).isSome := by simp [hy]
      have hz : z = true := by cases κ <;> exact (hF.vars y _ z hy).1
      subst hz
      rw [hfootR y lb hyS hg (Or.inr he)]
      have h := hC.bfree y κ C true lb hg hy he hb
      rintro w hw (h' | h')
      · rcases hregs w h' with h' | h' | h'
        · exact h w hw (Or.inl h')
        · exact hAO w h' (Or.inr ⟨κ, y, C, lb, hy, hg, he, hw⟩)
        · exact hfresh lb w hw h'
      · exact h w hw (Or.inr h')
  refine ⟨⟨hF', hC', ?_, ?_, ?_, ?_, hk, hprot, fun _ _ _ _ => rfl, fun _ _ _ _ => rfl, ?_⟩, hocc⟩
  · intro x hx hn
    refine hu x hx ?_
    rintro (h | h)
    · exact hn (Or.inr h)
    · by_cases hfz : Frz L G s E x
      · exact hF.frz_not_free hC hH hfz h
      · exact hn (Or.inl ⟨Or.inr h.sub_mono, hfz⟩)
  · intro x hx
    rcases hx with h | h
    · rw [hres] at h; exact Or.inl h
    · exact h.elim
  · intro x hx
    rcases hregs x hx with h | h | h
    · exact Or.inl h
    · exact Or.inr (Or.inr (Or.inl h))
    · exact Or.inr (Or.inr (Or.inr h))
  · intro x hx
    have := Free.back' hHs hH' (H₀ := o.H) (fun h hh => List.mem_append_right _ hh)
      (fun h hh => List.mem_append_right _ hh) (A := A)
      (fun x hx hn => hu x hx (fun h => hn (h.elim Or.inl (fun h => Or.inr h.sub_mono)))) hAc hregs x hx
    rcases this with h | h | h
    · exact Or.inl h
    · exact Or.inr (Or.inr (Or.inl h))
    · exact Or.inr (Or.inr (Or.inr h))
  · intro b κ C lb hg hb he hun
    exact hun.sim (hOcc lb (hF.base_occ hg hb he))

end FCres
