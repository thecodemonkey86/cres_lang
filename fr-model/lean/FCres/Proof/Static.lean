import FCres.Proof.Table
import FCres.Typing

/-!
# Stufe B, statische Hilfssätze

* Umgebungen: `get` nach `set`, `restrict`, `join`, Anhängen.
* `Ext Γ Γ' D`: Die Typisierung ändert die Typen der Variablen in `Γ` nicht, Borrow-Variablen
  bleiben verfügbar, und neu sind genau die deklarierten Variablen `D` (mit Speichertypen).
* Methodensuche: Die gefundene Methode einer Unterklasse hat dieselbe Signatur (R-5.22).
* `noSh`: Programme ohne `share`.
-/

namespace FCres

/-! ## Umgebungen -/

namespace Ctx

theorem get_nil (x : Var) : Ctx.get [] x = none := rfl

theorem get_cons (e : Var × Ty × Bool) (Γ : Ctx) (x : Var) :
    Ctx.get (e :: Γ) x = if e.1 = x then some e.2 else Ctx.get Γ x := by
  simp only [Ctx.get, List.find?_cons]
  by_cases h : e.1 = x
  · simp [h]
  · have : (e.1 == x) = false := by simp [h]
    simp [this, h]

theorem get_cons_self (x : Var) (v : Ty × Bool) (Γ : Ctx) : Ctx.get ((x, v) :: Γ) x = some v := by
  simp [get_cons]

theorem get_cons_ne {x y : Var} (v : Ty × Bool) (Γ : Ctx) (h : x ≠ y) :
    Ctx.get ((x, v) :: Γ) y = Ctx.get Γ y := by
  simp [get_cons, h]

theorem get_append (Δ Γ : Ctx) (x : Var) : Ctx.get (Δ ++ Γ) x = (Δ.get x).or (Γ.get x) := by
  induction Δ with
  | nil => simp [get_nil]
  | cons e Δ ih =>
    simp only [List.cons_append, get_cons]
    split <;> simp_all

theorem get_map (Γ : Ctx) (g : Var × Ty × Bool → Ty × Bool) (x : Var) :
    Ctx.get (Γ.map (fun e => (e.1, g e))) x = (Γ.find? (fun e => e.1 == x)).map g := by
  induction Γ with
  | nil => rfl
  | cons e Γ ih =>
    simp only [List.map_cons, get_cons, List.find?_cons]
    by_cases h : e.1 = x
    · simp [h]
    · have : (e.1 == x) = false := by simp [h]
      simp only [h, if_false, this]; exact ih

theorem find_map_snd (Γ : Ctx) (x : Var) :
    Ctx.get Γ x = (Γ.find? (fun e => e.1 == x)).map Prod.snd := rfl

theorem set_cons (e : Var × Ty × Bool) (Γ : Ctx) (x : Var) (v : Ty × Bool) :
    Ctx.set (e :: Γ) x v = (if e.1 = x then (x, v) else e) :: Ctx.set Γ x v := by
  simp [Ctx.set]

theorem get_set (Γ : Ctx) (x y : Var) (v : Ty × Bool) :
    (Γ.set x v).get y = if y = x then (Γ.get x).map (fun _ => v) else Γ.get y := by
  induction Γ with
  | nil => simp [Ctx.set, get_nil]
  | cons e Γ ih =>
    rw [set_cons, get_cons, get_cons, get_cons, ih]
    by_cases hx : e.1 = x
    · simp only [hx, if_true]
      by_cases hy : y = x
      · subst hy; simp
      · simp [hy, Ne.symm hy]
    · simp only [hx, if_false]
      by_cases hy : y = x
      · subst hy; simp [hx]
      · simp [hy]

theorem get_set_self {Γ : Ctx} {x : Var} {v : Ty × Bool} (h : (Γ.get x).isSome) :
    (Γ.set x v).get x = some v := by
  rw [get_set]; simp only [if_true]
  obtain ⟨e, he⟩ := Option.isSome_iff_exists.mp h
  rw [he]; rfl

theorem get_set_ne (Γ : Ctx) {x y : Var} (v : Ty × Bool) (h : y ≠ x) :
    (Γ.set x v).get y = Γ.get y := by
  rw [get_set]; simp [h]

theorem set_keys (Γ : Ctx) (x : Var) (v : Ty × Bool) : (Γ.set x v).map Prod.fst = Γ.map Prod.fst := by
  unfold Ctx.set
  induction Γ with
  | nil => rfl
  | cons e Γ ih =>
    simp only [List.map_cons, List.map_map] at ih ⊢
    rw [ih]
    by_cases h : e.1 = x <;> simp [h]

theorem get_restrict (Γ Γ₁ : Ctx) (x : Var) :
    (Γ.restrict Γ₁).get x = (Γ.get x).map (fun e => (e.1, Γ₁.avail x)) := by
  unfold Ctx.restrict
  rw [get_map]
  simp only [Ctx.get, Option.map_map]
  cases h : Γ.find? (fun e => e.1 == x) with
  | none => rfl
  | some e =>
    have h2 : e.1 = x := by simpa using List.find?_some h
    simp [Function.comp_def, h2]

theorem get_join (Γ Γ₁ Γ₂ : Ctx) (x : Var) :
    (Γ.join Γ₁ Γ₂).get x = (Γ.get x).map (fun e => (e.1, Γ₁.avail x && Γ₂.avail x)) := by
  unfold Ctx.join
  rw [get_map]
  simp only [Ctx.get, Option.map_map]
  cases h : Γ.find? (fun e => e.1 == x) with
  | none => rfl
  | some e =>
    have h2 : e.1 = x := by simpa using List.find?_some h
    simp [Function.comp_def, h2]

theorem restrict_keys (Γ Γ₁ : Ctx) : (Γ.restrict Γ₁).map Prod.fst = Γ.map Prod.fst := by
  simp [Ctx.restrict, Function.comp_def]

theorem join_keys (Γ Γ₁ Γ₂ : Ctx) : (Γ.join Γ₁ Γ₂).map Prod.fst = Γ.map Prod.fst := by
  simp [Ctx.join, Function.comp_def]

theorem get_isSome_iff (Γ : Ctx) (x : Var) : (Γ.get x).isSome ↔ x ∈ Γ.map Prod.fst := by
  induction Γ with
  | nil => simp [get_nil]
  | cons e Γ ih =>
    rw [get_cons]
    by_cases h : e.1 = x
    · simp [h]
    · simp [h, ih, Ne.symm h]

theorem avail_of_get {Γ : Ctx} {x : Var} {t : Ty} {z : Bool} (h : Γ.get x = some (t, z)) :
    Γ.avail x = z := by
  simp [avail, h]

theorem covers_get {Γ Γ₁ : Ctx} (h : Γ.covers Γ₁ = true) {x : Var} {t : Ty}
    (hx : Γ.get x = some (t, true)) : Γ₁.avail x = true := by
  unfold covers at h
  obtain ⟨e, he⟩ : ∃ e, Γ.find? (fun e => e.1 == x) = some e := by
    simp only [Ctx.get] at hx
    cases h' : Γ.find? (fun e => e.1 == x) with
    | none => rw [h'] at hx; cases hx
    | some e => exact ⟨e, rfl⟩
  have hm := List.mem_of_find?_eq_some he
  have h1 := List.all_eq_true.mp h e hm
  have h2 := List.find?_some he
  simp only [beq_iff_eq] at h2
  simp only [Ctx.get, he, Option.map_some, Option.some.injEq] at hx
  rw [hx] at h1; simp at h1; rw [h2] at h1; exact h1

end Ctx

/-! ## Typen bleiben, neu sind die deklarierten Variablen -/

def Stmt.decls : Stmt → List Var
  | .decl _ _ x _ => [x]
  | .unpack _ xs _ => xs.map Prod.snd
  | _ => []

theorem Block.decls_cons (st : Stmt) (ss : Block) :
    (Block.cons st ss).decls = st.decls ++ ss.decls := by
  cases st <;> rfl

/-- `Γ'` entsteht aus `Γ` durch eine Typisierung mit den neuen Variablen `D`. -/
structure Ext (Γ Γ' : Ctx) (D : List Var) : Prop where
  old : ∀ x t z, Γ.get x = some (t, z) → ∃ z', Γ'.get x = some (t, z')
  brw : ∀ x κ C, Γ.get x = some (brw κ C, true) → Γ'.get x = some (brw κ C, true)
  new : ∀ x, Γ.get x = none → ((Γ'.get x).isSome ↔ x ∈ D)
  newTy : ∀ x, Γ.get x = none → ∀ t z, Γ'.get x = some (t, z) → t.storage = true
  fresh : ∀ x ∈ D, Γ.get x = none
  nodup : (Γ.map Prod.fst).Nodup → (Γ'.map Prod.fst).Nodup

theorem Ext.refl (Γ : Ctx) : Ext Γ Γ [] where
  old := fun x t z h => ⟨z, h⟩
  brw := fun _ _ _ h => h
  new := fun x h => by simp [h]
  newTy := fun x h t z h' => by rw [h] at h'; cases h'
  fresh := fun x h => by cases h
  nodup := id

theorem Ext.trans {Γ Γ₁ Γ₂ : Ctx} {D₁ D₂ : List Var} (h₁ : Ext Γ Γ₁ D₁) (h₂ : Ext Γ₁ Γ₂ D₂) :
    Ext Γ Γ₂ (D₁ ++ D₂) where
  old x t z h := by
    obtain ⟨z₁, h1⟩ := h₁.old x t z h
    exact h₂.old x t z₁ h1
  brw x κ C h := h₂.brw x κ C (h₁.brw x κ C h)
  new x h := by
    cases h1 : Γ₁.get x with
    | none =>
      have := h₂.new x h1
      have hn : x ∉ D₁ := fun hx => by
        have := (h₁.new x h).mpr hx; rw [h1] at this; cases this
      rw [this]; simp [hn]
    | some e =>
      obtain ⟨t, z⟩ := e
      have hx : x ∈ D₁ := (h₁.new x h).mp (by simp [h1])
      obtain ⟨z', h2⟩ := h₂.old x t z h1
      simp [h2, hx]
  newTy x h t z h2 := by
    cases h1 : Γ₁.get x with
    | none => exact h₂.newTy x h1 t z h2
    | some e =>
      obtain ⟨t₁, z₁⟩ := e
      have := h₁.newTy x h t₁ z₁ h1
      obtain ⟨z', h3⟩ := h₂.old x t₁ z₁ h1
      rw [h3] at h2; cases h2; exact this
  fresh x hx := by
    rcases List.mem_append.mp hx with hx | hx
    · exact h₁.fresh x hx
    · have h1 := h₂.fresh x hx
      cases h : Γ.get x with
      | none => rfl
      | some e =>
        obtain ⟨t, z⟩ := e
        obtain ⟨z', h'⟩ := h₁.old x t z h
        rw [h1] at h'; cases h'
  nodup h := h₂.nodup (h₁.nodup h)

theorem Ext.set {Γ : Ctx} {x : Var} {t : Ty} {z z' : Bool} (hx : Γ.get x = some (t, z))
    (hb : ∀ κ C, t = FCres.brw κ C → z = true → z' = true) : Ext Γ (Γ.set x (t, z')) [] where
  old y t' z'' h := by
    by_cases hy : y = x
    · subst hy; rw [hx] at h; cases h
      exact ⟨z', Ctx.get_set_self (by simp [hx])⟩
    · exact ⟨z'', by rw [Ctx.get_set_ne _ _ hy]; exact h⟩
  brw y κ C h := by
    by_cases hy : y = x
    · subst hy; rw [hx] at h; cases h
      rw [Ctx.get_set_self (by simp [hx]), hb κ C rfl rfl]
    · rw [Ctx.get_set_ne _ _ hy]; exact h
  new y h := by
    by_cases hy : y = x
    · subst hy; rw [hx] at h; cases h
    · rw [Ctx.get_set_ne _ _ hy, h]; simp
  newTy y h t z h' := by
    by_cases hy : y = x
    · subst hy; rw [hx] at h; cases h
    · rw [Ctx.get_set_ne _ _ hy, h] at h'; cases h'
  fresh y h := by cases h
  nodup h := by rw [Ctx.set_keys]; exact h

/-- `Γ.restrict Γ'`: Typen aus `Γ`, Verfügbarkeit aus `Γ'`. -/
theorem ext_restrict {Γ Γ' : Ctx}
    (hb : ∀ x κ C, Γ.get x = some (brw κ C, true) → Γ'.avail x = true) : Ext Γ (Γ.restrict Γ') [] where
  old x t z hx := ⟨Γ'.avail x, by rw [Ctx.get_restrict, hx]; rfl⟩
  brw x κ C hx := by
    rw [Ctx.get_restrict, hx]
    simp [hb x κ C hx]
  new x hx := by rw [Ctx.get_restrict, hx]; simp
  newTy x hx t z h' := by rw [Ctx.get_restrict, hx] at h'; cases h'
  fresh x hx := by cases hx
  nodup hn := by rw [Ctx.restrict_keys]; exact hn

theorem ext_join {Γ Γ₁ Γ₂ : Ctx}
    (hb₁ : ∀ x κ C, Γ.get x = some (brw κ C, true) → Γ₁.avail x = true)
    (hb₂ : ∀ x κ C, Γ.get x = some (brw κ C, true) → Γ₂.avail x = true) :
    Ext Γ (Γ.join Γ₁ Γ₂) [] where
  old x t z hx := ⟨_, by rw [Ctx.get_join, hx]; rfl⟩
  brw x κ C hx := by
    rw [Ctx.get_join, hx]
    simp [hb₁ x κ C hx, hb₂ x κ C hx]
  new x hx := by rw [Ctx.get_join, hx]; simp
  newTy x hx t z h' := by rw [Ctx.get_join, hx] at h'; cases h'
  fresh x hx := by cases hx
  nodup hn := by rw [Ctx.join_keys]; exact hn

theorem Ext.availB {Γ Γ' : Ctx} {D : List Var} (h : Ext Γ Γ' D) :
    ∀ x κ C, Γ.get x = some (FCres.brw κ C, true) → Γ'.avail x = true :=
  fun x κ C hx => Ctx.avail_of_get (h.brw x κ C hx)

/-- Unter einer frischen Variablen: die Borrow-Variablen von `Γ` bleiben verfügbar. -/
theorem Ext.availB_cons {Γ Γ' : Ctx} {D : List Var} {y : Var} {e : Ty × Bool}
    (h : Ext ((y, e) :: Γ) Γ' D) (hy : Γ.fresh y = true) :
    ∀ x κ C, Γ.get x = some (FCres.brw κ C, true) → Γ'.avail x = true := by
  intro x κ C hx
  have hne : y ≠ x := by rintro rfl; simp [Ctx.fresh, hx] at hy
  exact h.availB x κ C (by rw [Ctx.get_cons_ne _ _ hne]; exact hx)

theorem Ext.cons {Γ Γ' : Ctx} (h : Ext Γ Γ' []) {x : Var} (hx : Γ.fresh x = true) {t : Ty}
    (ht : t.storage = true) : Ext Γ ((x, t, true) :: Γ') [x] where
  old y t' z hy := by
    have hne : x ≠ y := by
      rintro rfl; simp [Ctx.fresh, hy] at hx
    obtain ⟨z', h'⟩ := h.old y t' z hy
    exact ⟨z', by rw [Ctx.get_cons_ne _ _ hne]; exact h'⟩
  brw y κ C hy := by
    have hne : x ≠ y := by
      rintro rfl; simp [Ctx.fresh, hy] at hx
    rw [Ctx.get_cons_ne _ _ hne]; exact h.brw y κ C hy
  new y hy := by
    by_cases hxy : x = y
    · subst hxy; simp [Ctx.get_cons_self]
    · rw [Ctx.get_cons_ne _ _ hxy, h.new y hy]; simp [Ne.symm hxy]
  newTy y hy t' z h' := by
    by_cases hxy : x = y
    · subst hxy; rw [Ctx.get_cons_self] at h'; cases h'; exact ht
    · rw [Ctx.get_cons_ne _ _ hxy] at h'; exact h.newTy y hy t' z h'
  fresh y hy := by
    simp at hy; subst hy; simpa [Ctx.fresh] using hx
  nodup hn := by
    simp only [List.map_cons, List.nodup_cons]
    refine ⟨?_, h.nodup hn⟩
    intro hm
    have := (Ctx.get_isSome_iff Γ' x).mpr hm
    have h0 : Γ.get x = none := by simpa [Ctx.fresh] using hx
    rw [h.new x h0] at this; simp at this

/-- Vorn angehängte frische Variablen mit Speichertypen. -/
theorem Ext.prepend {Γ Γ' : Ctx} (h : Ext Γ Γ' []) (Δ : Ctx) (D : List Var)
    (hD : ∀ x, x ∈ Δ.map Prod.fst ↔ x ∈ D) (hnd : (Δ.map Prod.fst).Nodup)
    (hf : ∀ x ∈ D, Γ.get x = none) (hst : ∀ e ∈ Δ, e.2.1.storage = true) :
    Ext Γ (Δ ++ Γ') D where
  old y t z hy := by
    have hn : Δ.get y = none := by
      cases h' : Δ.get y with
      | none => rfl
      | some e =>
        have := (Ctx.get_isSome_iff Δ y).mp (by simp [h'])
        rw [hf y ((hD y).mp this)] at hy; cases hy
    obtain ⟨z', h'⟩ := h.old y t z hy
    exact ⟨z', by rw [Ctx.get_append, hn]; simpa using h'⟩
  brw y κ C hy := by
    have hn : Δ.get y = none := by
      cases h' : Δ.get y with
      | none => rfl
      | some e =>
        have := (Ctx.get_isSome_iff Δ y).mp (by simp [h'])
        rw [hf y ((hD y).mp this)] at hy; cases hy
    rw [Ctx.get_append, hn]; simpa using h.brw y κ C hy
  new y hy := by
    rw [Ctx.get_append]
    have h2 := h.new y hy
    simp only [List.not_mem_nil, iff_false] at h2
    cases h' : Δ.get y with
    | none =>
      have : y ∉ D := fun hm => by
        have := (Ctx.get_isSome_iff Δ y).mpr ((hD y).mpr hm); rw [h'] at this; cases this
      simp [this]; simpa using h2
    | some e =>
      have := (Ctx.get_isSome_iff Δ y).mp (by simp [h'])
      simp [(hD y).mp this]
  newTy y hy t z h' := by
    rw [Ctx.get_append] at h'
    cases h2 : Δ.get y with
    | none =>
      rw [h2] at h'
      have := h.new y hy
      simp at this; simp [this] at h'
    | some e =>
      rw [h2] at h'; simp at h'; subst h'
      obtain ⟨f, hf', hfe⟩ : ∃ f, Δ.find? (fun e => e.1 == y) = some f ∧ f.2 = (t, z) := by
        simp only [Ctx.get] at h2
        cases h3 : Δ.find? (fun e => e.1 == y) with
        | none => rw [h3] at h2; cases h2
        | some f => rw [h3] at h2; simp at h2; exact ⟨f, rfl, h2⟩
      have := hst f (List.mem_of_find?_eq_some hf')
      rw [hfe] at this; exact this
  fresh := hf
  nodup hn := by
    rw [List.map_append, List.nodup_append]
    refine ⟨hnd, h.nodup hn, ?_⟩
    intro a ha b hb hab; subst hab
    have h1 := (Ctx.get_isSome_iff Γ' a).mpr hb
    have h0 := hf a ((hD a).mp ha)
    rw [h.new a h0] at h1; simp at h1

mutual
theorem ExprTy.ext {P : Program} : ∀ {Γ L e S Γ'}, ExprTy P Γ L e S Γ' → Ext Γ Γ' []
  | _, _, _, _, _, .R_5_1_num => Ext.refl _
  | _, _, _, _, _, .R_5_2_copy .. => Ext.refl _
  | _, _, _, _, _, .R_5_3_move hx hm _ => Ext.set hx (fun κ C h => by
      subst h; cases κ <;> simp [brw, Ty.movable] at hm)
  | _, _, _, _, _, .R_5_4_new _ ha => ArgsTy.ext ha
  | _, _, _, _, _, .R_5_5_share he => ExprTy.ext he
  | _, _, _, _, _, .R_5_6_demote he => ExprTy.ext he
  | _, _, _, _, _, .R_5_7_replace he .. => ExprTy.ext he
  | _, _, _, _, _, .R_5_10_call _ _ _ _ _ _ ha => ArgsTy.ext ha
  | _, _, _, _, _, .bin ha hb => by
    have := (ExprTy.ext ha).trans (ExprTy.ext hb); simpa using this

theorem ArgsTy.ext {P : Program} : ∀ {Γ L as Ts Γ' L'}, ArgsTy P Γ L as Ts Γ' L' → Ext Γ Γ' []
  | _, _, _, _, _, _, .nil => Ext.refl _
  | _, _, _, _, _, _, .R_5_8_val he _ ha => by
    have := (ExprTy.ext he).trans (ArgsTy.ext ha); simpa using this
  | _, _, _, _, _, _, .R_5_9_brw _ _ _ _ _ ha => ArgsTy.ext ha
end

mutual
theorem StmtTy.ext {P : Program} : ∀ {Γ L st Γ'}, StmtTy P Γ L st Γ' → Ext Γ Γ' st.decls
  | _, _, _, _, .R_5_11_decl ht _ hx he _ => (ExprTy.ext he).cons hx ht
  | _, _, _, _, .R_5_12_asgV hx hst he _ _ => by
    have h1 := ExprTy.ext he
    obtain ⟨z', h2⟩ := h1.old _ _ _ hx
    have := h1.trans (Ext.set h2 (z' := true) (fun κ C h => by subst h; cases κ <;> simp [brw, Ty.storage] at hst))
    simpa [Stmt.decls] using this
  | _, _, _, _, .R_5_13_asgF he => ExprTy.ext he
  | _, _, _, _, .R_5_14_expr he => ExprTy.ext he
  | _, _, _, _, .print he => ExprTy.ext he
  | _, _, _, _, .R_5_15_if _ _ h₁ h₂ => ext_join (BlockTy.ext h₁).availB (BlockTy.ext h₂).availB
  | _, _, _, _, .R_5_16_while .. => Ext.refl _
  | _, _, _, _, .R_5_17_borrow _ _ _ _ hx hb => ext_restrict ((BlockTy.ext hb).availB_cons hx)
  | _, _, _, _, .R_5_18_upgrade _ _ hx h₁ h₂ =>
    ext_join ((BlockTy.ext h₁).availB_cons hx) (BlockTy.ext h₂).availB
  | _, _, _, _, .R_5_24_bcall _ _ _ _ _ _ ha hx hb => by
    have := (ArgsTy.ext ha).trans (ext_restrict ((BlockTy.ext hb).availB_cons hx))
    simpa [Stmt.decls] using this
  | _, _, _, _, .R_5_25_unpack (xs := xs) hy _ _ _ _ _ hst hnd => by
    have h1 : Ext _ _ [] := Ext.set hy (z' := false) (fun κ C h => by cases κ <;> cases h)
    refine h1.prepend (unpackCtx xs) (xs.map Prod.snd) ?_ ?_ ?_ ?_
    · intro x; simp [unpackCtx]
    · simp only [unpackCtx, List.map_reverse, List.map_map]
      exact (List.reverse_perm _).nodup_iff.mpr (by simpa [Function.comp_def] using hnd)
    · intro x hx
      obtain ⟨e, he, rfl⟩ := List.mem_map.mp hx
      have := List.all_eq_true.mp hst e he
      simp [Ctx.fresh] at this; exact this.2
    · intro e he
      simp [unpackCtx] at he
      obtain ⟨a, b, hab, rfl⟩ := he
      have := List.all_eq_true.mp hst (a, b) hab
      simp at this; exact this.1

theorem BlockTy.ext {P : Program} : ∀ {Γ L b Γ'}, BlockTy P Γ L b Γ' → Ext Γ Γ' b.decls
  | _, _, _, _, .nil => Ext.refl _
  | _, _, _, _, .R_5_19_seq hs hb => by
    rw [Block.decls_cons]; exact (StmtTy.ext hs).trans (BlockTy.ext hb)
end

/-! ## Methodensuche entlang der Vererbung -/

/-- R-5.22 für alle Klassen. -/
def Overrides (P : Program) : Prop :=
  ∀ k ∈ P.classes, ∀ d, k.base = some d → ∀ mt ∈ k.methods, ∀ mt',
    P.method d mt.name = some mt' → mt.sig = mt'.sig

/-- **Dynamische Bindung.** Hat die statische Klasse `c` eine Methode `m`, dann findet die Suche
in jeder Unterklasse `cd` eine Methode mit derselben Signatur, und zwar in einer Klasse der
Kette von `cd`. -/
theorem dispatch {P : Program} (hT : TableOk P) (hR : Overrides P) {m : MName} :
    ∀ cd c mt, P.method c m = some mt → P.sub cd c = true →
      ∃ mt' k, P.method cd m = some mt' ∧ mt'.sig = mt.sig ∧ k ∈ P.chain cd ∧ mt' ∈ k.methods := by
  intro cd
  induction cd using Program.chain_ind (P := P) hT with
  | hnone cd h =>
    intro c mt _ hs
    have := (Program.sub_known hT hs).1; rw [h] at this; cases this
  | hroot cd k hk hb =>
    intro c mt hm hs
    have hch : P.chain cd = [k] := by rw [Program.chain_cls hT hk, hb]
    obtain ⟨k', hk', hn⟩ := Program.sub_iff.mp hs
    rw [hch] at hk'; simp at hk'; subst hk'
    have : c = cd := by rw [← hn]; exact (Program.cls_spec hk).1
    subst this
    obtain ⟨k₀, hk₀, hmem, _⟩ := Program.method_found hm
    exact ⟨mt, k₀, hm, rfl, hk₀, hmem⟩
  | hstep cd k d hk hb ih =>
    intro c mt hm hs
    have hch : P.chain cd = k :: P.chain d := by rw [Program.chain_cls hT hk, hb]
    obtain ⟨k', hk', hn⟩ := Program.sub_iff.mp hs
    have hkn : k.name = cd := (Program.cls_spec hk).1
    rw [hch] at hk'
    rcases List.mem_cons.mp hk' with rfl | hk'
    · -- c = cd
      have : c = cd := by rw [← hn, hkn]
      subst this
      obtain ⟨k₀, hk₀, hmem, _⟩ := Program.method_found hm
      exact ⟨mt, k₀, hm, rfl, hk₀, hmem⟩
    · have hsd : P.sub d c = true := Program.sub_iff.mpr ⟨k', hk', hn⟩
      obtain ⟨mt'', k'', h1, h2, h3, h4⟩ := ih c mt hm hsd
      have hmeth : P.method cd m = (match k.methods.find? (fun mt => mt.name == m) with
          | some b => some b | none => P.method d m) := by
        simp only [Program.method, hch, List.findSome?_cons]
        cases k.methods.find? (fun mt => mt.name == m) <;> rfl
      cases hf : k.methods.find? (fun mt => mt.name == m) with
      | none =>
        rw [hf] at hmeth; simp only at hmeth
        refine ⟨mt'', k'', by rw [hmeth, h1], h2, by rw [hch]; exact List.mem_cons_of_mem _ h3, h4⟩
      | some mt₀ =>
        rw [hf] at hmeth; simp only at hmeth
        have hmem := List.mem_of_find?_eq_some hf
        have hname : mt₀.name = m := by simpa using List.find?_some hf
        have hkc : k ∈ P.classes := Program.chain_mem_classes hT (by rw [hch]; exact List.mem_cons_self ..)
        have := hR k hkc d hb mt₀ hmem mt'' (by rw [hname]; exact h1)
        exact ⟨mt₀, k, hmeth, this.trans h2, by rw [hch]; exact List.mem_cons_self .., hmem⟩

/-! ## Programme ohne `share` -/

mutual
def Expr.noSh : Expr → Bool
  | .num .. => true
  | .copy .. => true
  | .move .. => true
  | .new _ _ as => as.noSh
  | .share .. => false
  | .demote _ e => e.noSh
  | .replace _ _ _ e => e.noSh
  | .call _ _ _ as => as.noSh
  | .bin _ _ a b => a.noSh && b.noSh

def Arg.noSh : Arg → Bool
  | .val e => e.noSh
  | .brw .. => true

def Args.noSh : Args → Bool
  | .nil => true
  | .cons a as => a.noSh && as.noSh
end

mutual
def Stmt.noSh : Stmt → Bool
  | .decl _ _ _ e => e.noSh
  | .asgV _ _ e => e.noSh
  | .asgF _ _ _ e => e.noSh
  | .expr _ e => e.noSh
  | .print _ e => e.noSh
  | .ite _ _ b₁ b₂ => b₁.noSh && b₂.noSh
  | .while _ _ b => b.noSh
  | .borrow _ _ _ _ b => b.noSh
  | .upgrade _ _ _ b₁ b₂ => b₁.noSh && b₂.noSh
  | .bcall _ _ _ _ as b => as.noSh && b.noSh
  | .unpack .. => true

def Block.noSh : Block → Bool
  | .nil => true
  | .cons s ss => s.noSh && ss.noSh
end

def Ret.noSh : Ret → Bool
  | .val e => e.noSh
  | .brw .. => true

/-- Das Programm enthält keinen Ausdruck `share e`. -/
structure NoShare (P : Program) : Prop where
  methods : ∀ k ∈ P.classes, ∀ mt ∈ k.methods, mt.body.noSh = true ∧ mt.retE.noSh = true
  dtors : ∀ k ∈ P.classes, ∀ b, k.dtor = some b → b.noSh = true
  main : P.main.noSh = true

end FCres
