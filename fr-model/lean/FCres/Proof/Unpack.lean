import FCres.Proof.BCall

/-!
# Stufe C, das Zerlegen (F-14)

`unpack (x̄) = y`: Der Baum von `y` wird aus dem Rahmen gelöst; die Destruktoren seiner Klasse
laufen, die Felder hinter denen von `C` werden freigegeben, das Objekt stirbt, und die Felder von
`C` gehen an die frischen Variablen `x̄`. Wie bei `destroy` liegt die Zelle, während ihre Felder
freigegeben werden, in der Menge `Z`; die `sh`-Werte der behaltenen Felder zählen danach in den
neuen Variablen.
-/

namespace FCres

set_option linter.unusedSectionVars false
variable [Bolt]

open LSet

variable {P : Program} {Γ : Ctx} {L : Loans} {s : St} {E : Env} {G : Ghost} {o : Outer}

/-! ## Umgebungen: Belegungen verschiedener Variablen vertauschen -/

theorem Env.get_set_if (E : Env) (x : Var) (v : Val) (z : Var) :
    (E.set x v).get z = if z = x then some v else E.get z := by
  by_cases h : z = x
  · subst h; rw [Env.get_set_self, if_pos rfl]
  · rw [Env.get_set_ne _ _ h, if_neg h]

theorem Env.any_key {E : Env} {y : Var} (h : (E.get y).isSome) : E.any (fun e => e.1 == y) = true := by
  unfold Env.get at h
  have h' : (List.find? (fun e => e.fst == y) E).isSome = true := by simpa using h
  obtain ⟨e, he, hp⟩ := List.find?_isSome.mp h'
  exact List.any_eq_true.mpr ⟨e, he, hp⟩

theorem Env.any_map_key {E : Env} {f : Var × Val → Var × Val} (hf : ∀ e, (f e).1 = e.1) (k : Var) :
    (E.map f).any (fun e => e.1 == k) = E.any (fun e => e.1 == k) := by
  rw [List.any_map]; congr 1; funext e; simp [Function.comp, hf]

theorem Env.set_key (k : Var) (u : Val) (e : Var × Val) :
    ((fun e : Var × Val => if e.1 == k then (k, u) else e) e).1 = e.1 := by
  by_cases h : e.1 = k
  · simp [h]
  · simp [h]

theorem Env.set_comm {E : Env} {x y : Var} (hne : x ≠ y) (v w : Val) (hy : (E.get y).isSome) :
    (E.set y w).set x v = (E.set x v).set y w := by
  have hyA := Env.any_key hy
  by_cases hx : E.any (fun e => e.1 == x) = true
  · have h1 : E.set y w = E.map (fun e => if e.1 == y then (y, w) else e) := by
      unfold Env.set; rw [if_pos hyA]
    have h2 : E.set x v = E.map (fun e => if e.1 == x then (x, v) else e) := by
      unfold Env.set; rw [if_pos hx]
    rw [h1, h2]
    unfold Env.set
    rw [Env.any_map_key (Env.set_key y w), if_pos hx, Env.any_map_key (Env.set_key x v), if_pos hyA,
      List.map_map, List.map_map]
    congr 1; funext e
    simp only [Function.comp]
    by_cases h1 : e.1 = x <;> by_cases h2 : e.1 = y <;> simp_all
  · have h1 : E.set y w = E.map (fun e => if e.1 == y then (y, w) else e) := by
      unfold Env.set; rw [if_pos hyA]
    have h2 : E.set x v = (x, v) :: E := by
      unfold Env.set; rw [if_neg hx]
    rw [h1, h2]
    unfold Env.set
    rw [Env.any_map_key (Env.set_key y w), if_neg hx, List.any_cons, hyA, Bool.or_true, if_pos rfl,
      List.map_cons]
    simp [hne]

theorem foldl_set_y : ∀ (ps : List ((Ty × Var) × (FName × Val))) {y : Var} (w : Val) (E : Env),
    (∀ e ∈ ps, e.1.2 ≠ y) → (E.get y).isSome →
    ps.foldl (fun E'' e => E''.set e.1.2 e.2.2) (E.set y w) =
      (ps.foldl (fun E'' e => E''.set e.1.2 e.2.2) E).set y w
  | [], _, _, _, _, _ => rfl
  | e :: ps, y, w, E, h, hy => by
    simp only [List.foldl_cons]
    have hne := h e (List.mem_cons_self ..)
    rw [Env.set_comm hne _ _ hy]
    refine foldl_set_y ps w _ (fun e' he' => h e' (List.mem_cons_of_mem _ he')) ?_
    rw [Env.get_set_if, if_neg (Ne.symm hne)]; exact hy

theorem zip_take_length {α β : Type} : ∀ (xs : List α) (ys : List β), xs.zip ys = xs.zip (ys.take xs.length)
  | [], _ => rfl
  | _ :: _, [] => rfl
  | x :: xs, y :: ys => by simp [zip_take_length xs ys]

/-! ## Den Baum einer Variablen lösen -/

section
variable (hWT : WellTyped P)
include hWT

omit hWT in
theorem Step.moveOut (hF : FrameOk P Γ L s E G) (hC : FrameC Γ L s E G o)
    (hH : HeapC P L s E o (fun _ => 0)) {y : Var} {c : CName} (hy : Γ.get y = some (.own c, true))
    (ha : allowed Γ L .mut (.var y) = true) {l : Loc} (hEy : E.get y = some (.own l)) {F : LSet}
    (hO : ObjT P s l c F) :
    Step P Γ L s E G o (Γ.set y (.own c, false)) L s (E.set y .bot) F ∧
      Disj F (Occ (Γ.set y (.own c, false)) s (E.set y .bot) G) ∧
      HeapC P L s (E.set y .bot) o (fun _ => 0) := by
  have ht : (Ty.own c).storage = true := rfl
  have hg := hF.ghost_ne hy ht
  have hp : ∀ c', Prot L G c' → c'.root ≠ y :=
    fun c' hc => move_prot hF.loans ha (by simp [writable, Ctx.rootTy, hy, Place.root]) hg hc
  have hEroot : ∀ (j : Nat) (κ : Kind) (q : Place), L[j]? = some (κ, q) →
      (E.set y .bot).get q.root = E.get q.root := by
    intro j κ q hj
    apply Env.get_set_ne
    intro hq
    apply hp _ (Or.inl ⟨j, κ, q, hj, rfl⟩)
    rw [canon_root, hq, anc_none hg]; rfl
  have hfr : FrameOk P (Γ.set y (.own c, false)) L s (E.set y .bot) G := by
    refine hF.setVar hy ht hp ⟨.bot, Env.get_set_self _ _ _, Or.inl ⟨rfl, rfl⟩⟩ ?_
    intro l' h; cases h
  have hFy : ∀ w, F w → OwnTree Γ s E y w := fun w hw => ⟨c, true, l, hy, hEy, (hO.foot w).mp hw⟩
  refine ⟨⟨hfr, hC.setVar hy ht (fun l h => by cases h), fun _ _ _ => Sim.refl _, ?_,
    fun _ h => Or.inl h, fun _ h => Or.inl h, Keep.refl s, fun c' hc => target_set_ne (hp c' hc),
    envB_set hy ht, hEroot, fun _ _ _ _ _ _ _ h => h⟩, ?_, ?_⟩
  · intro w hw
    rcases hw with hw | hw
    · rcases res_set hy ht hw with ⟨l', h, _⟩ | h
      · cases h
      · exact Or.inl h
    · exact Or.inl (Or.inl ⟨y, hFy w hw⟩)
  · intro w h1 h2
    rcases occ_set hy ht h2 with ⟨l', h, _⟩ | ⟨y', hyx, hy'⟩ | ⟨κ, b, hb⟩
    · cases h
    · exact hF.disjOwn y y' (Ne.symm hyx) w (hFy w h1) hy'
    · exact hF.disjOB y b w (hFy w h1) (by cases κ; exact Or.inl hb; exact Or.inr hb)
  · show HeapOk P s o.Z _ (locksOf L (E.set y .bot) ++ o.H)
    rw [locksOf_congr hEroot]
    refine HeapOk.congr_T hH (fun m => ?_)
    have := cntE_set hC.envNd y .bot m
    rw [hEy] at this
    simp only [shc, Option.getD] at this ⊢
    omega

end

/-! ## Frische Variablen binden -/

theorem Step.bindOne {Γ₁ : Ctx} {s₁ : St} {E₁ : Env} {V V₁ Vr : LSet} {x : Var} {v : Val} {t : Ty}
    {D : List Var} {W : Loc → Nat}
    (h₁ : Step P Γ L s E G o Γ₁ L s₁ E₁ V) (hext : Ext Γ Γ₁ D)
    (hH₁ : HeapC P L s₁ E₁ o (fun l => shc l v + W l))
    (hv : VT P s₁ v t V₁) (hsub : Sub V₁ V) (hd : Disj V (Occ Γ₁ s₁ E₁ G))
    (hdF : Disj V (Foreign s₁ o.Z)) (hx : Γ₁.get x = none)
    (ht : t.storage = true) (hr : Sub Vr V) (hrd : Disj Vr V₁) :
    Step P Γ L s E G o ((x, t, true) :: Γ₁) L s₁ (E₁.set x v) Vr ∧
      Disj Vr (Occ ((x, t, true) :: Γ₁) s₁ (E₁.set x v) G) ∧
      HeapC P L s₁ (E₁.set x v) o W := by
  have hF₁ := h₁.frame
  have hC₁ := h₁.frameC
  have hp : ∀ c, Prot L G c → c.root ≠ x := by
    intro c hc h
    have := (hF₁.prot_base hc).1; rw [h, hx] at this; cases this
  have hlit : ∀ (j : Nat) (κ : Kind) (q : Place), L[j]? = some (κ, q) → q.root ≠ x := by
    intro j κ q hj h
    have := hF₁.loans.roots j κ q hj; rw [h, hx] at this; cases this
  have hocc : ∀ w, Occ ((x, t, true) :: Γ₁) s₁ (E₁.set x v) G w → V₁ w ∨ Occ Γ₁ s₁ E₁ G w := by
    rintro w (⟨y, C, z, l, h1, h2, h3⟩ | ⟨κ, b, C, l, h1, hg, h2, h3⟩)
    · by_cases hyx : y = x
      · subst hyx; rw [Env.get_set_self] at h2; cases h2; exact Or.inl (hv.foot rfl h3)
      · rw [Ctx.get_cons_ne _ _ (Ne.symm hyx)] at h1; rw [Env.get_set_ne _ _ hyx] at h2
        exact Or.inr (Or.inl ⟨y, C, z, l, h1, h2, h3⟩)
    · by_cases hbx : b = x
      · subst hbx; rw [Ctx.get_cons_self] at h1; cases h1; cases κ <;> simp [brw, Ty.storage] at ht
      · rw [Ctx.get_cons_ne _ _ (Ne.symm hbx)] at h1; rw [Env.get_set_ne _ _ hbx] at h2
        exact Or.inr (Or.inr ⟨κ, b, C, l, h1, hg, h2, h3⟩)
  have hSI : StepIn P Γ₁ L s₁ E₁ G o V ((x, t, true) :: Γ₁) L s₁ (E₁.set x v) Vr := by
    refine ⟨hF₁.push hx ht (hv.varOk x true) ?_,
      hC₁.push hx ht (fun l hl w hw hf => hdF w (hsub w (hv.foot hl hw)) hf),
      fun _ _ _ => Sim.refl _, ?_, fun _ h => Or.inl h, fun _ h => Or.inl h, Keep.refl _,
      fun c hc => target_set_ne (hp c hc), ?_, fun j κ q hj => Env.get_set_ne _ _ (hlit j κ q hj),
      fun _ _ _ _ _ _ _ h => h⟩
    · intro l' hl w hw h
      have hV := hsub w (hv.foot hl hw)
      rcases h with ⟨y, hy⟩ | ⟨κ, b, hb⟩
      · exact hd w hV (Or.inl ⟨y, hy⟩)
      · exact hd w hV (Or.inr ⟨κ, b, hb⟩)
    · intro w hw
      rcases hw with hw | hw
      · rcases res_push hx ht hw with ⟨l, hl, hf⟩ | h
        · exact Or.inr (Or.inr (Or.inl (hsub w (hv.foot hl hf))))
        · exact Or.inl h
      · exact Or.inr (Or.inr (Or.inl (hr w hw)))
    · intro y κ C hy
      apply Env.get_set_ne
      rintro rfl; rw [hx] at hy; cases hy
  refine ⟨h₁.trans_in hSI ⟨[], by simp⟩ hext (Disj.not_frz hF₁ hH₁ hd hdF), ?_, ?_⟩
  · intro w h1 h2
    rcases hocc w h2 with h | h
    · exact hrd w h1 h
    · exact hd w (hr w h1) h
  · show HeapOk P s₁ o.Z _ (locksOf L (E₁.set x v) ++ o.H)
    rw [locksOf_congr (fun j κ q hj => Env.get_set_ne _ _ (hlit j κ q hj))]
    refine HeapOk.congr_T hH₁ (fun m => ?_)
    have h1 := cntE_set hC₁.envNd x v m
    have h0 : shc m ((E₁.get x).getD .bot) = 0 := by
      cases he : E₁.get x with
      | none => rfl
      | some w =>
        have := hF₁.stale x w hx he
        cases w <;> simp [Val.weak, shc] at this ⊢
    simp only; omega

theorem FT.length_eq {s : St} : ∀ {fs : List (FName × Val)} {ts : List (Ty × FName)} {F : LSet},
    FT P s fs ts F → fs.length = ts.length
  | _, _, _, .nil => rfl
  | _, _, _, .cons _ hf _ => by simp [hf.length_eq]

theorem FT.split {s : St} : ∀ (k : Nat) {fs : List (FName × Val)} {ts : List (Ty × FName)} {F : LSet},
    FT P s fs ts F → ∃ F₁ F₂, Sub F₁ F ∧ Sub F₂ F ∧ Disj F₁ F₂ ∧
      FT P s (fs.take k) (ts.take k) F₁ ∧ FT P s (fs.drop k) (ts.drop k) F₂
  | 0, _, _, _, h => ⟨emp, _, fun _ h => h.elim, fun _ h => h, fun _ h _ => h, .nil, h⟩
  | _ + 1, _, _, _, .nil => ⟨emp, emp, fun _ h => h, fun _ h => h, fun _ h _ => h, .nil, .nil⟩
  | k + 1, _, _, _, .cons (F₁ := A) (F₂ := B) hv hf hd => by
    obtain ⟨F₁, F₂, h1, h2, h3, h4, h5⟩ := FT.split k hf
    refine ⟨uni A F₁, F₂, fun x hx => hx.imp id (h1 x), fun x hx => Or.inr (h2 x hx), ?_,
      .cons hv h4 (fun x ha hb => hd x ha (h1 x hb)), h5⟩
    rintro x (ha | hb) hc
    · exact hd x ha (h2 x hc)
    · exact h3 x hb hc

theorem Step.bindAll (hT : TableOk P) {s₁ : St} : ∀ (xs : List (Ty × Var)) {Γ₁ : Ctx} {E₁ : Env} {V : LSet}
    {D : List Var} {fs : List (FName × Val)} {ts : List (Ty × FName)} {F : LSet},
    Step P Γ L s E G o Γ₁ L s₁ E₁ V → Ext Γ Γ₁ D → FT P s₁ fs ts F →
    HeapC P L s₁ E₁ o (fun l => lcnt l (fs.map Prod.snd)) → xs.length = fs.length → (ts.zip xs).all (fun e => P.subTy e.1.1 e.2.1) = true →
    (∀ e ∈ xs, e.1.storage = true ∧ Γ₁.get e.2 = none) → (xs.map Prod.snd).Nodup →
    Sub F V → Disj V (Occ Γ₁ s₁ E₁ G) → Disj V (Foreign s₁ o.Z) →
    SPost P Γ L s E G o ((xs.map (fun e => (e.2, e.1, true))).reverse ++ Γ₁)
      (s₁, (xs.zip fs).foldl (fun E' e => E'.set e.1.2 e.2.2) E₁)
  | [], _, _, _, _, fs, _, _, h₁, _, _, hH, hlen, _, _, _, _, _, _ => by
    have : fs = [] := List.eq_nil_of_length_eq_zero hlen.symm
    subst this
    exact ⟨by simpa using h₁.monoV (fun _ h => h.elim), HeapOk.congr_T hH (fun _ => rfl)⟩
  | _ :: _, _, _, _, _, _, _, _, _, _, .nil, _, hlen, _, _, _, _, _, _ => by cases hlen
  | (t, x) :: xs, Γ₁, E₁, V, D, _, _, _, h₁, hext,
      .cons (f := f) (v := v) (t := T) (F₁ := A) (F₂ := B) hv hf hd, hH,
      hlen, hsub, hfr, hnd, hFV, hdV, hdF => by
    simp only [List.zip_cons_cons, List.all_cons, Bool.and_eq_true] at hsub
    obtain ⟨hst, hx⟩ := hfr (t, x) (List.mem_cons_self ..)
    simp only [List.map_cons, List.nodup_cons] at hnd
    obtain ⟨hxn, hnd'⟩ := hnd
    obtain ⟨h₂, hd₂, hH₂⟩ := h₁.bindOne hext (HeapOk.congr_T hH (fun _ => rfl)) (hv.sub hT hsub.1)
      (fun w h => hFV w (Or.inl h)) hdV hdF hx hst
      (fun w h => hFV w (Or.inr h)) (fun w h1 h2 => hd w h2 h1)
    have hext' : Ext Γ ((x, t, true) :: Γ₁) (D ++ [x]) :=
      hext.trans ((Ext.refl Γ₁).cons (by simp [Ctx.fresh, hx]) hst)
    have hfr' : ∀ e ∈ xs, e.1.storage = true ∧ Ctx.get ((x, t, true) :: Γ₁) e.2 = none := by
      intro e he
      obtain ⟨h1, h2⟩ := hfr e (List.mem_cons_of_mem _ he)
      have hne : e.2 ≠ x := by
        rintro h; apply hxn; rw [← h]; exact List.mem_map_of_mem he
      exact ⟨h1, by rw [Ctx.get_cons_ne _ _ (Ne.symm hne)]; exact h2⟩
    have := Step.bindAll hT xs h₂ hext' hf hH₂ (by simpa using hlen) hsub.2 hfr' hnd' (fun _ h => h) hd₂
      (fun w h1 h2 => hdF w (hFV w (Or.inr h1)) h2)
    simp only [List.map_cons, List.reverse_cons, List.append_assoc, List.singleton_append,
      List.zip_cons_cons, List.foldl_cons]
    exact this

/-! ## Zerlegen -/

section
variable (hWT : WellTyped P)
include hWT

theorem spec_unpack {n : Nat} (ih : AllSpec P n) {ln : Nat} {xs : List (Ty × Var)} {y : Var} {Γ' : Ctx}
    (hty : StmtTy P Γ L (.unpack ln xs y) Γ') (hF : FrameOk P Γ L s E G) (hC : FrameC Γ L s E G o)
    (hH : HeapC P L s E o (fun _ => 0)) :
    (evalS P (n + 1) s E (.unpack ln xs y)).Safe (SPost P Γ L s E G o Γ') := by
  have hT := hWT.table
  cases hty with
  | @R_5_25_unpack _ _ _ _ _ c hy ha hdt hlen hkn hsubT hfr hnd =>
  obtain ⟨v, hEy, hv⟩ := hF.vars y _ _ hy
  rcases hv with ⟨_, h⟩ | ⟨l, F, rfl, hO, hU⟩
  · cases h
  have hEnv : envVal E y = .ok (.own l) := by simp [envVal, hEy]
  obtain ⟨cd, fs, k0, hcell, hcd⟩ := hO.cell
  have hk0 : k0 = none := hU cd fs k0 hcell
  subst hk0
  simp only [evalS, Out.bind_def, hEnv, Out.bind, liveCell_ok hcell]
  obtain ⟨hmv, hmd, hHy⟩ := Step.moveOut hF hC hH hy ha hEy hO
  have hFy := hmv.frame
  have hCy := hmv.frameC
  have hHys : HeapOk P s o.Z (fun m => o.X m + cntE (E.set y .bot) m)
      (locksOf L (E.set y .bot) ++ o.H) := HeapOk.congr_T hHy (fun m => by simp)
  have hFF : Disj F (Foreign s o.Z) := fun w hw => hC.own y c true l hy hEy w ((hO.foot w).mp hw)
  have hAR : Disj F (Regs s o.Z) := fun w h1 h2 => hFF w h1 (Or.inl h2)
  have hpin : Pinned (locksOf L (E.set y .bot) ++ o.H) (fun m => o.X m + cntE (E.set y .bot) m) := by
    intro h hh
    rcases List.mem_append.mp hh with hh | hh
    · obtain ⟨j, q, _, hq⟩ := mem_locksOf.mp hh
      have := cntE_pos hq; show 0 < o.X h.1 + cntE (E.set y .bot) h.1; omega
    · have := hCy.opin h hh; show 0 < o.X h.1 + cntE (E.set y .bot) h.1; omega
  have hOd : ObjT P s l cd F := hO.retype hcell (Program.sub_refl hT (Program.sub_known hT hcd).1)
  refine Out.Safe.seqB (ih.dtors s l cd fs none F (P.dtors cd) o.Z _ _ hcell (fun e h => by cases h)
    hOd hFF hHys hpin (fun b hb => Program.dtor_found hb)) ?_
  rintro s₁ ⟨hD₁, c₁, fs₁, k₁, F₁, hc₁, hk₁, hO₁, hF₁, hFF₁⟩
  cases hO₁ with
  | @mk _ c₂ fs₂ k₂ _ F₁' hc₂ hs₁ hn₁ hf₁ hl₁ =>
  rw [hc₁] at hc₂; cases hc₂
  have hc1d : c₁ = cd := by
    rcases hD₁.keep.live l cd fs none hcell with h | ⟨fs', k', h⟩ <;> rw [h] at hc₁ <;> cases hc₁; rfl
  subst c₁
  simp only [liveCell_ok hc₁]
  obtain ⟨ext, hext⟩ := Program.fields_sub hT hcd
  have hk : xs.length ≤ fs₁.length := by
    rw [hf₁.length_eq, hext, List.length_append, ← hlen]; omega
  rw [if_pos hk]
  obtain ⟨Fa, Fb, hsa, hsb, hdab, hfta, hftb⟩ := FT.split xs.length hf₁
  -- die Zelle geht in die Freigabe, die hinteren Felder werden freigegeben
  have hZl : o.Z l = false := by
    cases hz : o.Z l
    · rfl
    · exact (hFF l hO.mem (Or.inr hz)).elim
  have hlR : ¬ Regs s₁ o.Z l := fun h => hFF₁ l (ObjT.mk hc₁ hs₁ hn₁ hf₁ hl₁).mem (Or.inl h)
  have hH₂ := hD₁.heap.zombAdd hc₁ hk₁ hZl hlR
  obtain ⟨Z', hZ'⟩ : ∃ Z' : Loc → Bool, Z' = fun i => o.Z i || i == l := ⟨_, rfl⟩
  rw [← hZ'] at hH₂
  have hRegsZ' : ∀ x, Regs s₁ Z' x → Regs s₁ o.Z x := by
    rintro x ⟨m, ⟨hz, h⟩, hx⟩
    exact ⟨m, ⟨by rw [hZ'] at hz; simp at hz; exact hz.1, h⟩, hx⟩
  have hFF' : Disj Fb (Foreign s₁ Z') := by
    rintro x hx (h | hz)
    · exact hFF₁ x (Or.inr (hsb x hx)) (Or.inl (hRegsZ' x h))
    · rw [hZ'] at hz
      simp at hz
      rcases hz with hz | rfl
      · exact hFF₁ x (Or.inr (hsb x hx)) (Or.inr hz)
      · exact hl₁ (hsb _ hx)
  have hH₂' : HeapOk P s₁ Z' (fun m => (o.X m + cntE (E.set y .bot) m +
      lcnt m ((fs₁.take xs.length).map Prod.snd)) + lcnt m ((fs₁.drop xs.length).map Prod.snd).reverse)
      (locksOf L (E.set y .bot) ++ o.H) := by
    refine hH₂.congr_T (fun m => ?_)
    have := congrArg (fun vs => lcnt m vs) (congrArg (List.map Prod.snd) (List.take_append_drop xs.length fs₁))
    simp only [List.map_append, lcnt_append] at this
    simp only [lcnt_reverse]
    omega
  refine Out.Safe.seqB (ih.dropAll s₁ _ Fb Z' _ _ hftb.dropList hFF' hH₂'
    (fun h hh => by have := hpin h hh; dsimp only at this ⊢; omega)) ?_
  rintro s₂ hD₂
  have hl₂ : Sim (s₂.cell l) (s₁.cell l) := by
    refine hD₂.unch l (St.cell_lt hc₁) ?_
    rintro (h | ⟨m, ha, _, hm⟩)
    · exact hl₁ (hsb l h)
    · exact hlR (hRegsZ' l ⟨m, ha, hm⟩)
  rw [hc₁] at hl₂
  obtain ⟨k₃, hc₃, _⟩ := Sim.lv hl₂
  simp only [liveCell_ok hc₃]
  have hlt₃ := St.cell_lt hc₃
  have hH₂'' := hD₂.heap
  rw [hZ'] at hH₂''
  have hH₃ : HeapOk P (s₂.setCell l .dead) o.Z (fun m => o.X m + cntE (E.set y .bot) m +
      lcnt m ((fs₁.take xs.length).map Prod.snd)) (locksOf L (E.set y .bot) ++ o.H) :=
    hH₂''.kill hZl ⟨_, _, _, hc₃⟩
  have hfree₁ := Free.back hHys hD₁.heap hD₁.unch hAR hD₁.keep hD₁.regs
  have hkeep₁₃ : Keep s₁ (s₂.setCell l .dead) := hD₂.keep.trans (keep_kill hc₃)
  have hkeep : Keep s (s₂.setCell l .dead) := hD₁.keep.trans hkeep₁₃
  have hunch : Unch s (s₂.setCell l .dead) (uni F (Free s o.Z (locksOf L (E.set y .bot) ++ o.H))) := by
    intro x hx hn
    have hxl : x ≠ l := by rintro rfl; exact hn (Or.inl hO.mem)
    rw [St.cell_setCell_ne (Ne.symm hxl)]
    refine Sim.trans (hD₂.unch x (Nat.lt_of_lt_of_le hx hD₁.keep.size) ?_) (hD₁.unch x hx hn)
    rintro (h | ⟨m, ha, hun, hm⟩)
    · rcases hF₁ x (Or.inr (hsb x h)) with h | h | h
      · exact hn (Or.inl h)
      · exact hn (Or.inr h)
      · omega
    · have hm' : Free s₁ o.Z (locksOf L (E.set y .bot) ++ o.H) x :=
        ⟨m, ⟨by have := ha.1; rw [hZ'] at this; simp at this; exact this.1, ha.2⟩, hun, hm⟩
      rcases hfree₁ x hm' with h | h | h
      · exact hn (Or.inr h)
      · exact hn (Or.inl h)
      · omega
  have hregs₁ : ∀ x, Regs (s₂.setCell l .dead) o.Z x → Regs s₁ o.Z x ∨ Fb x ∨ s₁.heap.size ≤ x := by
    intro x hx
    have h₂ := hH₂''.regs_kill ⟨_, _, _, hc₃⟩ hx
    rw [← hZ'] at h₂
    rcases hD₂.regs x h₂ with h | h | h
    · exact Or.inl (hRegsZ' x h)
    · exact Or.inr (Or.inl h)
    · exact Or.inr (Or.inr h)
  have hregs : ∀ x, Regs (s₂.setCell l .dead) o.Z x → Regs s o.Z x ∨ F x ∨ s.heap.size ≤ x := by
    intro x hx
    rcases hregs₁ x hx with h | h | h
    · rcases hD₁.regs x h with h | h | h
      · exact Or.inl h
      · exact Or.inr (Or.inl h)
      · exact Or.inr (Or.inr h)
    · rcases hF₁ x (Or.inr (hsb x h)) with h | h | h
      · exact Or.inr (Or.inl h)
      · exact Or.inl h.regs
      · exact Or.inr (Or.inr h)
    · exact Or.inr (Or.inr (Nat.le_trans hD₁.keep.size h))
  obtain ⟨hSI, hocc⟩ := StepIn.ofPost (A := F) hFy hCy hHys hkeep hunch hmd hAR
    (fun a b ha hab => (hO.foot b).mpr (Foot.trans ((hO.foot a).mp ha) hab)) hregs hH₃
  have hIn : StepIn P (Γ.set y (.own c, false)) L s (E.set y .bot) G o F (Γ.set y (.own c, false)) L
      (s₂.setCell l .dead) (E.set y .bot) Fa :=
    { hSI with
      incl := by
        rintro x (hr | hr)
        · exact hSI.incl x (Or.inl hr)
        · rcases hF₁ x (Or.inr (hsa x hr)) with h | h | h
          · exact Or.inr (Or.inr (Or.inl h))
          · exact Or.inr (Or.inl (Free.sub_mono h))
          · exact Or.inr (Or.inr (Or.inr h)) }
  have hAB := Step.trans_in hmv hIn ⟨[], by simp⟩
    (Ext.set hy (fun κ C h => by cases κ <;> cases h)) (Disj.not_frz hFy hHy hmd hFF)
  have hFa₁ : ∀ x, Fa x → x < s₁.heap.size := by
    intro x hx
    obtain ⟨c', fs', k', h⟩ := hf₁.live x (hsa x hx)
    exact St.cell_lt h
  have hdF₁ : Disj Fa (Occ (Γ.set y (.own c, false)) (s₂.setCell l .dead) (E.set y .bot) G) := by
    rw [hocc]
    intro x h1 h2
    rcases hF₁ x (Or.inr (hsa x h1)) with h | h | h
    · exact hmd x h h2
    · exact hCy.occ_not_free hFy hHys h2 (Free.sub_mono h)
    · exact absurd (hFy.occ_lt h2) (Nat.not_lt.mpr h)
  have hFaF : Disj Fa (Foreign (s₂.setCell l .dead) o.Z) := by
    rintro x hx (h | hz)
    · rcases hregs₁ x h with h | h | h
      · exact hFF₁ x (Or.inr (hsa x hx)) (Or.inl h)
      · exact hdab x hx h
      · exact absurd (hFa₁ x hx) (Nat.not_lt.mpr h)
    · exact hFF₁ x (Or.inr (hsa x hx)) (Or.inr hz)
  -- die Felder von C an die Variablen
  have hft3 : FT P (s₂.setCell l .dead) (fs₁.take xs.length) ((P.fields cd).take xs.length) Fa := by
    refine hfta.frame (fun w hw => ?_) hkeep₁₃
    have hne : l ≠ w := by rintro rfl; exact hl₁ (hsa l hw)
    rw [St.cell_setCell_ne hne]
    refine hD₂.unch w (hFa₁ w hw) ?_
    rintro (h | h)
    · exact hdab w hw h
    · exact hFF₁ w (Or.inr (hsa w hw)) (Or.inl (hRegsZ' w h.regs))
  rw [hext, List.take_left' hlen] at hft3
  have hfr' : ∀ e ∈ xs, e.1.storage = true ∧ (Γ.set y (.own c, false)).get e.2 = none := by
    intro e he
    have := List.all_eq_true.mp hfr e he
    simp only [Bool.and_eq_true] at this
    obtain ⟨h1, h2⟩ := this
    have h0 : Γ.get e.2 = none := by simpa [Ctx.fresh] using h2
    have hne : e.2 ≠ y := by rintro h; rw [h, hy] at h0; cases h0
    exact ⟨h1, by rw [Ctx.get_set_ne _ _ hne]; exact h0⟩
  have hlen' : xs.length = (fs₁.take xs.length).length := by simp; omega
  have hfin := Step.bindAll hT xs hAB (Ext.set hy (fun κ C h => by cases κ <;> cases h)) hft3 hH₃ hlen'
    hsubT hfr' hnd (fun _ h => h) hdF₁ hFaF
  have heq : ((xs.zip fs₁).foldl (fun E' e => E'.set e.1.2 e.2.2) E).set y .bot =
      (xs.zip (fs₁.take xs.length)).foldl (fun E' e => E'.set e.1.2 e.2.2) (E.set y .bot) := by
    rw [← zip_take_length xs fs₁]
    refine (foldl_set_y _ .bot E (fun e he h => ?_) (by rw [hEy]; rfl)).symm
    have hm := (List.of_mem_zip he).1
    have := (hfr' e.1 hm).2
    rw [h, Ctx.get_set_self (by simp [hy])] at this; cases this
  show SPost P Γ L s E G o _ (_, _)
  rw [heq]
  exact hfin

end

end FCres
