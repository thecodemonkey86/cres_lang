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
    (hf : ∀ l, V l → Sim (s'.cell l) (s.cell l)) (hk : Keep s s') : DropOk P s' v V := by
  rcases h with h | ⟨t, h⟩
  · exact Or.inl h
  · exact Or.inr ⟨t, h.frame hf hk⟩

theorem DropOk.lt {s : St} {v : Val} {V : LSet} (h : DropOk P s v V) {l : Loc} (hl : V l) :
    l < s.heap.size := by
  rcases h with ⟨_, rfl⟩ | ⟨t, h⟩
  · exact hl.elim
  · exact h.lt hl

theorem DropList.frame {s s' : St} : ∀ {vs : List Val} {F : LSet}, DropList P s vs F →
    (∀ l, F l → Sim (s'.cell l) (s.cell l)) → Keep s s' → DropList P s' vs F
  | _, _, .nil, _, _ => .nil
  | _, _, .cons hv hl hd, hf, hk =>
    .cons (hv.frame (fun x hx => hf x (Or.inl hx)) hk) (hl.frame (fun x hx => hf x (Or.inr hx)) hk) hd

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

theorem Unch.mono {s s' : St} {F F' : LSet} (h : Unch s s' F) (hF : ∀ x, F x → F' x) : Unch s s' F' :=
  fun x hx hn => h x hx (fun h' => hn (hF x h'))

theorem Unch.of_sim {s s' : St} {F : LSet} (h : ∀ x, Sim (s'.cell x) (s.cell x)) : Unch s s' F :=
  fun x _ _ => h x

/-- Zwei Freigaben nacheinander. -/
theorem DPost.trans {s : St} {Z : Loc → Bool} {T : Loc → Nat} {H : List Held} (hH : HeapOk P s Z T H)
    {X₁ X₂ : Loc → Nat} {A B C : LSet} {s₁ s₂ : St}
    (h₁ : DPost P s Z X₁ H A s₁) (h₂ : DPost P s₁ Z X₂ H B s₂) (hAR : Disj A (Regs s Z))
    (hA : ∀ x, A x → C x) (hB : ∀ x, x < s.heap.size → B x → C x ∨ Free s Z H x) :
    DPost P s Z X₂ H C s₂ := by
  have hfree := Free.back hH h₁.heap h₁.unch hAR h₁.keep h₁.regs
  refine ⟨h₁.keep.trans h₂.keep, ?_, h₂.heap, ?_⟩
  · intro x hx hn
    refine Sim.trans (h₂.unch x (Nat.lt_of_lt_of_le hx h₁.keep.size) ?_) (h₁.unch x hx ?_)
    · rintro (h | h)
      · exact hn (hB x hx h)
      · rcases hfree x h with h | h | h
        · exact hn (Or.inr h)
        · exact hn (Or.inl (hA x h))
        · omega
    · rintro (h | h)
      · exact hn (Or.inl (hA x h))
      · exact hn (Or.inr h)
  · intro x hx
    rcases h₂.regs x hx with h | h | h
    · rcases h₁.regs x h with h | h | h
      · exact Or.inl h
      · exact Or.inr (Or.inl (hA x h))
      · exact Or.inr (Or.inr h)
    · by_cases hlt : x < s.heap.size
      · rcases hB x hlt h with h | h
        · exact Or.inr (Or.inl h)
        · exact Or.inl h.regs
      · exact Or.inr (Or.inr (Nat.le_of_not_lt hlt))
    · exact Or.inr (Or.inr (Nat.le_trans h₁.keep.size h))

theorem DPost.refl {s : St} {Z : Loc → Bool} {X : Loc → Nat} {H : List Held} (hH : HeapOk P s Z X H)
    (V : LSet) : DPost P s Z X H V s :=
  ⟨Keep.refl s, Unch.of_sim (fun _ => Sim.refl _), hH, fun _ h => Or.inl h⟩

/-- Ein Wert ohne `sh` zählt nicht. -/
theorem shc_own (l m : Loc) : shc m (.own l) = 0 := rfl

/-- Keine `sh`-Werte in der Umgebung. -/
theorem cntE_zero {E : Env} (hnd : (E.map Prod.fst).Nodup)
    (h : ∀ x v, E.get x = some v → ∀ m, v ≠ .sh m) (l : Loc) : cntE E l = 0 := by
  unfold cntE
  induction E with
  | nil => rfl
  | cons e E ih =>
    obtain ⟨y, u⟩ := e
    simp only [List.map_cons, List.nodup_cons] at hnd
    simp only [List.map_cons, lcnt]
    have hu : shc l u = 0 := by
      have := h y u (by simp [Env.get])
      exact shc_of_not_sh this l
    have ht : lcnt l (E.map Prod.snd) = 0 := by
      refine ih hnd.2 (fun x v hx => h x v ?_)
      by_cases hxy : x = y
      · subst hxy
        exfalso
        apply hnd.1
        unfold Env.get at hx
        obtain ⟨e, he, _⟩ := Option.map_eq_some_iff.mp hx
        have := List.find?_some he
        simp at this
        rw [← this]
        exact List.mem_map.mpr ⟨e, List.mem_of_find?_eq_some he, rfl⟩
      · have : (y == x) = false := by simp; exact Ne.symm hxy
        have hg : Env.get ((y, u) :: E) x = Env.get E x := by simp [Env.get, this]
        exact hg ▸ hx
    omega

/-- Ohne `shared`-Variablen hält die Umgebung keinen `sh`-Wert. -/
theorem FrameOk.no_sh_of {Γ : Ctx} {L : Loans} {s : St} {E : Env} {G : Ghost} (hF : FrameOk P Γ L s E G)
    (hΓ : ∀ x t z, Γ.get x = some (t, z) → ∀ C, t ≠ .shared C) :
    ∀ x v, E.get x = some v → ∀ m, v ≠ .sh m := by
  intro x v hx m hv
  subst hv
  cases hg : Γ.get x with
  | none => exact hF.stale x _ hg hx
  | some tz =>
    obtain ⟨t, z⟩ := tz
    have hv := hF.vars x t z hg
    cases t with
    | int =>
      obtain ⟨v, h1, h2⟩ := hv; rw [hx] at h1; cases h1
      rcases h2 with ⟨h, _⟩ | ⟨n, h⟩ <;> cases h
    | own C =>
      obtain ⟨v, h1, h2⟩ := hv; rw [hx] at h1; cases h1
      rcases h2 with ⟨h, _⟩ | ⟨l, F, h, _⟩ <;> cases h
    | ref C =>
      obtain ⟨_, l, h1, _⟩ := hv; rw [hx] at h1; cases h1
    | mutb C =>
      obtain ⟨_, l, h1, _⟩ := hv; rw [hx] at h1; cases h1
    | shared C => exact hΓ x _ z hg C rfl
    | weak C =>
      obtain ⟨v, h1, h2⟩ := hv; rw [hx] at h1; cases h1
      rcases h2 with ⟨h, _⟩ | ⟨l, h, _⟩ <;> cases h

/-- Der Rahmen eines Destruktors: `this` liegt außerhalb aller Bereiche. -/
theorem frameC_dtor {s : St} {l : Loc} {k : CName} {F : LSet} {Z : Loc → Bool} {X : Loc → Nat}
    {H : List Held} (hO : ObjT P s l k F) (hFF : Disj F (Foreign s Z)) (hpin : Pinned H X) :
    FrameC [(thisVar, .mutb k, true)] [] s [(thisVar, .ref l)] (fun _ => none) ⟨Z, X, H, fun _ => False⟩ := by
  refine ⟨by simp, fun y C z l' h _ => ?_, fun y κ C z lb _ h hE => ?_, hpin,
    fun y κ C z lb _ h hE _ => ?_⟩
  · rw [Ctx.get_cons, Ctx.get_nil] at h; split at h <;> cases h
  rotate_left
  · rw [Ctx.get_cons, Ctx.get_nil] at h
    split at h
    · rename_i hy; subst hy
      simp [Env.get] at hE; subst hE
      intro x hx h'; exact hFF x ((hO.foot x).mpr hx) h'
    · cases h
  · rw [Ctx.get_cons, Ctx.get_nil] at h
    split at h
    · rename_i hy; subst hy
      simp [Env.get] at hE; subst hE
      left; intro x hx h'; exact hFF x ((hO.foot x).mpr hx) h'
    · cases h

/-! ## Die Fälle -/

section
variable (hWT : WellTyped P) (hNS : Bolt.allowed ∨ NoShare P)
include hWT

omit hWT in
theorem spec_drop_succ {n : Nat} (ih : AllSpec P n) : SpecDrop P (n + 1) := by
  intro s v V Z X H hv hVF hH hpin
  cases v with
  | own l =>
    rcases hv with ⟨h, _⟩ | ⟨t, h⟩
    · exact h.elim
    · cases h with
      | own hO hu =>
        obtain ⟨c, fs, hc, _⟩ := hO.cellN hu
        simp only [drop, bind, Out.bind, liveCell, hc]
        have hH' : HeapOk P s Z X H := hH.congr_T (fun l => by simp [shc_own])
        exact (ih.destroy s l _ _ c fs none Z X H hc (fun e h => by cases h) hO hVF hH' hpin).mono
          (fun _ h => h.1)
  | sh l =>
    have hV : V = emp := by
      rcases hv with ⟨h, _⟩ | ⟨t, h⟩
      · exact h.elim
      · cases h; rfl
    subst hV
    have hpos : 0 < cnt s Z l + (X l + shc l (.sh l)) := by simp [shc]; omega
    obtain ⟨hZl, c, fs, rc, b, hc, hle⟩ := hH.count l hpos
    simp only [shc_sh_self] at hle
    obtain ⟨r, rfl⟩ : ∃ r, rc = r + 1 := ⟨rc - 1, by omega⟩
    simp only [drop, bind, Out.bind, liveCell, hc]
    have hlt := St.cell_lt hc
    obtain ⟨s', hs'⟩ : ∃ s', s' = s.setCell l (.live c fs (some ⟨r, b⟩)) := ⟨_, rfl⟩
    rw [← hs']
    have hH' : HeapOk P s' Z X H := by
      rw [hs']
      refine hH.setRc hc hZl (fun m hm => by simp [shc_sh_ne (Ne.symm hm)]) (by omega) (fun _ => by omega)
        (fun h hh e => ?_)
      have := hpin h hh; rw [e] at this; omega
    have hsim : ∀ x, Sim (s'.cell x) (s.cell x) := by
      intro x; rw [hs']
      by_cases e : x = l
      · subst e; rw [St.cell_setCell_self hlt, hc]; exact Sim.setSh
      · rw [St.cell_setCell_ne (Ne.symm e)]; exact Sim.refl _
    have hkeep : Keep s s' := by
      rw [hs']; exact Keep.setLive hc (fun e he => by cases he; exact ⟨_, rfl, fun h => by simp at h⟩)
    have hfoot := foot_allSim hsim
    have hact : ∀ m, Active s' Z m → Active s Z m := by
      rintro m ⟨hz, c', fs', r', b', hm⟩
      refine ⟨hz, ?_⟩
      by_cases e : m = l
      · subst e; exact ⟨c, fs, r, b, hc⟩
      · rw [hs', St.cell_setCell_ne (Ne.symm e)] at hm; exact ⟨c', fs', r', b', hm⟩
    have hregs : ∀ x, Regs s' Z x → Regs s Z x := by
      rintro x ⟨m, ha, hx⟩; exact ⟨m, hact m ha, by rw [← hfoot]; exact hx⟩
    have hfree : ∀ x, Free s' Z H x → Free s Z H x := by
      rintro x ⟨m, ha, hun, hx⟩; exact ⟨m, hact m ha, hun, by rw [← hfoot]; exact hx⟩
    by_cases hr : r = 0
    · subst hr
      simp only [ite_true]
      have hla : Active s Z l := ⟨hZl, c, fs, 0, b, hc⟩
      obtain ⟨c', fs', k', F, hc', hO⟩ := hH.tree l hla
      rw [hc] at hc'; cases hc'
      have hO' : ObjT P s' l c F := hO.frame (fun x _ => hsim x) hkeep
      have hFe : ∀ x, F x ↔ Foot s l x := hO.foot
      -- der Bereich von `l` ist ungesperrt
      have hunl : ∀ κ, (l, κ) ∉ H := fun κ hκ => by have := hpin _ hκ; simp at this; omega
      have hFfree : ∀ x, F x → Free s Z H x := fun x hx => ⟨l, hla, hunl, (hFe x).mp hx⟩
      have hFF : Disj F (Foreign s' Z) := by
        rintro x hx (⟨m, ha, hxm⟩ | hz)
        · have hml : m ≠ l := by
            rintro rfl; obtain ⟨_, _, _, r', _, hm⟩ := ha
            rw [hs', St.cell_setCell_self hlt] at hm; cases hm
          rw [hfoot] at hxm
          exact hH.disj m l hml (hact m ha) hla x hxm ((hFe x).mp hx)
        · exact (hH.zomb x hz).2 ⟨l, hla, (hFe x).mp hx⟩
      refine (ih.destroy s' l c F c fs (some ⟨0, b⟩) Z X H (by rw [hs']; exact St.cell_setCell_self hlt)
        (fun e h => by cases h; rfl) hO' hFF hH' hpin).mono ?_
      rintro s₂ ⟨hD, _⟩
      refine ⟨hkeep.trans hD.keep, ?_, hD.heap, ?_⟩
      · intro x hx hn
        refine Sim.trans (hD.unch x (by rw [hs']; simpa using hx) ?_) (hsim x)
        rintro (h | h)
        · exact hn (Or.inr (hFfree x h))
        · exact hn (Or.inr (hfree x h))
      · intro x hx
        rcases hD.regs x hx with h | h | h
        · exact Or.inl (hregs x h)
        · exact Or.inl (hFfree x h).regs
        · right; right; rw [hs'] at h; simpa using h
    · simp only [hr, ite_false]
      exact ⟨hkeep, Unch.of_sim hsim, hH', fun x h => Or.inl (hregs x h)⟩
  | int k =>
    exact DPost.refl (hH.congr_T (fun l => by simp [shc])) V
  | ref l =>
    exact DPost.refl (hH.congr_T (fun l => by simp [shc])) V
  | bot =>
    exact DPost.refl (hH.congr_T (fun l => by simp [shc])) V
  | wk l =>
    exact DPost.refl (hH.congr_T (fun l => by simp [shc])) V

theorem spec_destroy_succ {n : Nat} (ih : AllSpec P n) : SpecDestroy P (n + 1) := by
  intro s l C F c fs k Z X H hc hk0 hO hFF hH hpin
  have hT := hWT.table
  obtain ⟨c', fs', k', hc', hsub⟩ := hO.cell
  rw [hc] at hc'; cases hc'
  have hOc : ObjT P s l c F := hO.retype hc (Program.sub_refl hT (Program.sub_known hT hsub).1)
  have hAR : Disj F (Regs s Z) := fun y hy h => hFF y hy (Or.inl h)
  simp only [destroy, Out.bind_def]
  refine Out.Safe.seqB (ih.dtors s l c fs k F (P.dtors c) Z X H hc hk0 hOc hFF hH hpin
    (fun b hb => Program.dtor_found hb)) ?_
  rintro s₁ ⟨hD₁, c₁, fs₁, k₁, F₁, hc₁, hk₁, hO₁, hF₁, hFF₁⟩
  cases hO₁ with
  | @mk _ c₂ fs₂ k₂ _ F₁' hc₂ hs₁ hn₁ hf₁ hl₁ =>
  rw [hc₁] at hc₂; cases hc₂
  have hZl : Z l = false := by
    cases hz : Z l
    · rfl
    · exact (hFF l hO.mem (Or.inr hz)).elim
  have hlR : ¬ Regs s₁ Z l := fun h => hFF₁ l (ObjT.mk hc₁ hs₁ hn₁ hf₁ hl₁).mem (Or.inl h)
  simp only [liveCell, hc₁, Out.bind]
  have hH₂ := hD₁.heap.zombAdd hc₁ hk₁ hZl hlR
  obtain ⟨Z', hZ'⟩ : ∃ Z' : Loc → Bool, Z' = fun i => Z i || i == l := ⟨_, rfl⟩
  rw [← hZ'] at hH₂
  have hRegsZ' : ∀ x, Regs s₁ Z' x → Regs s₁ Z x := by
    rintro x ⟨m, ⟨hz, h⟩, hx⟩
    exact ⟨m, ⟨by rw [hZ'] at hz; simp at hz; exact hz.1, h⟩, hx⟩
  have hF₁'F₁ : ∀ x, F₁' x → ins l F₁' x := fun x hx => Or.inr hx
  have hFF' : Disj F₁' (Foreign s₁ Z') := by
    rintro x hx (h | hz)
    · exact hFF₁ x (hF₁'F₁ x hx) (Or.inl (hRegsZ' x h))
    · rw [hZ'] at hz
      simp at hz
      rcases hz with hz | rfl
      · exact hFF₁ x (hF₁'F₁ x hx) (Or.inr hz)
      · exact hl₁ hx
  refine Out.Safe.seqB (ih.dropAll s₁ _ F₁' Z' X H hf₁.dropList hFF' hH₂ hpin) ?_
  rintro s₂ hD₂
  -- `l` bleibt bis zum Schluss
  have hl₂ : Sim (s₂.cell l) (s₁.cell l) := by
    refine hD₂.unch l (St.cell_lt hc₁) ?_
    rintro (h | ⟨m, ha, _, hm⟩)
    · exact hl₁ h
    · exact hlR (hRegsZ' l ⟨m, ha, hm⟩)
  rw [hc₁] at hl₂
  obtain ⟨k₃, hc₃, _⟩ := Sim.lv hl₂
  simp only [hc₃]
  have hlt₃ := St.cell_lt hc₃
  have hH₂' := hD₂.heap
  rw [hZ'] at hH₂'
  have hH₃ : HeapOk P (s₂.setCell l .dead) Z X H := hH₂'.kill hZl ⟨_, _, _, hc₃⟩
  have hfree₁ := Free.back hH hD₁.heap hD₁.unch hAR hD₁.keep hD₁.regs
  refine ⟨⟨hD₁.keep.trans (hD₂.keep.trans (keep_kill hc₃)), ?_, hH₃, ?_⟩,
    St.cell_setCell_self hlt₃⟩
  · intro x hx hn
    have hxl : x ≠ l := by rintro rfl; exact hn (Or.inl hO.mem)
    rw [St.cell_setCell_ne (Ne.symm hxl)]
    refine Sim.trans (hD₂.unch x (Nat.lt_of_lt_of_le hx hD₁.keep.size) ?_) (hD₁.unch x hx hn)
    rintro (h | ⟨m, ha, hun, hm⟩)
    · rcases hF₁ x (hF₁'F₁ x h) with h | h | h
      · exact hn (Or.inl h)
      · exact hn (Or.inr h)
      · omega
    · have hm' : Free s₁ Z H x :=
        ⟨m, ⟨by have := ha.1; rw [hZ'] at this; simp at this; exact this.1, ha.2⟩, hun, hm⟩
      rcases hfree₁ x hm' with h | h | h
      · exact hn (Or.inr h)
      · exact hn (Or.inl h)
      · omega
  · intro x hx
    have h₂ := hH₂'.regs_kill ⟨_, _, _, hc₃⟩ hx
    rw [← hZ'] at h₂
    rcases hD₂.regs x h₂ with h | h | h
    · rcases hD₁.regs x (hRegsZ' x h) with h | h | h
      · exact Or.inl h
      · exact Or.inr (Or.inl h)
      · exact Or.inr (Or.inr h)
    · rcases hF₁ x (hF₁'F₁ x h) with h | h | h
      · exact Or.inr (Or.inl h)
      · exact Or.inl h.regs
      · exact Or.inr (Or.inr h)
    · exact Or.inr (Or.inr (Nat.le_trans hD₁.keep.size h))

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

include hNS in
theorem spec_dtors_succ {n : Nat} (ih : AllSpec P n) : SpecDtors P (n + 1) := by
  have hT := hWT.table
  intro s l c fs k F bs Z X H hc hk0 hO hFF hH hpin hbs
  cases bs with
  | nil =>
    exact ⟨DPost.refl hH F, c, fs, k, F, hc, hk0, hO, fun x h => Or.inl h, hFF⟩
  | cons b bs =>
    obtain ⟨kd, hk, hkd⟩ := hbs b (List.mem_cons_self ..)
    have hkc : kd ∈ P.classes := Program.chain_mem_classes hT hk
    obtain ⟨Γd, hbt⟩ := (hWT.classes kd hkc).dtor b hkd
    have hsub : P.sub c kd.name = true := Program.sub_of_chain hk
    have hOk : ObjT P s l kd.name F := hO.retype hc hsub
    have hfr := frameOk_dtor hWT hOk
    have hAR : Disj F (Regs s Z) := fun y hy h => hFF y hy (Or.inl h)
    have hfc : FrameC [(thisVar, .mutb kd.name, true)] [] s [(thisVar, .ref l)] (fun _ => none)
        ⟨Z, X, H, fun _ => False⟩ := frameC_dtor hOk (by intro x hx h; exact hFF x hx h) hpin
    have hhc : HeapC P [] s [(thisVar, .ref l)] ⟨Z, X, H, fun _ => False⟩ (fun _ => 0) :=
      hH.congr_T (fun m => by simp [cntE, lcnt, shc])
    have hsh : ShOkE b.noSh := hNS.elim Or.inl (fun h => Or.inr (h.dtors kd hkc b hkd))
    simp only [runDtors, Out.bind_def]
    refine Out.Safe.seqB (ih.b _ _ b Γd s _ _ ⟨Z, X, H, fun _ => False⟩ hbt hsh hfr hfc hhc) ?_
    rintro ⟨s₁, E₁⟩ ⟨hst, hhc₁⟩
    -- `this` hat weiter einen Baum
    have hthis : Ctx.get (Ctx.restrict [(thisVar, .mutb kd.name, true)] Γd) thisVar =
        some (.mutb kd.name, true) := by
      have := (BlockTy.ext hbt).brw thisVar .mut kd.name (by simp [Ctx.get_cons_self, brw])
      rw [Ctx.get_restrict, Ctx.get_cons_self]
      simp [Ctx.avail_of_get this]
    have hv := hst.frame.vars thisVar _ _ hthis
    obtain ⟨_, l', hl', hO₁⟩ := hv
    have he := hst.envB thisVar .mut kd.name (by simp [Ctx.get_cons_self, brw])
    rw [he] at hl'
    simp [Env.get] at hl'
    subst hl'
    obtain ⟨F₁, hO₁⟩ := hO₁
    obtain ⟨c₁, fs₁, k₁, hc₁, _⟩ := hO₁.cell
    have hcls : c₁ = c := by
      rcases hst.keep.live l c fs k hc with h | ⟨fs'', k'', h⟩
      · rw [hc₁] at h; cases h
      · rw [hc₁] at h; cases h; rfl
    subst hcls
    have hO₁' : ObjT P s₁ l c₁ F₁ := hO₁.retype hc₁ (Program.sub_refl hT (Program.sub_known hT hsub).1)
    -- der Zähler bleibt 0, ein `own`-Objekt bleibt ohne Zähler
    have hk₁ : ∀ e, k₁ = some e → e.rc = 0 := by
      intro e he; subst he
      cases k with
      | none =>
        have hu := hst.bk thisVar .mut kd.name l rfl (by simp [Ctx.get_cons_self, brw])
          (by simp [Env.get]) (Unsh.of_cell hc)
        exact absurd (hu _ _ _ hc₁) (by simp)
      | some e₀ =>
        have h0 := hk0 e₀ rfl
        obtain ⟨rc₀, b₀⟩ := e₀
        simp only at h0; subst h0
        rcases hst.keep.z0 l c₁ fs b₀ hc with h | ⟨fs'', b', h⟩
        · rw [hc₁] at h; cases h
        · rw [hc₁] at h; cases h; rfl
    -- der Bereich von `this` ist `F`
    have hres : ∀ x, Res [(thisVar, .mutb kd.name, true)] s [(thisVar, .ref l)] (fun _ => none) x →
        F x := by
      rintro x (⟨y, C, z, l₀, h1, _⟩ | ⟨b', C, l₀, h1, _, h3, h4⟩)
      · rw [Ctx.get_cons, Ctx.get_nil] at h1; split at h1 <;> cases h1
      · rw [Ctx.get_cons, Ctx.get_nil] at h1
        split at h1
        · rename_i hb; subst hb
          simp [Env.get] at h3; subst h3
          exact (hO.foot x).mpr h4
        · cases h1
    have hres₁ : ∀ x, F₁ x → Res (Ctx.restrict [(thisVar, .mutb kd.name, true)] Γd) s₁ E₁
        (fun _ => none) x := by
      intro x hx
      right
      refine ⟨thisVar, kd.name, l, hthis, rfl, ?_, (hO₁.foot x).mp hx⟩
      rw [he]; simp [Env.get]
    have hH₁ : HeapOk P s₁ Z X H := by
      have h0 := cntE_zero hst.frameC.envNd (hst.frame.no_sh_of (fun x t z hx C ht => by
        rw [Ctx.get_restrict] at hx
        rw [Ctx.get_cons, Ctx.get_nil] at hx
        split at hx
        · simp at hx; rw [← hx.1] at ht; cases ht
        · cases hx))
      exact hhc₁.congr_T (fun m => by simp [h0])
    have hD₁ : DPost P s Z X H F s₁ := by
      refine ⟨hst.keep, hst.unch.mono (fun x h => ?_), hH₁, fun x hx => ?_⟩
      · rcases h.1 with h | h
        · exact Or.inl (hres x h)
        · exact Or.inr h
      · rcases hst.regs x hx with h | h | h
        · exact Or.inl h
        · exact Or.inr (Or.inl (hres x h))
        · exact Or.inr (Or.inr h)
    have hF₁ : ∀ x, F₁ x → F x ∨ Free s Z H x ∨ s.heap.size ≤ x := by
      intro x hx
      rcases hst.incl x (Or.inl (hres₁ x hx)) with h | h | h
      · exact Or.inl (hres x h)
      · exact Or.inr (Or.inl h)
      · exact Or.inr (Or.inr h)
    have hFF₁ : Disj F₁ (Foreign s₁ Z) := by
      rcases hst.frameC.base thisVar .mut kd.name true l rfl hthis (by rw [he]; simp [Env.get]) with
        h | ⟨m, κ', ha, hlm, hm, _⟩
      · intro x hx h'; exact h x ((hO₁.foot x).mp hx) h'
      · exfalso
        have hf := hH.foot_locked hD₁.unch hAR hst.keep hm
        rw [hf] at hlm
        exact hFF l hO.mem (Or.inl ⟨m, hH.held _ hm, hlm⟩)
    refine (ih.dtors s₁ l c₁ fs₁ k₁ F₁ bs Z X H hc₁ hk₁ hO₁' hFF₁ hH₁ hpin
      (fun b' hb' => hbs b' (List.mem_cons_of_mem _ hb'))).mono ?_
    rintro s₂ ⟨hD₂, c₂, fs₂, k₂, F₂, hc₂, hk₂, hO₂, hF₂, hFF₂⟩
    have hfree₁ := Free.back hH hD₁.heap hD₁.unch hAR hD₁.keep hD₁.regs
    refine ⟨hD₁.trans hH hD₂ hAR (fun x h => h) (fun x hx h => ?_), c₂, fs₂, k₂, F₂, hc₂, hk₂, hO₂,
      fun x hx => ?_, hFF₂⟩
    · rcases hF₁ x h with h | h | h
      · exact Or.inl h
      · exact Or.inr h
      · omega
    · rcases hF₂ x hx with h | h | h
      · exact hF₁ x h
      · rcases hfree₁ x h with h | h | h
        · exact Or.inr (Or.inl h)
        · exact Or.inl h
        · exact Or.inr (Or.inr h)
      · exact Or.inr (Or.inr (Nat.le_trans hD₁.keep.size h))

omit hWT in
theorem spec_dropAll_succ {n : Nat} (ih : AllSpec P n) : SpecDropAll P (n + 1) := by
  intro s vs F Z X H hl hFF hH hpin
  cases hl with
  | nil => exact DPost.refl (hH.congr_T (fun m => by simp [lcnt])) _
  | @cons v vs V W hv hw hd =>
    simp only [dropAll, Out.bind_def]
    have hVF : Disj V (Foreign s Z) := fun x h h' => hFF x (Or.inl h) h'
    have hWF : Disj W (Foreign s Z) := fun x h h' => hFF x (Or.inr h) h'
    have hVR : Disj V (Regs s Z) := fun x h h' => hVF x h (Or.inl h')
    have hH₀ : HeapOk P s Z (fun m => (X m + lcnt m vs) + shc m v) H :=
      hH.congr_T (fun m => by simp only [lcnt]; omega)
    refine Out.Safe.seqB (ih.drop s v V Z _ H hv hVF hH₀ (fun h hh => by have := hpin h hh; omega)) ?_
    rintro s₁ hD₁
    have hsimW : ∀ x, W x → Sim (s₁.cell x) (s.cell x) := fun x hx => hD₁.unch x (hw.lt hx) (by
      rintro (h | h)
      · exact hd x h hx
      · exact hWF x hx (Or.inl h.regs))
    have hw₁ : DropList P s₁ vs W := hw.frame hsimW hD₁.keep
    have hWF₁ : Disj W (Foreign s₁ Z) := by
      rintro x hx (h | h)
      · rcases hD₁.regs x h with h | h | h
        · exact hWF x hx (Or.inl h)
        · exact hd x h hx
        · exact absurd (hw.lt hx) (Nat.not_lt.mpr h)
      · exact hWF x hx (Or.inr h)
    refine (ih.dropAll s₁ vs W Z X H hw₁ hWF₁ hD₁.heap hpin).mono ?_
    intro s₂ hD₂
    exact hD₁.trans hH hD₂ hVR (fun x h => Or.inl h) (fun x _ h => Or.inl (Or.inr h))

omit hWT in
theorem spec_dropVars_succ {n : Nat} (ih : AllSpec P n) : SpecDropVars P (n + 1) := by
  intro s E xs VF Z X H hv hd hVF hnd hH hpin
  cases xs with
  | nil =>
    refine ⟨DPost.refl hH _, fun y => by simp, hnd⟩
  | cons x xs =>
    simp only [dropVars, Out.bind_def]
    obtain ⟨E', hE'⟩ : ∃ E', E' = E.set x .bot := ⟨_, rfl⟩
    have hcnt : ∀ m, cntE E m = cntE E' m + shc m ((E.get x).getD .bot) := by
      intro m; have h1 := cntE_set hnd x .bot m; rw [← hE'] at h1
      have h2 : shc m Val.bot = 0 := rfl
      omega
    have hH₀ : HeapOk P s Z (fun m => (X m + cntE E' m) + shc m ((E.get x).getD .bot)) H :=
      hH.congr_T (fun m => by rw [hcnt]; omega)
    have hpin₀ : Pinned H (fun m => X m + cntE E' m) := by
      intro h hh
      show 0 < X h.1 + cntE E' h.1
      rcases hpin h hh with h1 | ⟨y, hy, hyE⟩
      · omega
      · have hyx : y ≠ x := fun e => hy (e ▸ List.mem_cons_self ..)
        have : E'.get y = some (.sh h.1) := by rw [hE', Env.get_set_ne _ _ hyx]; exact hyE
        have := cntE_pos this; omega
    have hVR : Disj (VF x) (Regs s Z) := fun z h h' => hVF x (List.mem_cons_self ..) z h (Or.inl h')
    refine Out.Safe.seqB (ih.drop s _ (VF x) Z _ H (hv x (List.mem_cons_self ..))
      (hVF x (List.mem_cons_self ..)) hH₀ hpin₀) ?_
    intro s₁ hD₁
    let VF' : Var → LSet := fun y => if y = x then emp else VF y
    have hsim : ∀ y ∈ xs, y ≠ x → ∀ z, VF y z → Sim (s₁.cell z) (s.cell z) := by
      intro y hy hyx z hz
      have h1 := hv y (List.mem_cons_of_mem _ hy)
      refine hD₁.unch z (h1.lt hz) ?_
      rintro (h | h)
      · exact hd x (List.mem_cons_self ..) y (List.mem_cons_of_mem _ hy) (Ne.symm hyx) z h hz
      · exact hVF y (List.mem_cons_of_mem _ hy) z hz (Or.inl h.regs)
    have hv' : ∀ y ∈ xs, DropOk P s₁ ((E'.get y).getD .bot) (VF' y) := by
      intro y hy
      by_cases hyx : y = x
      · subst hyx
        simp only [VF', if_true, hE', Env.get_set_self, Option.getD_some]
        exact Or.inl ⟨trivial, rfl⟩
      · simp only [VF', hyx, if_false, hE', Env.get_set_ne _ _ hyx]
        exact (hv y (List.mem_cons_of_mem _ hy)).frame (hsim y hy hyx) hD₁.keep
    have hd' : ∀ a ∈ xs, ∀ b ∈ xs, a ≠ b → Disj (VF' a) (VF' b) := by
      intro a ha b hb hab
      simp only [VF']
      split
      · exact fun _ h _ => h
      · split
        · exact disj_emp _
        · exact hd a (List.mem_cons_of_mem _ ha) b (List.mem_cons_of_mem _ hb) hab
    have hVF' : ∀ y ∈ xs, Disj (VF' y) (Foreign s₁ Z) := by
      intro y hy
      simp only [VF']
      split
      · exact fun _ h _ => h
      · rename_i hyx
        rintro z hz (h | h)
        · rcases hD₁.regs z h with h | h | h
          · exact hVF y (List.mem_cons_of_mem _ hy) z hz (Or.inl h)
          · exact hd x (List.mem_cons_self ..) y (List.mem_cons_of_mem _ hy) (Ne.symm hyx) z h hz
          · exact absurd ((hv y (List.mem_cons_of_mem _ hy)).lt hz) (Nat.not_lt.mpr h)
        · exact hVF y (List.mem_cons_of_mem _ hy) z hz (Or.inr h)
    have hnd' : (E'.map Prod.fst).Nodup := by rw [hE']; exact envNd_set hnd x .bot
    have hpin' : ∀ h ∈ H, 0 < X h.1 ∨ ∃ y, y ∉ xs ∧ E'.get y = some (.sh h.1) := by
      intro h hh
      rcases hpin h hh with h1 | ⟨y, hy, hyE⟩
      · exact Or.inl h1
      · have hyx : y ≠ x := fun e => hy (e ▸ List.mem_cons_self ..)
        refine Or.inr ⟨y, fun h' => hy (List.mem_cons_of_mem _ h'), ?_⟩
        rw [hE', Env.get_set_ne _ _ hyx]; exact hyE
    rw [← hE']
    refine (ih.dropVars s₁ E' xs VF' Z X H hv' hd' hVF' hnd' hD₁.heap hpin').mono ?_
    rintro ⟨s₂, E₂⟩ ⟨hD₂, hE₂, hnd₂⟩
    refine ⟨hD₁.trans hH hD₂ hVR (fun z h => ⟨x, List.mem_cons_self .., h⟩) (fun z _ h => ?_), ?_, hnd₂⟩
    · obtain ⟨y, hy, h⟩ := h
      simp only [VF'] at h
      split at h
      · exact h.elim
      · exact Or.inl ⟨y, List.mem_cons_of_mem _ hy, h⟩
    · intro y
      rw [hE₂ y]
      by_cases hy : y ∈ xs
      · simp [hy]
      · simp only [hy, if_false, List.mem_cons, hE']
        by_cases hyx : y = x
        · subst hyx; simp [Env.get_set_self]
        · simp [hyx, Env.get_set_ne _ _ hyx]

end

end FCres
