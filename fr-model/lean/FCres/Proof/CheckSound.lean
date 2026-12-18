import FCres.Check
import Lean.Elab.Tactic

/-!
# `check_sound`: der ausführbare Prüfer ist korrekt

`check P = .ok () → WellTyped P`: Was `check` annimmt, ist nach den Regeln aus `Typing.lean`
wohlgetypt (Ziel 3 von M56). Jeder Fall entfaltet die `do`-Kette von `check` in ihre Prämissen
(`chk_simp`) und setzt den Konstruktor der Regel daraus zusammen.
-/

namespace FCres

theorem bind_ok {ε α β} {x : Except ε α} {f : α → Except ε β} {b : β} :
    (x >>= f) = .ok b ↔ ∃ a, x = .ok a ∧ f a = .ok b := by
  cases x <;> simp [bind, Except.bind]

theorem need_eq_ok {b : Bool} {r ln m} {u : Unit} : need b r ln m = .ok u ↔ b = true := by
  cases b <;> simp [need, fail, pure, Except.pure]

theorem pure_eq_ok {α} {a b : α} : (pure a : Chk α) = .ok b ↔ a = b := by
  simp [pure, Except.pure]

theorem fail_eq_ok {α} {r ln m} {a : α} : (fail r ln m : Chk α) = .ok a ↔ False := by
  simp [fail]

section
variable {P : Program}

theorem plTy_sound {Γ : Ctx} {ln : Nat} : ∀ {p : Place} {τ : Ty},
    plTy P Γ ln p = .ok τ → PlTy P Γ p τ
  | .var x, τ, h => by
    simp only [plTy] at h
    split at h
    · rename_i hx; simp only [pure_eq_ok] at h; subst h; exact .O_Var hx
    · simp [fail_eq_ok] at h
    · simp [fail_eq_ok] at h
  | .fld p f, τ, h => by
    simp only [plTy, bind_ok] at h
    obtain ⟨τ', h1, h2⟩ := h
    split at h2
    · simp [fail_eq_ok] at h2
    · rename_i c hc
      split at h2
      · simp [fail_eq_ok] at h2
      · rename_i S hS
        simp only [pure_eq_ok] at h2; subst h2
        exact .O_Feld (plTy_sound h1) hc hS

theorem objPl_eq_ok {Γ : Ctx} {ln : Nat} {r : String} {p : Place} {c : CName} :
    objPl P Γ ln r p = .ok c ↔ ∃ τ, plTy P Γ ln p = .ok τ ∧ objOf τ p = some c := by
  simp only [objPl, bind_ok]
  constructor
  · rintro ⟨τ, h1, h2⟩
    refine ⟨τ, h1, ?_⟩
    split at h2
    · rename_i hc; simp only [pure_eq_ok] at h2; subst h2; exact hc
    · simp [fail_eq_ok] at h2
  · rintro ⟨τ, h1, h2⟩
    refine ⟨τ, h1, ?_⟩
    simp [h2, pure_eq_ok]

theorem condTy_sound {Γ : Ctx} {L : Loans} {r ln p} (h : condTy P Γ L r ln p = .ok ()) :
    PlTy P Γ p .int ∧ allowed Γ L .ro p = true := by
  simp only [condTy, needAllowed, bind_ok, need_eq_ok, beq_iff_eq] at h
  obtain ⟨S, h1, _, rfl, h3⟩ := h
  exact ⟨plTy_sound h1, h3⟩

macro "chk_simp" " at " h:ident : tactic => `(tactic|
  simp only [chkE, chkArgs, chkS, chkB, needSub, needAllowed, needWritable, bind_ok, need_eq_ok,
    pure_eq_ok, fail_eq_ok, objPl_eq_ok, Prod.exists, exists_const, exists_and_left,
    exists_and_right, exists_eq_left, exists_eq_right, Prod.mk.injEq, beq_iff_eq,
    and_true, true_and, false_and, and_false, exists_false] at $h:ident)

open Lean Elab Tactic Meta in
/-- Zerlegt alle Hypothesen der Form `∃ _, _` und `_ ∧ _` und setzt Gleichungen ein. -/
elab "chk_destr" : tactic => do
  let rec loop : Nat → TacticM Unit
    | 0 => pure ()
    | n + 1 => do
      let g ← getMainGoal
      let some d ← g.withContext do
          (← getLCtx).findDeclM? fun d => do
            if d.isImplementationDetail then return none
            let t ← whnfR (← instantiateMVars d.type)
            if t.isAppOfArity ``Exists 2 || t.isAppOfArity ``And 2 then return some d
            return none
        | return
      let gs ← g.cases d.fvarId
      replaceMainGoal (gs.map (·.mvarId)).toList
      loop n
  loop 200
  evalTactic (← `(tactic| try subst_vars))

mutual
theorem chkE_sound {Γ : Ctx} {L : Loans} : ∀ {e : Expr} {S : Ty} {Γ' : Ctx},
    chkE P Γ L e = .ok (S, Γ') → ExprTy P Γ L e S Γ'
  | .num _ _, S, Γ', h => by
    chk_simp at h; chk_destr; exact .R_5_1_num
  | .copy ln p, S, Γ', h => by
    chk_simp at h; chk_destr
    exact .R_5_2_copy (plTy_sound ‹_›) ‹_› ‹_›
  | .move ln x, S, Γ', h => by
    simp only [chkE] at h
    split at h
    · chk_simp at h; chk_destr
      exact .R_5_3_move ‹_› ‹_› ‹_›
    · chk_simp at h
    · chk_simp at h
  | .new ln c as, S, Γ', h => by
    chk_simp at h; chk_destr
    exact .R_5_4_new ‹_› (chkArgs_sound ‹_›)
  | .share ln e, S, Γ', h => by
    simp only [chkE, bind_ok] at h
    obtain ⟨⟨S₀, Γ₀⟩, h1, h2⟩ := h
    split at h2
    · chk_simp at h2; chk_destr; exact .R_5_5_share (chkE_sound h1)
    · chk_simp at h2
  | .demote ln e, S, Γ', h => by
    simp only [chkE, bind_ok] at h
    obtain ⟨⟨S₀, Γ₀⟩, h1, h2⟩ := h
    split at h2
    · chk_simp at h2; chk_destr; exact .R_5_6_demote (chkE_sound h1)
    · chk_simp at h2
  | .replace ln p f e, S, Γ', h => by
    simp only [chkE, bind_ok] at h
    obtain ⟨⟨S₀, Γ₀⟩, h1, h2⟩ := h
    chk_simp at h2; chk_destr
    exact .R_5_7_replace (chkE_sound h1) (plTy_sound ‹_›) ‹_› ‹_› ‹_›
  | .call ln p m as, S, Γ', h => by
    simp only [chkE, bind_ok, objPl_eq_ok] at h
    obtain ⟨c, ⟨τ, hp, ho⟩, h2⟩ := h
    split at h2
    · chk_simp at h2
    · rename_i mt hm
      simp only [needAllowed, bind_ok, need_eq_ok] at h2
      obtain ⟨_, hst, _, ha, h2⟩ := h2
      split at h2
      · rename_i hmu
        chk_simp at h2; chk_destr
        exact .R_5_10_call (plTy_sound hp) ho hm hst ha (fun _ => ‹_›) (chkArgs_sound ‹_›)
      · rename_i hmu
        chk_simp at h2; chk_destr
        exact .R_5_10_call (plTy_sound hp) ho hm hst ha (fun h' => absurd h' hmu)
          (chkArgs_sound ‹_›)
  | .bin ln op a b, S, Γ', h => by
    simp only [chkE, bind_ok] at h
    obtain ⟨⟨S₁, Γ₁⟩, h1, h2⟩ := h
    simp only [need_eq_ok, beq_iff_eq] at h2
    obtain ⟨_, rfl, ⟨S₂, Γ₂⟩, h3, h4⟩ := h2
    chk_simp at h4; chk_destr
    exact .bin (chkE_sound h1) (chkE_sound h3)

theorem chkArgs_sound {Γ : Ctx} {L : Loans} : ∀ {as : Args} {Ts : List Ty} {r : String}
    {ln : Nat} {Γ' : Ctx} {L' : Loans},
    chkArgs P Γ L as Ts r ln = .ok (Γ', L') → ArgsTy P Γ L as Ts Γ' L'
  | .nil, [], _, _, Γ', L', h => by
    chk_simp at h; chk_destr; exact .nil
  | .nil, _ :: _, _, _, _, _, h => by chk_simp at h
  | .cons (.val _) _, [], _, _, _, _, h => by chk_simp at h
  | .cons (.brw _ _ _) _, [], _, _, _, _, h => by chk_simp at h
  | .cons (.val e) as, T :: Ts, r, ln, Γ', L', h => by
    simp only [chkArgs, bind_ok] at h
    obtain ⟨⟨S, Γ₁⟩, h1, h2⟩ := h
    simp only [needSub, need_eq_ok] at h2
    obtain ⟨_, hs, h2⟩ := h2
    exact .R_5_8_val (chkE_sound h1) hs (chkArgs_sound h2)
  | .cons (.brw ln' k p) as, T :: Ts, r, ln, Γ', L', h => by
    simp only [chkArgs, bind_ok, need_eq_ok, objPl_eq_ok, needAllowed] at h
    obtain ⟨_, _, c, ⟨τ, hp, ho⟩, _, ha, h2⟩ := h
    split at h2
    · rename_i hk
      simp only [needWritable, needSub, bind_ok, need_eq_ok] at h2
      obtain ⟨_, hw, _, hs, h2⟩ := h2
      exact .R_5_9_brw (plTy_sound hp) ho ha (fun _ => hw) hs (chkArgs_sound h2)
    · rename_i hk
      simp only [needSub, bind_ok, need_eq_ok] at h2
      obtain ⟨_, hs, h2⟩ := h2
      exact .R_5_9_brw (plTy_sound hp) ho ha (fun h' => absurd h' hk) hs (chkArgs_sound h2)
end

mutual
theorem chkS_sound {Γ : Ctx} {L : Loans} : ∀ {s : Stmt} {Γ' : Ctx},
    chkS P Γ L s = .ok Γ' → StmtTy P Γ L s Γ'
  | .decl ln t x e, Γ', h => by
    simp only [chkS, bind_ok, need_eq_ok] at h
    obtain ⟨_, hst, _, hk, _, hf, ⟨S, Γ₁⟩, h1, h2⟩ := h
    chk_simp at h2; chk_destr
    exact .R_5_11_decl hst hk hf (chkE_sound h1) ‹_›
  | .asgV ln x e, Γ', h => by
    simp only [chkS] at h
    split at h
    · chk_simp at h
    · rename_i t z hx
      simp only [bind_ok, need_eq_ok] at h
      obtain ⟨_, hst, ⟨S, Γ₁⟩, h1, h2⟩ := h
      chk_simp at h2; chk_destr
      exact .R_5_12_asgV hx hst (chkE_sound h1) ‹_› ‹_›
  | .asgF ln p f e, Γ', h => by
    simp only [chkS, bind_ok] at h
    obtain ⟨⟨S, Γ₁⟩, h1, h2⟩ := h
    chk_simp at h2; subst h2
    exact .R_5_13_asgF (chkE_sound h1)
  | .expr ln e, Γ', h => by
    simp only [chkS, bind_ok] at h
    obtain ⟨⟨S, Γ₁⟩, h1, h2⟩ := h
    chk_simp at h2; subst h2
    exact .R_5_14_expr (chkE_sound h1)
  | .print ln e, Γ', h => by
    simp only [chkS, bind_ok] at h
    obtain ⟨⟨S, Γ₁⟩, h1, h2⟩ := h
    chk_simp at h2; chk_destr
    exact .print (chkE_sound h1)
  | .ite ln p s₁ s₂, Γ', h => by
    simp only [chkS, bind_ok] at h
    obtain ⟨⟨⟩, h0, Γ₁, h1, Γ₂, h2, h3⟩ := h
    obtain ⟨hp, ha⟩ := condTy_sound h0
    chk_simp at h3; subst h3
    exact .R_5_15_if hp ha (chkB_sound h1) (chkB_sound h2)
  | .while ln p s, Γ', h => by
    simp only [chkS, bind_ok] at h
    obtain ⟨⟨⟩, h0, Γ₁, h1, h2⟩ := h
    obtain ⟨hp, ha⟩ := condTy_sound h0
    chk_simp at h2; chk_destr
    exact .R_5_16_while hp ha (chkB_sound h1) ‹_›
  | .borrow ln x k p s, Γ', h => by
    simp only [chkS, bind_ok, objPl_eq_ok, needAllowed, need_eq_ok] at h
    obtain ⟨c, ⟨τ, hp, ho⟩, _, ha, h2⟩ := h
    split at h2
    · rename_i hk
      simp only [needWritable, bind_ok, need_eq_ok] at h2
      obtain ⟨_, hw, _, hf, Γ₁, h3, h4⟩ := h2
      chk_simp at h4; subst h4
      exact .R_5_17_borrow (plTy_sound hp) ho ha (fun _ => hw) hf (chkB_sound h3)
    · rename_i hk
      simp only [bind_ok, need_eq_ok] at h2
      obtain ⟨_, hf, Γ₁, h3, h4⟩ := h2
      chk_simp at h4; subst h4
      exact .R_5_17_borrow (plTy_sound hp) ho ha (fun h' => absurd h' hk) hf (chkB_sound h3)
  | .upgrade ln x p s₁ s₂, Γ', h => by
    simp only [chkS, bind_ok] at h
    obtain ⟨S, h1, h2⟩ := h
    split at h2
    · rename_i c
      simp only [needAllowed, bind_ok, need_eq_ok] at h2
      obtain ⟨_, ha, _, hf, Γ₁, h3, Γ₂, h5, h6⟩ := h2
      chk_simp at h6; subst h6
      exact .R_5_18_upgrade (plTy_sound h1) ha hf (chkB_sound h3) (chkB_sound h5)
    · chk_simp at h2
  | .bcall ln x p m as s, Γ', h => by
    simp only [chkS, bind_ok, objPl_eq_ok] at h
    obtain ⟨c, ⟨τ, hp, ho⟩, h2⟩ := h
    split at h2
    · chk_simp at h2
    · rename_i mt hm
      split at h2
      · chk_simp at h2
      · rename_i k c' hk
        simp only [needAllowed, bind_ok, need_eq_ok] at h2
        obtain ⟨_, ha, h2⟩ := h2
        split at h2
        · rename_i hmu
          simp only [needWritable, bind_ok, need_eq_ok] at h2
          obtain ⟨_, hw, ⟨Γ₁, L₁⟩, h3, _, hf, Γ₂, h5, h6⟩ := h2
          chk_simp at h6; subst h6
          exact .R_5_24_bcall (plTy_sound hp) ho hm hk ha (fun _ => hw) (chkArgs_sound h3) hf
            (chkB_sound h5)
        · rename_i hmu
          simp only [bind_ok, need_eq_ok] at h2
          obtain ⟨⟨Γ₁, L₁⟩, h3, _, hf, Γ₂, h5, h6⟩ := h2
          chk_simp at h6; subst h6
          exact .R_5_24_bcall (plTy_sound hp) ho hm hk ha (fun h' => absurd h' hmu)
            (chkArgs_sound h3) hf (chkB_sound h5)
  | .unpack ln xs y, Γ', h => by
    simp only [chkS] at h
    split at h
    · rename_i c hy
      simp only [needAllowed, bind_ok, need_eq_ok, pure_eq_ok] at h
      obtain ⟨_, ha, _, hd, _, hl, _, hk, _, hs, _, hx, _, hn, rfl⟩ := h
      simp only [List.isEmpty_iff] at hd
      simp only [beq_iff_eq] at hl
      exact .R_5_25_unpack hy ha hd hl hk hs hx (of_decide_eq_true hn)
    · chk_simp at h
    · chk_simp at h
    · chk_simp at h

theorem chkB_sound {Γ : Ctx} {L : Loans} : ∀ {b : Block} {Γ' : Ctx},
    chkB P Γ L b = .ok Γ' → BlockTy P Γ L b Γ'
  | .nil, Γ', h => by
    chk_simp at h; subst h; exact .nil
  | .cons s ss, Γ', h => by
    simp only [chkB, bind_ok] at h
    obtain ⟨Γ₁, h1, h2⟩ := h
    exact .R_5_19_seq (chkS_sound h1) (chkB_sound h2)
end


/-- `for a in xs do …` in `Chk` mit einem Rumpf, der nie abbricht: Gelingt die Schleife,
gelingt der Rumpf für jedes Element. -/
theorem forIn_ok {α} {xs : List α} {g : α → PUnit → Chk (ForInStep PUnit)} {r : PUnit}
    (hy : ∀ a st, g a PUnit.unit = .ok st → st = .yield PUnit.unit)
    (h : forIn xs PUnit.unit g = .ok r) : ∀ a ∈ xs, ∃ st, g a PUnit.unit = .ok st := by
  induction xs with
  | nil => intro a ha; cases ha
  | cons x xs ih =>
    simp only [List.forIn_cons, bind_ok] at h
    obtain ⟨st, h1, h2⟩ := h
    rw [hy x st h1] at h2
    intro a ha
    cases ha with
    | head => exact ⟨st, h1⟩
    | tail _ ha => exact ih h2 a ha

theorem seq_yield {β} {x : Chk β} {st : ForInStep PUnit}
    (h : (x >>= fun _ => (pure (ForInStep.yield PUnit.unit) : Chk _)) = .ok st) :
    (∃ v, x = .ok v) ∧ st = .yield PUnit.unit := by
  simp only [bind_ok, pure_eq_ok] at h
  obtain ⟨v, h1, rfl⟩ := h
  exact ⟨⟨v, h1⟩, rfl⟩

theorem chkMethod_sound {c : CName} {mt : Method}
    (h : chkMethod P c mt = .ok ()) : MethodOk P c mt := by
  simp only [chkMethod, bind_ok, need_eq_ok] at h
  obtain ⟨_, hn, Γ₁, h1, h2⟩ := h
  have hn' : mt.namesOk := of_decide_eq_true hn
  split at h2
  · rename_i e he
    simp only [bind_ok, need_eq_ok, needSub] at h2
    obtain ⟨_, hst, ⟨S, Γ₂⟩, h3, hs⟩ := h2
    exact .R_5_20_method hst hn' (chkB_sound h1) he (chkE_sound h3) hs
  · rename_i ln k q he
    split at h2
    · chk_simp at h2
    · rename_i k' c' hk
      simp only [bind_ok, need_eq_ok, beq_iff_eq, objPl_eq_ok] at h2
      obtain ⟨_, rfl, _, hr, c'', ⟨τ, hp, ho⟩, _, hs, hm⟩ := h2
      refine .R_5_23_bmethod hk hn' (chkB_sound h1) he (by simpa using hr) (plTy_sound hp) ho hs ?_
      intro hk'; subst hk'; simpa using hm

theorem needAll_ok {α} {xs : List α} {p : α → Bool} {r ln m} {u : Unit}
    (h : needAll xs p r ln m = .ok u) : ∀ a ∈ xs, p a = true := by
  unfold needAll at h
  split at h
  · rename_i hf
    intro a ha
    simpa using List.find?_eq_none.mp hf a ha
  · simp [fail_eq_ok] at h

theorem chkClassTable_sound {k : ClassDecl} (h : chkClassTable P k = .ok ()) :
    ((P.fields k.name).map Prod.snd).Nodup ∧
    (∀ e ∈ k.fields, e.1.storage = true ∧ P.known e.1 = true) ∧
    (k.methods.map Method.name).Nodup ∧
    ∀ mt ∈ k.methods, P.known mt.ret = true ∧ ∀ e ∈ mt.params, P.known e.1 = true := by
  simp only [chkClassTable, bind_ok, need_eq_ok] at h
  obtain ⟨_, h1, _, h2, _, h3, h4⟩ := h
  refine ⟨of_decide_eq_true h1, fun e he => ?_, of_decide_eq_true h3, fun mt hmt => ?_⟩
  · simpa using (List.all_eq_true.mp h2) e he
  · have := needAll_ok h4 mt hmt
    simp only [Bool.and_eq_true, List.all_eq_true] at this
    exact ⟨this.1, fun e he => this.2 e he⟩

theorem chkTable_sound (h : chkTable P = .ok ()) : TableOk P := by
  simp only [chkTable, bind_ok, need_eq_ok] at h
  obtain ⟨_, h1, _, h2, _, h3, _, h4, _⟩ := h
  have hb := needAll_ok h2
  have ht := forIn_ok (fun k st hs => (seq_yield hs).2) h4
  have ht' : ∀ k ∈ P.classes, chkClassTable P k = .ok () := by
    intro k hk
    obtain ⟨st, hs⟩ := ht k hk
    obtain ⟨⟨⟨⟩, h⟩, _⟩ := seq_yield hs
    exact h
  refine ⟨of_decide_eq_true h1, fun k hk d hd => ?_, needAll_ok h3,
    fun k hk => (chkClassTable_sound (ht' k hk)).1,
    fun k hk => (chkClassTable_sound (ht' k hk)).2.1,
    fun k hk => (chkClassTable_sound (ht' k hk)).2.2.1,
    fun k hk => (chkClassTable_sound (ht' k hk)).2.2.2⟩
  have := hb k hk
  simp only [hd] at this
  exact this

theorem chkClass_sound {k : ClassDecl} (h : chkClass P k = .ok ()) : ClassOk P k := by
  simp only [chkClass, bind_ok] at h
  obtain ⟨⟨⟩, h1, h2⟩ := h
  -- der Schleifenrumpf: erst die Prüfung von R-5.22, dann die Methode
  have hbody : ∀ mt st, (match k.base with
      | none => do chkMethod P k.name mt; pure (ForInStep.yield PUnit.unit)
      | some d =>
        match P.method d mt.name with
        | none => do chkMethod P k.name mt; pure (ForInStep.yield PUnit.unit)
        | some mt' => do
          need (mt.sig == mt'.sig) "R-5.22" mt.ln (toString mt.name ++ toString " ändert die Signatur")
          chkMethod P k.name mt
          pure (ForInStep.yield PUnit.unit) : Chk (ForInStep PUnit)) = .ok st →
      st = .yield PUnit.unit ∧ chkMethod P k.name mt = .ok () ∧
      ∀ d mt', k.base = some d → P.method d mt.name = some mt' → mt.sig = mt'.sig := by
    intro mt st hs
    split at hs
    · rename_i hb
      obtain ⟨⟨⟨⟩, hc⟩, rfl⟩ := seq_yield hs
      exact ⟨rfl, hc, fun d _ hd => by simp [hb] at hd⟩
    · rename_i d hb
      split at hs
      · rename_i hn
        obtain ⟨⟨⟨⟩, hc⟩, rfl⟩ := seq_yield hs
        refine ⟨rfl, hc, fun d' mt' hd hm => ?_⟩
        rw [hb] at hd; cases hd; simp [hn] at hm
      · rename_i mt'' hn
        simp only [bind_ok, need_eq_ok, beq_iff_eq] at hs
        obtain ⟨_, hsig, ⟨⟩, hc, hp⟩ := hs
        simp only [pure_eq_ok] at hp; subst hp
        refine ⟨rfl, hc, fun d' mt' hd hm => ?_⟩
        rw [hb] at hd; cases hd; rw [hn] at hm; cases hm; exact hsig
  have hm := forIn_ok (fun mt st hs => (hbody mt st hs).1) h1
  refine ⟨?_, ?_, ?_⟩
  · intro mt hmt
    obtain ⟨st, hs⟩ := hm mt hmt
    exact chkMethod_sound (hbody mt st hs).2.1
  · intro s hs
    rw [hs] at h2
    simp only [bind_ok] at h2
    obtain ⟨Γ', h3, _⟩ := h2
    exact ⟨Γ', chkB_sound h3⟩
  · intro d hd mt hmt mt' hmt'
    obtain ⟨st, hs⟩ := hm mt hmt
    exact (hbody mt st hs).2.2 d mt' hd hmt'

/-- **check_sound** (Ziel 3 von M56): Was `check` annimmt, ist wohlgetypt. -/
theorem check_sound (h : check P = .ok ()) : WellTyped P := by
  simp only [check, bind_ok] at h
  obtain ⟨⟨⟩, h0, ⟨⟩, h1, Γ', h3, _⟩ := h
  have hc := forIn_ok (fun k st hs => (seq_yield hs).2) h1
  refine ⟨chkTable_sound h0, fun k hk => ?_, ⟨Γ', chkB_sound h3⟩⟩
  obtain ⟨st, hs⟩ := hc k hk
  obtain ⟨⟨⟨⟩, h4⟩, _⟩ := seq_yield hs
  exact chkClass_sound h4

end

end FCres
