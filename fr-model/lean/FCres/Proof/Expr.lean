import FCres.Proof.Steps
import FCres.Proof.SafeDrop

/-!
# Stufe C, Ausdrücke

Die Fälle von `SpecE` im Nachfolger: Zahl, `copy`, `move`, `new`, `share`, `demote`, `replace`,
Aufruf, Operator. `copy` eines `shared`-Werts erhöht den Zähler, `share` macht einen `own`-Baum zum
Bereich einer neuen `shared`-Zelle (nur mit `⚡`), `demote` gibt einen `sh`-Wert frei. `replace`
schreibt über eine Basis (`Res`) oder in einen `shared`-Bereich; dort sichern die Sperren, dass kein
anderer Rahmen und kein `ro`-Loan den Bereich hält.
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

/-! ## Bausteine der Stufe C: Zählen, Freigabemenge, Umgebung -/

variable {o : Outer}

theorem le_sumTo {f : Nat → Nat} : ∀ {n i : Nat}, i < n → f i ≤ sumTo f n
  | 0, _, h => absurd h (Nat.not_lt_zero _)
  | n + 1, i, h => by
    simp only [sumTo]
    by_cases e : i = n
    · subst e; omega
    · have := le_sumTo (f := f) (n := n) (i := i) (by omega); omega

theorem shc_le_lcnt_find {l : Loc} {f : FName} {v : Val} : ∀ {fs : List (FName × Val)} {f' : FName},
    fs.find? (fun e => e.1 == f) = some (f', v) → shc l v ≤ lcnt l (fs.map Prod.snd)
  | [], _, h => by simp at h
  | (g, u) :: fs, f', h => by
    simp only [List.find?_cons] at h
    simp only [List.map_cons, lcnt]
    split at h
    · simp at h; rw [← h.2]; omega
    · have := shc_le_lcnt_find (l := l) (fs := fs) h; omega

theorem lcnt_le_cnt {s : St} {Z : Loc → Bool} {i : Loc} {c : CName} {fs : List (FName × Val)}
    {k : Option ShSt} (hc : s.cell i = some (.live c fs k)) (hz : Z i = false) (l : Loc) :
    lcnt l (fs.map Prod.snd) ≤ cnt s Z l := by
  have h1 : ccnt s Z l i = lcnt l (fs.map Prod.snd) := by simp [ccnt, hz, hc]
  rw [← h1]; exact le_sumTo (St.cell_lt hc)

theorem liveCell_cell {s : St} {l : Loc} {c : CName} {fs : List (FName × Val)} {k : Option ShSt}
    (h : liveCell s l = .ok (c, fs, k)) : s.cell l = some (.live c fs k) := by
  unfold liveCell at h; split at h <;> cases h; assumption

theorem value_fld_cell {s : St} {E : Env} {p : Place} {f : FName} {v : Val}
    (h : FCres.value s E (.fld p f) = .ok v) :
    ∃ o c fs k f', target s E p = .ok o ∧ s.cell o = some (.live c fs k) ∧
      fs.find? (fun e => e.1 == f) = some (f', v) := by
  simp only [FCres.value] at h
  obtain ⟨o, ho, h⟩ := Out.bind_eq_ok.mp h
  obtain ⟨⟨c, fs, k⟩, hl, h⟩ := Out.bind_eq_ok.mp h
  obtain ⟨w, hw, h⟩ := Out.bind_eq_ok.mp h
  have hv : w = v := by cases w <;> first | (cases h; rfl) | (cases h)
  subst hv
  unfold fieldVal at hw
  split at hw
  · rename_i f' u hf; cases hw; exact ⟨o, c, fs, k, f', ho, liveCell_cell hl, hf⟩
  · cases hw

theorem FrameC.occ_notZ (hC : FrameC Γ L s E G o) {T : Loc → Nat} {H : List Held}
    (hH : HeapOk P s o.Z T H) {w : Loc} (hw : Occ Γ s E G w) : o.Z w = false := by
  cases hz : o.Z w
  · rfl
  · exfalso
    rcases hw with ⟨y, C, z, l, h1, h2, h3⟩ | ⟨κ, b, C, lb, h1, hg, h2, h3⟩
    · exact hC.own y C z l h1 h2 w h3 (Or.inr hz)
    · rcases hC.base b κ C true lb hg h1 h2 with h | ⟨m, κ', ha, hm, _, _⟩
      · exact h w h3 (Or.inr hz)
      · exact (hH.zomb w hz).2 ⟨m, ha, hm.trans h3⟩

theorem FrameC.root_notZ (hF : FrameOk P Γ L s E G) (hC : FrameC Γ L s E G o) {W : Loc → Nat}
    (hH : HeapC P L s E o W) {y : Var} {lb : Loc} (hy : (Γ.get y).isSome) (hg : G y = none)
    (hr : RootValS E y lb) {w : Loc} (hw : Foot s lb w) : o.Z w = false := by
  rcases hr with hr | hr
  · exact hC.occ_notZ hH ((hF.occ_iff s w).mpr ⟨y, hy, hg, lb, hr, hw⟩)
  · cases hz : o.Z w
    · rfl
    · exfalso
      have hpos : 0 < o.X lb + cntE E lb + W lb := by have := cntE_pos hr; omega
      exact (HeapOk.zomb hH w hz).2 ⟨lb, HeapOk.active_of_sh hH hpos, hw⟩

/-- Ein gelesener `sh`-Wert zählt. -/
theorem FrameOk.value_counted (hT : TableOk P) (hF : FrameOk P Γ L s E G) (hC : FrameC Γ L s E G o)
    {W : Loc → Nat} (hH : HeapC P L s E o W) {p : Place} {S : Ty} (hp : PlTy P Γ p S) {l : Loc}
    (hval : FCres.value s E p = .ok (.sh l)) : 0 < cnt s o.Z l + cntE E l := by
  cases p with
  | var x =>
    simp only [FCres.value] at hval
    obtain ⟨v, hv, h⟩ := Out.bind_eq_ok.mp hval
    have : v = .sh l := by cases v <;> first | (cases h; rfl) | (cases h)
    subst this
    have hx : E.get x = some (.sh l) := by unfold envVal at hv; split at hv <;> cases hv; assumption
    have := cntE_pos hx; omega
  | fld p f =>
    cases hp with
    | O_Feld hp' hcp _ =>
    obtain ⟨o', ⟨ht, _, hg, hin, lb, _, _, hr, _, hreach⟩, _⟩ := hF.resolve hT hH.shOk hp' hcp
    obtain ⟨o'', c, fs, k, f', ho, hc, hf⟩ := value_fld_cell hval
    rw [ht] at ho; cases ho
    have hz := hC.root_notZ hF hH hin hg hr ⟨_, hreach⟩
    have h1 := shc_le_lcnt_find (l := l) hf
    have h2 := lcnt_le_cnt hc hz l
    simp [shc] at h1; omega

theorem HeapC.pinned {W : Loc → Nat} (hC : FrameC Γ L s E G o) (_ : HeapC P L s E o W) :
    Pinned (locksOf L E ++ o.H) (fun l => o.X l + cntE E l) := by
  intro h hh
  show 0 < o.X h.1 + cntE E h.1
  rcases List.mem_append.mp hh with hh | hh
  · obtain ⟨j, q, _, hq⟩ := mem_locksOf.mp hh
    have := cntE_pos hq; omega
  · have := hC.opin h hh; omega

theorem Out.Safe.checkB {β : Type} {x : Out Unit} {f : Unit → Out β} {Q : β → Prop}
    (h : x = .ok () ∨ (x = .bErr ∧ Bolt.allowed)) (hf : (f ()).Safe Q) : (Out.bind x f).Safe Q := by
  rcases h with h | ⟨h, hb⟩
  · rw [h]; exact hf
  · rw [h]; exact hb

/-- Eine Variable mit Speichertyp setzen: die Bedingungen an Bereiche. -/
theorem FrameC.setVar (hC : FrameC Γ L s E G o) {x : Var} {t : Ty} {z z' : Bool}
    (hx : Γ.get x = some (t, z)) (ht : t.storage = true) {v : Val}
    (hv : ∀ l, v = .own l → Disj (Foot s l) (Foreign s o.Z)) :
    FrameC (Γ.set x (t, z')) L s (E.set x v) G o := by
  refine ⟨envNd_set hC.envNd x v, fun y C z'' l hy he => ?_, fun y κ C z'' lb hg hy he => ?_, hC.opin,
    fun y κ C z'' lb hg hy he hb => ?_⟩
  · by_cases hyx : y = x
    · subst hyx; rw [Env.get_set_self] at he; cases he; exact hv l rfl
    · rw [Ctx.get_set_ne _ _ hyx] at hy; rw [Env.get_set_ne _ _ hyx] at he
      exact hC.own y C z'' l hy he
  · by_cases hyx : y = x
    · subst hyx
      rw [Ctx.get_set_self (by simp [hx])] at hy; cases hy
      cases κ <;> simp [brw, Ty.storage] at ht
    · rw [Ctx.get_set_ne _ _ hyx] at hy; rw [Env.get_set_ne _ _ hyx] at he
      exact hC.base y κ C z'' lb hg hy he
  · by_cases hyx : y = x
    · subst hyx
      rw [Ctx.get_set_self (by simp [hx])] at hy; cases hy
      cases κ <;> simp [brw, Ty.storage] at ht
    · rw [Ctx.get_set_ne _ _ hyx] at hy; rw [Env.get_set_ne _ _ hyx] at he
      exact hC.bfree y κ C z'' lb hg hy he hb

theorem FrameC.push (hC : FrameC Γ L s E G o) {x : Var} {t : Ty} (hx : Γ.get x = none)
    (ht : t.storage = true) {v : Val} (hv : ∀ l, v = .own l → Disj (Foot s l) (Foreign s o.Z)) :
    FrameC ((x, t, true) :: Γ) L s (E.set x v) G o := by
  refine ⟨envNd_set hC.envNd x v, fun y C z'' l hy he => ?_, fun y κ C z'' lb hg hy he => ?_, hC.opin,
    fun y κ C z'' lb hg hy he hb => ?_⟩
  · by_cases hyx : y = x
    · subst hyx; rw [Env.get_set_self] at he; cases he; exact hv l rfl
    · rw [Ctx.get_cons_ne _ _ (Ne.symm hyx)] at hy; rw [Env.get_set_ne _ _ hyx] at he
      exact hC.own y C z'' l hy he
  · by_cases hyx : y = x
    · subst hyx
      rw [Ctx.get_cons_self] at hy; cases hy
      cases κ <;> simp [brw, Ty.storage] at ht
    · rw [Ctx.get_cons_ne _ _ (Ne.symm hyx)] at hy; rw [Env.get_set_ne _ _ hyx] at he
      exact hC.base y κ C z'' lb hg hy he
  · by_cases hyx : y = x
    · subst hyx
      rw [Ctx.get_cons_self] at hy; cases hy
      cases κ <;> simp [brw, Ty.storage] at ht
    · rw [Ctx.get_cons_ne _ _ (Ne.symm hyx)] at hy; rw [Env.get_set_ne _ _ hyx] at he
      exact hC.bfree y κ C z'' lb hg hy he hb

/-! ## Zähler ändern, `share` -/

theorem rc_sim {l : Loc} {c : CName} {fs : List (FName × Val)} {r r' : Nat} {b b' : Lock}
    (hc : s.cell l = some (.live c fs (some ⟨r + 1, b⟩))) :
    (∀ x, Sim ((s.setCell l (.live c fs (some ⟨r' + 1, b'⟩))).cell x) (s.cell x)) ∧
    (∀ (Z : Loc → Bool) m, Active (s.setCell l (.live c fs (some ⟨r' + 1, b'⟩))) Z m ↔ Active s Z m) ∧
    Keep s (s.setCell l (.live c fs (some ⟨r' + 1, b'⟩))) := by
  have hlt := St.cell_lt hc
  refine ⟨fun x => ?_, fun Z m => ?_, Keep.setLive hc (fun e he => by
    cases he; exact ⟨_, rfl, fun h => by simp at h⟩)⟩
  · by_cases e : x = l
    · subst e; rw [St.cell_setCell_self hlt, hc]; exact Sim.setSh
    · rw [St.cell_setCell_ne (Ne.symm e)]; exact Sim.refl _
  · by_cases e : m = l
    · subst e
      constructor
      · rintro ⟨hz', c', fs', r'', b'', hm⟩
        rw [St.cell_setCell_self hlt] at hm; cases hm; exact ⟨hz', c, fs, r, b, hc⟩
      · rintro ⟨hz', c', fs', r'', b'', hm⟩
        rw [hc] at hm; cases hm; exact ⟨hz', c, fs, r', b', St.cell_setCell_self hlt⟩
    · simp only [Active, St.cell_setCell_ne (Ne.symm e)]

theorem ObjT.setRootN {l : Loc} {C : CName} {F : LSet} (h : ObjT P s l C F) {c : CName}
    {fs : List (FName × Val)} (hc : s.cell l = some (.live c fs none)) (k' : Option ShSt) :
    ObjT P (s.setCell l (.live c fs k')) l C F := by
  have hlt := St.cell_lt hc
  cases h with
  | mk hc0 hs hn hft hl =>
    rw [hc] at hc0; cases hc0
    exact .mk (St.cell_setCell_self hlt) hs hn
      (hft.frame (fun x hx => Sim.of_eq (St.cell_setCell_ne (fun e => hl (e ▸ hx))))
        (Keep.setLive hc (fun e he => by cases he))) hl

theorem no_locks {H : List Held} {l : Loc} (h : ∀ κ, (l, κ) ∉ H) : rcnt H l = 0 ∧ wcnt H l = 0 := by
  by_cases hp : 0 < rcnt H l + wcnt H l
  · obtain ⟨κ, hκ⟩ := mem_of_cnt_pos hp; exact (h κ hκ).elim
  · omega

/-- `share`: Ein `own`-Baum wird der Bereich eines neuen `shared`-Objekts. -/
theorem share_step (hT : TableOk P) (hF : FrameOk P Γ L s E G) (hC : FrameC Γ L s E G o) {W : Loc → Nat}
    (hH : HeapC P L s E o W) (hb : Bolt.allowed) {l : Loc} {C : CName} {V : LSet}
    (hO : ObjT P s l C V) (hu : Unsh s l) (hW0 : W l = 0) (hVO : Disj V (Occ Γ s E G))
    (hVF : Disj V (Foreign s o.Z)) :
    ∃ c fs, s.cell l = some (.live c fs none) ∧
      StepIn P Γ L s E G o V Γ L (s.setCell l (.live c fs (some ⟨1, .free⟩))) E emp ∧
      HeapC P L (s.setCell l (.live c fs (some ⟨1, .free⟩))) E o (fun m => W m + shc m (.sh l)) ∧
      VT P (s.setCell l (.live c fs (some ⟨1, .free⟩))) (.sh l) (.shared C) emp := by
  obtain ⟨c, fs, hc, hsub⟩ := hO.cellN hu
  refine ⟨c, fs, hc, ?_⟩
  have hlt := St.cell_lt hc
  obtain ⟨s', hs'⟩ : ∃ s', s' = s.setCell l (.live c fs (some ⟨1, .free⟩)) := ⟨_, rfl⟩
  rw [← hs']
  have hcl : s'.cell l = some (.live c fs (some ⟨1, .free⟩)) := by rw [hs']; exact St.cell_setCell_self hlt
  have hne : ∀ m, m ≠ l → s'.cell m = s.cell m := fun m e => by rw [hs']; exact St.cell_setCell_ne (Ne.symm e)
  have hkeep : Keep s s' := by rw [hs']; exact Keep.setLive hc (fun e he => by cases he)
  have hlV : V l := hO.mem
  have hO' : ObjT P s' l C V := by rw [hs']; exact hO.setRootN hc _
  have hfootl : Foot s' l = Foot s l := by
    funext w; apply propext; rw [← hO'.foot w, ← hO.foot w]
  have hHs : HeapOk P s o.Z _ (locksOf L E ++ o.H) := hH
  -- `l` war nicht aktiv und nicht gesperrt
  have hlna : ¬ Active s o.Z l := by
    rintro ⟨_, c', fs', r, b', h⟩; rw [hc] at h; cases h
  have hlZ : o.Z l = false := by
    cases hz : o.Z l
    · rfl
    · exact (hVF l hlV (Or.inr hz)).elim
  -- aktive Zellen außer `l` bleiben
  have hact : ∀ m, m ≠ l → (Active s' o.Z m ↔ Active s o.Z m) := by
    intro m e; simp only [Active, hne m e]
  have hfootm : ∀ m, Active s o.Z m → Foot s' m = Foot s m := by
    intro m ha
    obtain ⟨c', fs', k', F, _, hOm⟩ := hHs.tree m ha
    refine foot_same hOm (fun w hw => Sim.of_eq (hne w ?_)) hkeep
    intro e
    exact hVF w (by rw [e]; exact hlV) (Or.inl ⟨m, ha, (hOm.foot w).mp hw⟩)
  have hregs : ∀ x, Regs s' o.Z x → Regs s o.Z x ∨ V x := by
    rintro x ⟨m, ha, hx⟩
    by_cases e : m = l
    · subst e; rw [hfootl] at hx; exact Or.inr ((hO.foot x).mpr hx)
    · have ha' := (hact m e).mp ha
      exact Or.inl ⟨m, ha', by rw [← hfootm m ha']; exact hx⟩
  have hforeign : ∀ x, Foreign s' o.Z x → Foreign s o.Z x ∨ V x := by
    rintro x (h | h)
    · rcases hregs x h with h | h
      · exact Or.inl (Or.inl h)
      · exact Or.inr h
    · exact Or.inl (Or.inr h)
  have hOcc : ∀ w, Occ Γ s E G w → Sim (s'.cell w) (s.cell w) := fun w hw =>
    Sim.of_eq (hne w (fun e => hVO l hlV (e ▸ hw)))
  have hprot := hF.prot_same hOcc (fun c' hc' l' hl' w hw => by
    refine Sim.of_eq (hne w ?_)
    rintro rfl
    have hpos : 0 < o.X l' + cntE E l' + W l' := by have := cntE_pos hl'; omega
    exact hVF w hlV (Or.inl ⟨l', HeapOk.active_of_sh hH hpos, hw⟩))
  obtain ⟨hF', hocc, hres⟩ := hF.detach hkeep hOcc hprot
  have hfootR : ∀ y lb, (Γ.get y).isSome → G y = none → RootVal E y lb → Foot s' lb = Foot s lb := by
    intro y lb hy hg hr
    obtain ⟨C', F, hOy⟩ := hF.root_tree hy hg hr
    exact foot_same hOy (fun w hw => hOcc w ((hF.occ_iff s w).mpr ⟨y, hy, hg, lb, hr, (hOy.foot w).mp hw⟩))
      hkeep
  have hC' : FrameC Γ L s' E G o := by
    refine ⟨hC.envNd, fun y C' z l' hy he => ?_, fun y κ C' z lb hg hy he => ?_, hC.opin,
      fun y κ C' z lb hg hy he hb => ?_⟩
    · rw [hfootR y l' (by simp [hy]) (hF.ghost_ne hy rfl) (Or.inl he)]
      intro w hw hf
      rcases hforeign w hf with h | h
      · exact hC.own y C' z l' hy he w hw h
      · exact hVO w h (Or.inl ⟨y, C', z, l', hy, he, hw⟩)
    · have hz : z = true := by cases κ <;> exact (hF.vars y _ z hy).1
      subst hz
      rw [hfootR y lb (by simp [hy]) hg (Or.inr he)]
      rcases hC.base y κ C' true lb hg hy he with h | ⟨m, κ', ha, hm, hin, hk⟩
      · left; intro w hw hf
        rcases hforeign w hf with h' | h'
        · exact h w hw h'
        · exact hVO w h' (Or.inr ⟨κ, y, C', lb, hy, hg, he, hw⟩)
      · right
        have hml : m ≠ l := fun e => hlna (e ▸ ha)
        exact ⟨m, κ', (hact m hml).mpr ha, by rw [hfootm m ha]; exact hm, hin, hk⟩
    · have hz : z = true := by cases κ <;> exact (hF.vars y _ z hy).1
      subst hz
      rw [hfootR y lb (by simp [hy]) hg (Or.inr he)]
      have h := hC.bfree y κ C' true lb hg hy he hb
      intro w hw hf
      rcases hforeign w hf with h' | h'
      · exact h w hw h'
      · exact hVO w h' (Or.inr ⟨κ, y, C', lb, hy, hg, he, hw⟩)
  refine ⟨⟨hF', hC', fun x hx hn => ?_, fun x hx => ?_, fun x hx => ?_, fun x hx => ?_, hkeep, hprot,
    fun _ _ _ _ => rfl, fun _ _ _ _ => rfl, fun b κ C' lb hg hb' he hun => ?_⟩, ?_, .sh (.inl ⟨c, fs, _, hcl, hsub⟩)⟩
  · refine Sim.of_eq (hne x ?_)
    rintro rfl; exact hn (Or.inr hlV)
  · rcases hx with h | h
    · rw [hres] at h; exact Or.inl h
    · exact h.elim
  · rcases hregs x hx with h | h
    · exact Or.inl h
    · exact Or.inr (Or.inr (Or.inl h))
  · obtain ⟨m, ha, hun, hxm⟩ := hx
    by_cases e : m = l
    · subst e; rw [hfootl] at hxm; exact Or.inr (Or.inr (Or.inl ((hO.foot x).mpr hxm)))
    · have ha' := (hact m e).mp ha
      exact Or.inl ⟨m, ha', hun, by rw [← hfootm m ha']; exact hxm⟩
  · exact hun.sim (hOcc lb (hF.base_occ hg hb' he))
  · -- die Invariante des Heaps
    have hcnt : ∀ m, cnt s' o.Z m = cnt s o.Z m := fun m => by rw [hs']; exact cnt_set_same hc m
    have hl0 : cnt s o.Z l + (o.X l + cntE E l + W l) = 0 := by
      by_cases hp : 0 < cnt s o.Z l + (o.X l + cntE E l + W l)
      · obtain ⟨_, c', fs', rc, b', h, _⟩ := hHs.count l hp; rw [hc] at h; cases h
      · omega
    have hnl : ∀ κ, (l, κ) ∉ locksOf L E ++ o.H := fun κ h => hlna (hHs.held _ h)
    refine ⟨fun m hm => ?_, fun m ha => ?_, fun m m' hmm ha ha' => ?_, fun m c' fs' r b' hm => ?_,
      fun h hh => ?_, fun m hm => ?_, fun hnb => absurd hb hnb⟩
    · dsimp only at hm ⊢
      rw [hcnt] at hm ⊢
      by_cases e : m = l
      · subst e; refine ⟨hlZ, c, fs, 1, .free, hcl, ?_⟩; simp [shc] at hm ⊢; omega
      · have h0 : shc m (.sh l) = 0 := shc_sh_ne (Ne.symm e)
        rw [h0] at hm ⊢
        obtain ⟨hz, c', fs', r, b', h1, h2⟩ := hHs.count m (by simpa using hm)
        exact ⟨hz, c', fs', r, b', by rw [hne m e]; exact h1, by simpa using h2⟩
    · by_cases e : m = l
      · subst e; exact ⟨c, fs, _, V, hcl, hO'.retype hcl (Program.sub_refl hT (Program.sub_known hT hsub).1)⟩
      · obtain ⟨c', fs', k', F, h1, h2⟩ := hHs.tree m ((hact m e).mp ha)
        refine ⟨c', fs', k', F, by rw [hne m e]; exact h1, h2.frame (fun x hx => Sim.of_eq (hne x ?_)) hkeep⟩
        intro ex
        exact hVF x (by rw [ex]; exact hlV) (Or.inl ⟨m, (hact m e).mp ha, (h2.foot x).mp hx⟩)
    · have hfV : ∀ m, Active s' o.Z m → m ≠ l → ∀ x, Foot s' m x → Foot s m x ∧ ¬ V x := by
        intro m ha e x hx
        have ha' := (hact m e).mp ha
        rw [hfootm m ha'] at hx
        exact ⟨hx, fun hv => hVF x hv (Or.inl ⟨m, ha', hx⟩)⟩
      by_cases e : m = l
      · subst e
        have e' : m' ≠ m := Ne.symm hmm
        intro x h1 h2
        rw [hfootl] at h1
        exact (hfV m' ha' e' x h2).2 ((hO.foot x).mpr h1)
      · by_cases e' : m' = l
        · subst e'
          intro x h1 h2
          rw [hfootl] at h2
          exact (hfV m ha e x h1).2 ((hO.foot x).mpr h2)
        · intro x h1 h2
          exact hHs.disj m m' hmm ((hact m e).mp ha) ((hact m' e').mp ha') x (hfV m ha e x h1).1
            (hfV m' ha' e' x h2).1
    · by_cases e : m = l
      · subst e; rw [hcl] at hm; cases hm
        obtain ⟨h1, h2⟩ := no_locks hnl
        rw [h1, h2]; simp [Agree]
      · rw [hne m e] at hm; exact hHs.agree m c' fs' r b' hm
    · have ha := hHs.held h hh
      have e : h.1 ≠ l := fun e => hlna (e ▸ ha)
      exact (hact _ e).mpr ha
    · have e : m ≠ l := fun e => by rw [e, hlZ] at hm; cases hm
      obtain ⟨h1, h2⟩ := hHs.zomb m hm
      refine ⟨by rw [hne m e]; exact h1, fun h => ?_⟩
      rcases hregs m h with h | h
      · exact h2 h
      · exact hVF m h (Or.inr hm)

theorem HeapOk.rot {Z : Loc → Bool} {T : Loc → Nat} {A B C D : List Held}
    (hH : HeapOk P s Z T (A ++ B ++ C ++ D)) : HeapOk P s Z T ((B ++ C) ++ (A ++ D)) := by
  refine hH.congr_H (fun l => ?_) (fun l => ?_) (fun h hh => ⟨h.2, ?_⟩)
  · simp only [rcnt_append]; omega
  · simp only [wcnt_append]; omega
  · simp only [List.mem_append] at hh ⊢
    rcases hh with (h | h) | (h | h) <;> simp [h]

/-! ## `new`: eine neue Zelle -/

theorem Foot.lt' {s : St} {l w : Loc} (h : Foot s l w) : w < s.heap.size := by
  obtain ⟨c, fs, k, hc⟩ := (h.choose_spec).live_end; exact St.cell_lt hc

theorem push_step (hF : FrameOk P Γ L s E G) (hC : FrameC Γ L s E G o) {W : Loc → Nat}
    (hH : HeapC P L s E o W) {c : CName} {fs : List (FName × Val)}
    (hW : ∀ m, W m = lcnt m (fs.map Prod.snd)) (V : LSet) :
    StepIn P Γ L s E G o V Γ L { s with heap := s.heap.push (.live c fs none) } E (ins s.heap.size V) ∧
    HeapC P L { s with heap := s.heap.push (.live c fs none) } E o (fun _ => 0) ∧
    Occ Γ { s with heap := s.heap.push (.live c fs none) } E G = Occ Γ s E G ∧
    (∀ x, Foreign { s with heap := s.heap.push (.live c fs none) } o.Z x ↔ Foreign s o.Z x) ∧
    o.Z s.heap.size = false := by
  have hHs : HeapOk P s o.Z _ (locksOf L E ++ o.H) := hH
  obtain ⟨s', hs'⟩ : ∃ s', s' = { s with heap := s.heap.push (.live c fs none) } := ⟨_, rfl⟩
  rw [← hs']
  have hne : ∀ x, x < s.heap.size → s'.cell x = s.cell x := fun x hx => by
    rw [hs', St.cell_push, if_neg (Nat.ne_of_lt hx)]
  have hnew : s'.cell s.heap.size = some (.live c fs none) := by rw [hs', St.cell_push, if_pos rfl]
  have hkeep : Keep s s' := by rw [hs']; exact keep_push s _
  have hsz : s'.heap.size = s.heap.size + 1 := by rw [hs']; simp
  have hcases : ∀ x, x < s.heap.size ∨ x = s.heap.size ∨ s'.cell x = none := by
    intro x
    by_cases h1 : x < s.heap.size
    · exact Or.inl h1
    · by_cases h2 : x = s.heap.size
      · exact Or.inr (Or.inl h2)
      · right; right
        cases h : s'.cell x with
        | none => rfl
        | some _ => have := St.cell_lt h; rw [hsz] at this; exact absurd (Nat.le_antisymm (Nat.le_of_lt_succ this) (Nat.not_lt.mp h1)) h2
  have hZ : o.Z s.heap.size = false := by
    cases hz : o.Z s.heap.size
    · rfl
    · obtain ⟨⟨c', fs', k', h, _⟩, _⟩ := hHs.zomb _ hz
      exact absurd (St.cell_lt h) (Nat.lt_irrefl _)
  have hact : ∀ m, Active s' o.Z m ↔ Active s o.Z m := by
    intro m
    rcases hcases m with hm | rfl | hm
    · simp only [Active, hne m hm]
    · constructor
      · rintro ⟨_, c', fs', r, b, h⟩; rw [hnew] at h; cases h
      · rintro ⟨_, c', fs', r, b, h⟩; exact absurd (St.cell_lt h) (Nat.lt_irrefl _)
    · constructor
      · rintro ⟨_, c', fs', r, b, h⟩; rw [hm] at h; cases h
      · rintro ⟨_, c', fs', r, b, h⟩
        have := St.cell_lt h
        have h' := hne m this; rw [hm] at h'; rw [← h'] at h; cases h
  have hfootm : ∀ m, Active s o.Z m → Foot s' m = Foot s m := by
    intro m ha
    obtain ⟨c', fs', k', F, _, hOm⟩ := hHs.tree m ha
    exact foot_same hOm (fun w hw => Sim.of_eq (hne w (hOm.lt hw))) hkeep
  have hregs : ∀ x, Regs s' o.Z x ↔ Regs s o.Z x := by
    intro x; constructor
    · rintro ⟨m, ha, hx⟩
      have ha' := (hact m).mp ha
      exact ⟨m, ha', by rw [← hfootm m ha']; exact hx⟩
    · rintro ⟨m, ha, hx⟩; exact ⟨m, (hact m).mpr ha, by rw [hfootm m ha]; exact hx⟩
  have hfree : ∀ x, Free s' o.Z o.H x ↔ Free s o.Z o.H x := by
    intro x; constructor
    · rintro ⟨m, ha, hu, hx⟩
      have ha' := (hact m).mp ha
      exact ⟨m, ha', hu, by rw [← hfootm m ha']; exact hx⟩
    · rintro ⟨m, ha, hu, hx⟩; exact ⟨m, (hact m).mpr ha, hu, by rw [hfootm m ha]; exact hx⟩
  have hforeign : ∀ x, Foreign s' o.Z x ↔ Foreign s o.Z x := by
    intro x; unfold Foreign; rw [hregs]
  have hOcc : ∀ w, Occ Γ s E G w → Sim (s'.cell w) (s.cell w) := fun w hw =>
    Sim.of_eq (hne w (hF.occ_lt hw))
  have hprot := hF.prot_same hOcc (fun _ _ _ _ w hw => Sim.of_eq (hne w (Foot.lt' hw)))
  obtain ⟨hF', hocc, hres⟩ := hF.detach hkeep hOcc hprot
  have hfootR : ∀ y lb, (Γ.get y).isSome → G y = none → RootVal E y lb → Foot s' lb = Foot s lb := by
    intro y lb hy hg hr
    obtain ⟨C', F, hOy⟩ := hF.root_tree hy hg hr
    exact foot_same hOy (fun w hw => hOcc w ((hF.occ_iff s w).mpr ⟨y, hy, hg, lb, hr, (hOy.foot w).mp hw⟩))
      hkeep
  have hC' : FrameC Γ L s' E G o := by
    refine ⟨hC.envNd, fun y C' z l' hy he => ?_, fun y κ C' z lb hg hy he => ?_, hC.opin,
      fun y κ C' z lb hg hy he hb => ?_⟩
    · rw [hfootR y l' (by simp [hy]) (hF.ghost_ne hy rfl) (Or.inl he)]
      intro w hw hf; rw [hforeign] at hf; exact hC.own y C' z l' hy he w hw hf
    · have hz : z = true := by cases κ <;> exact (hF.vars y _ z hy).1
      subst hz
      rw [hfootR y lb (by simp [hy]) hg (Or.inr he)]
      rcases hC.base y κ C' true lb hg hy he with h | ⟨m, κ', ha, hm, hin, hk⟩
      · left; intro w hw hf; rw [hforeign] at hf; exact h w hw hf
      · right; exact ⟨m, κ', (hact m).mpr ha, by rw [hfootm m ha]; exact hm, hin, hk⟩
    · have hz : z = true := by cases κ <;> exact (hF.vars y _ z hy).1
      subst hz
      rw [hfootR y lb (by simp [hy]) hg (Or.inr he)]
      intro w hw hf; rw [hforeign] at hf; exact hC.bfree y κ C' true lb hg hy he hb w hw hf
  refine ⟨⟨hF', hC', fun x hx _ => Sim.of_eq (hne x hx), fun x hx => ?_,
    fun x hx => Or.inl ((hregs x).mp hx), fun x hx => Or.inl ((hfree x).mp hx), hkeep, hprot,
    fun _ _ _ _ => rfl, fun _ _ _ _ => rfl, fun b κ C' lb _ _ _ hun => ?_⟩, ?_, hocc, hforeign, hZ⟩
  · rcases hx with h | rfl | h
    · rw [hres] at h; exact Or.inl h
    · exact Or.inr (Or.inr (Or.inr (Nat.le_refl _)))
    · exact Or.inr (Or.inr (Or.inl h))
  · intro c' fs' k' h
    rcases hcases lb with hm | rfl | hm
    · rw [hne lb hm] at h; exact hun c' fs' k' h
    · rw [hnew] at h; cases h; rfl
    · rw [hm] at h; cases h
  · -- die Invariante des Heaps
    have hcnt : ∀ m, cnt s' o.Z m = cnt s o.Z m + W m := fun m => by
      rw [hs', cnt_push hZ, hW]
    refine ⟨fun m hm => ?_, fun m ha => ?_, fun m m' hmm ha ha' => ?_, fun m c' fs' r b' hm => ?_,
      fun h hh => (hact h.1).mpr (hHs.held h hh), fun m hm => ?_, fun hnb m c' fs' e => ?_⟩
    · dsimp only at hm ⊢
      rw [hcnt] at hm ⊢
      obtain ⟨hz, c', fs', r, b', h1, h2⟩ := hHs.count m (by simp at hm ⊢; omega)
      exact ⟨hz, c', fs', r, b', by rw [hne m (St.cell_lt h1)]; exact h1, by simp at h2 ⊢; omega⟩
    · have ha' := (hact m).mp ha
      obtain ⟨c', fs', k', F, h1, h2⟩ := hHs.tree m ha'
      exact ⟨c', fs', k', F, by rw [hne m (St.cell_lt h1)]; exact h1,
        h2.frame (fun x hx => Sim.of_eq (hne x (h2.lt hx))) hkeep⟩
    · have ha1 := (hact m).mp ha
      have ha2 := (hact m').mp ha'
      rw [hfootm m ha1, hfootm m' ha2]; exact hHs.disj m m' hmm ha1 ha2
    · rcases hcases m with h | rfl | h
      · rw [hne m h] at hm; exact hHs.agree m c' fs' r b' hm
      · rw [hnew] at hm; cases hm
      · rw [h] at hm; cases hm
    · obtain ⟨⟨c', fs', k', h1, h2⟩, h3⟩ := hHs.zomb m hm
      exact ⟨⟨c', fs', k', by rw [hne m (St.cell_lt h1)]; exact h1, h2⟩, fun h => h3 ((hregs m).mp h)⟩
    · intro h
      rcases hcases m with hm | rfl | hm
      · rw [hne m hm] at h; exact hHs.nob hnb m c' fs' e h
      · rw [hnew] at h; cases h
      · rw [hm] at h; cases h

/-! ## Sperren: zwei Sperren auf einer Zelle, eine schreibend -/

theorem wcnt_pos_of_mut {H : List Held} {l : Loc} (h : (l, Kind.mut) ∈ H) : 0 < wcnt H l := by
  induction H with
  | nil => simp at h
  | cons e H ih =>
    simp only [wcnt_cons]
    rcases List.mem_cons.mp h with h | h
    · subst h; simp [isMut] <;> omega
    · have := ih h; omega

/-- Zwei Einträge für dieselbe Zelle, einer schreibend, widersprechen `Agree`. -/
theorem agree_dup {b : Lock} {A B : List Held} {l : Loc} {κ κ' : Kind}
    (h : Agree b (rcnt (A ++ (l, κ) :: B) l) (wcnt (A ++ (l, κ) :: B) l)) (h' : (l, κ') ∈ A ++ B)
    (hm : κ = .mut ∨ κ' = .mut) : False := by
  have hw : 0 < wcnt (A ++ (l, κ) :: B) l := by
    rcases hm with rfl | rfl
    · exact wcnt_pos_of_mut (List.mem_append_right _ (List.mem_cons_self ..))
    · rcases List.mem_append.mp h' with h' | h'
      · exact wcnt_pos_of_mut (List.mem_append_left _ h')
      · exact wcnt_pos_of_mut (List.mem_append_right _ (List.mem_cons_of_mem _ h'))
  have h2 := cnt_pos_of_mem h'
  have h1 : rcnt (A ++ (l, κ) :: B) l + wcnt (A ++ (l, κ) :: B) l =
      rcnt (A ++ B) l + wcnt (A ++ B) l + 1 := by
    simp only [rcnt_append, wcnt_append, rcnt_cons, wcnt_cons, if_pos rfl]
    cases κ <;> simp [isRo, isMut] <;> omega
  cases b <;> simp only [Agree] at h <;> omega

theorem agree_two_mem {b : Lock} {A B : List Held} {l : Loc} {κ κ' : Kind}
    (h : Agree b (rcnt (A ++ B) l) (wcnt (A ++ B) l)) (hA : (l, κ) ∈ A) (hB : (l, κ') ∈ B)
    (hm : κ = .mut ∨ κ' = .mut) : False := by
  obtain ⟨A₁, A₂, rfl⟩ := List.append_of_mem hA
  rw [List.append_assoc, List.cons_append] at h
  exact agree_dup h (List.mem_append_right _ (List.mem_append_right _ hB)) hm

/-- Ein Loan mit wörtlicher `shared`-Wurzel ist ein Eintrag der Sperren; die übrigen Loans
mit derselben Zelle sind die übrigen Einträge. -/
theorem locksOf_split {E : Env} {l : Loc} : ∀ {L : Loans} {j : Nat} {κ : Kind} {q : Place},
    L[j]? = some (κ, q) → E.get q.root = some (.sh l) →
    ∃ A B, locksOf L E = A ++ (l, κ) :: B ∧ ∀ (j' : Nat) (κ' : Kind) (q' : Place), L[j']? = some (κ', q') →
      j' ≠ j → E.get q'.root = some (.sh l) → (l, κ') ∈ A ++ B
  | [], _, _, _, h, _ => by simp at h
  | e :: L, 0, κ, q, h, hq => by
    simp only [List.getElem?_cons_zero, Option.some.injEq] at h; subst h
    refine ⟨[], locksOf L E, by simp [locksOf, List.filterMap_cons, lockOf, hq], ?_⟩
    intro j' κ' q' hj' hne hq'
    cases j' with
    | zero => exact absurd rfl hne
    | succ j' => exact mem_locksOf.mpr ⟨j', q', hj', hq'⟩
  | e :: L, j + 1, κ, q, h, hq => by
    obtain ⟨A, B, hAB, hrest⟩ := locksOf_split (L := L) h hq
    obtain ⟨κ₀, q₀⟩ := e
    cases hl : lockOf E (κ₀, q₀) with
    | none =>
      refine ⟨A, B, by simp only [locksOf, List.filterMap_cons, hl]; exact hAB, ?_⟩
      intro j' κ' q' hj' hne hq'
      cases j' with
      | zero =>
        simp only [List.getElem?_cons_zero, Option.some.injEq, Prod.mk.injEq] at hj'
        obtain ⟨rfl, rfl⟩ := hj'
        simp [lockOf, hq'] at hl
      | succ j' => exact hrest j' κ' q' hj' (fun e => hne (by rw [e])) hq'
    | some h₀ =>
      refine ⟨h₀ :: A, B, ?_, ?_⟩
      · simp only [locksOf, List.filterMap_cons, hl]
        show h₀ :: locksOf L E = _
        rw [hAB]; rfl
      intro j' κ' q' hj' hne hq'
      cases j' with
      | zero =>
        simp only [List.getElem?_cons_zero, Option.some.injEq, Prod.mk.injEq] at hj'
        obtain ⟨rfl, rfl⟩ := hj'
        simp only [lockOf, hq', Option.some.injEq] at hl
        subst hl; exact List.mem_cons_self ..
      | succ j' =>
        exact List.mem_cons_of_mem _ (hrest j' κ' q' hj' (fun e => hne (by rw [e])) hq')

/-- Zwei Loans mit verschiedenen Indizes auf derselben `shared`-Zelle, einer `mut`. -/
theorem two_loans {b : Lock} {E : Env} {L : Loans} {R : List Held} {l : Loc}
    (h : Agree b (rcnt (locksOf L E ++ R) l) (wcnt (locksOf L E ++ R) l))
    {j j' : Nat} {κ κ' : Kind} {q q' : Place} (hj : L[j]? = some (κ, q)) (hj' : L[j']? = some (κ', q'))
    (hne : j' ≠ j) (hq : E.get q.root = some (.sh l)) (hq' : E.get q'.root = some (.sh l))
    (hm : κ = .mut ∨ κ' = .mut) : False := by
  obtain ⟨A, B, hAB, hrest⟩ := locksOf_split hj hq
  rw [hAB, List.append_assoc, List.cons_append] at h
  have := hrest j' κ' q' hj' hne hq'
  refine agree_dup h ?_ hm
  rcases List.mem_append.mp this with h1 | h1
  · exact List.mem_append_left _ h1
  · exact List.mem_append_right _ (List.mem_append_left _ h1)

/-! ## Schreiben in eine Zelle: die Invariante des Heaps -/

theorem HeapOk.write {Z : Loc → Bool} {T : Loc → Nat} {H : List Held} (hH : HeapOk P s Z T H)
    {o : Loc} {cd : CName} {fs : List (FName × Val)} {k : Option ShSt} {f : FName} {v w : Val}
    (hc : s.cell o = some (.live cd fs k)) (hZ : Z o = false) (hnd : (fs.map Prod.fst).Nodup)
    (hfind : fs.find? (fun e => e.1 == f) = some (f, w)) {V' Fw : LSet} (hV' : Disj V' (Foreign s Z))
    (htree : ∀ l₀ C₀ A, ObjT P s l₀ C₀ A → A o → Disj V' A →
      ObjT P (s.setCell o (.live cd (setField fs f v) k)) l₀ C₀ (uni (dif A Fw) V'))
    {T' : Loc → Nat} (hT : ∀ m, T' m + shc m v = T m + shc m w) :
    HeapOk P (s.setCell o (.live cd (setField fs f v) k)) Z T' H ∧
    (∀ m, Active (s.setCell o (.live cd (setField fs f v) k)) Z m ↔ Active s Z m) ∧
    (∀ m, Active s Z m → ¬ Foot s m o → Foot (s.setCell o (.live cd (setField fs f v) k)) m = Foot s m) ∧
    (∀ m, Active s Z m → Foot s m o → ∀ x, Foot (s.setCell o (.live cd (setField fs f v) k)) m x →
      (Foot s m x ∧ ¬ Fw x) ∨ V' x) := by
  have hlt := St.cell_lt hc
  obtain ⟨s', hs'⟩ : ∃ s', s' = s.setCell o (.live cd (setField fs f v) k) := ⟨_, rfl⟩
  rw [← hs']; rw [← hs'] at htree
  have hne : ∀ x, x ≠ o → s'.cell x = s.cell x := fun x hx => by
    rw [hs']; exact St.cell_setCell_ne (Ne.symm hx)
  have hco : s'.cell o = some (.live cd (setField fs f v) k) := by rw [hs']; exact St.cell_setCell_self hlt
  have hkeep : Keep s s' := by rw [hs']; exact keep_setCell hc
  have hact : ∀ m, Active s' Z m ↔ Active s Z m := by
    intro m
    by_cases e : m = o
    · subst e; simp only [Active, hco, hc]
      constructor
      · rintro ⟨h1, c', fs', r, b, h⟩; cases h; exact ⟨h1, _, _, r, b, rfl⟩
      · rintro ⟨h1, c', fs', r, b, h⟩; cases h; exact ⟨h1, _, _, r, b, rfl⟩
    · simp only [Active, hne m e]
  have hout : ∀ m, Active s Z m → ¬ Foot s m o → Foot s' m = Foot s m := by
    intro m ha hno
    obtain ⟨c', fs', k', F, _, hOm⟩ := hH.tree m ha
    refine foot_same hOm (fun x hx => Sim.of_eq (hne x ?_)) hkeep
    rintro rfl; exact hno ((hOm.foot _).mp hx)
  have hin : ∀ m c' F, Active s Z m → ObjT P s m c' F → Foot s m o →
      ObjT P s' m c' (uni (dif F Fw) V') := by
    intro m c' F ha hOm ho
    exact htree m c' F hOm ((hOm.foot o).mpr ho) (fun x h1 h2 => hV' x h1 (Or.inl ⟨m, ha, (hOm.foot x).mp h2⟩))
  have hin' : ∀ m, Active s Z m → Foot s m o → ∀ x, Foot s' m x → (Foot s m x ∧ ¬ Fw x) ∨ V' x := by
    intro m ha ho x hx
    obtain ⟨c', fs', k', F, _, hOm⟩ := hH.tree m ha
    have hO' := hin m c' F ha hOm ho
    rcases (hO'.foot x).mpr hx with ⟨h1, h2⟩ | h1
    · exact Or.inl ⟨(hOm.foot x).mp h1, h2⟩
    · exact Or.inr h1
  have hsub : ∀ m, Active s Z m → ∀ x, Foot s' m x → Foot s m x ∨ V' x := by
    intro m ha x hx
    by_cases ho : Foot s m o
    · exact (hin' m ha ho x hx).imp_left And.left
    · rw [hout m ha ho] at hx; exact Or.inl hx
  have hcnt : ∀ m, cnt s' Z m + T' m = cnt s Z m + T m := by
    intro m
    have h1 := cnt_set_live (c' := cd) (fs' := setField fs f v) (k' := k) hc hZ m
    have h2 := lcnt_setField m (v := v) hnd hfind
    have h3 := hT m
    rw [← hs'] at h1
    omega
  refine ⟨⟨fun m hm => ?_, fun m ha => ?_, fun m m' hmm ha ha' => ?_, fun m c' fs' r b hm => ?_,
    fun h hh => (hact h.1).mpr (hH.held h hh), fun m hm => ?_, fun hnb m c' fs' e => ?_⟩,
    hact, hout, hin'⟩
  · rw [hcnt] at hm ⊢
    obtain ⟨hz, c', fs', r, b, h1, h2⟩ := hH.count m hm
    by_cases e : m = o
    · subst e; rw [hc] at h1; cases h1
      exact ⟨hz, _, _, r, b, hco, h2⟩
    · exact ⟨hz, c', fs', r, b, by rw [hne m e]; exact h1, h2⟩
  · have ha' := (hact m).mp ha
    obtain ⟨c', fs', k', F, h1, h2⟩ := hH.tree m ha'
    by_cases ho : Foot s m o
    · have hO' := hin m c' F ha' h2 ho
      have hcl : ∃ fs'' k'', s'.cell m = some (.live c' fs'' k'') := by
        by_cases e : m = o
        · subst e; rw [hc] at h1; cases h1; exact ⟨_, _, hco⟩
        · exact ⟨fs', k', by rw [hne m e]; exact h1⟩
      obtain ⟨fs'', k'', hcl⟩ := hcl
      exact ⟨c', fs'', k'', _, hcl, hO'⟩
    · refine ⟨c', fs', k', F, ?_, h2.frame (fun x hx => Sim.of_eq (hne x ?_)) hkeep⟩
      · have e : m ≠ o := fun e => ho (by subst e; exact Foot.self ⟨_, _, _, hc⟩)
        rw [hne m e]; exact h1
      · rintro rfl; exact ho ((h2.foot _).mp hx)
  · have ha1 := (hact m).mp ha
    have ha2 := (hact m').mp ha'
    intro x h1 h2
    have hd := hH.disj m m' hmm ha1 ha2
    by_cases ho : Foot s m o
    · have ho' : ¬ Foot s m' o := fun h => hd o ho h
      rw [hout m' ha2 ho'] at h2
      rcases hin' m ha1 ho x h1 with ⟨h1, _⟩ | h1
      · exact hd x h1 h2
      · exact hV' x h1 (Or.inl ⟨m', ha2, h2⟩)
    · rw [hout m ha1 ho] at h1
      rcases hsub m' ha2 x h2 with h2 | h2
      · exact hd x h1 h2
      · exact hV' x h2 (Or.inl ⟨m, ha1, h1⟩)
  · by_cases e : m = o
    · subst e; rw [hco] at hm; cases hm; exact hH.agree _ _ _ r b hc
    · rw [hne m e] at hm; exact hH.agree m c' fs' r b hm
  · have e : m ≠ o := fun e => by rw [e, hZ] at hm; cases hm
    obtain ⟨⟨c', fs', k', h1, h2⟩, h3⟩ := hH.zomb m hm
    refine ⟨⟨c', fs', k', by rw [hne m e]; exact h1, h2⟩, ?_⟩
    rintro ⟨a, ha, hx⟩
    rcases hsub a ((hact a).mp ha) m hx with h | h
    · exact h3 ⟨a, (hact a).mp ha, h⟩
    · exact hV' m h (Or.inr hm)
  · intro h
    by_cases e' : m = o
    · subst e'; rw [hco] at h; cases h; exact hH.nob hnb _ _ _ e hc
    · rw [hne m e'] at h; exact hH.nob hnb m c' fs' e h

/-! ## `replace`: der gemeinsame Abschluss -/

theorem foot_after_write (hT : TableOk P) {s' : St} {V' Fw : LSet} {t : Loc}
    (htrees : ∀ l₀ C₀ A, ObjT P s l₀ C₀ A → A t → Disj V' A → ObjT P s' l₀ C₀ (uni (dif A Fw) V'))
    (hne : ∀ x, x ≠ t → s'.cell x = s.cell x) (hk : Keep s s') {l : Loc} {C : CName} {F : LSet}
    (hO : ObjT P s l C F) (hd : Disj V' (Foot s l)) :
    (Foot s l t → ∀ x, Foot s' l x → (Foot s l x ∧ ¬ Fw x) ∨ V' x) ∧
    (Foot s l t → ∀ x, Foot s l x → ¬ Fw x → Foot s' l x) ∧
    (¬ Foot s l t → Foot s' l = Foot s l) := by
  refine ⟨fun ho x hx => ?_, fun ho x hx hn => ?_, fun ho => ?_⟩
  · have hO' := htrees l C F hO ((hO.foot t).mpr ho) (fun x h1 h2 => hd x h1 ((hO.foot x).mp h2))
    rcases (hO'.foot x).mpr hx with ⟨h1, h2⟩ | h1
    · exact Or.inl ⟨(hO.foot x).mp h1, h2⟩
    · exact Or.inr h1
  · have hO' := htrees l C F hO ((hO.foot t).mpr ho) (fun x h1 h2 => hd x h1 ((hO.foot x).mp h2))
    exact (hO'.foot x).mp (Or.inl ⟨(hO.foot x).mpr hx, hn⟩)
  · refine foot_same hO (fun x hx => Sim.of_eq (hne x ?_)) hk
    rintro rfl; exact ho ((hO.foot _).mp hx)

theorem write_finish (hT : TableOk P) (hF : FrameOk P Γ L s E G) (hC : FrameC Γ L s E G o) {v : Val}
    (hH : HeapC P L s E o (fun l => shc l v)) {S : Ty} {V' : LSet}
    (hdO : Disj V' (Occ Γ s E G)) (hdF : Disj V' (Foreign s o.Z))
    {t : Loc} {cd : CName} {fs : List (FName × Val)} {k : Option ShSt} {f : FName} {w : Val}
    (hc : s.cell t = some (.live cd fs k)) (hfind : fs.find? (fun e => e.1 == f) = some (f, w))
    (hnd : (fs.map Prod.fst).Nodup)
    (hW : WriteOut P Γ L s E G V' S (s.setCell t (.live cd (setField fs f v) k)) w t)
    (hmod : Mod Γ L s E G o t)
    (hsubT : ∀ x, Foot s t x → Res Γ s E G x ∨ Free s o.Z o.H x)
    (hOF : ∀ x, Foot s t x → Occ Γ s E G x ∨ Regs s o.Z x)
    (hOR : ∀ x, Foot s t x → ∀ m, Active s o.Z m → Foot s m x → Foot s m t)
    (hlb : ∀ b κ C z lb, G b = none → Γ.get b = some (brw κ C, z) → E.get b = some (.ref lb) →
      (∃ m κ', Active s o.Z m ∧ Foot s m lb ∧ (m, κ') ∈ o.H) → Foot s t lb → lb = t) :
    ∃ Fw, StepIn P Γ L s E G o V' Γ L (s.setCell t (.live cd (setField fs f v) k)) E Fw ∧
      HeapC P L (s.setCell t (.live cd (setField fs f v) k)) E o (fun l => shc l w) ∧
      VT P (s.setCell t (.live cd (setField fs f v) k)) w S Fw ∧
      Disj Fw (Occ Γ (s.setCell t (.live cd (setField fs f v) k)) E G) ∧
      Disj Fw (Foreign (s.setCell t (.live cd (setField fs f v) k)) o.Z) := by
  have hHs : HeapOk P s o.Z _ (locksOf L E ++ o.H) := hH
  obtain ⟨s', hs'⟩ : ∃ s', s' = s.setCell t (.live cd (setField fs f v) k) := ⟨_, rfl⟩
  rw [← hs']; rw [← hs'] at hW
  obtain ⟨Fw, hvw, hdw, hFwT, hres', htrees⟩ := hW.old
  have hne : ∀ x, x ≠ t → s'.cell x = s.cell x := hW.unch
  have hZnot : ∀ x, Foot s t x → o.Z x = false := by
    intro x hx
    rcases hOF x hx with h | h
    · exact hC.occ_notZ hHs h
    · cases hz : o.Z x
      · rfl
      · exact ((hHs.zomb x hz).2 h).elim
  have hVt : Disj V' (Foot s t) := by
    intro x h1 h2
    rcases hOF x h2 with h | h
    · exact hdO x h1 h
    · exact hdF x h1 (Or.inl h)
  have hW' := HeapOk.write (T' := fun l => o.X l + cntE E l + shc l w) hHs hc
    (hZnot t (Foot.self ⟨_, _, _, hc⟩)) hnd hfind hdF (by rw [← hs']; exact htrees)
    (fun m => by simp only; omega)
  rw [← hs'] at hW'
  obtain ⟨hH', hact, hout, hin'⟩ := hW'
  have hregs : ∀ x, Regs s' o.Z x → Regs s o.Z x ∨ (V' x ∧ ∃ m, Active s o.Z m ∧ Foot s m t) := by
    rintro x ⟨m, ha, hx⟩
    have ha' := (hact m).mp ha
    by_cases ho : Foot s m t
    · rcases hin' m ha' ho x hx with ⟨h1, _⟩ | h1
      · exact Or.inl ⟨m, ha', h1⟩
      · exact Or.inr ⟨h1, m, ha', ho⟩
    · rw [hout m ha' ho] at hx; exact Or.inl ⟨m, ha', hx⟩
  have hfree : ∀ x, Free s' o.Z o.H x → Free s o.Z o.H x ∨ V' x := by
    rintro x ⟨m, ha, hun, hx⟩
    have ha' := (hact m).mp ha
    by_cases ho : Foot s m t
    · rcases hin' m ha' ho x hx with ⟨h1, _⟩ | h1
      · exact Or.inl ⟨m, ha', hun, h1⟩
      · exact Or.inr h1
    · rw [hout m ha' ho] at hx; exact Or.inl ⟨m, ha', hun, hx⟩
  -- Bäume der Wurzeln nach dem Schreiben
  have hroot : ∀ y lb, (Γ.get y).isSome → G y = none → RootVal E y lb →
      (Foot s lb t → ∀ x, Foot s' lb x → Foot s lb x ∨ V' x) ∧ (¬ Foot s lb t → Foot s' lb = Foot s lb) := by
    intro y lb hy hg hr
    obtain ⟨C', F, hOy⟩ := hF.root_tree hy hg hr
    have hd : Disj V' (Foot s lb) := fun x h1 h2 =>
      hdO x h1 ((hF.occ_iff s x).mpr ⟨y, hy, hg, lb, hr, h2⟩)
    obtain ⟨h1, _, h3⟩ := foot_after_write hT htrees hne hW.keep hOy hd
    exact ⟨fun ho x hx => (h1 ho x hx).imp_left And.left, h3⟩
  -- ein Baum ohne fremden Bereich bleibt ohne
  have hkeepD : ∀ y lb, (Γ.get y).isSome → G y = none → RootVal E y lb →
      Disj (Foot s lb) (Foreign s o.Z) → Disj (Foot s' lb) (Foreign s' o.Z) := by
    intro y lb hy hg hr hD x h1 h2
    have hocc : ∀ z, Foot s lb z → Occ Γ s E G z := fun z hz =>
      (hF.occ_iff s z).mpr ⟨y, hy, hg, lb, hr, hz⟩
    obtain ⟨hA, hB⟩ := hroot y lb hy hg hr
    have hx : Foot s lb x ∨ (V' x ∧ Foot s lb t) := by
      by_cases ho : Foot s lb t
      · exact (hA ho x h1).imp_right (fun h => ⟨h, ho⟩)
      · rw [hB ho] at h1; exact Or.inl h1
    rcases h2 with h2 | h2
    · rcases hregs x h2 with h2 | ⟨h2, m, ha, hm⟩
      · rcases hx with h1 | ⟨h1, _⟩
        · exact hD x h1 (Or.inl h2)
        · exact hdF x h1 (Or.inl h2)
      · rcases hx with h1 | ⟨_, ho⟩
        · exact hdO x h2 (hocc x h1)
        · exact hD t ho (Or.inl ⟨m, ha, hm⟩)
    · rcases hx with h1 | ⟨h1, _⟩
      · exact hD x h1 (Or.inr h2)
      · exact hdF x h1 (Or.inr h2)
  have hC' : FrameC Γ L s' E G o := by
    refine ⟨hC.envNd, fun y C' z l' hy he => ?_, fun y κ C' z lb hg hy he => ?_, hC.opin,
      fun y κ C' z lb hg hy he hb => hkeepD y lb (by simp [hy]) hg (Or.inr he) (hC.bfree y κ C' z lb hg hy he hb)⟩
    · exact hkeepD y l' (by simp [hy]) (hF.ghost_ne hy rfl) (Or.inl he) (hC.own y C' z l' hy he)
    · rcases hC.base y κ C' z lb hg hy he with h | ⟨m, κ', ha, hm, hin, hk⟩
      · exact Or.inl (hkeepD y lb (by simp [hy]) hg (Or.inr he) h)
      · right
        refine ⟨m, κ', (hact m).mpr ha, ?_, hin, hk⟩
        obtain ⟨c', fs', k', F, _, hOm⟩ := hHs.tree m ha
        have hd : Disj V' (Foot s m) := fun x h1 h2 => hdF x h1 (Or.inl ⟨m, ha, h2⟩)
        obtain ⟨_, h2, h3⟩ := foot_after_write hT htrees hne hW.keep hOm hd
        by_cases ho : Foot s m t
        · refine h2 ho lb hm (fun hfw => ?_)
          obtain ⟨hfl, hne'⟩ := hFwT lb hfw
          exact hne' (hlb y κ C' z lb hg hy he ⟨m, κ', ha, hm, hin⟩ hfl)
        · rw [h3 ho]; exact hm
  refine ⟨Fw, ⟨hW.frame, hC', fun x hx hn => ?_, fun x hx => ?_, fun x hx => ?_, fun x hx => ?_, hW.keep,
    hW.prot, fun _ _ _ _ => rfl, fun _ _ _ _ => rfl, fun b κ C' lb _ _ _ hun => by rw [hs']; exact Unsh.setCell hc hun⟩,
    hH', hvw, hdw, ?_⟩
  · by_cases e : x = t
    · subst e; exact (hn (Or.inl hmod)).elim
    · exact Sim.of_eq (hne x e)
  · rcases hx with hx | hx
    · rcases hres' x hx with h | h
      · exact Or.inl h
      · exact Or.inr (Or.inr (Or.inl h))
    · rcases hsubT x (hFwT x hx).1 with h | h
      · exact Or.inl h
      · exact Or.inr (Or.inl h)
  · rcases hregs x hx with h | ⟨h, _⟩
    · exact Or.inl h
    · exact Or.inr (Or.inr (Or.inl h))
  · rcases hfree x hx with h | h
    · exact Or.inl h
    · exact Or.inr (Or.inr (Or.inl h))
  · intro x h1 h2
    obtain ⟨hft, hxt⟩ := hFwT x h1
    rcases h2 with ⟨m, ha, hx⟩ | h2
    · have ha' := (hact m).mp ha
      by_cases ho : Foot s m t
      · rcases hin' m ha' ho x hx with ⟨_, h3⟩ | h3
        · exact h3 h1
        · exact hVt x h3 hft
      · rw [hout m ha' ho] at hx
        exact ho (hOR x hft m ha' hx)
    · rw [hZnot x hft] at h2; cases h2

/-! ## `replace`: die Fälle des Schreibens -/

theorem FrameOk.writer_not_sh (hF : FrameOk P Γ L s E G) {B : Var} (hB : Writer Γ G B) (l : Loc) :
    E.get B ≠ some (.sh l) := by
  intro h
  obtain ⟨_, ⟨C, z, hty⟩ | ⟨C, hty⟩⟩ := hB
  · have hv := hF.vars B _ _ hty
    simp only [VarOk] at hv
    obtain ⟨v, h1, h2⟩ := hv
    rw [h] at h1; cases h1
    rcases h2 with ⟨h, _⟩ | ⟨_, _, h, _⟩ <;> cases h
  · have hv := hF.vars B _ _ hty
    simp only [VarOk, RefOk] at hv
    obtain ⟨_, l', h1, _⟩ := hv
    rw [h] at h1; cases h1

theorem FrameOk.writer_rootVal (hF : FrameOk P Γ L s E G) {B : Var} (hB : Writer Γ G B) {lb : Loc}
    (hr : RootValS E B lb) : RootVal E B lb := by
  rcases hr with hr | hr
  · exact hr
  · exact absurd hr (hF.writer_not_sh hB lb)

/-- Der Bereich einer schreibenden Basis liegt in keinem gesperrten `shared`-Bereich. -/
theorem FrameC.writer_locked (hF : FrameOk P Γ L s E G) (hC : FrameC Γ L s E G o) {W : Loc → Nat}
    (hH : HeapC P L s E o W) {B : Var} (hB : Writer Γ G B) {l : Loc} {κ : Kind}
    (hl : (l, κ) ∈ locksOf L E) {x : Loc} (hx : Foot s l x) (hv : VFoot s E B x) : False := by
  have hHs : HeapOk P s o.Z _ (locksOf L E ++ o.H) := hH
  have ha : Active s o.Z l := hHs.held _ (List.mem_append_left _ hl)
  obtain ⟨lb, hr, hfx⟩ := hv
  obtain ⟨hg, ⟨C, z, hty⟩ | ⟨C, hty⟩⟩ := hB
  · have he : E.get B = some (.own lb) := by
      rcases hr with h | h
      · exact h
      · exfalso
        have hv := hF.vars B _ _ hty
        simp only [VarOk] at hv
        obtain ⟨v, h1, h2⟩ := hv
        rw [h] at h1; cases h1
        rcases h2 with ⟨h, _⟩ | ⟨_, _, h, _⟩ <;> cases h
    exact hC.own B C z lb hty he x hfx (Or.inl ⟨l, ha, hx⟩)
  · have he : E.get B = some (.ref lb) := by
      rcases hr with h | h
      · exfalso
        have hv := hF.vars B _ _ hty
        simp only [VarOk, RefOk] at hv
        obtain ⟨_, l', h1, _⟩ := hv
        rw [h] at h1; cases h1
      · exact h
    rcases hC.base B .mut C true lb hg hty he with h | ⟨m, κ', hma, hm, hin, hk⟩
    · exact h x hfx (Or.inl ⟨l, ha, hx⟩)
    · have hκ' : κ' = .mut := hk rfl
      have hml : m = l := Classical.byContradiction (fun hne =>
        hHs.disj m l hne hma ha x (Foot.trans hm hfx) hx)
      subst hml; subst hκ'
      obtain ⟨_, c, fs, r, b, hcl⟩ := ha
      exact agree_two_mem (hHs.agree m c fs (r + 1) b hcl) hl hin (Or.inr rfl)

/-- Liegt etwas unter einer schreibenden Basis in einem aktiven Bereich, dann die Basis auch. -/
theorem FrameC.writer_reg (hF : FrameOk P Γ L s E G) (hC : FrameC Γ L s E G o) {W : Loc → Nat}
    (hH : HeapC P L s E o W) {B : Var} (hB : Writer Γ G B) {lB : Loc} (hr : RootVal E B lB)
    {x : Loc} (hx : Foot s lB x) {m : Loc} (ha : Active s o.Z m) (hm : Foot s m x) : Foot s m lB := by
  have hHs : HeapOk P s o.Z _ (locksOf L E ++ o.H) := hH
  obtain ⟨hg, ⟨C, z, hty⟩ | ⟨C, hty⟩⟩ := hB
  · exfalso
    rcases hr with h | h
    · exact hC.own B C z lB hty h x hx (Or.inl ⟨m, ha, hm⟩)
    · have hv := hF.vars B _ _ hty
      simp only [VarOk] at hv
      obtain ⟨v, h1, h2⟩ := hv
      rw [h] at h1; cases h1
      rcases h2 with ⟨h, _⟩ | ⟨_, _, h, _⟩ <;> cases h
  · have he : E.get B = some (.ref lB) := by
      rcases hr with h | h
      · exfalso
        have hv := hF.vars B _ _ hty
        simp only [VarOk, RefOk] at hv
        obtain ⟨_, l', h1, _⟩ := hv
        rw [h] at h1; cases h1
      · exact h
    rcases hC.base B .mut C true lB hg hty he with h | ⟨m', κ', hma, hm', _, _⟩
    · exact (h x hx (Or.inl ⟨m, ha, hm⟩)).elim
    · have e : m' = m := Classical.byContradiction (fun hne =>
        hHs.disj m' m hne hma ha x (Foot.trans hm' hx) hm)
      subst e; exact hm'

theorem ObjT.acyc {l : Loc} {C : CName} {F : LSet} (h : ObjT P s l C F) {t : Loc}
    (h1 : Foot s l t) (h2 : Foot s t l) : t = l := by
  obtain ⟨π, hπ⟩ := h1
  obtain ⟨ρ, hρ⟩ := h2
  have hl : Reach s l [] l := .nil (h.liveAt h.mem)
  have := h.path_unique (hπ.append hρ) hl
  have hπ0 : π = [] := (List.append_eq_nil_iff.mp this).1
  subst hπ0
  cases hπ; rfl

/-- Zwei Orte mit derselben Wurzel: Ein `ro`-Loan über dem geschriebenen Ort widerspricht
`allowed`. -/
theorem same_root_conflict (hF : FrameOk P Γ L s E G) {p q : Place} {f : FName} {j : Nat}
    (hj : L[j]? = some (.ro, q)) (hw : writable Γ (.fld p f) = true)
    (ha : allowed Γ L .mut (.fld p f) = true) (hroot : (canon G q).root = (canon G p).root)
    {lb : Loc} {CB : CName} {FB : LSet} (hO : ObjT P s lb CB FB) {o' t : Loc} {π : List FName}
    (hq : Reach s lb (canon G q).path o') (hπ : Reach s o' π t) (hp : Reach s lb (canon G p).path t) :
    False := by
  have hpath := hO.path_unique (hq.append hπ) hp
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

theorem FrameOk.not_frzW (hF : FrameOk P Γ L s E G) (hC : FrameC Γ L s E G o) {W : Loc → Nat}
    (hH : HeapC P L s E o W) {p : Place} {f : FName} {t : Loc} (hres : Resolved P Γ s E G p t)
    (hB : Writer Γ G (canon G p).root) (hw : writable Γ (.fld p f) = true)
    (ha : allowed Γ L .mut (.fld p f) = true) : ¬ Frz L G s E t := by
  rintro ⟨j, q, o', hj, ht', π, hπ⟩
  obtain ⟨_, _, _, _, lb, CB, FB, hr, hO, hreach⟩ := hres
  have hr' := hF.writer_rootVal hB hr
  obtain ⟨hinq, hgq⟩ := hF.canon_base (hF.loans.roots j _ q hj)
  obtain ⟨lq, hrq, hreachq⟩ := reach_of_targetS ht'
  by_cases hroot : (canon G q).root = (canon G p).root
  · rw [hroot] at hrq
    have := RootValS.det hrq hr; subst this
    exact same_root_conflict hF hj hw ha hroot hO hreachq hπ hreach
  · rcases hrq with hrq | hrq
    · exact hF.base_disj hB (Ne.symm hroot) hgq hinq t ⟨lb, hr', _, hreach⟩ ⟨lq, hrq, _, hreachq.append hπ⟩
    · obtain ⟨κ', hκ, _⟩ := hF.loans.loan_locked hj hrq
      exact hC.writer_locked hF hH hB hκ ⟨_, hreachq.append hπ⟩ ⟨lb, hr', _, hreach⟩

/-- Der Fall einer `shared`-Wurzel: was die Sperren zusichern. -/
theorem shared_ctx (hF : FrameOk P Γ L s E G) (hC : FrameC Γ L s E G o) {W : Loc → Nat}
    (hH : HeapC P L s E o W) {B : Var} {l : Loc} (hl : E.get B = some (.sh l))
    (hLk : ∀ (j : Nat) (κ : Kind) (q : Place), L[j]? = some (κ, q) → E.get q.root = some (.sh l) →
      q.root ≠ B → False)
    (hNL : ∀ κ, (l, κ) ∉ o.H) :
    Active s o.Z l ∧ Disj (Foot s l) (Occ Γ s E G) ∧
    (∀ c, Prot L G c → ∀ l', E.get c.root = some (.sh l') → c.root ≠ B → Disj (Foot s l') (Foot s l)) ∧
    (∀ x, Foot s l x → Free s o.Z o.H x) := by
  have hHs : HeapOk P s o.Z _ (locksOf L E ++ o.H) := hH
  have ha : Active s o.Z l := HeapOk.active_of_sh hH (by have := cntE_pos hl; omega)
  refine ⟨ha, ?_, ?_, fun x hx => ⟨l, ha, hNL, hx⟩⟩
  · intro x hx hocc
    rcases hocc with ⟨y, C, z, ly, h1, h2, h3⟩ | ⟨κ, b, C, lb, h1, hg, h2, h3⟩
    · exact hC.own y C z ly h1 h2 x h3 (Or.inl ⟨l, ha, hx⟩)
    · rcases hC.base b κ C true lb hg h1 h2 with h | ⟨m, κ', hma, hm, hin, _⟩
      · exact h x h3 (Or.inl ⟨l, ha, hx⟩)
      · have e : m = l := Classical.byContradiction (fun hne =>
          hHs.disj m l hne hma ha x (Foot.trans hm h3) hx)
        subst e; exact hNL κ' hin
  · intro c hc l' hl' hne x h1 h2
    have ha' : Active s o.Z l' := HeapOk.active_of_sh hH (by have := cntE_pos hl'; omega)
    have e : l' = l := Classical.byContradiction (fun hne' => hHs.disj l' l hne' ha' ha x h1 h2)
    subst e
    obtain ⟨j, κ, q, hj, hr⟩ := hF.loans.prot_lit hc
    exact hLk j κ q hj (by rw [hr]; exact hl') (by rw [hr]; exact hne)

theorem FrameOk.not_frzS (hF : FrameOk P Γ L s E G) {W : Loc → Nat} (hH : HeapC P L s E o W)
    {p : Place} {f : FName} {t : Loc} (hres : Resolved P Γ s E G p t) {l : Loc}
    (hl : E.get (canon G p).root = some (.sh l)) (hw : writable Γ (.fld p f) = true)
    (ha : allowed Γ L .mut (.fld p f) = true)
    (hLk : ∀ (j : Nat) (κ : Kind) (q : Place), L[j]? = some (κ, q) → E.get q.root = some (.sh l) →
      q.root ≠ (canon G p).root → False)
    (hOcc : Disj (Foot s l) (Occ Γ s E G)) (hal : Active s o.Z l) : ¬ Frz L G s E t := by
  have hHs : HeapOk P s o.Z _ (locksOf L E ++ o.H) := hH
  rintro ⟨j, q, o', hj, ht', π, hπ⟩
  obtain ⟨_, _, _, _, lb, CB, FB, hr, hO, hreach⟩ := hres
  have hlb : lb = l := RootValS.det hr (Or.inr hl)
  subst hlb
  obtain ⟨hinq, hgq⟩ := hF.canon_base (hF.loans.roots j _ q hj)
  obtain ⟨lq, hrq, hreachq⟩ := reach_of_targetS ht'
  by_cases hroot : (canon G q).root = (canon G p).root
  · rw [hroot] at hrq
    have := RootValS.det hrq hr; subst this
    exact same_root_conflict hF hj hw ha hroot hO hreachq hπ hreach
  · rcases hrq with hrq | hrq
    · exact hOcc t ⟨_, hreach⟩ ((hF.occ_iff s t).mpr ⟨_, hinq, hgq, lq, hrq, _, hreachq.append hπ⟩)
    · have ha' : Active s o.Z lq := HeapOk.active_of_sh hH (by have := cntE_pos hrq; omega)
      have e : lq = lb := Classical.byContradiction (fun hne =>
        hHs.disj lq lb hne ha' hal t ⟨_, hreachq.append hπ⟩ ⟨_, hreach⟩)
      subst e
      obtain ⟨j', κ', q', hj', hr', _, _⟩ := hF.loans.litRoot hj
      exact hLk j' κ' q' hj' (by rw [hr']; exact hrq) (by rw [hr']; exact hroot)

/-- Was die Prüfung über eine `shared`-Wurzel oder der `mut`-Loan einer Borrow-Variablen über die
Sperren der Zelle sagt. -/
theorem lock_facts (hF : FrameOk P Γ L s E G) {W : Loc → Nat} (hH : HeapC P L s E o W) {p : Place}
    {f : FName} {l : Loc} (hl : E.get (canon G p).root = some (.sh l)) (hw : writable Γ (.fld p f) = true)
    (hca : checkAccess s E (.fld p f) .mut = .ok ()) :
    (∀ (j : Nat) (κ : Kind) (q : Place), L[j]? = some (κ, q) → E.get q.root = some (.sh l) →
      q.root ≠ (canon G p).root → False) ∧ (∀ κ, (l, κ) ∉ o.H) := by
  have hHs : HeapOk P s o.Z _ (locksOf L E ++ o.H) := hH
  have ha : Active s o.Z l := HeapOk.active_of_sh hH (by have := cntE_pos hl; omega)
  obtain ⟨_, c, fs, r, b, hcl⟩ := ha
  have hag := hHs.agree l c fs (r + 1) b hcl
  cases hg : G p.root with
  | none =>
    have hroot : (canon G p).root = p.root := by simp [canon_root, anc_none hg, Place.root]
    rw [hroot] at hl
    have hfree : b = .free := by
      unfold checkAccess at hca
      have hsr : sharedRoot E (.fld p f) = some l := by simp [sharedRoot, Place.root, hl]
      rw [hsr] at hca
      simp only [Out.bind_def, liveCell_ok hcl, Out.bind] at hca
      cases b <;> simp [lockOk] at hca ⊢
    subst hfree
    simp only [Agree] at hag
    have hno : ∀ κ, (l, κ) ∉ locksOf L E ++ o.H := fun κ h => by
      have := cnt_pos_of_mem h; omega
    exact ⟨fun j κ q hj hq _ => hno κ (List.mem_append_left _ (mem_locksOf.mpr ⟨j, q, hj, hq⟩)),
      fun κ h => hno κ (List.mem_append_right _ h)⟩
  | some e =>
    obtain ⟨i, a⟩ := e
    obtain ⟨κ', q', π, κy, C, h1, h2, h3, h4, h5⟩ := hF.loans.hold p.root i a hg
    have hκy : κy = .mut := by
      cases κy
      · simp [writable, Ctx.rootTy, Place.root, h3, brw] at hw
      · rfl
    obtain ⟨j₁, κ₁, q₁, hj₁, hr₁, _, hm₁⟩ := hF.loans.litRoot_aux (i + 1) i κ' q' (by omega) h1 h5
    have hκ₁ : κ₁ = .mut := hm₁ (h4 hκy)
    subst hκ₁
    have hroot : (canon G p).root = q₁.root := by rw [hr₁, canon_root, anc_some hg, h2, Place.root_app]
    rw [hroot] at hl
    have hmem : (l, Kind.mut) ∈ locksOf L E := mem_locksOf.mpr ⟨j₁, q₁, hj₁, hl⟩
    refine ⟨fun j κ q hj hq hne => ?_, fun κ h => agree_two_mem hag hmem h (Or.inl rfl)⟩
    rw [hroot] at hne
    have hjne : j ≠ j₁ := by
      rintro rfl; rw [hj₁] at hj; cases hj; exact hne rfl
    exact two_loans hag hj₁ hj hjne hl hq (Or.inl rfl)

/-! ## Die Fälle -/

theorem ShOkE.and {a b : Bool} (h : ShOkE (a && b)) : ShOkE a ∧ ShOkE b := by
  rcases h with h | h
  · exact ⟨Or.inl h, Or.inl h⟩
  · simp only [Bool.and_eq_true] at h; exact ⟨Or.inr h.1, Or.inr h.2⟩

theorem HeapC.zeroW {W : Loc → Nat} (hH : HeapC P L s E o W) (h0 : ∀ l, W l = 0) :
    HeapC P L s E o (fun _ => 0) :=
  HeapOk.congr_T hH (fun l => by simp [h0 l])

theorem HeapC.ofZero (hH : HeapC P L s E o (fun _ => 0)) {W : Loc → Nat} (h0 : ∀ l, W l = 0) :
    HeapC P L s E o W :=
  HeapOk.congr_T hH (fun l => by simp [h0 l])

section
variable (hWT : WellTyped P)
include hWT

omit hWT in
theorem spec_e_num {n : Nat} {ln : Nat} {k : Int} {Γ' : Ctx} {S : Ty}
    (hty : ExprTy P Γ L (.num ln k) S Γ') (hF : FrameOk P Γ L s E G) (hC : FrameC Γ L s E G o)
    (hH : HeapC P L s E o (fun _ => 0)) :
    (evalE P (n + 1) s E (.num ln k)).Safe (EPost P Γ L s E G o S Γ') := by
  cases hty
  exact ⟨emp, Step.refl hF hC, hH.ofZero (fun _ => by simp [shc]), .int k, fun _ h _ => h, fun _ h _ => h⟩

theorem spec_e_copy {n : Nat} {ln : Nat} {p : Place} {Γ' : Ctx} {S : Ty}
    (hty : ExprTy P Γ L (.copy ln p) S Γ') (hF : FrameOk P Γ L s E G) (hC : FrameC Γ L s E G o)
    (hH : HeapC P L s E o (fun _ => 0)) :
    (evalE P (n + 1) s E (.copy ln p)).Safe (EPost P Γ L s E G o S Γ') := by
  cases hty with
  | R_5_2_copy hp hc ha =>
  have hT := hWT.table
  have hHs : HeapOk P s o.Z _ (locksOf L E ++ o.H) := hH
  obtain ⟨v, hv, hok⟩ := hF.readVal hT hH.shOk hp
  have trivialCase : ∀ (w : Val) (S' : Ty), VT P s w S' emp → (∀ l, shc l w = 0) →
      EPost P Γ L s E G o S' Γ (w, s, E) := fun w S' hw h0 =>
    ⟨emp, Step.refl hF hC, hH.ofZero h0, hw, fun _ h _ => h, fun _ h _ => h⟩
  simp only [evalE]
  split
  rotate_left
  refine Out.Safe.check (checkAccess_cases hHs (fun l => by omega) p .ro) ?_
  all_goals
    simp only [Out.bind_def, Out.bind, hv]
    cases S with
    | int =>
      obtain ⟨k, rfl⟩ := hok
      exact trivialCase _ _ (.int k) (fun _ => by simp [shc])
    | weak C =>
      obtain ⟨l, rfl, hs⟩ := hok
      exact trivialCase _ _ (.wk hs) (fun _ => by simp [shc])
    | shared C =>
      obtain ⟨l, rfl, hs⟩ := hok
      have hpos := hF.value_counted hT hC hH hp hv
      obtain ⟨hz, c, fs, rc, b, hcl, hle⟩ := hHs.count l (by simp; omega)
      obtain ⟨r, rfl⟩ : ∃ r, rc = r + 1 := ⟨rc - 1, by simp at hle; omega⟩
      simp only [liveCell_ok hcl]
      obtain ⟨hsim, hact, hk⟩ := rc_sim (r' := r + 1) (b' := b) hcl
      obtain ⟨hstep, hocc⟩ := Step.ofSim hF hC hsim (hact o.Z) hk
      refine ⟨emp, hstep, ?_, .sh (hs.keep hk), fun _ h _ => h, fun _ h _ => h⟩
      refine hHs.setRc hcl hz (fun m hm => ?_) ?_ (fun _ => by omega) (fun _ _ _ => by omega)
      · simp [shc, Ne.symm hm]
      · simp [shc] at hle ⊢; omega
    | own c => simp [Ty.copyable] at hc
    | ref c => simp [Ty.copyable] at hc
    | mutb c => simp [Ty.copyable] at hc

omit hWT in
theorem spec_e_move {n : Nat} {ln : Nat} {x : Var} {Γ' : Ctx} {S : Ty}
    (hty : ExprTy P Γ L (.move ln x) S Γ') (hF : FrameOk P Γ L s E G) (hC : FrameC Γ L s E G o)
    (hH : HeapC P L s E o (fun _ => 0)) :
    (evalE P (n + 1) s E (.move ln x)).Safe (EPost P Γ L s E G o S Γ') := by
  cases hty with
  | R_5_3_move hx hm ha =>
  have ht : S.storage = true := by cases S <;> simp [Ty.movable] at hm <;> rfl
  have hg := hF.ghost_ne hx ht
  have hwx : writable Γ (.var x) = true := by
    cases S <;> simp_all [Ty.movable, writable, Ctx.rootTy, Place.root]
  have hp : ∀ c, Prot L G c → c.root ≠ x :=
    fun c hc => move_prot hF.loans ha hwx hg hc
  -- die Sperren hängen nicht an `x`
  have hEroot : ∀ (j : Nat) (κ : Kind) (q : Place), L[j]? = some (κ, q) →
      (E.set x .bot).get q.root = E.get q.root := by
    intro j κ q hj
    apply Env.get_set_ne
    intro hq
    apply hp _ (Or.inl ⟨j, κ, q, hj, rfl⟩)
    rw [canon_root, hq, anc_none hg]; rfl
  have hlk : locksOf L (E.set x .bot) = locksOf L E := locksOf_congr hEroot
  have hstep : ∀ v, E.get x = some v →
      (∀ w, (∃ l, v = .own l ∧ Foot s l w) → OwnTree Γ s E x w) →
      Step P Γ L s E G o (Γ.set x (S, false)) L s (E.set x .bot) (fun w => ∃ l, v = .own l ∧ Foot s l w) ∧
      HeapC P L s (E.set x .bot) o (fun l => shc l v) := by
    intro v hEx hown
    have hfr : FrameOk P (Γ.set x (S, false)) L s (E.set x .bot) G := by
      refine hF.setVar hx ht hp ?_ (fun l h => by cases h)
      cases S <;> simp [Ty.movable] at hm <;>
        exact ⟨.bot, Env.get_set_self _ _ _, Or.inl ⟨rfl, rfl⟩⟩
    refine ⟨⟨hfr, hC.setVar hx ht (fun l h => by cases h), fun _ _ _ => Sim.refl _, fun w hw => ?_,
      fun _ h => Or.inl h, fun _ h => Or.inl h, Keep.refl s, fun c hc => target_set_ne (hp c hc),
      envB_set hx ht, fun j κ q hj => hEroot j κ q hj, fun _ _ _ _ _ _ _ h => h⟩, ?_⟩
    · rcases hw with hw | ⟨l, rfl, hw⟩
      · rcases res_set hx ht hw with ⟨l', h, _⟩ | h
        · cases h
        · exact Or.inl h
      · exact Or.inl (Or.inl ⟨x, hown w ⟨l, rfl, hw⟩⟩)
    · show HeapOk P s o.Z _ _
      rw [hlk]
      refine HeapOk.congr_T hH (fun m => ?_)
      have := cntE_set hC.envNd x .bot m
      rw [hEx] at this; simp [shc] at this ⊢; omega
  cases S with
  | own C =>
    obtain ⟨v, hEx, hv⟩ := hF.vars x _ _ hx
    rcases hv with ⟨_, h⟩ | ⟨l, F, rfl, hO, hu⟩
    · cases h
    have hEnv : envVal E x = .ok (.own l) := by simp [envVal, hEx]
    simp only [evalE, Out.bind_def, hEnv, Out.bind]
    have hFx : ∀ w, F w → OwnTree Γ s E x w := fun w hw => ⟨C, true, l, hx, hEx, (hO.foot w).mp hw⟩
    obtain ⟨hs, hHC⟩ := hstep _ hEx (fun w ⟨l', h, hw⟩ => by cases h; exact ⟨C, true, l, hx, hEx, hw⟩)
    refine ⟨F, hs.monoV (fun w hw => ⟨l, rfl, (hO.foot w).mp hw⟩), hHC, .own hO hu, ?_,
      fun w h1 h2 => hC.own x C true l hx hEx w ((hO.foot w).mp h1) h2⟩
    intro w h1 h2
    rcases occ_set hx ht h2 with ⟨l', h, _⟩ | ⟨y, hyx, hy⟩ | ⟨κ, b, hb⟩
    · cases h
    · exact hF.disjOwn x y (Ne.symm hyx) w (hFx w h1) hy
    · exact hF.disjOB x b w (hFx w h1) (by cases κ; exact Or.inl hb; exact Or.inr hb)
  | shared C =>
    obtain ⟨v, hEx, hv⟩ := hF.vars x _ _ hx
    rcases hv with ⟨_, h⟩ | ⟨l, rfl, hs⟩
    · cases h
    have hEnv : envVal E x = .ok (.sh l) := by simp [envVal, hEx]
    simp only [evalE, Out.bind_def, hEnv, Out.bind]
    obtain ⟨hst, hHC⟩ := hstep _ hEx (fun w ⟨l', h, _⟩ => by cases h)
    exact ⟨emp, hst.monoV (fun _ h => h.elim), hHC, .sh hs, fun _ h _ => h, fun _ h _ => h⟩
  | int => simp [Ty.movable] at hm
  | weak C => simp [Ty.movable] at hm
  | ref C => simp [Ty.movable] at hm
  | mutb C => simp [Ty.movable] at hm

omit hWT in
theorem spec_e_bin {n : Nat} (ih : AllSpec P n) {ln : Nat} {op : BinOp} {a b : Expr} {Γ' : Ctx}
    {S : Ty} (hty : ExprTy P Γ L (.bin ln op a b) S Γ') (hns : ShOkE (Expr.bin ln op a b).noSh)
    (hF : FrameOk P Γ L s E G) (hC : FrameC Γ L s E G o) (hH : HeapC P L s E o (fun _ => 0)) :
    (evalE P (n + 1) s E (.bin ln op a b)).Safe (EPost P Γ L s E G o S Γ') := by
  cases hty with
  | bin ha hb =>
  obtain ⟨hna, hnb⟩ := ShOkE.and (a := a.noSh) (b := b.noSh) hns
  simp only [evalE, Out.bind_def]
  refine Out.Safe.seqB (ih.e _ _ _ _ _ _ _ _ _ ha hna hF hC hH) ?_
  rintro ⟨va, s₁, E₁⟩ ⟨V₁, h₁, hH₁, hva, _, _⟩
  cases hva with
  | int x =>
  refine Out.Safe.seqB (ih.e _ _ _ _ _ _ _ _ _ hb hnb h₁.frame h₁.frameC
    (hH₁.zeroW (fun _ => by simp [shc]))) ?_
  rintro ⟨vb, s₂, E₂⟩ ⟨V₂, h₂, hH₂, hvb, _, _⟩
  cases hvb with
  | int y =>
  exact ⟨emp, (h₁.trans h₂ ⟨[], by simp⟩ ha.ext).monoV (fun _ h => h.elim),
    HeapOk.congr_T hH₂ (fun _ => by simp [shc]), .int _, fun _ h _ => h, fun _ h _ => h⟩

omit hWT in
theorem spec_e_demote {n : Nat} (ih : AllSpec P n) {ln : Nat} {e : Expr} {Γ' : Ctx}
    {S : Ty} (hty : ExprTy P Γ L (.demote ln e) S Γ') (hns : ShOkE (Expr.demote ln e).noSh)
    (hF : FrameOk P Γ L s E G) (hC : FrameC Γ L s E G o) (hH : HeapC P L s E o (fun _ => 0)) :
    (evalE P (n + 1) s E (.demote ln e)).Safe (EPost P Γ L s E G o S Γ') := by
  cases hty with
  | R_5_6_demote he =>
  simp only [evalE, Out.bind_def]
  refine Out.Safe.seqB (ih.e _ _ _ _ _ _ _ _ _ he hns hF hC hH) ?_
  rintro ⟨v, s₁, E₁⟩ ⟨V₁, h₁, hH₁, hv, _, _⟩
  cases hv with
  | sh hs =>
  refine Out.Safe.seqB (ih.drop s₁ _ emp o.Z (fun m => o.X m + cntE E₁ m) (locksOf L E₁ ++ o.H)
    (Or.inr ⟨_, .sh hs⟩) (fun _ h _ => h) hH₁ (HeapC.pinned h₁.frameC hH₁)) ?_
  intro s₂ hD
  obtain ⟨hSI, _⟩ := StepIn.ofPost (A := emp) h₁.frame h₁.frameC hH₁ hD.keep hD.unch
    (fun _ h _ => h) (fun _ h _ => h) (fun _ _ h _ => h) hD.regs hD.heap
  exact ⟨emp, h₁.trans_in hSI ⟨[], by simp⟩ he.ext (fun _ h _ => h),
    HeapOk.congr_T hD.heap (fun m => by simp [shc]), .wk (hs.keep hD.keep), fun _ h _ => h,
    fun _ h _ => h⟩

theorem spec_e_share {n : Nat} (ih : AllSpec P n) {ln : Nat} {e : Expr} {Γ' : Ctx}
    {S : Ty} (hty : ExprTy P Γ L (.share ln e) S Γ') (hns : ShOkE (Expr.share ln e).noSh)
    (hF : FrameOk P Γ L s E G) (hC : FrameC Γ L s E G o) (hH : HeapC P L s E o (fun _ => 0)) :
    (evalE P (n + 1) s E (.share ln e)).Safe (EPost P Γ L s E G o S Γ') := by
  cases hty with
  | R_5_5_share he =>
  have hb : Bolt.allowed := by
    rcases hns with h | h
    · exact h
    · simp [Expr.noSh] at h
  simp only [evalE, Out.bind_def]
  refine Out.Safe.seqB (ih.e _ _ _ _ _ _ _ _ _ he (Or.inl hb) hF hC hH) ?_
  rintro ⟨v, s₁, E₁⟩ ⟨V₁, h₁, hH₁, hv, hdO, hdF⟩
  cases hv with
  | own hO hu =>
  obtain ⟨c, fs, hc, hSI, hHC, hvt⟩ :=
    share_step hWT.table h₁.frame h₁.frameC hH₁ hb hO hu (by simp [shc]) hdO hdF
  simp only [liveCell_ok hc]
  exact ⟨emp, h₁.trans_in hSI ⟨[], by simp⟩ he.ext (Disj.not_frz h₁.frame hH₁ hdO hdF),
    HeapOk.congr_T hHC (fun m => by simp [shc]), hvt, fun _ h _ => h, fun _ h _ => h⟩

omit hWT in
theorem spec_e_call {n : Nat} (ih : AllSpec P n) {ln : Nat} {p : Place} {m : MName} {as : Args}
    {Γ' : Ctx} {S : Ty} (hty : ExprTy P Γ L (.call ln p m as) S Γ')
    (hns : ShOkE (Expr.call ln p m as).noSh) (hF : FrameOk P Γ L s E G) (hC : FrameC Γ L s E G o)
    (hH : HeapC P L s E o (fun _ => 0)) :
    (evalE P (n + 1) s E (.call ln p m as)).Safe (EPost P Γ L s E G o S Γ') := by
  cases hty with
  | R_5_10_call hp hc hm hst ha hw has =>
  simp only [evalE, Out.bind_def]
  refine Out.Safe.seqB (ih.call _ _ _ _ _ _ _ _ _ _ _ _ _ _ hp hc hm ha hw has hns hF hC hH) ?_
  rintro ⟨v, s₁, E₁, h₀, hs⟩ ⟨Lb, rfl, h0, hs0, _, V, hstep, hH₁, _, hret⟩
  simp only at h0 hs0
  subst h0 hs0
  rw [locksOf_append, locksOf_append] at hH₁
  obtain ⟨s₂, hu, hH₂, hsim, hact, hk⟩ := HeapOk.unlockAll _ _ hH₁.rot
  rw [hu]
  have hstepL := hstep.dropL hF
  obtain ⟨hst2, hocc⟩ := Step.ofSim hstepL.frame hstepL.frameC hsim hact hk
  obtain ⟨hvt, hdO, hdF⟩ := hret.1 hst
  refine ⟨V, (hstepL.trans hst2 ⟨[], by simp⟩ has.ext).monoV (fun x hx => Or.inl hx), hH₂,
    hvt.frame (fun l _ => hsim l) hk, by rw [hocc]; exact hdO, fun w h1 h2 => ?_⟩
  rw [foreign_iff_of hsim hact] at h2; exact hdF w h1 h2

theorem spec_e_new {n : Nat} (ih : AllSpec P n) {ln : Nat} {c : CName} {as : Args}
    {Γ' : Ctx} {S : Ty} (hty : ExprTy P Γ L (.new ln c as) S Γ')
    (hns : ShOkE (Expr.new ln c as).noSh) (hF : FrameOk P Γ L s E G) (hC : FrameC Γ L s E G o)
    (hH : HeapC P L s E o (fun _ => 0)) :
    (evalE P (n + 1) s E (.new ln c as)).Safe (EPost P Γ L s E G o S Γ') := by
  cases hty with
  | R_5_4_new hcls has =>
  have hT := hWT.table
  obtain ⟨k, hk⟩ := Option.isSome_iff_exists.mp hcls
  obtain ⟨hkn, hkm⟩ := Program.cls_spec hk
  simp only [evalE, Out.bind_def]
  refine Out.Safe.seqB (ih.a _ _ _ _ _ _ _ _ _ _ has hns hF hC hH) ?_
  rintro ⟨vs, s₁, E₁, hs⟩ ⟨Lb, W, hL, _, hav, hdW, hdWF, h₁, hH₁⟩
  have hst : ∀ T ∈ (P.fields c).map Prod.fst, T.storage = true := by
    intro T hT'
    obtain ⟨e, he, rfl⟩ := List.mem_map.mp hT'
    exact (Program.fields_mem hT he).1
  obtain ⟨rfl, hft⟩ := hav.fields hst
  obtain ⟨hlen, hFT⟩ := hft (P.fields c) rfl
  simp only [List.length_map, hlen, ite_true]
  simp only [List.append_nil] at hL; subst hL
  obtain ⟨fs, hfs⟩ : ∃ fs, fs = ((P.fields c).map Prod.snd).zip vs := ⟨_, rfl⟩
  rw [← hfs]; rw [← hfs] at hFT
  have hW : ∀ m, lcnt m vs = lcnt m (fs.map Prod.snd) := by
    intro m; rw [hfs, List.map_snd_zip (by simp [hlen])]
  obtain ⟨hSI, hHC, hocc, hfor, hZ⟩ := push_step (c := c) h₁.frame h₁.frameC hH₁ hW W
  have hcell : ({ s₁ with heap := s₁.heap.push (.live c fs none) } : St).cell s₁.heap.size =
      some (.live c fs none) := by
    rw [St.cell_push, if_pos rfl]
  have hFT' : FT P ({ s₁ with heap := s₁.heap.push (.live c fs none) } : St) fs (P.fields c) W :=
    hFT.frame (fun x hx => by
      rw [St.cell_push]
      have : x ≠ s₁.heap.size := Nat.ne_of_lt (hav.lt hx)
      simp only [this, if_false]; exact Sim.refl _) (keep_push _ _)
  have hnd : (fs.map Prod.fst).Nodup := by
    rw [hfs, List.map_fst_zip (by simp [hlen])]
    rw [← hkn]; exact hT.fields k hkm
  have hO : ObjT P _ s₁.heap.size c (ins s₁.heap.size W) :=
    .mk hcell (Program.sub_refl hT hcls) hnd hFT' (fun h => Nat.lt_irrefl _ (hav.lt h))
  refine ⟨ins s₁.heap.size W, h₁.trans_in hSI ⟨[], by simp⟩ has.ext (Disj.not_frz h₁.frame hH₁ hdW hdWF),
    hHC.ofZero (fun _ => by simp [shc]), .own hO (fun c' fs' k' h => by rw [hcell] at h; cases h; rfl),
    ?_, ?_⟩
  · rw [hocc]
    rintro x (rfl | h1) h2
    · exact Nat.lt_irrefl _ (h₁.frame.occ_lt h2)
    · exact hdW x h1 h2
  · rintro x (rfl | h1) h2
    · rcases (hfor _).mp h2 with ⟨m, _, hm⟩ | h
      · exact Nat.lt_irrefl _ (Foot.lt' hm)
      · rw [hZ] at h; cases h
    · exact hdWF x h1 ((hfor x).mp h2)

theorem spec_e_replace {n : Nat} (ih : AllSpec P n) {ln : Nat} {p : Place} {f : FName} {e : Expr}
    {Γ' : Ctx} {S : Ty} (hty : ExprTy P Γ L (.replace ln p f e) S Γ')
    (hns : ShOkE (Expr.replace ln p f e).noSh) (hF : FrameOk P Γ L s E G) (hC : FrameC Γ L s E G o)
    (hH : HeapC P L s E o (fun _ => 0)) :
    (evalE P (n + 1) s E (.replace ln p f e)).Safe (EPost P Γ L s E G o S Γ') := by
  cases hty with
  | R_5_7_replace he hpl hsub hwr hal =>
  have hT := hWT.table
  simp only [evalE, Out.bind_def]
  refine Out.Safe.seqB (ih.e _ _ _ _ _ _ _ _ _ he hns hF hC hH) ?_
  rintro ⟨v, s₁, E₁⟩ ⟨V₁, h₁, hH₁, hv, hd, hdF⟩
  have hF₁ := h₁.frame
  have hC₁ := h₁.frameC
  have hHs₁ : HeapOk P s₁ o.Z (fun l => o.X l + cntE E₁ l + shc l v) (locksOf L E₁ ++ o.H) := hH₁
  have hv' := hv.sub hT hsub
  have hpl₀ := hpl
  dsimp only at h₁ hH₁ hv hd hdF hF₁ hC₁ hv' ⊢
  rcases checkAccess_cases (E := E₁) hHs₁ (fun l => by omega) (.fld p f) .mut with hca | ⟨hca, hb⟩
  rotate_left
  · rw [hca]; exact hb
  rw [hca]
  have hwp : writable Γ' p = true := by unfold writable at hwr ⊢; exact hwr
  cases hpl with
  | O_Feld hp hcp _ =>
  obtain ⟨t, hres, _, _, _, _, _⟩ := hF₁.resolve hT hH₁.shOk hp hcp
  have hext := he.ext
  have hnf := Disj.not_frz hF₁ hH₁ hd hdF
  rcases hF₁.writer_of hres hwp with hB | ⟨l, hl⟩
  · -- über eine schreibende Basis
    obtain ⟨t', cd, fs, k, w, ht, hc, hfv, hfind, hnd, hRes, hW⟩ := hF₁.write hT hH₁.shOk hpl₀ hwr hal hv' hd
      (fun l => hF₁.writer_not_sh hB l)
      (fun c hc l' hl' x hx hvx => by
        obtain ⟨κ, hκ⟩ := hF₁.loans.prot_locked hc hl'
        exact hC₁.writer_locked hF₁ hH₁ hB hκ hx hvx)
    have htt : t' = t := by have := hres.1; rw [ht] at this; cases this; rfl
    subst htt
    simp only [ht, liveCell_ok hc, hfv, Out.bind]
    have hnfz := hF₁.not_frzW hC₁ hH₁ hres hB hwr hal
    obtain ⟨_, _, _, _, lb, CB, FB, hr, hO, hreach⟩ := hres
    have hr' := hF₁.writer_rootVal hB hr
    obtain ⟨Fw, hSI, hHC, hvw, hdw, hdwF⟩ := write_finish hT hF₁ hC₁ hH₁ hd hdF hc hfind hnd hW
      ⟨Or.inl hRes, hnfz⟩
      (fun x hx => Or.inl (hRes.closed hx))
      (fun x hx => Or.inl (hF₁.res_occ (hRes.closed hx)))
      (fun x hx m ham hm => Foot.trans (hC₁.writer_reg hF₁ hH₁ hB hr' (Foot.trans ⟨_, hreach⟩ hx) ham hm)
        ⟨_, hreach⟩)
      (fun b κ C z lb' hg hb he' _ hfl => by
        by_cases hbB : b = (canon G p).root
        · rw [hbB] at he'
          have : lb' = lb := RootVal.det (Or.inr he') hr'
          subst this
          exact (hO.acyc ⟨_, hreach⟩ hfl).symm
        · exact (hF₁.base_disj hB (Ne.symm hbB) hg (by simp [hb]) lb'
            ⟨lb, hr', Foot.trans ⟨_, hreach⟩ hfl⟩
            ⟨lb', Or.inr he', Foot.self (hfl.choose_spec.live_end)⟩).elim)
    exact ⟨Fw, h₁.trans_in hSI ⟨[], by simp⟩ hext hnf, hHC, hvw, hdw, hdwF⟩
  · -- über eine `shared`-Wurzel
    obtain ⟨hLk, hNL⟩ := lock_facts hF₁ hH₁ hl hwr hca
    obtain ⟨hal_l, hOcc, hPW, hFree⟩ := shared_ctx hF₁ hC₁ hH₁ hl hLk hNL
    obtain ⟨t', cd, fs, k, w, ht, hc, hfv, hfind, hnd, htl, hW⟩ := hF₁.writeSh hT hH₁.shOk hpl₀ hwr hal hv'
      hl hOcc (fun x h1 h2 => hdF x h1 (Or.inl ⟨l, hal_l, h2⟩)) hPW
    have htt : t' = t := by have := hres.1; rw [ht] at this; cases this; rfl
    subst htt
    simp only [ht, liveCell_ok hc, hfv, Out.bind]
    have hHs₁' : HeapOk P s₁ o.Z _ (locksOf L E₁ ++ o.H) := hH₁
    obtain ⟨Fw, hSI, hHC, hvw, hdw, hdwF⟩ := write_finish hT hF₁ hC₁ hH₁ hd hdF hc hfind hnd hW
      ⟨Or.inr (hFree t' htl), hF₁.not_frzS hH₁ hres hl hwr hal hLk hOcc hal_l⟩
      (fun x hx => Or.inr (hFree x (Foot.trans htl hx)))
      (fun x hx => Or.inr ⟨l, hal_l, Foot.trans htl hx⟩)
      (fun x hx m ham hm => by
        have e : m = l := Classical.byContradiction (fun hne =>
          hHs₁'.disj m l hne ham hal_l x hm (Foot.trans htl hx))
        subst e; exact htl)
      (fun b κ C z lb' hg hb he' ⟨m, κ', ham, hm, hin⟩ hfl => by
        have e : m = l := Classical.byContradiction (fun hne =>
          hHs₁'.disj m l hne ham hal_l lb' hm (Foot.trans htl hfl))
        subst e; exact (hNL κ' hin).elim)
    exact ⟨Fw, h₁.trans_in hSI ⟨[], by simp⟩ hext hnf, hHC, hvw, hdw, hdwF⟩

end

end FCres
