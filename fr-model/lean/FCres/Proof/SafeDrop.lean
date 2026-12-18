import FCres.Proof.Spec

/-!
# Stufe B, Freigeben

`drop`, `destroy`, die Destruktoren, `dropAll` und `dropVars` für einen Treibstoff `n + 1`, aus
den Aussagen für `n`. Ein freigegebener Baum ist abgetrennt: Außerhalb seines Fußabdrucks
ändert sich kein Objekt.
-/

namespace FCres

set_option linter.unusedSectionVars false
variable [Bolt]

open LSet

variable {P : Program}

/-! ## Hilfssätze -/

theorem ObjT.retype {s : St} {l : Loc} {C : CName} {F : LSet} (h : ObjT P s l C F)
    {c : CName} {fs : List (FName × Val)} {k : Option ShSt} (hc : s.cell l = some (.live c fs k))
    {D : CName} (hd : P.sub c D = true) : ObjT P s l D F := by
  cases h with
  | mk hc' _ hn hf hl =>
    rw [hc] at hc'; cases hc'
    exact .mk hc hd hn hf hl

theorem DropOk.frame {s s' : St} {v : Val} {V : LSet} (h : DropOk P s v V)
    (hf : ∀ l, V l → s'.cell l = s.cell l) : DropOk P s' v V := by
  rcases h with h | ⟨t, h⟩
  · exact Or.inl h
  · exact Or.inr ⟨t, h.frame hf⟩

theorem DropOk.lt {s : St} {v : Val} {V : LSet} (h : DropOk P s v V) {l : Loc} (hl : V l) :
    l < s.heap.size := by
  rcases h with ⟨_, rfl⟩ | ⟨t, h⟩
  · exact hl.elim
  · exact h.lt hl

theorem DropList.frame {s s' : St} : ∀ {vs : List Val} {F : LSet}, DropList P s vs F →
    (∀ l, F l → s'.cell l = s.cell l) → DropList P s' vs F
  | _, _, .nil, _ => .nil
  | _, _, .cons hv hl hd, hf =>
    .cons (hv.frame (fun x hx => hf x (Or.inl hx))) (hl.frame (fun x hx => hf x (Or.inr hx))) hd

theorem DropList.lt {s : St} : ∀ {vs : List Val} {F : LSet}, DropList P s vs F →
    ∀ {l : Loc}, F l → l < s.heap.size
  | _, _, .nil, _, h => h.elim
  | _, _, .cons hv hl _, _, h => by
    rcases h with h | h
    · exact hv.lt h
    · exact hl.lt h

theorem DropList.congr {s : St} {vs : List Val} {F F' : LSet} (h : DropList P s vs F)
    (e : ∀ x, F x ↔ F' x) : DropList P s vs F' := by
  rw [← LSet.ext e]; exact h

theorem DropList.append {s : St} : ∀ {vs₁ vs₂ : List Val} {F₁ F₂ : LSet}, DropList P s vs₁ F₁ →
    DropList P s vs₂ F₂ → Disj F₁ F₂ → DropList P s (vs₁ ++ vs₂) (uni F₁ F₂)
  | _, _, _, _, .nil, h₂, _ => h₂.congr (fun x => by simp [uni, emp])
  | _, _, _, _, .cons (V := V) (W := W) hv hl hd, h₂, hd₂ => by
    have h1 := hl.append h₂ (fun x h h' => hd₂ x (Or.inr h) h')
    have h2 := DropList.cons hv h1 (fun x h h' => by
      rcases h' with h' | h'
      · exact hd x h h'
      · exact hd₂ x (Or.inl h) h')
    exact h2.congr (fun x => by simp only [uni]; exact or_assoc.symm)

theorem FT.dropList {s : St} : ∀ {fs : List (FName × Val)} {ts : List (Ty × FName)} {F : LSet},
    FT P s fs ts F → DropList P s (fs.map Prod.snd).reverse F
  | _, _, _, .nil => .nil
  | _, _, _, .cons (F₁ := F₁) (F₂ := F₂) hv hf hd => by
    simp only [List.map_cons, List.reverse_cons]
    have := (FT.dropList hf).append (.cons (Or.inr ⟨_, hv⟩) .nil (disj_emp _)) (fun x h h' => by
      rcases h' with h' | h'
      · exact hd x h' h
      · exact h')
    exact this.congr (fun x => by simp only [uni, emp, or_false]; exact or_comm)

/-- Ein Teil einer `FT`-Liste ab einer Stelle ist wieder freigebbar. -/
theorem FT.dropList_drop {s : St} : ∀ (k : Nat) {fs : List (FName × Val)} {ts : List (Ty × FName)}
    {F : LSet}, FT P s fs ts F → ∃ F', Sub F' F ∧ DropList P s ((fs.drop k).map Prod.snd).reverse F'
  | 0, _, _, _, h => ⟨_, fun _ h => h, by simpa using h.dropList⟩
  | _ + 1, _, _, _, .nil => ⟨emp, fun _ h => h.elim, by simpa using (DropList.nil : DropList P s [] emp)⟩
  | k + 1, _, _, _, .cons _ hf _ => by
    obtain ⟨F', h1, h2⟩ := FT.dropList_drop k hf
    exact ⟨F', fun x h => Or.inr (h1 x h), by simpa using h2⟩

theorem keep_kill {s : St} {l : Loc} {c : CName} {fs : List (FName × Val)} {k : Option ShSt}
    (hc : s.cell l = some (.live c fs k)) : Keep s (s.setCell l .dead) := by
  refine ⟨by simp, fun x c' fs' k' h => ?_, fun x h => ?_⟩
  · by_cases hx : x = l
    · subst hx; left; exact St.cell_setCell_self (St.cell_lt hc)
    · right; exact ⟨fs', k', by rw [St.cell_setCell_ne (Ne.symm hx)]; exact h⟩
  · by_cases hx : x = l
    · subst hx; exact St.cell_setCell_self (St.cell_lt hc)
    · rw [St.cell_setCell_ne (Ne.symm hx)]; exact h

theorem Unch.trans {s₁ s₂ s₃ : St} {F₁ F₂ : LSet} (h₁ : Unch s₁ s₂ F₁) (h₂ : Unch s₂ s₃ F₂)
    (hk : Keep s₁ s₂) (hF : ∀ x, x < s₁.heap.size → F₂ x → F₁ x) : Unch s₁ s₃ F₁ := by
  intro x hx hn
  rw [h₂ x (Nat.lt_of_lt_of_le hx hk.size) (fun h => hn (hF x hx h)), h₁ x hx hn]

theorem Unch.mono {s s' : St} {F F' : LSet} (h : Unch s s' F) (hF : ∀ x, F x → F' x) : Unch s s' F' :=
  fun x hx hn => h x hx (fun h' => hn (hF x h'))

/-! ## Die Fälle -/

section
variable (hWT : WellTyped P) (hNS : NoShare P)
include hWT

omit hWT in
theorem spec_drop_succ {n : Nat} (ih : AllSpec P n) : SpecDrop P (n + 1) := by
  intro s v V hv
  cases v with
  | own l =>
    rcases hv with ⟨h, _⟩ | ⟨t, h⟩
    · exact h.elim
    · cases h with
      | own hO =>
        obtain ⟨c, fs, hc, _⟩ := hO.cell
        simp only [drop, bind, Out.bind, liveCell, hc]
        exact ih.destroy s l _ _ c fs hc hO
  | sh l =>
    rcases hv with ⟨h, _⟩ | ⟨t, h⟩
    · exact h.elim
    · cases h
  | int k => exact ⟨Keep.refl _, fun _ _ _ => rfl⟩
  | ref l => exact ⟨Keep.refl _, fun _ _ _ => rfl⟩
  | bot => exact ⟨Keep.refl _, fun _ _ _ => rfl⟩
  | wk l => exact ⟨Keep.refl _, fun _ _ _ => rfl⟩

theorem spec_destroy_succ {n : Nat} (ih : AllSpec P n) : SpecDestroy P (n + 1) := by
  intro s l C F c fs hc hO
  have hT := hWT.table
  obtain ⟨c', fs', hc', hsub⟩ := hO.cell
  rw [hc] at hc'; cases hc'
  have hOc : ObjT P s l c F := hO.retype hc (Program.sub_refl hT (Program.sub_known hT hsub).1)
  simp only [destroy, Out.bind_def]
  refine Out.Safe.seqB (ih.dtors s l c fs F (P.dtors c) hc hOc (fun b hb => Program.dtor_found hb)) ?_
  rintro s₁ ⟨hk₁, hu₁, F₁, hO₁, hF₁⟩
  cases hO₁ with
  | @mk _ c₁ fs₁ _ F₁' hc₁ hs₁ hn₁ hf₁ hl₁ =>
  -- die Klasse bleibt
  have hcls : c₁ = c := by
    rcases hk₁.live l c fs none hc with h | ⟨fs'', k'', h⟩
    · rw [hc₁] at h; cases h
    · rw [hc₁] at h; cases h; rfl
  subst hcls
  simp only [liveCell, hc₁, Out.bind]
  refine Out.Safe.seqB (ih.dropAll s₁ _ F₁' hf₁.dropList) ?_
  rintro s₂ ⟨hk₂, hu₂⟩
  have hc₂ : s₂.cell l = s₁.cell l := hu₂ l (St.cell_lt hc₁) hl₁
  simp only [hc₂, hc₁, Out.bind]
  refine ⟨hk₁.trans (hk₂.trans (keep_kill (hc₂.trans hc₁))), ?_⟩
  intro x hx hn
  have hxl : x ≠ l := by rintro rfl; exact hn hO.mem
  rw [St.cell_setCell_ne (Ne.symm hxl)]
  have hx1 : ¬ F₁' x := fun h => by
    rcases hF₁ x (Or.inr h) with h | h
    · exact hn h
    · omega
  rw [hu₂ x (Nat.lt_of_lt_of_le hx hk₁.size) hx1, hu₁ x hx hn]

/-- Der Rahmen eines Destruktors: `this : mut C` auf ein Objekt mit Baum. -/
theorem frameOk_dtor {s : St} {l : Loc} {k : CName} {F : LSet} (hO : ObjT P s l k F) :
    FrameOk P [(thisVar, .mutb k, true)] [] s [(thisVar, .ref l)] (fun _ => none) := by
  have hE : ∀ x, Env.get [(thisVar, .ref l)] x = if x = thisVar then some (.ref l) else none := by
    intro x
    by_cases h : x = thisVar
    · subst h; simp [Env.get]
    · have : (thisVar == x) = false := by simp; exact Ne.symm h
      simp [Env.get, List.find?, this, h]
  have hΓ : ∀ x, Ctx.get [(thisVar, .mutb k, true)] x =
      if x = thisVar then some (.mutb k, true) else none := by
    intro x
    rw [Ctx.get_cons, Ctx.get_nil]
    by_cases h : x = thisVar
    · subst h; simp
    · simp [Ne.symm h, h]
  refine ⟨by simp, ?_, ?_, ?_, ?_, ?_, ?_, ?_, ?_, ?_⟩
  · intro x t z hx
    rw [hΓ] at hx
    split at hx
    · cases hx; subst_vars
      exact ⟨rfl, l, by rw [hE]; simp, ⟨F, hO⟩⟩
    · cases hx
  · intro x v hx hv
    rw [hΓ] at hx; rw [hE] at hv
    split at hv
    · simp_all
    · cases hv
  · intro x e h; simp at h
  · refine ⟨(fun y i a h => by simp at h), (fun y i a h => by simp at h),
      (fun y y' i a a' h => by simp at h), (fun j q h => by simp at h), (fun j κ q h => by simp at h),
      (fun i j _ _ _ _ _ h => by simp at h)⟩
  · intro y i a h; simp at h
  · intro j κ q h; simp at h
  · intro y y' _ x ⟨C, z, l', h, _⟩
    rw [hΓ] at h; split at h <;> cases h
  · intro y b x ⟨C, z, l', h, _⟩
    rw [hΓ] at h; split at h <;> cases h
  · intro b b' hne x ⟨C, l₁, h1, _⟩ h2
    have hb : b = thisVar := by
      rw [hΓ] at h1; split at h1
      · assumption
      · cases h1
    have hb' : b' = thisVar := by
      rcases h2 with ⟨C', l₂, h2, _⟩ | ⟨C', l₂, h2, _⟩ <;> rw [hΓ] at h2 <;> split at h2 <;>
        first | assumption | cases h2
    exact hne (hb.trans hb'.symm)

theorem spec_dtors_succ (hNS : NoShare P) {n : Nat} (ih : AllSpec P n) : SpecDtors P (n + 1) := by
  have hT := hWT.table
  intro s l c fs F bs hc hO hbs
  cases bs with
  | nil =>
    exact ⟨Keep.refl _, fun _ _ _ => rfl, F, hO, fun x h => Or.inl h⟩
  | cons b bs =>
    obtain ⟨k, hk, hkd⟩ := hbs b (List.mem_cons_self ..)
    have hkc : k ∈ P.classes := Program.chain_mem_classes hT hk
    obtain ⟨Γd, hbt⟩ := (hWT.classes k hkc).dtor b hkd
    have hsub : P.sub c k.name = true := Program.sub_of_chain hk
    have hOk : ObjT P s l k.name F := hO.retype hc hsub
    have hfr := frameOk_dtor hWT hOk
    simp only [runDtors, Out.bind_def]
    refine Out.Safe.seqB (ih.b _ _ b Γd s _ _ hbt (hNS.dtors k hkc b hkd) hfr) ?_
    rintro ⟨s₁, E₁⟩ hst
    obtain ⟨hfr₁, hu₁, hin₁, hk₁, _, henv⟩ := hst
    -- `this` hat weiter einen Baum
    have hthis : Ctx.get (Ctx.restrict [(thisVar, .mutb k.name, true)] Γd) thisVar =
        some (.mutb k.name, true) := by
      have := (BlockTy.ext hbt).brw thisVar .mut k.name (by simp [Ctx.get_cons_self, brw])
      rw [Ctx.get_restrict, Ctx.get_cons_self]
      simp [Ctx.avail_of_get this]
    have hv := hfr₁.vars thisVar _ _ hthis
    obtain ⟨_, l', hl', hO₁⟩ := hv
    have he := henv thisVar .mut k.name (by simp [Ctx.get_cons_self, brw])
    rw [he] at hl'
    simp [Env.get] at hl'
    subst hl'
    obtain ⟨F₁, hO₁⟩ := hO₁
    obtain ⟨c₁, fs₁, hc₁, _⟩ := hO₁.cell
    have hcls : c₁ = c := by
      rcases hk₁.live l c fs none hc with h | ⟨fs'', k'', h⟩
      · rw [hc₁] at h; cases h
      · rw [hc₁] at h; cases h; rfl
    subst hcls
    have hO₁' : ObjT P s₁ l c₁ F₁ := hO₁.retype hc₁ (Program.sub_refl hT (Program.sub_known hT hsub).1)
    -- der Bereich von `this` ist `F`
    have hres : ∀ x, Res [(thisVar, .mutb k.name, true)] s [(thisVar, .ref l)] (fun _ => none) x →
        F x := by
      rintro x (⟨y, C, z, l₀, h1, _⟩ | ⟨b', C, l₀, h1, _, h3, h4⟩)
      · rw [Ctx.get_cons, Ctx.get_nil] at h1; split at h1 <;> cases h1
      · rw [Ctx.get_cons, Ctx.get_nil] at h1
        split at h1
        · rename_i hb; subst hb
          simp [Env.get] at h3; subst h3
          exact (hO.foot x).mpr h4
        · cases h1
    have hres₁ : ∀ x, F₁ x → Res (Ctx.restrict [(thisVar, .mutb k.name, true)] Γd) s₁ E₁
        (fun _ => none) x := by
      intro x hx
      right
      refine ⟨thisVar, k.name, l, hthis, rfl, ?_, (hO₁.foot x).mp hx⟩
      rw [he]; simp [Env.get]
    refine (ih.dtors s₁ l c₁ fs₁ F₁ bs hc₁ hO₁' (fun b' hb' => hbs b' (List.mem_cons_of_mem _ hb'))).mono ?_
    rintro s₂ ⟨hk₂, hu₂, F₂, hO₂, hF₂⟩
    refine ⟨hk₁.trans hk₂, ?_, F₂, hO₂, ?_⟩
    · refine Unch.trans (hu₁.mono (fun x h => hres x h.1)) hu₂ hk₁ ?_
      intro x hx h
      rcases hin₁ x (Or.inl (hres₁ x h)) with h' | h'
      · exact hres x h'
      · omega
    · intro x hx
      rcases hF₂ x hx with h | h
      · rcases hin₁ x (Or.inl (hres₁ x h)) with h' | h'
        · exact Or.inl (hres x h')
        · exact Or.inr h'
      · exact Or.inr (Nat.le_trans hk₁.size h)

omit hWT in
theorem spec_dropAll_succ {n : Nat} (ih : AllSpec P n) : SpecDropAll P (n + 1) := by
  intro s vs F hl
  cases hl with
  | nil => exact ⟨Keep.refl _, fun _ _ _ => rfl⟩
  | @cons v vs V W hv hw hd =>
    simp only [dropAll, Out.bind_def]
    refine Out.Safe.seqB (ih.drop s v V hv) ?_
    rintro s₁ ⟨hk₁, hu₁⟩
    have hw₁ : DropList P s₁ vs W := hw.frame (fun x hx => hu₁ x (hw.lt hx) (fun h => hd x h hx))
    refine (ih.dropAll s₁ vs W hw₁).mono ?_
    rintro s₂ ⟨hk₂, hu₂⟩
    refine ⟨hk₁.trans hk₂, ?_⟩
    intro x hx hn
    rw [hu₂ x (Nat.lt_of_lt_of_le hx hk₁.size) (fun h => hn (Or.inr h)),
      hu₁ x hx (fun h => hn (Or.inl h))]

omit hWT in
theorem spec_dropVars_succ {n : Nat} (ih : AllSpec P n) : SpecDropVars P (n + 1) := by
  intro s E xs VF hv hd
  cases xs with
  | nil =>
    exact ⟨Keep.refl _, fun _ _ _ => rfl, fun y => by simp⟩
  | cons x xs =>
    simp only [dropVars, Out.bind_def]
    refine Out.Safe.seqB (ih.drop s _ (VF x) (hv x (List.mem_cons_self ..))) ?_
    rintro s₁ ⟨hk₁, hu₁⟩
    let VF' : Var → LSet := fun y => if y = x then emp else VF y
    have hv' : ∀ y ∈ xs, DropOk P s₁ (((E.set x .bot).get y).getD .bot) (VF' y) := by
      intro y hy
      by_cases hyx : y = x
      · subst hyx
        simp only [VF', if_true, Env.get_set_self, Option.getD_some]
        exact Or.inl ⟨trivial, rfl⟩
      · simp only [VF', hyx, if_false, Env.get_set_ne _ _ hyx]
        have h1 := hv y (List.mem_cons_of_mem _ hy)
        exact h1.frame (fun l hl => hu₁ l (h1.lt hl)
          (fun h => hd x (List.mem_cons_self ..) y (List.mem_cons_of_mem _ hy) (Ne.symm hyx) l h hl))
    have hd' : ∀ a ∈ xs, ∀ b ∈ xs, a ≠ b → Disj (VF' a) (VF' b) := by
      intro a ha b hb hab
      simp only [VF']
      split
      · exact fun _ h _ => h
      · split
        · exact disj_emp _
        · exact hd a (List.mem_cons_of_mem _ ha) b (List.mem_cons_of_mem _ hb) hab
    refine (ih.dropVars s₁ (E.set x .bot) xs VF' hv' hd').mono ?_
    rintro ⟨s₂, E₂⟩ ⟨hk₂, hu₂, hE₂⟩
    refine ⟨hk₁.trans hk₂, ?_, ?_⟩
    · intro z hz hn
      rw [hu₂ z (Nat.lt_of_lt_of_le hz hk₁.size) ?_, hu₁ z hz (fun h => hn ⟨x, List.mem_cons_self .., h⟩)]
      rintro ⟨y, hy, h⟩
      simp only [VF'] at h
      split at h
      · exact h.elim
      · exact hn ⟨y, List.mem_cons_of_mem _ hy, h⟩
    · intro y
      rw [hE₂ y]
      by_cases hy : y ∈ xs
      · simp [hy]
      · simp only [hy, if_false, List.mem_cons]
        by_cases hyx : y = x
        · subst hyx; simp [Env.get_set_self]
        · simp [hyx, Env.get_set_ne _ _ hyx]

end

end FCres
