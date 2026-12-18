import FCres.Proof.Steps
import FCres.Proof.SafeDrop

/-!
# Stufe B, Ausdrücke

Die Fälle von `SpecE` im Nachfolger: Zahl, `copy`, `move`, `new`, `replace`, Aufruf, Operator.
`share` kommt nicht vor (`NoShare`), `demote` braucht einen `shared`-Wert, den es dann nicht gibt.
-/

namespace FCres

set_option linter.unusedSectionVars false
variable [Bolt]

open LSet

variable {P : Program} {Γ : Ctx} {L : Loans} {s : St} {E : Env} {G : Ghost}

/-! ## Variablen setzen: Bäume und Bereiche -/

theorem ownTree_set_ne {x y : Var} {e : Ty × Bool} {v : Val} (hy : y ≠ x) :
    OwnTree (Γ.set x e) s (E.set x v) y = OwnTree Γ s E y := by
  funext w; simp only [OwnTree, Ctx.get_set_ne _ _ hy, Env.get_set_ne _ _ hy]

theorem baseReg_set {x : Var} {t : Ty} {z z' : Bool} (hx : Γ.get x = some (t, z))
    (ht : t.storage = true) {v : Val} (κ : Kind) (b : Var) :
    BaseReg (Γ.set x (t, z')) s (E.set x v) G κ b = BaseReg Γ s E G κ b := by
  funext w
  by_cases hb : b = x
  · subst hb
    simp only [BaseReg, Ctx.get_set_self (show (Γ.get b).isSome by simp [hx]), hx]
    apply propext; constructor
    · rintro ⟨C, l, h, _⟩; cases h; cases κ <;> simp [brw, Ty.storage] at ht
    · rintro ⟨C, l, h, _⟩; cases h; cases κ <;> simp [brw, Ty.storage] at ht
  · simp only [BaseReg, Ctx.get_set_ne _ _ hb, Env.get_set_ne _ _ hb]

theorem ownTree_set_self {x : Var} {e : Ty × Bool} {v : Val} {w : Loc}
    (h : OwnTree (Γ.set x e) s (E.set x v) x w) : ∃ l, v = .own l ∧ Foot s l w := by
  obtain ⟨C, z, l, _, h2, h3⟩ := h
  rw [Env.get_set_self] at h2; cases h2; exact ⟨l, rfl, h3⟩

/-- Was nach dem Setzen belegt ist: der neue Baum oder etwas, das vorher belegt war. -/
theorem occ_set {x : Var} {t : Ty} {z z' : Bool} (hx : Γ.get x = some (t, z))
    (ht : t.storage = true) {v : Val} {w : Loc} (h : Occ (Γ.set x (t, z')) s (E.set x v) G w) :
    (∃ l, v = .own l ∧ Foot s l w) ∨ (∃ y, y ≠ x ∧ OwnTree Γ s E y w) ∨
      ∃ κ b, BaseReg Γ s E G κ b w := by
  rcases h with ⟨y, hy⟩ | ⟨κ, b, hb⟩
  · by_cases hyx : y = x
    · subst hyx; exact Or.inl (ownTree_set_self hy)
    · rw [ownTree_set_ne hyx] at hy; exact Or.inr (Or.inl ⟨y, hyx, hy⟩)
  · rw [baseReg_set hx ht] at hb; exact Or.inr (Or.inr ⟨κ, b, hb⟩)

theorem res_set {x : Var} {t : Ty} {z z' : Bool} (hx : Γ.get x = some (t, z))
    (ht : t.storage = true) {v : Val} {w : Loc} (h : Res (Γ.set x (t, z')) s (E.set x v) G w) :
    (∃ l, v = .own l ∧ Foot s l w) ∨ Res Γ s E G w := by
  rcases h with ⟨y, hy⟩ | ⟨b, hb⟩
  · by_cases hyx : y = x
    · subst hyx; exact Or.inl (ownTree_set_self hy)
    · rw [ownTree_set_ne hyx] at hy; exact Or.inr (Or.inl ⟨y, hy⟩)
  · rw [baseReg_set hx ht] at hb; exact Or.inr (Or.inr ⟨b, hb⟩)

theorem envB_set {x : Var} {t : Ty} {z : Bool} (hx : Γ.get x = some (t, z)) (ht : t.storage = true)
    {v : Val} : ∀ y κ C, Γ.get y = some (brw κ C, true) → (E.set x v).get y = E.get y := by
  intro y κ C hy
  apply Env.get_set_ne
  rintro rfl; rw [hx] at hy; cases hy; cases κ <;> simp [brw, Ty.storage] at ht

/-! ## Typen ohne `shared` -/

theorem subTy_brw_storage {k : Kind} {c : CName} {T : Ty} (h : P.subTy (brw k c) T = true) :
    T.storage = false := by
  cases k <;> cases T <;> simp [brw, Program.subTy, Ty.storage] at h ⊢

theorem ExprTy.noSh_share {Γ L ln e S Γ'} (_ : ExprTy P Γ L (.share ln e) S Γ') :
    (Expr.share ln e).noSh = false := rfl

/-! ## Werte für Felder -/

theorem ArgVals.fields {s₁ : St} {E₁ : Env} : ∀ {Ts : List Ty} {vs : List Val} {Lb : Loans} {W : LSet},
    ArgVals P s₁ E₁ G Ts vs Lb W → (∀ T ∈ Ts, T.storage = true) →
    Lb = [] ∧ ∀ fl : List (Ty × FName), fl.map Prod.fst = Ts →
      vs.length = fl.length ∧ FT P s₁ ((fl.map Prod.snd).zip vs) fl W
  | _, _, _, _, .nil, _ => ⟨rfl, fun fl h => by
      cases fl with
      | nil => exact ⟨rfl, .nil⟩
      | cons _ _ => cases h⟩
  | _, _, _, _, .val (T := T) hv hd rest, hs => by
    obtain ⟨h1, h2⟩ := rest.fields (fun T' h => hs T' (List.mem_cons_of_mem _ h))
    refine ⟨h1, fun fl hfl => ?_⟩
    cases fl with
    | nil => cases hfl
    | cons e fl =>
      obtain ⟨t, f⟩ := e
      simp only [List.map_cons, List.cons.injEq] at hfl
      obtain ⟨rfl, hfl⟩ := hfl
      obtain ⟨hl, hft⟩ := h2 fl hfl
      exact ⟨by simp [hl], by simpa using FT.cons hv hft hd⟩
  | _, _, _, _, .brw hsub _ _ _, hs => by
    have := hs _ (List.mem_cons_self ..)
    rw [subTy_brw_storage hsub] at this; cases this

theorem ArgVals.lt {s₁ : St} {E₁ : Env} : ∀ {Ts : List Ty} {vs : List Val} {Lb : Loans} {W : LSet},
    ArgVals P s₁ E₁ G Ts vs Lb W → ∀ {l}, W l → l < s₁.heap.size
  | _, _, _, _, .nil, _, h => h.elim
  | _, _, _, _, .val hv _ rest, _, h => h.elim (fun h => hv.lt h) (fun h => rest.lt h)
  | _, _, _, _, .brw _ _ _ rest, _, h => rest.lt h

section
variable (hWT : WellTyped P) (hNS : NoShare P)
include hWT

/-! ## Die Fälle -/

omit hWT in
theorem spec_e_num {n : Nat} {ln : Nat} {k : Int} {Γ' : Ctx} {S : Ty}
    (hty : ExprTy P Γ L (.num ln k) S Γ') (hF : FrameOk P Γ L s E G) :
    (evalE P (n + 1) s E (.num ln k)).Safe (EPost P Γ L s E G S Γ') := by
  cases hty
  exact ⟨emp, Step.refl hF, .int k, fun _ h _ => h⟩

theorem spec_e_copy {n : Nat} {ln : Nat} {p : Place} {Γ' : Ctx} {S : Ty}
    (hty : ExprTy P Γ L (.copy ln p) S Γ') (hF : FrameOk P Γ L s E G) :
    (evalE P (n + 1) s E (.copy ln p)).Safe (EPost P Γ L s E G S Γ') := by
  cases hty with
  | R_5_2_copy hp hc ha =>
  obtain ⟨v, hv, hok⟩ := hF.readVal hWT.table hp
  cases S with
  | int =>
    obtain ⟨k, rfl⟩ := hok
    simp only [evalE, Out.bind_def, Out.bind, hv]
    split
    · exact ⟨emp, Step.refl hF, .int k, fun _ h _ => h⟩
    · rw [hF.checkAccess_ok p .ro]
      exact ⟨emp, Step.refl hF, .int k, fun _ h _ => h⟩
  | shared c => exact hok.elim
  | weak c => exact hok.elim
  | own c => simp [Ty.copyable] at hc
  | ref c => simp [Ty.copyable] at hc
  | mutb c => simp [Ty.copyable] at hc

omit hWT in
theorem spec_e_move {n : Nat} {ln : Nat} {x : Var} {Γ' : Ctx} {S : Ty}
    (hty : ExprTy P Γ L (.move ln x) S Γ') (hF : FrameOk P Γ L s E G) :
    (evalE P (n + 1) s E (.move ln x)).Safe (EPost P Γ L s E G S Γ') := by
  cases hty with
  | R_5_3_move hx hm ha =>
  cases S with
  | own C =>
    obtain ⟨v, hEx, hv⟩ := hF.vars x _ _ hx
    rcases hv with ⟨_, h⟩ | ⟨l, F, rfl, hO⟩
    · cases h
    have hEnv : envVal E x = .ok (.own l) := by simp [envVal, hEx]
    simp only [evalE, Out.bind_def, hEnv, Out.bind]
    have ht : (Ty.own C).storage = true := rfl
    have hg := hF.ghost_ne hx ht
    have hp : ∀ c, Prot L G c → c.root ≠ x :=
      fun c hc => move_prot hF.loans ha (by simp [writable, Ctx.rootTy, hx, Place.root]) hg hc
    have hfr : FrameOk P (Γ.set x (.own C, false)) L s (E.set x .bot) G := by
      refine hF.setVar hx ht hp ⟨.bot, Env.get_set_self _ _ _, Or.inl ⟨rfl, rfl⟩⟩ ?_
      intro l' h; cases h
    have hFx : ∀ w, F w → OwnTree Γ s E x w := fun w hw => ⟨C, true, l, hx, hEx, (hO.foot w).mp hw⟩
    refine ⟨F, ⟨hfr, fun _ _ _ => rfl, ?_, Keep.refl s, fun c hc => target_set_ne (hp c hc),
      envB_set hx ht⟩, .own hO, ?_⟩
    · intro w hw
      rcases hw with hw | hw
      · rcases res_set hx ht hw with ⟨l', h, _⟩ | h
        · cases h
        · exact Or.inl h
      · exact Or.inl (Or.inl ⟨x, hFx w hw⟩)
    · intro w h1 h2
      rcases occ_set hx ht h2 with ⟨l', h, _⟩ | ⟨y, hyx, hy⟩ | ⟨κ, b, hb⟩
      · cases h
      · exact hF.disjOwn x y (Ne.symm hyx) w (hFx w h1) hy
      · exact hF.disjOB x b w (hFx w h1) (by cases κ; exact Or.inl hb; exact Or.inr hb)
  | shared C => exact (hF.vars x _ _ hx).elim
  | int => simp [Ty.movable] at hm
  | weak C => simp [Ty.movable] at hm
  | ref C => simp [Ty.movable] at hm
  | mutb C => simp [Ty.movable] at hm

omit hWT in
theorem spec_e_bin {n : Nat} (ih : AllSpec P n) {ln : Nat} {op : BinOp} {a b : Expr} {Γ' : Ctx}
    {S : Ty} (hty : ExprTy P Γ L (.bin ln op a b) S Γ') (hns : (Expr.bin ln op a b).noSh = true)
    (hF : FrameOk P Γ L s E G) :
    (evalE P (n + 1) s E (.bin ln op a b)).Safe (EPost P Γ L s E G S Γ') := by
  cases hty with
  | bin ha hb =>
  simp only [Expr.noSh, Bool.and_eq_true] at hns
  simp only [evalE, Out.bind_def]
  refine Out.Safe.seqB (ih.e _ _ _ _ _ _ _ _ ha hns.1 hF) ?_
  rintro ⟨va, s₁, E₁⟩ ⟨V₁, h₁, hva, _⟩
  refine Out.Safe.seqB (ih.e _ _ _ _ _ _ _ _ hb hns.2 h₁.frame) ?_
  rintro ⟨vb, s₂, E₂⟩ ⟨V₂, h₂, hvb, _⟩
  cases hva with
  | int x =>
  cases hvb with
  | int y =>
  exact ⟨emp, (h₁.trans h₂ ⟨[], by simp⟩ ha.ext).monoV (fun _ h => h.elim), .int _, fun _ h _ => h⟩

omit hWT in
theorem spec_e_demote {n : Nat} (ih : AllSpec P n) {ln : Nat} {e : Expr} {Γ' : Ctx}
    {S : Ty} (hty : ExprTy P Γ L (.demote ln e) S Γ') (hns : (Expr.demote ln e).noSh = true)
    (hF : FrameOk P Γ L s E G) :
    (evalE P (n + 1) s E (.demote ln e)).Safe (EPost P Γ L s E G S Γ') := by
  cases hty with
  | R_5_6_demote he =>
  simp only [evalE, Out.bind_def]
  refine Out.Safe.seqB (ih.e _ _ _ _ _ _ _ _ he hns hF) ?_
  rintro ⟨v, s₁, E₁⟩ ⟨V₁, _, hv, _⟩
  exact (VT.not_shared hv).elim

omit hWT in
theorem spec_e_call {n : Nat} (ih : AllSpec P n) {ln : Nat} {p : Place} {m : MName} {as : Args}
    {Γ' : Ctx} {S : Ty} (hty : ExprTy P Γ L (.call ln p m as) S Γ')
    (hns : (Expr.call ln p m as).noSh = true) (hF : FrameOk P Γ L s E G) :
    (evalE P (n + 1) s E (.call ln p m as)).Safe (EPost P Γ L s E G S Γ') := by
  cases hty with
  | R_5_10_call hp hc hm hst ha hw has =>
  simp only [evalE, Out.bind_def]
  refine Out.Safe.seqB (ih.call _ _ _ _ _ _ _ _ _ _ _ _ _ hp hc hm ha hw has hns hF) ?_
  rintro ⟨v, s₁, E₁, h₀, hs⟩ ⟨rfl, rfl, V, hstep, _, hret, _⟩
  obtain ⟨hvt, hd⟩ := hret hst
  exact ⟨V, hstep.dropL hF, hvt, hd⟩

theorem spec_e_replace {n : Nat} (ih : AllSpec P n) {ln : Nat} {p : Place} {f : FName} {e : Expr}
    {Γ' : Ctx} {S : Ty} (hty : ExprTy P Γ L (.replace ln p f e) S Γ')
    (hns : (Expr.replace ln p f e).noSh = true) (hF : FrameOk P Γ L s E G) :
    (evalE P (n + 1) s E (.replace ln p f e)).Safe (EPost P Γ L s E G S Γ') := by
  cases hty with
  | R_5_7_replace he hpl hsub hwr hal =>
  have hT := hWT.table
  simp only [evalE, Out.bind_def]
  refine Out.Safe.seqB (ih.e _ _ _ _ _ _ _ _ he hns hF) ?_
  rintro ⟨v, s₁, E₁⟩ ⟨V₁, h₁, hv, hd⟩
  have hF₁ := h₁.frame
  obtain ⟨o, cd, fs, w, ht, hc, hfv, hW⟩ := hF₁.write hT hpl hwr hal (hv.sub hT hsub) hd
  simp only [hF₁.checkAccess_ok, Out.bind, ht, liveCell_ok hc, hfv]
  obtain ⟨Fw, hvw, hdw, hinc⟩ := hW.old
  -- das geschriebene Objekt ist veränderbar
  have hmod : Mod Γ' L s₁ E₁ G o := by
    cases hpl with
    | O_Feld hp hcp _ =>
    obtain ⟨o', hres, _⟩ := hF₁.resolve hT hp hcp
    have : o' = o := by have := hres.1; rw [ht] at this; cases this; rfl
    subst this
    have hwp : writable Γ' p = true := by unfold writable at hwr ⊢; exact hwr
    obtain ⟨_, _, _, _, lb, _, _, hr, _, hreach⟩ := id hres
    exact ⟨hF₁.writer_res (hF₁.writer_of hres hwp) ⟨lb, hr, _, hreach⟩, hF₁.not_frz hres hwr hal⟩
  have h₂ : StepIn P Γ' L s₁ E₁ G V₁ Γ' L (s₁.setCell o (.live cd (setField fs f v) none)) E₁ Fw :=
    ⟨hW.frame, fun x _ hx => by
      have hxo : x ≠ o := by rintro rfl; exact hx (Or.inl hmod)
      exact St.cell_setCell_ne (Ne.symm hxo),
     fun x h => (hinc x h).elim Or.inl (fun h => Or.inr (Or.inl h)), hW.keep, hW.prot,
     fun _ _ _ _ => rfl⟩
  exact ⟨Fw, h₁.trans_in h₂ ⟨[], by simp⟩ he.ext hd, hvw, hdw⟩

theorem spec_e_new {n : Nat} (ih : AllSpec P n) {ln : Nat} {c : CName} {as : Args}
    {Γ' : Ctx} {S : Ty} (hty : ExprTy P Γ L (.new ln c as) S Γ')
    (hns : (Expr.new ln c as).noSh = true) (hF : FrameOk P Γ L s E G) :
    (evalE P (n + 1) s E (.new ln c as)).Safe (EPost P Γ L s E G S Γ') := by
  cases hty with
  | R_5_4_new hcls has =>
  have hT := hWT.table
  obtain ⟨k, hk⟩ := Option.isSome_iff_exists.mp hcls
  obtain ⟨hkn, hkm⟩ := Program.cls_spec hk
  simp only [evalE, Out.bind_def]
  refine Out.Safe.seqB (ih.a _ _ _ _ _ _ _ _ _ has hns hF) ?_
  rintro ⟨vs, s₁, E₁, hs⟩ ⟨Lb, W, hL, _, hav, hdW, h₁⟩
  have hst : ∀ T ∈ (P.fields c).map Prod.fst, T.storage = true := by
    intro T hT'
    obtain ⟨e, he, rfl⟩ := List.mem_map.mp hT'
    exact (Program.fields_mem hT he).1
  obtain ⟨rfl, hft⟩ := hav.fields hst
  obtain ⟨hlen, hFT⟩ := hft (P.fields c) rfl
  simp only [List.length_map, hlen, if_true]
  simp only [List.append_nil] at hL; subst hL
  obtain ⟨hpush, hocc⟩ := h₁.frame.pushCell (.live c (((P.fields c).map Prod.snd).zip vs) none)
  obtain ⟨l, hl⟩ : ∃ l, l = s₁.heap.size := ⟨_, rfl⟩
  rw [← hl]
  have hcell : ({ s₁ with heap := s₁.heap.push (.live c (((P.fields c).map Prod.snd).zip vs) none) } : St).cell l =
      some (.live c (((P.fields c).map Prod.snd).zip vs) none) := by
    rw [St.cell_push, if_pos hl]
  have hWl : ∀ x, W x → x < l := fun x hx => hl ▸ hav.lt hx
  have hFT' : FT P ({ s₁ with heap := s₁.heap.push (.live c (((P.fields c).map Prod.snd).zip vs) none) } : St)
      (((P.fields c).map Prod.snd).zip vs) (P.fields c) W :=
    hFT.frame (fun x hx => by
      rw [St.cell_push]
      have : x ≠ s₁.heap.size := Nat.ne_of_lt (hl ▸ hWl x hx)
      simp [this])
  have hnd : ((((P.fields c).map Prod.snd).zip vs).map Prod.fst).Nodup := by
    rw [List.map_fst_zip (by simp [hlen])]
    rw [← hkn]; exact hT.fields k hkm
  have hO : ObjT P _ l c (ins l W) :=
    .mk hcell (Program.sub_refl hT hcls) hnd hFT' (fun h => Nat.lt_irrefl _ (hWl l h))
  refine ⟨ins l W, h₁.trans_in ⟨hpush.frame, fun x hx _ => by
      rw [St.cell_push, if_neg (Nat.ne_of_lt hx)], ?_, hpush.keep, hpush.prot, hpush.envB⟩
    ⟨[], by simp⟩ has.ext hdW, .own hO, ?_⟩
  · intro x hx
    rcases hx with hx | hx | hx
    · rcases hpush.incl x (Or.inl hx) with h | h | h
      · exact Or.inl h
      · exact h.elim
      · exact Or.inr (Or.inr h)
    · exact Or.inr (Or.inr (Nat.le_of_eq (hl ▸ hx).symm))
    · exact Or.inr (Or.inl hx)
  · rw [hocc]
    intro x h1 h2
    rcases h1 with rfl | h1
    · exact Nat.lt_irrefl _ (hl ▸ h₁.frame.occ_lt h2)
    · exact hdW x h1 h2

end

end FCres
