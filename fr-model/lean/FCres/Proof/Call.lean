import FCres.Proof.Flight

/-!
# Stufe B, der Rumpf einer Methode

Was ein Rumpf mit `return` und der Freigabe seiner Variablen bewirkt, von seinem Rahmen aus
gesehen: Er ändert nur die Bäume der Wertparameter und die Bereiche der `mut`-Basen; dort hängen
danach getypte Bäume, getrennt voneinander und vom Ergebnis.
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
structure BodyOut (P : Program) (Γ₀ : Ctx) (s₂ : St) (F : Env) (mt : Method) (v : Val) (s₅ : St) :
    Prop where
  keep : Keep s₂ s₅
  unch : Unch s₂ s₅ (Res Γ₀ s₂ F G0)
  base : ∀ κ b C l, Γ₀.get b = some (FCres.brw κ C, true) → F.get b = some (.ref l) →
    ObjT P s₅ l C (Foot s₅ l) ∧ (κ = .mut → ∀ x, Foot s₅ l x → Res Γ₀ s₂ F G0 x ∨ s₂.heap.size ≤ x)
  disj : ∀ b b' C C' l l', b ≠ b' → Γ₀.get b = some (FCres.brw .mut C, true) →
    Γ₀.get b' = some (FCres.brw .mut C', true) → F.get b = some (.ref l) → F.get b' = some (.ref l') →
    Disj (Foot s₅ l) (Foot s₅ l')
  val : mt.ret.storage = true → ∃ V, VT P s₅ v mt.ret V ∧
    (∀ x, V x → Res Γ₀ s₂ F G0 x ∨ s₂.heap.size ≤ x) ∧
    ∀ b C l, Γ₀.get b = some (FCres.brw .mut C, true) → F.get b = some (.ref l) → Disj V (Foot s₅ l)
  brw : ∀ k c', mt.ret.brwKind = some (k, c') → ∃ l lr π, F.get thisVar = some (.ref l) ∧ v = .ref lr ∧
    Reach s₅ l π lr ∧ (∃ cd fs, s₅.cell lr = some (.live cd fs none) ∧ P.sub cd c' = true) ∧
    (k = .mut → mt.mode = .mut)

section
variable (hWT : WellTyped P)
include hWT

omit hWT in
/-- Nach dem Rumpf und `return`: die Variablen freigeben. -/
theorem body_finish {n : Nat} (ih : AllSpec P n) {Γ₀ Γ₂ : Ctx} {D : List Var} {s₂ s₄ : St}
    {F F₂ : Env} {Vr : LSet} (hst : Step P Γ₀ [] s₂ F G0 Γ₂ [] s₄ F₂ Vr) (hext : Ext Γ₀ Γ₂ D)
    (xs : List Var) :
    (dropVars P n s₄ F₂ xs).Safe (fun r => Keep s₂ r.1 ∧ Unch s₂ r.1 (Res Γ₀ s₂ F G0) ∧
      (∀ κ b C l, Γ₀.get b = some (FCres.brw κ C, true) → F.get b = some (.ref l) →
        ObjT P r.1 l C (Foot r.1 l) ∧ (∀ x, Foot r.1 l x → Foot s₄ l x) ∧
        (κ = .mut → ∀ x, Foot r.1 l x → Res Γ₀ s₂ F G0 x ∨ s₂.heap.size ≤ x)) ∧
      (∀ b b' C C' l l', b ≠ b' → Γ₀.get b = some (FCres.brw .mut C, true) →
        Γ₀.get b' = some (FCres.brw .mut C', true) → F.get b = some (.ref l) →
        F.get b' = some (.ref l') → Disj (Foot r.1 l) (Foot r.1 l')) ∧
      (∀ X : LSet, (∀ w, X w → ∀ y, ¬ OwnTree Γ₂ s₄ F₂ y w) → ∀ w, X w → w < s₄.heap.size →
        r.1.cell w = s₄.cell w)) := by
  have hF₂ := hst.frame
  refine (ih.dropVars s₄ F₂ xs (OwnTree Γ₂ s₄ F₂) (fun x _ => hF₂.dropOk_all x)
    (fun x _ y _ hxy => hF₂.disjOwn x y hxy)).mono ?_
  rintro ⟨s₅, F₃⟩ ⟨hk, hu, _⟩
  simp only at hk hu ⊢
  have hkeep : ∀ X : LSet, (∀ w, X w → ∀ y, ¬ OwnTree Γ₂ s₄ F₂ y w) → ∀ w, X w → w < s₄.heap.size →
      s₅.cell w = s₄.cell w := by
    intro X hX w hw hlt
    exact hu w hlt (fun ⟨y, _, hy⟩ => hX w hw y hy)
  -- die Basen nach dem Rumpf
  have hframe : ∀ κ b C l, Γ₀.get b = some (FCres.brw κ C, true) → F.get b = some (.ref l) →
      ∃ Fb, ObjT P s₅ l C Fb ∧ ObjT P s₄ l C Fb ∧ (∀ x, Fb x → BaseReg Γ₂ s₄ F₂ G0 κ b x) := by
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
    refine ⟨Fb, hO.frame (fun w hw => hkeep Fb ?_ w hw (hO.lt hw)), hO, hFb⟩
    intro x h1 y hy
    cases κ
    · exact hF₂.disjOB y b x hy (Or.inl (hFb x h1))
    · exact hF₂.disjOB y b x hy (Or.inr (hFb x h1))
  refine ⟨hst.keep.trans hk, ?_, ?_, ?_, ?_⟩
  · have h1 : Unch s₂ s₄ (Res Γ₀ s₂ F G0) := hst.unch.mono (fun x h => h.1)
    refine Unch.trans h1 hu hst.keep (fun x hx ⟨y, _, hy⟩ => ?_)
    rcases hst.incl x (Or.inl (Or.inl ⟨y, hy⟩)) with h | h
    · exact h
    · exact absurd hx (Nat.not_lt.mpr h)
  · intro κ b C l hb hl
    obtain ⟨Fb, hO5, hO4, hFb⟩ := hframe κ b C l hb hl
    refine ⟨hO5.toFoot, fun x hx => (hO4.foot x).mp ((hO5.foot x).mpr hx), fun hκ x hx => ?_⟩
    subst hκ
    have := hFb x ((hO5.foot x).mpr hx)
    rcases hst.incl x (Or.inl (Or.inr ⟨b, this⟩)) with h | h
    · exact Or.inl h
    · exact Or.inr h
  · intro b b' C C' l l' hne hb hb' hl hl' x h1 h2
    obtain ⟨Fb, hO5, _, hFb⟩ := hframe .mut b C l hb hl
    obtain ⟨Fb', hO5', _, hFb'⟩ := hframe .mut b' C' l' hb' hl'
    exact hF₂.disjMB b b' hne x (hFb x ((hO5.foot x).mpr h1)) (Or.inr (hFb' x ((hO5'.foot x).mpr h2)))
  · exact hkeep

omit hWT in
theorem storage_brwKind {t : Ty} (h : t.storage = true) : t.brwKind = none := by
  cases t <;> simp [Ty.storage, Ty.brwKind] at h ⊢

omit hWT in
theorem canon_G0 (q : Place) : canon G0 q = q := by
  rw [canon, anc_none (by rfl : G0 q.root = none)]; exact Place.var_app_path q

/-- Der Rumpf einer Methode, mit `return` und der Freigabe der Variablen. -/
theorem spec_body {n : Nat} (ih : AllSpec P n) {cn : CName} {mt : Method} (hmo : MethodOk P cn mt)
    (hbn : mt.body.noSh = true) (hrn : mt.retE.noSh = true) {s₂ : St} {F : Env}
    (hF0 : FrameOk P (mt.ctx0 cn) [] s₂ F G0) {β : Type} {Q : β → Prop} (K : Val → St → Out β)
    (hK : ∀ v s₅, BodyOut P (mt.ctx0 cn) s₂ F mt v s₅ → (K v s₅).Safe Q) :
    ((evalSeq P n s₂ F mt.body).bind fun x2 => (evalRet P n x2.1 x2.2 mt.retE).bind fun x3 =>
      (dropVars P n x3.2.1 x3.2.2 (frameVars mt)).bind fun x4 => K x3.1 x4.1).Safe Q := by
  have hT := hWT.table
  cases hmo with
  | @R_5_20_method Γ₁ e S Γ₂ hsto _ hbody hret he hsub =>
    refine Out.Safe.seqB (ih.seq _ _ _ _ _ _ _ hbody hbn hF0) ?_
    rintro ⟨s₃, F₁⟩ h₁
    simp only
    rw [hret] at hrn ⊢
    refine Out.Safe.seqB (ih.ret _ _ _ _ _ _ _ _ he (by simpa [Ret.noSh] using hrn) h₁.frame) ?_
    rintro ⟨v, s₄, F₂⟩ ⟨V, h₂, hv, hd⟩
    simp only at h₂ hv hd ⊢
    have h12 := Step.trans h₁ h₂ ⟨[], rfl⟩ hbody.ext
    have hext := hbody.ext.trans he.ext
    refine Out.Safe.seqB (body_finish ih h12 hext _) ?_
    rintro ⟨s₅, F₃⟩ ⟨hk, hu, hb, hdj, hX⟩
    apply hK
    refine ⟨hk, hu, fun κ b C l h1 h2 => ⟨(hb κ b C l h1 h2).1, (hb κ b C l h1 h2).2.2⟩, hdj,
      fun _ => ?_, fun k c' h => ?_⟩
    · have hV5 : VT P s₅ v S V :=
        hv.frame (fun w hw => hX V (fun w hw y hy => hd w hw (Or.inl ⟨y, hy⟩)) w hw (hv.lt hw))
      refine ⟨V, hV5.sub hT hsub, fun x hx => h12.incl x (Or.inr (Or.inr hx)), ?_⟩
      intro b C l hb' hl x h1 h2
      have h4 := (hb .mut b C l hb' hl).2.1 x h2
      exact hd x h1 (Or.inr ⟨.mut, b, C, l, hext.brw b .mut C hb', rfl,
        by rw [h12.envB b .mut C hb']; exact hl, h4⟩)
    · rw [storage_brwKind hsto] at h; cases h
  | @R_5_23_bmethod Γ₁ k c' ln q τ c'' hbk _ hbody hret hroot hq hobj hsubc hkm =>
    refine Out.Safe.seqB (ih.seq _ _ _ _ _ _ _ hbody hbn hF0) ?_
    rintro ⟨s₃, F₁⟩ h₁
    simp only
    rw [hret]
    cases n with
    | zero => exact Out.safe_oof
    | succ n' =>
    have hF₁ := h₁.frame
    obtain ⟨o, hres, cd, fs, hcell, hcd⟩ := hF₁.resolve hT hq hobj
    obtain ⟨ht, _, _, _, lb, CB, FB, hr, _, hreach⟩ := hres
    simp only [evalRet, Out.bind_def, Out.bind, ht]
    refine Out.Safe.seqB (body_finish ih h₁ hbody.ext _) ?_
    rintro ⟨s₅, F₃⟩ ⟨hk, hu, hb, hdj, hX⟩
    apply hK
    refine ⟨hk, hu, fun κ b C l h1 h2 => ⟨(hb κ b C l h1 h2).1, (hb κ b C l h1 h2).2.2⟩, hdj,
      fun h => ?_, fun k0 c0 h => ?_⟩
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
      have : lb = l := by rcases hr with hr | hr <;> rw [hl₁] at hr <;> cases hr; rfl
      subst this
      have hthis₁ := hbody.ext.brw _ _ _ hthis
      have hown : ∀ w, Foot s₃ lb w → ∀ y, ¬ OwnTree Γ₁ s₃ F₁ y w := by
        intro w hw y hy
        have hB : BaseReg Γ₁ s₃ F₁ G0 mt.mode thisVar w := ⟨cn, lb, hthis₁, rfl, hl₁, hw⟩
        cases h' : mt.mode <;> rw [h'] at hB
        · exact hF₁.disjOB y thisVar w hy (Or.inl hB)
        · exact hF₁.disjOB y thisVar w hy (Or.inr hB)
      have hsame : ∀ w, Foot s₃ lb w → s₅.cell w = s₃.cell w := fun w hw =>
        hX (Foot s₃ lb) hown w hw (by
          obtain ⟨c₀, fs₀, k₀, hc₀⟩ := (hw.elim fun _ r => r.live_end)
          exact St.cell_lt hc₀)
      refine ⟨lb, o, q.path, hl, rfl, ?_, ⟨cd, fs, ?_, Program.sub_trans hT hcd hsubc⟩, hkm⟩
      · refine hreach.stable (fun ρ y _ _ hρ => hsame y ⟨ρ, hρ⟩) ?_
        exact ⟨cd, fs, none, by rw [hsame o ⟨_, hreach⟩]; exact hcell⟩
      · rw [hsame o ⟨_, hreach⟩]; exact hcell

end

end FCres
