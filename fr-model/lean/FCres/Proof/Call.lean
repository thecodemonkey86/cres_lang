import FCres.Proof.Flight

/-!
# Stufe C, der Rumpf einer Methode

Was ein Rumpf mit `return` und der Freigabe seiner Variablen bewirkt, von seinem Rahmen aus
gesehen: Er ändert nur die Bäume der Wertparameter, die Bereiche der `mut`-Basen und die
ungesperrten Bereiche; dort hängen danach getypte Bäume, getrennt voneinander und vom Ergebnis.
Basen außerhalb von `o.B` bleiben von allen Bereichen getrennt; die Invariante des Heaps gilt mit
dem Ergebnis als Zwischenwert.
-/

namespace FCres

set_option linter.unusedSectionVars false
variable [Bolt]

open LSet

variable {P : Program} {Γ : Ctx} {L : Loans} {s : St} {E : Env} {G : Ghost}

theorem ObjT.toFoot {l : Loc} {C : CName} {F : LSet} (h : ObjT P s l C F) : ObjT P s l C (Foot s l) := by
  have : F = Foot s l := funext fun x => propext (h.foot x)
  rw [← this]; exact h

/-- Jede Variable darf freigegeben werden, mit ihrem Baum. -/
theorem FrameOk.dropOk_all (hF : FrameOk P Γ L s E G) (x : Var) :
    DropOk P s ((E.get x).getD .bot) (OwnTree Γ s E x) := by
  have hemp : (∀ C z, Γ.get x ≠ some (.own C, z)) → OwnTree Γ s E x = emp := by
    intro hn; funext w; apply propext; constructor
    · rintro ⟨C, z, l, h1, _⟩; exact absurd h1 (hn C z)
    · intro h; exact h.elim
  have hweak : ∀ v, E.get x = some v → v.weak → (∀ C z, Γ.get x ≠ some (.own C, z)) →
      DropOk P s ((E.get x).getD .bot) (OwnTree Γ s E x) := by
    intro v hv hw hn; rw [hv, hemp hn]; exact Or.inl ⟨hw, rfl⟩
  cases hx : Γ.get x with
  | none =>
    cases he : E.get x with
    | none => rw [hemp (fun C z h => by rw [hx] at h; cases h)]; exact Or.inl ⟨trivial, rfl⟩
    | some v => rw [← he]; exact hweak v he (hF.stale x v hx he) (fun C z h => by rw [hx] at h; cases h)
  | some e =>
    obtain ⟨t, z⟩ := e
    cases ht : t.storage
    · have hv := hF.vars x t z hx
      cases t with
      | ref C | mutb C =>
        obtain ⟨_, l, h1, _⟩ := hv
        exact hweak _ h1 trivial (fun C' z' h => by rw [hx] at h; cases h)
      | _ => simp [Ty.storage] at ht
    · exact hF.dropOk_var hx ht

/-- Was ein Rumpf bewirkt, von seinem Rahmen aus gesehen. -/
structure BodyOut (P : Program) (Γ₀ : Ctx) (s₂ : St) (F : Env) (o : Outer) (mt : Method) (v : Val)
    (s₅ : St) : Prop where
  keep : Keep s₂ s₅
  unch : Unch s₂ s₅ (fun x => Res Γ₀ s₂ F G0 x ∨ Free s₂ o.Z o.H x)
  base : ∀ κ b C l, Γ₀.get b = some (FCres.brw κ C, true) → F.get b = some (.ref l) →
    ObjT P s₅ l C (Foot s₅ l) ∧
    (κ = .mut → ∀ x, Foot s₅ l x → Res Γ₀ s₂ F G0 x ∨ Free s₂ o.Z o.H x ∨ s₂.heap.size ≤ x) ∧
    (¬ o.B l → Disj (Foot s₅ l) (Foreign s₅ o.Z)) ∧ (Unsh s₂ l → Unsh s₅ l)
  disj : ∀ b b' C C' l l', b ≠ b' → Γ₀.get b = some (FCres.brw .mut C, true) →
    Γ₀.get b' = some (FCres.brw .mut C', true) → F.get b = some (.ref l) → F.get b' = some (.ref l') →
    Disj (Foot s₅ l) (Foot s₅ l')
  val : mt.ret.storage = true → ∃ V, VT P s₅ v mt.ret V ∧
    (∀ x, V x → Res Γ₀ s₂ F G0 x ∨ Free s₂ o.Z o.H x ∨ s₂.heap.size ≤ x) ∧
    (∀ b C l, Γ₀.get b = some (FCres.brw .mut C, true) → F.get b = some (.ref l) → Disj V (Foot s₅ l)) ∧
    Disj V (Foreign s₅ o.Z)
  brw : ∀ k c', mt.ret.brwKind = some (k, c') → ∃ l lr π, F.get thisVar = some (.ref l) ∧ v = .ref lr ∧
    Reach s₅ l π lr ∧ (∃ cd fs sk, s₅.cell lr = some (.live cd fs sk) ∧ P.sub cd c' = true) ∧
    (k = .mut → mt.mode = .mut)
  regs : ∀ x, Regs s₅ o.Z x → Regs s₂ o.Z x ∨ Res Γ₀ s₂ F G0 x ∨ s₂.heap.size ≤ x
  heap : HeapOk P s₅ o.Z (fun l => o.X l + shc l v) o.H

section
variable (hWT : WellTyped P)
include hWT

omit hWT in
/-- Nach dem Rumpf und `return`: die Variablen freigeben. -/
theorem body_finish {n : Nat} (ih : AllSpec P n) {Γ₀ Γ₂ : Ctx} {D : List Var} {s₂ s₄ : St}
    {F F₂ : Env} {Vr : LSet} {o : Outer} {Y : Loc → Nat}
    (hst : Step P Γ₀ [] s₂ F G0 o Γ₂ [] s₄ F₂ Vr) (hH : HeapC P [] s₄ F₂ o Y) (hext : Ext Γ₀ Γ₂ D)
    (xs : List Var) :
    (dropVars P n s₄ F₂ xs).Safe (fun r => Keep s₄ r.1 ∧
      Unch s₂ r.1 (fun x => Res Γ₀ s₂ F G0 x ∨ Free s₂ o.Z o.H x) ∧
      (∀ κ b C l, Γ₀.get b = some (FCres.brw κ C, true) → F.get b = some (.ref l) →
        ObjT P r.1 l C (Foot r.1 l) ∧ (∀ x, Foot r.1 l x → Foot s₄ l x) ∧
        (κ = .mut → ∀ x, Foot r.1 l x → Res Γ₀ s₂ F G0 x ∨ Free s₂ o.Z o.H x ∨ s₂.heap.size ≤ x) ∧
        (¬ o.B l → Disj (Foot r.1 l) (Foreign r.1 o.Z)) ∧ (Unsh s₂ l → Unsh r.1 l)) ∧
      (∀ b b' C C' l l', b ≠ b' → Γ₀.get b = some (FCres.brw .mut C, true) →
        Γ₀.get b' = some (FCres.brw .mut C', true) → F.get b = some (.ref l) →
        F.get b' = some (.ref l') → Disj (Foot r.1 l) (Foot r.1 l')) ∧
      (∀ X : LSet, (∀ w, X w → ∀ y, ¬ OwnTree Γ₂ s₄ F₂ y w) → (∀ w, X w → ¬ Free s₄ o.Z o.H w) →
        ∀ w, X w → w < s₄.heap.size → Sim (r.1.cell w) (s₄.cell w)) ∧
      (∀ x, Regs r.1 o.Z x → Regs s₄ o.Z x ∨ (∃ y, OwnTree Γ₂ s₄ F₂ y x) ∨ s₄.heap.size ≤ x) ∧
      HeapOk P r.1 o.Z (fun l => o.X l + Y l) o.H) := by
  have hF₂ := hst.frame
  have hC₂ := hst.frameC
  have hHs : HeapOk P s₄ o.Z (fun l => (o.X l + Y l) + cntE F₂ l) o.H := by
    have h : HeapOk P s₄ o.Z _ (locksOf [] F₂ ++ o.H) := hH
    rw [locksOf_nil, List.nil_append] at h
    exact HeapOk.congr_T h (fun l => by omega)
  have hVF : ∀ x ∈ xs, Disj (OwnTree Γ₂ s₄ F₂ x) (Foreign s₄ o.Z) := by
    rintro x _ w ⟨C, z, l, h1, h2, h3⟩ hf
    exact hC₂.own x C z l h1 h2 w h3 hf
  refine (ih.dropVars s₄ F₂ xs (OwnTree Γ₂ s₄ F₂) o.Z (fun l => o.X l + Y l) o.H
    (fun x _ => hF₂.dropOk_all x) (fun x _ y _ hxy => hF₂.disjOwn x y hxy) hVF hC₂.envNd hHs
    (fun h hh => Or.inl (by have := hC₂.opin h hh; show 0 < o.X h.1 + Y h.1; omega))).mono ?_
  rintro ⟨s₅, F₃⟩ ⟨⟨hk, hu, hheap, hregs⟩, _, _⟩
  simp only at hk hu hheap hregs ⊢
  have hkeep : ∀ X : LSet, (∀ w, X w → ∀ y, ¬ OwnTree Γ₂ s₄ F₂ y w) → (∀ w, X w → ¬ Free s₄ o.Z o.H w) →
      ∀ w, X w → w < s₄.heap.size → Sim (s₅.cell w) (s₄.cell w) := by
    intro X hX hXF w hw hlt
    refine hu w hlt ?_
    rintro (⟨y, _, hy⟩ | h)
    · exact hX w hw y hy
    · exact hXF w hw h
  -- die Basen nach dem Rumpf
  have hframe : ∀ κ b C l, Γ₀.get b = some (FCres.brw κ C, true) → F.get b = some (.ref l) →
      ∃ Fb, ObjT P s₅ l C Fb ∧ ObjT P s₄ l C Fb ∧ (∀ x, Fb x → BaseReg Γ₂ s₄ F₂ G0 κ b x) ∧
        (∀ x, Fb x → Sim (s₅.cell x) (s₄.cell x)) := by
    intro κ b C l hb hl
    have hb₂ := hext.brw b κ C hb
    have hl₂ : F₂.get b = some (.ref l) := by rw [hst.envB b κ C hb]; exact hl
    have hv := hF₂.vars b _ true hb₂
    have hR : RefOk P s₄ F₂ G0 b C := by cases κ <;> exact hv.2
    obtain ⟨l', h1, hR'⟩ := hR
    rw [hl₂] at h1; cases h1
    obtain ⟨Fb, hO⟩ := hR'
    have hFb : ∀ x, Fb x → BaseReg Γ₂ s₄ F₂ G0 κ b x :=
      fun x hx => ⟨C, l, hb₂, rfl, hl₂, (hO.foot x).mp hx⟩
    have hsim : ∀ x, Fb x → Sim (s₅.cell x) (s₄.cell x) := by
      refine fun w hw => hkeep Fb ?_ ?_ w hw (hO.lt hw)
      · intro x h1 y hy
        cases κ
        · exact hF₂.disjOB y b x hy (Or.inl (hFb x h1))
        · exact hF₂.disjOB y b x hy (Or.inr (hFb x h1))
      · intro x h1
        exact hC₂.base_not_free hHs rfl hb₂ hl₂ ((hO.foot x).mp h1)
    exact ⟨Fb, hO.frame hsim hk, hO, hFb, hsim⟩
  refine ⟨hk, ?_, ?_, ?_, hkeep, ?_, HeapOk.mono_T hheap (fun l => by omega)⟩
  · have h1 : Unch s₂ s₄ (fun x => Res Γ₀ s₂ F G0 x ∨ Free s₂ o.Z o.H x) :=
      fun x hx hn => hst.unch x hx (fun h => hn h.1)
    intro x hx hn
    refine Sim.trans ?_ (h1 x hx hn)
    refine hu x (Nat.lt_of_lt_of_le hx hst.keep.size) ?_
    rintro (⟨y, _, hy⟩ | h)
    · rcases hst.incl x (Or.inl (Or.inl ⟨y, hy⟩)) with h | h | h
      · exact hn (Or.inl h)
      · exact hn (Or.inr h)
      · omega
    · rcases hst.free x h with h | h | h
      · exact hn (Or.inr h)
      · exact hn (Or.inl h)
      · omega
  · intro κ b C l hb hl
    obtain ⟨Fb, hO5, hO4, hFb, hsim⟩ := hframe κ b C l hb hl
    have hfeq : ∀ x, Foot s₅ l x ↔ Foot s₄ l x := fun x => (hO5.foot x).symm.trans (hO4.foot x)
    have hb₂ := hext.brw b κ C hb
    have hl₂ : F₂.get b = some (.ref l) := by rw [hst.envB b κ C hb]; exact hl
    refine ⟨hO5.toFoot, fun x hx => (hfeq x).mp hx, fun hκ x hx => ?_, fun hB x hx hf => ?_, fun hu0 => ?_⟩
    · subst hκ
      have := hFb x ((hO5.foot x).mpr hx)
      rcases hst.incl x (Or.inl (Or.inr ⟨b, this⟩)) with h | h | h
      · exact Or.inl h
      · exact Or.inr (Or.inl h)
      · exact Or.inr (Or.inr h)
    · have h4 := (hfeq x).mp hx
      have hd := hC₂.bfree b κ C true l rfl hb₂ hl₂ hB
      rcases hf with hf | hf
      · rcases hregs x hf with h | ⟨y, _, hy⟩ | h
        · exact hd x h4 (Or.inl h)
        · cases κ
          · exact hF₂.disjOB y b x hy (Or.inl (hFb x ((hO4.foot x).mpr h4)))
          · exact hF₂.disjOB y b x hy (Or.inr (hFb x ((hO4.foot x).mpr h4)))
        · exact absurd (hO4.lt ((hO4.foot x).mpr h4)) (Nat.not_lt.mpr h)
      · exact hd x h4 (Or.inr hf)
    · have hu4 := hst.bk b κ C l rfl hb hl hu0
      exact hu4.sim (hsim l ((hO4.foot l).mpr (Foot.self (hO4.liveAt hO4.mem))))
  · intro b b' C C' l l' hne hb hb' hl hl' x h1 h2
    obtain ⟨Fb, hO5, _, hFb, _⟩ := hframe .mut b C l hb hl
    obtain ⟨Fb', hO5', _, hFb', _⟩ := hframe .mut b' C' l' hb' hl'
    exact hF₂.disjMB b b' hne x (hFb x ((hO5.foot x).mpr h1)) (Or.inr (hFb' x ((hO5'.foot x).mpr h2)))
  · intro x hx
    rcases hregs x hx with h | ⟨y, _, hy⟩ | h
    · exact Or.inl h
    · exact Or.inr (Or.inl ⟨y, hy⟩)
    · exact Or.inr (Or.inr h)

omit hWT in
theorem storage_brwKind {t : Ty} (h : t.storage = true) : t.brwKind = none := by
  cases t <;> simp [Ty.storage, Ty.brwKind] at h ⊢

omit hWT in
theorem canon_G0 (q : Place) : canon G0 q = q := by
  rw [canon, anc_none (by rfl : G0 q.root = none)]; exact Place.var_app_path q

omit hWT in
/-- Die Bereiche nach dem Rumpf, über den Schritt des Rumpfs. -/
theorem body_regs {Γ₀ Γ₂ : Ctx} {s₂ s₄ s₅ : St} {F F₂ : Env} {Vr : LSet} {o : Outer}
    (hst : Step P Γ₀ [] s₂ F G0 o Γ₂ [] s₄ F₂ Vr)
    (hr : ∀ x, Regs s₅ o.Z x → Regs s₄ o.Z x ∨ (∃ y, OwnTree Γ₂ s₄ F₂ y x) ∨ s₄.heap.size ≤ x) :
    ∀ x, Regs s₅ o.Z x → Regs s₂ o.Z x ∨ Res Γ₀ s₂ F G0 x ∨ s₂.heap.size ≤ x := by
  intro x hx
  rcases hr x hx with h | ⟨y, hy⟩ | h
  · exact hst.regs x h
  · rcases hst.incl x (Or.inl (Or.inl ⟨y, hy⟩)) with h | h | h
    · exact Or.inr (Or.inl h)
    · exact Or.inl h.regs
    · exact Or.inr (Or.inr h)
  · exact Or.inr (Or.inr (Nat.le_trans hst.keep.size h))

/-- Der Rumpf einer Methode, mit `return` und der Freigabe der Variablen. -/
theorem spec_body {n : Nat} (ih : AllSpec P n) {cn : CName} {mt : Method} (hmo : MethodOk P cn mt)
    (hbn : ShOkE mt.body.noSh) (hrn : ShOkE mt.retE.noSh) {s₂ : St} {F : Env} {o : Outer}
    (hF0 : FrameOk P (mt.ctx0 cn) [] s₂ F G0) (hC0 : FrameC (mt.ctx0 cn) [] s₂ F G0 o)
    (hH0 : HeapC P [] s₂ F o (fun _ => 0)) {β : Type} {Q : β → Prop} (K : Val → St → Out β)
    (hK : ∀ v s₅, BodyOut P (mt.ctx0 cn) s₂ F o mt v s₅ → (K v s₅).Safe Q) :
    ((evalSeq P n s₂ F mt.body).bind fun x2 => (evalRet P n x2.1 x2.2 mt.retE).bind fun x3 =>
      (dropVars P n x3.2.1 x3.2.2 (frameVars mt)).bind fun x4 => K x3.1 x4.1).Safe Q := by
  have hT := hWT.table
  cases hmo with
  | @R_5_20_method Γ₁ e S Γ₂ hsto _ hbody hret he hsub =>
    refine Out.Safe.seqB (ih.seq _ _ _ _ _ _ _ _ hbody hbn hF0 hC0 hH0) ?_
    rintro ⟨s₃, F₁⟩ ⟨h₁, hH₁⟩
    simp only
    rw [hret] at hrn ⊢
    refine Out.Safe.seqB (ih.ret _ _ _ _ _ _ _ _ _ he (by simpa [Ret.noSh] using hrn) h₁.frame
      h₁.frameC hH₁) ?_
    rintro ⟨v, s₄, F₂⟩ ⟨V, h₂, hH₂, hv, hd, hdF⟩
    simp only at h₂ hH₂ hv hd hdF ⊢
    have h12 := Step.trans h₁ h₂ ⟨[], rfl⟩ hbody.ext
    have hext := hbody.ext.trans he.ext
    refine Out.Safe.seqB (body_finish ih h12 hH₂ hext _) ?_
    rintro ⟨s₅, F₃⟩ ⟨hk, hu, hb, hdj, hX, hrg, hheap⟩
    apply hK
    refine ⟨h12.keep.trans hk, hu, fun κ b C l h1 h2 => ⟨(hb κ b C l h1 h2).1, (hb κ b C l h1 h2).2.2⟩, hdj,
      fun _ => ?_, fun k c' h => ?_, body_regs h12 hrg, hheap⟩
    · have hsim : ∀ w, V w → w < s₄.heap.size → Sim (s₅.cell w) (s₄.cell w) :=
        hX V (fun w hw y hy => hd w hw (Or.inl ⟨y, hy⟩)) (fun w hw hf => hdF w hw (Or.inl hf.regs))
      have hV5 : VT P s₅ v S V := hv.frame (fun w hw => hsim w hw (hv.lt hw)) hk
      refine ⟨V, hV5.sub hT hsub, fun x hx => h12.incl x (Or.inr (Or.inr hx)), ?_, ?_⟩
      · intro b C l hb' hl x h1 h2
        have h4 := (hb .mut b C l hb' hl).2.1 x h2
        exact hd x h1 (Or.inr ⟨.mut, b, C, l, hext.brw b .mut C hb', rfl,
          by rw [h12.envB b .mut C hb']; exact hl, h4⟩)
      · intro x h1 h2
        rcases h2 with h2 | h2
        · rcases hrg x h2 with h | ⟨y, hy⟩ | h
          · exact hdF x h1 (Or.inl h)
          · exact hd x h1 (Or.inl ⟨y, hy⟩)
          · exact absurd (hv.lt h1) (Nat.not_lt.mpr h)
        · exact hdF x h1 (Or.inr h2)
    · rw [storage_brwKind hsto] at h; cases h
  | @R_5_23_bmethod Γ₁ k c' ln q τ c'' hbk _ hbody hret hroot hq hobj hsubc hkm =>
    refine Out.Safe.seqB (ih.seq _ _ _ _ _ _ _ _ hbody hbn hF0 hC0 hH0) ?_
    rintro ⟨s₃, F₁⟩ ⟨h₁, hH₁⟩
    simp only
    rw [hret]
    cases n with
    | zero => exact Out.safe_oof
    | succ n' =>
    have hF₁ := h₁.frame
    obtain ⟨o₁, hres, cd, fs, sk, hcell, hcd⟩ := hF₁.resolve hT (HeapC.shOk hH₁) hq hobj
    obtain ⟨ht, _, _, _, lb, CB, FB, hr, _, hreach⟩ := hres
    simp only [evalRet, Out.bind_def, Out.bind, ht]
    have hH₁' : HeapC P [] s₃ F₁ o (fun l => shc l (.ref o₁)) :=
      HeapOk.congr_T hH₁ (fun l => by simp [shc])
    refine Out.Safe.seqB (body_finish ih h₁ hH₁' hbody.ext _) ?_
    rintro ⟨s₅, F₃⟩ ⟨hk, hu, hb, hdj, hX, hrg, hheap⟩
    apply hK
    refine ⟨h₁.keep.trans hk, hu, fun κ b C l h1 h2 => ⟨(hb κ b C l h1 h2).1, (hb κ b C l h1 h2).2.2⟩, hdj,
      fun h => ?_, fun k0 c0 h => ?_, body_regs h₁ hrg, hheap⟩
    · rw [storage_brwKind h] at hbk; cases hbk
    · rw [hbk] at h; cases h
      -- der Empfänger im Rahmen
      have hthis : (mt.ctx0 cn).get thisVar = some (FCres.brw mt.mode cn, true) := by
        simp [Method.ctx0, Ctx.get_cons_self]
      have hv := hF0.vars thisVar _ true hthis
      have hR : RefOk P s₂ F G0 thisVar cn := by cases h' : mt.mode <;> rw [h'] at hv <;> exact hv.2
      obtain ⟨l, hl, _⟩ := hR
      have hl₁ : F₁.get thisVar = some (.ref l) := by rw [h₁.envB _ _ _ hthis]; exact hl
      rw [canon_G0] at hr hreach
      rw [hroot] at hr
      have : lb = l := by rcases hr with (hr | hr) | hr <;> rw [hl₁] at hr <;> cases hr; rfl
      subst this
      have hthis₁ := hbody.ext.brw _ _ _ hthis
      have hown : ∀ w, Foot s₃ lb w → ∀ y, ¬ OwnTree Γ₁ s₃ F₁ y w := by
        intro w hw y hy
        have hB : BaseReg Γ₁ s₃ F₁ G0 mt.mode thisVar w := ⟨cn, lb, hthis₁, rfl, hl₁, hw⟩
        cases h' : mt.mode <;> rw [h'] at hB
        · exact hF₁.disjOB y thisVar w hy (Or.inl hB)
        · exact hF₁.disjOB y thisVar w hy (Or.inr hB)
      have hHs₁ : HeapOk P s₃ o.Z _ (locksOf [] F₁ ++ o.H) := hH₁
      have hnf : ∀ w, Foot s₃ lb w → ¬ Free s₃ o.Z o.H w :=
        fun w hw => h₁.frameC.base_not_free hHs₁ rfl hthis₁ hl₁ hw
      have hsame : ∀ w, Foot s₃ lb w → Sim (s₅.cell w) (s₃.cell w) := fun w hw =>
        hX (Foot s₃ lb) hown hnf w hw (by
          obtain ⟨c₀, fs₀, k₀, hc₀⟩ := (hw.elim fun _ r => r.live_end)
          exact St.cell_lt hc₀)
      obtain ⟨sk', hc5, _⟩ := Sim.lv (by have := hsame o₁ ⟨_, hreach⟩; rw [hcell] at this; exact this)
      refine ⟨lb, o₁, q.path, hl, rfl, ?_, ⟨cd, fs, sk', hc5, Program.sub_trans hT hcd hsubc⟩, hkm⟩
      refine hreach.stable (fun ρ y _ _ hρ => hsame y ⟨ρ, hρ⟩) ?_
      exact ⟨cd, fs, sk', hc5⟩

end

end FCres
