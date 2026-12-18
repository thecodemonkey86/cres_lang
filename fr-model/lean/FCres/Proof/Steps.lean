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

variable {P : Program} {Γ : Ctx} {L : Loans} {s : St} {E : Env} {G : Ghost}

/-! ## Unveränderte Bereiche -/

theorem foot_same {s s' : St} {o : Loc} {C : CName} {F : LSet} (h : ObjT P s o C F)
    (hu : ∀ w, F w → s'.cell w = s.cell w) : Foot s' o = Foot s o := by
  funext w
  have h' := h.frame hu
  apply propext
  rw [← h'.foot w, ← h.foot w]

theorem FrameOk.vfoot_same (hF : FrameOk P Γ L s E G) {s' : St} {y : Var}
    (hy : (Γ.get y).isSome) (hg : G y = none)
    (hu : ∀ w, VFoot s E y w → s'.cell w = s.cell w) : VFoot s' E y = VFoot s E y := by
  funext w
  apply propext
  constructor
  · rintro ⟨lb, hr, hw⟩
    obtain ⟨C, F, hO⟩ := hF.root_tree hy hg hr
    rw [foot_same hO (fun x hx => hu x ⟨lb, hr, (hO.foot x).mp hx⟩)] at hw
    exact ⟨lb, hr, hw⟩
  · rintro ⟨lb, hr, hw⟩
    obtain ⟨C, F, hO⟩ := hF.root_tree hy hg hr
    rw [← foot_same hO (fun x hx => hu x ⟨lb, hr, (hO.foot x).mp hx⟩)] at hw
    exact ⟨lb, hr, hw⟩

/-- Ein Ziel von einer Basis bleibt, wenn der Bereich der Basis bleibt. -/
theorem FrameOk.target_same (hF : FrameOk P Γ L s E G) {s' : St} {c : Place}
    (hin : (Γ.get c.root).isSome) (hg : G c.root = none) {o : Loc} (ht : target s E c = .ok o)
    (hu : ∀ w, VFoot s E c.root w → s'.cell w = s.cell w) : target s' E c = .ok o := by
  obtain ⟨lb, hr, hreach⟩ := reach_of_target ht (fun l => hF.no_sh _ l)
  apply target_of_rootVal hr
  refine hreach.stable (fun ρ y _ _ hρ => hu y ⟨lb, hr, ρ, hρ⟩) ?_
  obtain ⟨c', fs, k, hc⟩ := hreach.live_end
  exact ⟨c', fs, k, by rw [hu o ⟨lb, hr, _, hreach⟩]; exact hc⟩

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

/-! ## Abgetrennte Bäume freigeben -/

/-- Bleiben alle Objekte der Bereiche, bleibt die Invariante, und es bleiben `Occ`, `Res`, die
geschützten Ziele und die `ro`-Bereiche. -/
theorem FrameOk.detach (hF : FrameOk P Γ L s E G) {s' : St} (hk : Keep s s')
    (hu : ∀ w, Occ Γ s E G w → s'.cell w = s.cell w) :
    FrameOk P Γ L s' E G ∧ Occ Γ s' E G = Occ Γ s E G ∧ Res Γ s' E G = Res Γ s E G ∧
      (∀ c, Prot L G c → target s' E c = target s E c) := by
  have hv : ∀ y, (Γ.get y).isSome → G y = none → VFoot s' E y = VFoot s E y := fun y hy hg =>
    hF.vfoot_same hy hg (fun w h => hu w ((hF.occ_iff s w).mpr ⟨y, hy, hg, h⟩))
  have hocc : Occ Γ s' E G = Occ Γ s E G := by
    funext w; apply propext
    rw [hF.occ_iff s' w, hF.occ_iff s w]
    constructor
    · rintro ⟨y, hy, hg, h⟩; exact ⟨y, hy, hg, by rw [← hv y hy hg]; exact h⟩
    · rintro ⟨y, hy, hg, h⟩; exact ⟨y, hy, hg, by rw [hv y hy hg]; exact h⟩
  have hres : Res Γ s' E G = Res Γ s E G := by
    funext w; apply propext
    rw [hF.res_iff s' w, hF.res_iff s w]
    have hw : ∀ y, Writer Γ G y → (Γ.get y).isSome := by
      rintro y ⟨_, ⟨C, z, h⟩ | ⟨C, h⟩⟩ <;> simp [h]
    constructor
    · rintro ⟨y, hW, h⟩; exact ⟨y, hW, by rw [← hv y (hw y hW) hW.1]; exact h⟩
    · rintro ⟨y, hW, h⟩; exact ⟨y, hW, by rw [hv y (hw y hW) hW.1]; exact h⟩
  have hprot : ∀ c, Prot L G c → target s' E c = target s E c := by
    intro c hc
    obtain ⟨hin, hg, o, ho⟩ := hF.prot_base hc
    rw [ho, hF.target_same hin hg ho (fun w h => hu w ((hF.occ_iff s w).mpr ⟨_, hin, hg, h⟩))]
  have hown : ∀ y, OwnTree Γ s' E y = OwnTree Γ s E y := by
    intro y; funext w; apply propext
    constructor
    · rintro ⟨C, z, l, h1, h2, h3⟩
      have : VFoot s' E y w := ⟨l, Or.inl h2, h3⟩
      rw [hv y (by simp [h1]) (hF.ghost_ne h1 rfl)] at this
      obtain ⟨l', hr, h4⟩ := this
      rcases hr with hr | hr <;> rw [h2] at hr <;> cases hr
      exact ⟨C, z, l, h1, h2, h4⟩
    · rintro ⟨C, z, l, h1, h2, h3⟩
      have : VFoot s E y w := ⟨l, Or.inl h2, h3⟩
      rw [← hv y (by simp [h1]) (hF.ghost_ne h1 rfl)] at this
      obtain ⟨l', hr, h4⟩ := this
      rcases hr with hr | hr <;> rw [h2] at hr <;> cases hr
      exact ⟨C, z, l, h1, h2, h4⟩
  have hbase : ∀ κ b, BaseReg Γ s' E G κ b = BaseReg Γ s E G κ b := by
    intro κ b; funext w; apply propext
    constructor
    · rintro ⟨C, l, h1, hg, h2, h3⟩
      have : VFoot s' E b w := ⟨l, Or.inr h2, h3⟩
      rw [hv b (by simp [h1]) hg] at this
      obtain ⟨l', hr, h4⟩ := this
      rcases hr with hr | hr <;> rw [h2] at hr <;> cases hr
      exact ⟨C, l, h1, hg, h2, h4⟩
    · rintro ⟨C, l, h1, hg, h2, h3⟩
      have : VFoot s E b w := ⟨l, Or.inr h2, h3⟩
      rw [← hv b (by simp [h1]) hg] at this
      obtain ⟨l', hr, h4⟩ := this
      rcases hr with hr | hr <;> rw [h2] at hr <;> cases hr
      exact ⟨C, l, h1, hg, h2, h4⟩
  refine ⟨⟨hF.nodup, ?_, hF.stale, hF.ghost, hF.loans, hF.ancIn, ?_, ?_, ?_, ?_⟩, hocc, hres, hprot⟩
  · intro x t z hx
    have hvx := hF.vars x t z hx
    cases t with
    | int => exact hvx
    | own C =>
      obtain ⟨v, h1, h2⟩ := hvx
      refine ⟨v, h1, ?_⟩
      rcases h2 with h2 | ⟨l, F, rfl, hO⟩
      · exact Or.inl h2
      · refine Or.inr ⟨l, F, rfl, hO.frame (fun w hw => hu w ?_)⟩
        exact (hF.occ_iff s w).mpr ⟨x, by simp [hx], hF.ghost_ne hx rfl, l, Or.inl h1, (hO.foot w).mp hw⟩
    | ref C | mutb C =>
      obtain ⟨hz, l, h1, h2⟩ := hvx
      refine ⟨hz, l, h1, ?_⟩
      cases hg : G x with
      | none =>
        rw [hg] at h2
        obtain ⟨F, hO⟩ := h2
        refine ⟨F, hO.frame (fun w hw => hu w ?_)⟩
        exact (hF.occ_iff s w).mpr ⟨x, by simp [hx], hg, l, Or.inr h1, (hO.foot w).mp hw⟩
      | some e =>
        obtain ⟨i, a⟩ := e
        rw [hg] at h2
        obtain ⟨ht, cl, fsl, hcl, hsl⟩ := h2
        refine ⟨by rw [hprot a (Or.inr ⟨x, i, hg⟩)]; exact ht, cl, fsl, ?_, hsl⟩
        have hin := hF.ancIn x i a hg
        have hgb := hF.loans.base x i a hg
        obtain ⟨lb, hr, hreach⟩ := reach_of_target ht (fun l => hF.no_sh _ l)
        rw [hu l ((hF.occ_iff s l).mpr ⟨a.root, hin, hgb, lb, hr, _, hreach⟩)]; exact hcl
    | shared C => exact hvx
    | weak C => exact hvx
  · intro j κ q hj
    rw [hprot _ (Or.inl ⟨j, κ, q, hj, rfl⟩)]; exact hF.loanOk j κ q hj
  · intro y y' hne; rw [hown y, hown y']; exact hF.disjOwn y y' hne
  · intro y b; simp only [AnyBase, hown y, hbase]; exact hF.disjOB y b
  · intro b b' hne; simp only [AnyBase, hbase]; exact hF.disjMB b b' hne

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
    | shared C => exact hv
    | weak C => exact hv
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

/-! ## Schritte verketten -/

theorem Step.refl (hF : FrameOk P Γ L s E G) : Step P Γ L s E G Γ L s E emp :=
  ⟨hF, fun _ _ _ => rfl, fun x h => by rcases h with h | h; exact Or.inl h; exact h.elim,
    Keep.refl s, fun _ _ => rfl, fun _ _ _ _ => rfl⟩

theorem Step.monoV {Γ' : Ctx} {L' : Loans} {s' : St} {E' : Env} {V V' : LSet}
    (h : Step P Γ L s E G Γ' L' s' E' V) (hV : ∀ x, V' x → V x) : Step P Γ L s E G Γ' L' s' E' V' :=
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
theorem frz_carry {s₁ : St} {E₁ : Env} (hu : Unch s s₁ (Mod Γ L s E G))
    (hp : ∀ c, Prot L G c → target s₁ E₁ c = target s E c) {x : Loc} (hx : Frz L G s E x) :
    Frz L G s₁ E₁ x := by
  obtain ⟨j, q, o, hj, ht, π, hr⟩ := hx
  refine ⟨j, q, o, hj, by rw [hp _ (Or.inl ⟨j, .ro, q, hj, rfl⟩)]; exact ht, π, ?_⟩
  have hfz : ∀ y, Foot s o y → s₁.cell y = s.cell y := by
    intro y hy
    obtain ⟨c, fs, k, hc⟩ := (hy.choose_spec).live_end
    exact hu y (St.cell_lt hc) (fun h => h.2 ⟨j, q, o, hj, ht, hy⟩)
  refine hr.stable (fun ρ y _ _ hρ => hfz y ⟨ρ, hρ⟩) ?_
  obtain ⟨c, fs, k, hc⟩ := hr.live_end
  exact ⟨c, fs, k, by rw [hfz x ⟨π, hr⟩]; exact hc⟩

theorem frz_prefix {L₁ : Loans} (hL : ∃ Lb, L₁ = L ++ Lb) {x : Loc} (hx : Frz L G s E x) :
    Frz L₁ G s E x := by
  obtain ⟨Lb, rfl⟩ := hL
  obtain ⟨j, q, o, hj, h⟩ := hx
  have hlt : j < L.length := (List.getElem?_eq_some_iff.mp hj).1
  exact ⟨j, q, o, by rw [List.getElem?_append_left hlt]; exact hj, h⟩

theorem Step.trans {Γ₁ Γ₂ : Ctx} {L₁ L₂ : Loans} {s₁ s₂ : St} {E₁ E₂ : Env} {V₁ V₂ : LSet}
    {D : List Var} (h₁ : Step P Γ L s E G Γ₁ L₁ s₁ E₁ V₁) (h₂ : Step P Γ₁ L₁ s₁ E₁ G Γ₂ L₂ s₂ E₂ V₂)
    (hL : ∃ Lb, L₁ = L ++ Lb) (hx : Ext Γ Γ₁ D) : Step P Γ L s E G Γ₂ L₂ s₂ E₂ (uni V₁ V₂) where
  frame := h₂.frame
  unch := by
    intro x hlt hn
    rw [h₂.unch x (Nat.lt_of_lt_of_le hlt h₁.keep.size) ?_, h₁.unch x hlt hn]
    rintro ⟨hr, hf⟩
    by_cases hr0 : Res Γ s E G x
    · have : Frz L G s E x := Classical.byContradiction (fun hc => hn ⟨hr0, hc⟩)
      exact hf (frz_prefix hL (frz_carry h₁.unch h₁.prot this))
    · rcases h₁.incl x (Or.inl hr) with h | h
      · exact hr0 h
      · omega
  incl := by
    intro x hx
    rcases hx with hx | hx | hx
    · rcases h₂.incl x (Or.inl hx) with h | h
      · exact h₁.incl x (Or.inl h)
      · exact Or.inr (Nat.le_trans h₁.keep.size h)
    · exact h₁.incl x (Or.inr hx)
    · rcases h₂.incl x (Or.inr hx) with h | h
      · exact h₁.incl x (Or.inl h)
      · exact Or.inr (Nat.le_trans h₁.keep.size h)
  keep := h₁.keep.trans h₂.keep
  prot c hc := by rw [h₂.prot c (prot_prefix hL hc), h₁.prot c hc]
  envB x κ C hxb := by rw [h₂.envB x κ C (hx.brw x κ C hxb), h₁.envB x κ C hxb]

theorem VFoot.congr {s : St} {E E' : Env} {y : Var} (h : E.get y = E'.get y) :
    VFoot s E y = VFoot s E' y := by
  funext w; simp only [VFoot, RootVal, h]

/-- Was nach einem Schritt belegt ist, war vorher belegt oder ist neu. -/
theorem Step.occ {Γ' : Ctx} {L' : Loans} {s' : St} {E' : Env} {V : LSet} {D : List Var}
    (hs : Step P Γ L s E G Γ' L' s' E' V) (hF : FrameOk P Γ L s E G) (hx : Ext Γ Γ' D) {w : Loc}
    (hw : Occ Γ' s' E' G w) : Occ Γ s E G w ∨ s.heap.size ≤ w := by
  obtain ⟨y, hy, hg, hv⟩ := (hs.frame.occ_iff s' w).mp hw
  obtain ⟨⟨t, z⟩, ht⟩ := Option.isSome_iff_exists.mp hy
  have hvar := hs.frame.vars y t z ht
  have viaRes : Writer Γ' G y → Occ Γ s E G w ∨ s.heap.size ≤ w := by
    intro hW
    rcases hs.incl w (Or.inl (hs.frame.writer_res hW hv)) with h | h
    · exact Or.inl (hF.res_occ h)
    · exact Or.inr h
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
      (fun h => hF.ro_not_res h0 hg hx' h.1))] at hv
    exact Or.inl ((hF.occ_iff s w).mpr ⟨y, by simp [h0], hg, hv⟩)
  | shared C => exact hvar.elim
  | weak C => exact hvar.elim

/-- Ein Zwischenwert außerhalb des Rahmens bleibt durch einen Schritt erhalten. -/
theorem Step.carry {Γ' : Ctx} {L' : Loans} {s' : St} {E' : Env} {V' : LSet} {D : List Var}
    (hs : Step P Γ L s E G Γ' L' s' E' V') (hF : FrameOk P Γ L s E G) (hx : Ext Γ Γ' D)
    {v : Val} {t : Ty} {V : LSet} (hv : VT P s v t V) (hd : Disj V (Occ Γ s E G)) :
    VT P s' v t V ∧ Disj V (Occ Γ' s' E' G) ∧ Disj V V' := by
  refine ⟨hv.frame (fun l hl => hs.unch l (hv.lt hl) (fun h => hd l hl (hF.res_occ h.1))), ?_, ?_⟩
  · intro w h1 h2
    rcases hs.occ hF hx h2 with h | h
    · exact hd w h1 h
    · exact absurd (hv.lt h1) (Nat.not_lt.mpr h)
  · intro w h1 h2
    rcases hs.incl w (Or.inr h2) with h | h
    · exact hd w h1 (hF.res_occ h)
    · exact absurd (hv.lt h1) (Nat.not_lt.mpr h)

/-! ## Schritte mit Eingangswerten -/

/-- Wie `Step`, aber Ressourcen und Ergebnis dürfen auch aus `V₀` kommen (Werte, die der Schritt
übernimmt). -/
structure StepIn (P : Program) (Γ : Ctx) (L : Loans) (s : St) (E : Env) (G : Ghost) (V₀ : LSet)
    (Γ' : Ctx) (L' : Loans) (s' : St) (E' : Env) (V : LSet) : Prop where
  frame : FrameOk P Γ' L' s' E' G
  unch : Unch s s' (fun x => Mod Γ L s E G x ∨ V₀ x)
  incl : ∀ x, Res Γ' s' E' G x ∨ V x → Res Γ s E G x ∨ V₀ x ∨ s.heap.size ≤ x
  keep : Keep s s'
  prot : ∀ c, Prot L G c → target s' E' c = target s E c
  envB : ∀ x κ C, Γ.get x = some (brw κ C, true) → E'.get x = E.get x

/-- Die Bereiche der `ro`-Loans sind belegt. -/
theorem FrameOk.frz_occ (hF : FrameOk P Γ L s E G) {w : Loc} (hw : Frz L G s E w) :
    Occ Γ s E G w := by
  obtain ⟨j, q, o, hj, ht, hf⟩ := hw
  obtain ⟨hin, hg, _⟩ := hF.prot_base (Or.inl ⟨j, .ro, q, hj, rfl⟩)
  obtain ⟨lb, hr, hreach⟩ := reach_of_target ht (fun l => hF.no_sh _ l)
  exact (hF.occ_iff s w).mpr ⟨_, hin, hg, lb, hr, Foot.trans ⟨_, hreach⟩ hf⟩

theorem Step.trans_in {Γ₁ Γ₂ : Ctx} {L₁ L₂ : Loans} {s₁ s₂ : St} {E₁ E₂ : Env} {V₁ V₂ : LSet}
    {D : List Var} (h₁ : Step P Γ L s E G Γ₁ L₁ s₁ E₁ V₁)
    (h₂ : StepIn P Γ₁ L₁ s₁ E₁ G V₁ Γ₂ L₂ s₂ E₂ V₂)
    (hL : ∃ Lb, L₁ = L ++ Lb) (hx : Ext Γ Γ₁ D) (hd : Disj V₁ (Occ Γ₁ s₁ E₁ G)) :
    Step P Γ L s E G Γ₂ L₂ s₂ E₂ V₂ where
  frame := h₂.frame
  unch := by
    intro x hlt hn
    have hfrz : ¬ Res Γ s E G x ∨ Frz L₁ G s₁ E₁ x := by
      by_cases hr0 : Res Γ s E G x
      · have : Frz L G s E x := Classical.byContradiction (fun hc => hn ⟨hr0, hc⟩)
        exact Or.inr (frz_prefix hL (frz_carry h₁.unch h₁.prot this))
      · exact Or.inl hr0
    rw [h₂.unch x (Nat.lt_of_lt_of_le hlt h₁.keep.size) ?_, h₁.unch x hlt hn]
    rintro (⟨hr, hf⟩ | hv)
    · rcases hfrz with hr0 | hfz
      · rcases h₁.incl x (Or.inl hr) with h | h
        · exact hr0 h
        · omega
      · exact hf hfz
    · rcases hfrz with hr0 | hfz
      · rcases h₁.incl x (Or.inr hv) with h | h
        · exact hr0 h
        · omega
      · exact hd x hv (h₁.frame.frz_occ hfz)
  incl := by
    intro x hx
    rcases h₂.incl x hx with h | h | h
    · exact h₁.incl x (Or.inl h)
    · exact h₁.incl x (Or.inr h)
    · exact Or.inr (Nat.le_trans h₁.keep.size h)
  keep := h₁.keep.trans h₂.keep
  prot c hc := by rw [h₂.prot c (prot_prefix hL hc), h₁.prot c hc]
  envB x κ C hxb := by rw [h₂.envB x κ C (hx.brw x κ C hxb), h₁.envB x κ C hxb]

theorem Step.toIn {Γ' : Ctx} {L' : Loans} {s' : St} {E' : Env} {V V₀ : LSet}
    (h : Step P Γ L s E G Γ' L' s' E' V) : StepIn P Γ L s E G V₀ Γ' L' s' E' V :=
  ⟨h.frame, fun x hx hn => h.unch x hx (fun h => hn (Or.inl h)),
    fun x hx => (h.incl x hx).elim Or.inl (fun h => Or.inr (Or.inr h)), h.keep, h.prot, h.envB⟩

/-! ## Eine neue Zelle -/

theorem keep_push (s : St) (c : Cell) : Keep s { s with heap := s.heap.push c } := by
  refine ⟨by simp, fun l c' fs k h => Or.inr ⟨fs, k, ?_⟩, fun l h => ?_⟩
  · rw [St.cell_push, if_neg (Nat.ne_of_lt (St.cell_lt h))]; exact h
  · rw [St.cell_push, if_neg (Nat.ne_of_lt (St.cell_lt h))]; exact h

theorem FrameOk.pushCell (hF : FrameOk P Γ L s E G) (c : Cell) :
    StepIn P Γ L s E G emp Γ L { s with heap := s.heap.push c } E emp ∧
      Occ Γ { s with heap := s.heap.push c } E G = Occ Γ s E G := by
  have hu : ∀ w, Occ Γ s E G w → ({ s with heap := s.heap.push c } : St).cell w = s.cell w := by
    intro w hw
    rw [St.cell_push, if_neg (Nat.ne_of_lt (hF.occ_lt hw))]
  obtain ⟨hF', hocc, hres, hprot⟩ := hF.detach (keep_push s c) hu
  refine ⟨⟨hF', fun x hx _ => by rw [St.cell_push, if_neg (Nat.ne_of_lt hx)], ?_, keep_push s c,
    hprot, fun _ _ _ _ => rfl⟩, hocc⟩
  intro x hx
  rcases hx with hx | hx
  · rw [hres] at hx; exact Or.inl hx
  · exact hx.elim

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
    (h : Step P Γ L s E G Γ' (L ++ Lb) s' E' V) (hF : FrameOk P Γ L s E G) :
    Step P Γ L s E G Γ' L s' E' V :=
  { h with frame := h.frame.dropLoans hF.ghost_lt }

/-! ## Schreiben trifft keinen `ro`-Bereich -/

theorem FrameOk.not_frz (hF : FrameOk P Γ L s E G) {p : Place} {f : FName} {o : Loc}
    (hres : Resolved P Γ s E G p o) (hw : writable Γ (.fld p f) = true)
    (ha : allowed Γ L .mut (.fld p f) = true) : ¬ Frz L G s E o := by
  rintro ⟨j, q, o', hj, ht', π, hπ⟩
  obtain ⟨_, htc, hg, hin, lb, CB, FB, hr, hO, hreach⟩ := hres
  have hwp : writable Γ p = true := by unfold writable at hw ⊢; exact hw
  have hB := hF.writer_of ⟨‹_›, htc, hg, hin, lb, CB, FB, hr, hO, hreach⟩ hwp
  obtain ⟨hinq, hgq⟩ := hF.canon_base (hF.loans.roots j _ q hj)
  obtain ⟨lq, hrq, hreachq⟩ := reach_of_target ht' (fun l => hF.no_sh _ l)
  by_cases hroot : (canon G q).root = (canon G p).root
  · rw [hroot] at hrq
    have := RootVal.det hrq hr; subst this
    have hpath := hO.path_unique (hreachq.append hπ) hreach
    have hpre : Pre (canon G q) (canon G (.fld p f)) := by
      rw [canon_fld]
      refine ⟨by rw [hroot]; rfl, ?_⟩
      simp only [Place.path]
      rw [← hpath]
      exact (List.prefix_append _ _).trans (List.prefix_append _ _)
    rcases allowed_canon hF.loans ha (fun _ => hw) hj (Or.inr hpre) with ⟨h, _⟩ | h
    · cases h
    · obtain ⟨C, hC⟩ := h.ro_ref hF.loans hj
      simp [writable, Ctx.rootTy, hC] at hw
  · exact hF.base_disj hB (Ne.symm hroot) hgq hinq o ⟨lb, hr, _, hreach⟩ ⟨lq, hrq, _, hreachq.append hπ⟩

end FCres
