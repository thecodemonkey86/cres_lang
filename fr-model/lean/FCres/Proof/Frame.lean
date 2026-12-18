import FCres.Proof.Canon

/-!
# Stufe B, die Invariante eines Rahmens

`FrameOk P Γ L s E G` verbindet die statische Umgebung `Γ` und die Loans `L` mit dem Rahmen `E`
im Heap von `s`; `G` ist der Geist der Borrow-Variablen (Halter und Anker). Sie fasst I-1 bis I-4
für einen Rahmen:

* I-3: Eine verfügbare Variable hat einen Wert, `⊥` nur bei `○`.
* I-1 und I-2: Jede `own`-Variable hält einen getypten Baum lebender Objekte; die Bäume der
  Variablen sind getrennt, auch von den Bereichen der Parameter (`ref C`, `mut C`), und ein
  `mut`-Bereich ist von allen anderen Bereichen getrennt.
* I-4: Jede Borrow-Variable zeigt auf das Ziel ihres Ankers, und der Ort jedes Loans hat ein Ziel.

Was außerhalb des Rahmens liegt (die Rahmen der Aufrufer), sehen die Sätze über die Rahmenregel:
Eine Auswertung ändert nur Objekte in den Ressourcen des Rahmens (`Res`) und neue.
-/

namespace FCres

set_option linter.unusedSectionVars false
variable [Bolt]

open LSet

variable {P : Program}

/-- Werte ohne Besitz: Sie dürfen nach dem Ende ihres Gültigkeitsbereichs in `E` bleiben. -/
def Val.weak : Val → Prop
  | .int _ => True
  | .ref _ => True
  | .bot => True
  | _ => False

/-- Eine Borrow- oder Basisvariable `x : ref C` oder `mut C`. -/
def RefOk (P : Program) (s : St) (E : Env) (G : Ghost) (x : Var) (C : CName) : Prop :=
  ∃ l, E.get x = some (.ref l) ∧
    match G x with
    | some (_, a) => target s E a = .ok l ∧ ∃ c fs, s.cell l = some (.live c fs none) ∧ P.sub c C = true
    | none => ∃ F, ObjT P s l C F

/-- Der Wert einer Variablen des Typs `t` im Zustand `z`. -/
def VarOk (P : Program) (s : St) (E : Env) (G : Ghost) (x : Var) : Ty → Bool → Prop
  | .int, z => ∃ v, E.get x = some v ∧ ((v = .bot ∧ z = false) ∨ ∃ n, v = .int n)
  | .own C, z => ∃ v, E.get x = some v ∧ ((v = .bot ∧ z = false) ∨ ∃ l F, v = .own l ∧ ObjT P s l C F)
  | .ref C, z => z = true ∧ RefOk P s E G x C
  | .mutb C, z => z = true ∧ RefOk P s E G x C
  | .shared _, _ => False
  | .weak _, _ => False

/-- Der Baum einer `own`-Variablen. -/
def OwnTree (Γ : Ctx) (s : St) (E : Env) (y : Var) : LSet :=
  fun x => ∃ C z l, Γ.get y = some (.own C, z) ∧ E.get y = some (.own l) ∧ Foot s l x

/-- Der Bereich einer Basisvariablen der Art `κ`. -/
def BaseReg (Γ : Ctx) (s : St) (E : Env) (G : Ghost) (κ : Kind) (b : Var) : LSet :=
  fun x => ∃ C l, Γ.get b = some (brw κ C, true) ∧ G b = none ∧ E.get b = some (.ref l) ∧ Foot s l x

/-- Der Bereich einer Basisvariablen beliebiger Art. -/
def AnyBase (Γ : Ctx) (s : St) (E : Env) (G : Ghost) (b : Var) : LSet :=
  uni (BaseReg Γ s E G .ro b) (BaseReg Γ s E G .mut b)

/-- Die Ressourcen eines Rahmens: die Bäume seiner `own`-Variablen und seine `mut`-Bereiche. -/
def Res (Γ : Ctx) (s : St) (E : Env) (G : Ghost) : LSet :=
  fun x => (∃ y, OwnTree Γ s E y x) ∨ (∃ b, BaseReg Γ s E G .mut b x)

structure FrameOk (P : Program) (Γ : Ctx) (L : Loans) (s : St) (E : Env) (G : Ghost) : Prop where
  nodup : (Γ.map Prod.fst).Nodup
  vars : ∀ x t z, Γ.get x = some (t, z) → VarOk P s E G x t z
  stale : ∀ x v, Γ.get x = none → E.get x = some v → v.weak
  ghost : ∀ x e, G x = some e → ∃ κ C, Γ.get x = some (brw κ C, true)
  loans : LoanStruct Γ L G
  /-- Die Basis jedes Ankers ist eine Variable des Rahmens. -/
  ancIn : ∀ y i a, G y = some (i, a) → (Γ.get a.root).isSome
  /-- Der Ort jedes Loans hat ein Ziel. -/
  loanOk : ∀ (j : Nat) (κ : Kind) (q : Place), L[j]? = some (κ, q) → ∃ o, target s E (canon G q) = .ok o
  disjOwn : ∀ y y', y ≠ y' → Disj (OwnTree Γ s E y) (OwnTree Γ s E y')
  disjOB : ∀ y b, Disj (OwnTree Γ s E y) (AnyBase Γ s E G b)
  disjMB : ∀ b b', b ≠ b' → Disj (BaseReg Γ s E G .mut b) (AnyBase Γ s E G b')

/-! ## Ziele -/

/-- Der Wert einer Wurzel, von der aus Wege laufen. -/
def RootVal (E : Env) (x : Var) (l : Loc) : Prop :=
  E.get x = some (.own l) ∨ E.get x = some (.ref l)

/-- Ohne `shared`-Wurzel: `ziel(p)` ist der Weg von der Wurzel. -/
theorem reach_of_target {s : St} {E : Env} :
    ∀ {p : Place} {o : Loc}, target s E p = .ok o →
    (∀ l, E.get p.root ≠ some (.sh l)) → ∃ l, RootVal E p.root l ∧ Reach s l p.path o
  | .var x, o, h, hsh => by
    simp only [target, envVal, bind, Out.bind] at h
    cases hx : E.get x with
    | none => rw [hx] at h; simp [stuck] at h
    | some v =>
      rw [hx] at h
      cases v with
      | own l =>
        simp only [liveLoc] at h
        split at h <;> simp_all [stuck]
        exact ⟨_, Or.inl hx, .nil ⟨_, _, _, by assumption⟩⟩
      | ref l =>
        simp only [liveLoc] at h
        split at h <;> simp_all [stuck]
        exact ⟨_, Or.inr hx, .nil ⟨_, _, _, by assumption⟩⟩
      | sh l => exact absurd hx (hsh l)
      | _ => simp [stuck] at h
  | .fld p f, o, h, hsh => by
    simp only [target, bind, Out.bind] at h
    cases hp : target s E p with
    | ok m =>
      rw [hp] at h
      obtain ⟨l, hl, hr⟩ := reach_of_target hp hsh
      simp only [liveCell] at h
      cases hc : s.cell m with
      | none => rw [hc] at h; simp [stuck] at h
      | some cell =>
        rw [hc] at h
        cases cell with
        | dead => simp [stuck] at h
        | live c fs k =>
          simp only at h
          unfold fieldVal at h
          cases hf : fs.find? (fun e => e.1 == f) with
          | none => rw [hf] at h; simp [stuck] at h
          | some e =>
            rw [hf] at h
            obtain ⟨f', v⟩ := e
            cases v with
            | own o' =>
              simp only [liveLoc] at h
              cases ho : s.cell o' with
              | none => rw [ho] at h; simp [stuck] at h
              | some cell' =>
                rw [ho] at h
                cases cell' with
                | dead => simp [stuck] at h
                | live c' fs' k' =>
                  simp only [Out.ok.injEq] at h
                  subst h
                  refine ⟨l, hl, ?_⟩
                  simp only [Place.path]
                  refine hr.snoc ⟨c, fs, k, hc, ?_⟩ ⟨c', fs', k', ho⟩
                  simp [ownField, hf]
            | _ => simp [stuck] at h
    | _ => rw [hp] at h; simp [stuck] at h

/-- Der Weg einer Wurzel ergibt `ziel(p)`. -/
theorem target_of_rootVal {s : St} {E : Env} {p : Place} {l o : Loc} (hl : RootVal E p.root l)
    (h : Reach s l p.path o) : target s E p = .ok o :=
  target_of_reach hl h

/-! ## Orte lesen -/

/-- `p` hat das Ziel `o`, ebenso `canon p`, und `o` liegt im Baum der Basis von `canon p`. -/
def Resolved (P : Program) (Γ : Ctx) (s : St) (E : Env) (G : Ghost) (p : Place) (o : Loc) : Prop :=
  target s E p = .ok o ∧ target s E (canon G p) = .ok o ∧ G (canon G p).root = none ∧
    (Γ.get (canon G p).root).isSome ∧
    ∃ lb CB FB, RootVal E (canon G p).root lb ∧ ObjT P s lb CB FB ∧ Reach s lb (canon G p).path o

/-- Der Wert eines Orts vom Typ `τ`. -/
def ValOk (P : Program) (s : St) : Ty → Val → Prop
  | .int, v => ∃ n, v = .int n
  | .own C, v => ∃ l F, v = .own l ∧ ObjT P s l C F
  | .ref _, v => ∃ l, v = .ref l
  | .mutb _, v => ∃ l, v = .ref l
  | _, _ => False

variable {Γ : Ctx} {L : Loans} {s : St} {E : Env} {G : Ghost}

theorem FrameOk.no_sh (hF : FrameOk P Γ L s E G) (x : Var) (l : Loc) : E.get x ≠ some (.sh l) := by
  intro h
  cases hx : Γ.get x with
  | none => have := hF.stale x _ hx h; exact this
  | some e =>
    obtain ⟨t, z⟩ := e
    have := hF.vars x t z hx
    cases t <;> simp only [VarOk, RefOk] at this
    · obtain ⟨v, h1, h2⟩ := this; rw [h] at h1; cases h1
      rcases h2 with ⟨h2, _⟩ | ⟨n, h2⟩ <;> cases h2
    · obtain ⟨v, h1, h2⟩ := this; rw [h] at h1; cases h1
      rcases h2 with ⟨h2, _⟩ | ⟨_, _, h2, _⟩ <;> cases h2
    · obtain ⟨_, l', h1, _⟩ := this; rw [h] at h1; cases h1
    · obtain ⟨_, l', h1, _⟩ := this; rw [h] at h1; cases h1

/-- Der Wert einer Basis, von der Wege ausgehen, ist ein getypter Baum. -/
theorem FrameOk.root_tree (hF : FrameOk P Γ L s E G) {x : Var} {lb : Loc} (hx : (Γ.get x).isSome)
    (hg : G x = none) (hr : RootVal E x lb) : ∃ CB FB, ObjT P s lb CB FB := by
  obtain ⟨⟨t, z⟩, hx⟩ := Option.isSome_iff_exists.mp hx
  have := hF.vars x t z hx
  cases t <;> simp only [VarOk, RefOk, hg] at this
  · obtain ⟨v, h1, h2⟩ := this
    rcases hr with hr | hr <;> rw [hr] at h1 <;> cases h1 <;>
      rcases h2 with ⟨h2, _⟩ | ⟨n, h2⟩ <;> cases h2
  · obtain ⟨v, h1, h2⟩ := this
    rcases hr with hr | hr <;> rw [hr] at h1 <;> cases h1 <;>
      rcases h2 with ⟨h2, _⟩ | ⟨l, F, h2, h3⟩ <;> cases h2
    exact ⟨_, F, h3⟩
  · obtain ⟨_, l, h1, F, h2⟩ := this
    rcases hr with hr | hr <;> rw [hr] at h1 <;> cases h1
    exact ⟨_, F, h2⟩
  · obtain ⟨_, l, h1, F, h2⟩ := this
    rcases hr with hr | hr <;> rw [hr] at h1 <;> cases h1
    exact ⟨_, F, h2⟩

theorem canon_fld (G : Ghost) (p : Place) (f : FName) : canon G (.fld p f) = .fld (canon G p) f := by
  simp only [canon, Place.root, Place.path]
  exact Place.app_snoc _ _ _

/-- **Orte lesen.** Jeder getypte Objektort hat ein lebendes Ziel einer passenden Klasse, und
`ziel(p) = ziel(canon p)`. -/
theorem FrameOk.resolve (hT : TableOk P) (hF : FrameOk P Γ L s E G) :
    ∀ {p : Place} {τ : Ty}, PlTy P Γ p τ → ∀ {c : CName}, objOf τ p = some c →
    ∃ o, Resolved P Γ s E G p o ∧ ∃ cd fs, s.cell o = some (.live cd fs none) ∧ P.sub cd c = true
  | .var x, τ, .O_Var hx, c, hc => by
    have hv := hF.vars x τ true hx
    have hgx : ∀ e, G x = some e → ∃ κ C, τ = brw κ C := by
      intro e he
      obtain ⟨κ, C, h⟩ := hF.ghost x e he
      rw [hx] at h; cases h; exact ⟨κ, C, rfl⟩
    -- eine Basisvariable mit Baum
    have base : ∀ l C F, RootVal E x l → G x = none → ObjT P s l C F → P.sub C c = true →
        ∃ o, Resolved P Γ s E G (.var x) o ∧
          ∃ cd fs, s.cell o = some (.live cd fs none) ∧ P.sub cd c = true := by
      intro l C F hr hg hO hs
      obtain ⟨cd, fs, hcell, hsub⟩ := hO.cell
      have hcan : canon G (.var x) = .var x := by simp [canon, anc_none hg, Place.root, Place.path]
      refine ⟨l, ⟨target_of_rootVal hr (.nil ⟨_, _, _, hcell⟩), ?_, ?_, ?_, l, C, F, ?_, hO, ?_⟩,
        cd, fs, hcell, Program.sub_trans hT hsub hs⟩
      · rw [hcan]; exact target_of_rootVal hr (.nil ⟨_, _, _, hcell⟩)
      · rw [hcan]; exact hg
      · rw [hcan]; simp [Place.root, hx]
      · rw [hcan]; exact hr
      · rw [hcan]; exact .nil ⟨_, _, _, hcell⟩
    cases τ with
    | int => simp [objOf] at hc
    | shared => exact hv.elim
    | weak => exact hv.elim
    | own C =>
      simp only [objOf, Option.some.injEq] at hc; subst hc
      have hg : G x = none := by
        cases h : G x with
        | none => rfl
        | some e => obtain ⟨κ, C', h'⟩ := hgx e h; cases κ <;> cases h'
      obtain ⟨v, h1, h2⟩ := hv
      rcases h2 with ⟨_, h2⟩ | ⟨l, F, rfl, hO⟩
      · cases h2
      · obtain ⟨cd, fs, _, hs⟩ := hO.cell
        exact base l C F (Or.inl h1) hg hO (Program.sub_refl hT (Program.sub_known hT hs).2)
    | ref C | mutb C =>
      simp only [objOf, Option.some.injEq] at hc; subst hc
      obtain ⟨_, l, h1, h2⟩ := hv
      cases hg : G x with
      | none =>
        rw [hg] at h2
        obtain ⟨F, hO⟩ := h2
        obtain ⟨cd, fs, _, hs⟩ := hO.cell
        exact base l _ F (Or.inr h1) hg hO (Program.sub_refl hT (Program.sub_known hT hs).2)
      | some e =>
        obtain ⟨i, a⟩ := e
        rw [hg] at h2
        obtain ⟨ht, cd, fs, hcell, hsub⟩ := h2
        have hcan : canon G (.var x) = a := by simp [canon, anc_some hg, Place.root, Place.path]
        obtain ⟨lb, hr, hreach⟩ := reach_of_target ht (fun l => hF.no_sh a.root l)
        have hin := hF.ancIn x i a hg
        have hbase := hF.loans.base x i a hg
        obtain ⟨CB, FB, hO⟩ := hF.root_tree hin hbase hr
        refine ⟨l, ⟨target_of_rootVal (Or.inr h1) (.nil ⟨_, _, _, hcell⟩), by rw [hcan]; exact ht,
          by rw [hcan]; exact hbase, by rw [hcan]; exact hin, lb, CB, FB, by rw [hcan]; exact hr, hO,
          by rw [hcan]; exact hreach⟩, cd, fs, hcell, hsub⟩
  | .fld p f, τ, .O_Feld (τ := τp) (c := cp) hp hcp hft, c, hc => by
    obtain ⟨o, ⟨ht, htc, hg, hin, lb, CB, FB, hr, hO, hreach⟩, cd, fs, hcell, hsub⟩ :=
      FrameOk.resolve hT hF hp hcp
    cases τ with
    | own C =>
      simp only [objOf, Option.some.injEq] at hc; subst hc
      obtain ⟨Co, Fo, hOo, _⟩ := hO.subtree hreach
      have hft' := Program.fieldTy_sub hT hsub hft
      cases hOo with
      | mk hc0 _ hn hfo _ =>
        rw [hcell] at hc0; cases hc0
        obtain ⟨v, Fv, hfind, hv, _⟩ := FT.find_ty hfo (fieldTy_find hft')
        cases hv with
        | @own o' C' F' hO' =>
          obtain ⟨cd', fs', hcell', hsub'⟩ := hO'.cell
          have he : Edge s o f o' := ⟨cd, fs, none, hcell, by simp [ownField, hfind]⟩
          have hlive : LiveAt s o' := ⟨_, _, _, hcell'⟩
          have hreach' : Reach s lb (canon G (.fld p f)).path o' := by
            rw [canon_fld]; exact hreach.snoc he hlive
          have hroot : (canon G (.fld p f)).root = (canon G p).root := by rw [canon_fld]; rfl
          refine ⟨o', ⟨?_, ?_, by rw [hroot]; exact hg, by rw [hroot]; exact hin, lb, CB, FB,
            by rw [hroot]; exact hr, hO, hreach'⟩, cd', fs', hcell', hsub'⟩
          · simp only [target, ht, bind, Out.bind, liveCell_ok hcell, ownField_fieldVal
              (by simp [ownField, hfind] : ownField fs f = some o'), liveLoc_ok hlive]
          · exact target_of_rootVal (by rw [hroot]; exact hr) hreach'
    | ref _ | mutb _ =>
      have := Program.fieldTy_storage hT hft; simp [Ty.storage] at this
    | _ => simp [objOf, Place.isVar] at hc

/-- **Werte lesen.** Ein getypter Ort hat einen Wert seines Typs, nie `⊥`. -/
theorem FrameOk.readVal (hT : TableOk P) (hF : FrameOk P Γ L s E G) :
    ∀ {p : Place} {τ : Ty}, PlTy P Γ p τ → ∃ v, FCres.value s E p = .ok v ∧ ValOk P s τ v
  | .var x, τ, .O_Var hx => by
    have hv := hF.vars x τ true hx
    have hval : ∀ v, E.get x = some v → v ≠ .bot → FCres.value s E (.var x) = .ok v := by
      intro v h1 h2
      cases v <;> simp_all [FCres.value, envVal, bind, Out.bind] <;> rfl
    cases τ with
    | int =>
      obtain ⟨v, h1, h2⟩ := hv
      rcases h2 with ⟨_, h2⟩ | ⟨n, rfl⟩
      · cases h2
      · exact ⟨_, hval _ h1 (by simp), n, rfl⟩
    | own C =>
      obtain ⟨v, h1, h2⟩ := hv
      rcases h2 with ⟨_, h2⟩ | ⟨l, F, rfl, hO⟩
      · cases h2
      · exact ⟨_, hval _ h1 (by simp), l, F, rfl, hO⟩
    | ref C =>
      obtain ⟨_, l, h1, _⟩ := hv
      exact ⟨_, hval _ h1 (by simp), l, rfl⟩
    | mutb C =>
      obtain ⟨_, l, h1, _⟩ := hv
      exact ⟨_, hval _ h1 (by simp), l, rfl⟩
    | shared => exact hv.elim
    | weak => exact hv.elim
  | .fld p f, τ, .O_Feld (τ := τp) (c := cp) hp hcp hft => by
    obtain ⟨o, ⟨ht, _, _, _, lb, CB, FB, _, hO, hreach⟩, cd, fs, hcell, hsub⟩ :=
      hF.resolve hT hp hcp
    obtain ⟨Co, Fo, hOo, _⟩ := hO.subtree hreach
    have hft' := Program.fieldTy_sub hT hsub hft
    cases hOo with
    | mk hc0 _ hn hfo _ =>
      rw [hcell] at hc0; cases hc0
      obtain ⟨v, Fv, hfind, hv, _⟩ := FT.find_ty hfo (fieldTy_find hft')
      have hval : FCres.value s E (.fld p f) = .ok v := by
        simp only [value, ht, bind, Out.bind, liveCell_ok hcell, fieldVal, hfind]
        cases hv <;> rfl
      refine ⟨v, hval, ?_⟩
      cases hv with
      | int n => exact ⟨n, rfl⟩
      | own hO' => exact ⟨_, _, rfl, hO'⟩

theorem FrameOk.noShRoot (hF : FrameOk P Γ L s E G) (p : Place) : sharedRoot E p = none := by
  unfold FCres.sharedRoot
  split
  · rename_i l h; exact absurd h (hF.no_sh _ l)
  · rfl

theorem FrameOk.checkAccess_ok (hF : FrameOk P Γ L s E G) (p : Place) (k : Kind) :
    checkAccess s E p k = .ok () := by
  simp [FCres.checkAccess, hF.noShRoot p]

theorem FrameOk.lockPl_ok (hF : FrameOk P Γ L s E G) (p : Place) (k : Kind) :
    lockPl s E p k = .ok (s, []) := by
  simp [FCres.lockPl, hF.noShRoot p]

theorem FrameOk.readPl_eq (hF : FrameOk P Γ L s E G) (p : Place) : FCres.readPl s E p = FCres.value s E p := by
  unfold FCres.readPl
  split <;> simp [hF.checkAccess_ok p .ro, bind, Out.bind]

theorem unlockAll_nil (s : St) : unlockAll s [] = .ok s := rfl

/-! ## Basisvariablen -/

/-- Alles, was der Rahmen belegt: Bäume der `own`-Variablen und alle Bereiche der Basen. -/
def Occ (Γ : Ctx) (s : St) (E : Env) (G : Ghost) : LSet :=
  fun x => (∃ y, OwnTree Γ s E y x) ∨ (∃ κ b, BaseReg Γ s E G κ b x)

/-- Der Bereich einer Variablen: was von ihrem Wert aus erreichbar ist. -/
def VFoot (s : St) (E : Env) (x : Var) : LSet := fun y => ∃ lb, RootVal E x lb ∧ Foot s lb y

/-- Eine Basisvariable, über die geschrieben werden darf: `own C` oder ein `mut`-Parameter. -/
def Writer (Γ : Ctx) (G : Ghost) (B : Var) : Prop :=
  G B = none ∧ ((∃ C z, Γ.get B = some (.own C, z)) ∨ ∃ C, Γ.get B = some (.mutb C, true))

theorem RootVal.det {E : Env} {x : Var} {l l' : Loc} (h : RootVal E x l) (h' : RootVal E x l') :
    l = l' := by
  rcases h with h | h <;> rcases h' with h' | h' <;> rw [h] at h' <;> cases h' <;> rfl

/-- Der Bereich einer `own`-Variablen kommt nur von ihrem `own`-Wert. -/
theorem FrameOk.vfoot_own (hF : FrameOk P Γ L s E G) (s₂ : St) {y : Var} {C : CName} {z : Bool}
    (hy : Γ.get y = some (.own C, z)) : VFoot s₂ E y = OwnTree Γ s₂ E y := by
  apply LSet.ext; intro x
  constructor
  · rintro ⟨lb, hr | hr, hf⟩
    · exact ⟨C, z, lb, hy, hr, hf⟩
    · have := hF.vars y _ z hy
      obtain ⟨v, h1, h2⟩ := this
      rw [hr] at h1; cases h1
      rcases h2 with ⟨h2, _⟩ | ⟨_, _, h2, _⟩ <;> cases h2
  · rintro ⟨C', z', l, h1, h2, h3⟩
    exact ⟨l, Or.inl h2, h3⟩

theorem FrameOk.vfoot_base (hF : FrameOk P Γ L s E G) (s₂ : St) {b : Var} {κ : Kind} {C : CName}
    (hb : Γ.get b = some (brw κ C, true)) (hg : G b = none) : VFoot s₂ E b = BaseReg Γ s₂ E G κ b := by
  apply LSet.ext; intro x
  constructor
  · rintro ⟨lb, hr | hr, hf⟩
    · have := hF.vars b _ true hb
      cases κ <;> simp only [brw, VarOk, RefOk] at this <;> obtain ⟨_, l, h1, _⟩ := this <;>
        rw [hr] at h1 <;> cases h1
    · exact ⟨C, lb, hb, hg, hr, hf⟩
  · rintro ⟨C', l, h1, h2, h3, h4⟩
    exact ⟨l, Or.inr h3, h4⟩

/-- Zwei verschiedene Basen, von denen eine schreiben darf, haben getrennte Bereiche. -/
theorem FrameOk.base_disj (hF : FrameOk P Γ L s E G) {B B' : Var} (hB : Writer Γ G B)
    (hne : B ≠ B') (hg' : G B' = none) (hin' : (Γ.get B').isSome) :
    Disj (VFoot s E B) (VFoot s E B') := by
  intro x h1 h2
  obtain ⟨hg, hk⟩ := hB
  -- der Bereich von B'
  have hB' : ∀ t z, Γ.get B' = some (t, z) → OwnTree Γ s E B' x ∨ AnyBase Γ s E G B' x := by
    intro t z ht
    have hv := hF.vars B' t z ht
    cases t with
    | int =>
      obtain ⟨lb, hr, _⟩ := h2
      obtain ⟨v, h3, h4⟩ := hv
      rcases hr with hr | hr <;> rw [hr] at h3 <;> cases h3 <;>
        rcases h4 with ⟨h4, _⟩ | ⟨_, h4⟩ <;> cases h4
    | own C => left; rw [← hF.vfoot_own s ht]; exact h2
    | ref C =>
      obtain ⟨rfl, _⟩ := hv
      right; left; rw [← hF.vfoot_base s (κ := .ro) ht hg']; exact h2
    | mutb C =>
      obtain ⟨rfl, _⟩ := hv
      right; right; rw [← hF.vfoot_base s (κ := .mut) ht hg']; exact h2
    | shared => exact hv.elim
    | weak => exact hv.elim
  have hin : ∃ t z, Γ.get B' = some (t, z) := by
    obtain ⟨⟨t, z⟩, h⟩ := Option.isSome_iff_exists.mp hin'
    exact ⟨t, z, h⟩
  obtain ⟨t, z, ht⟩ := hin
  rcases hk with ⟨C, z0, hBt⟩ | ⟨C, hBt⟩
  · rw [hF.vfoot_own s hBt] at h1
    rcases hB' t z ht with h3 | h3
    · exact hF.disjOwn B B' hne x h1 h3
    · exact hF.disjOB B B' x h1 h3
  · rw [hF.vfoot_base s (κ := .mut) hBt hg] at h1
    rcases hB' t z ht with h3 | h3
    · exact hF.disjOB B' B x h3 (Or.inr h1)
    · exact hF.disjMB B B' hne x h1 h3

/-- Unter der Invariante: Belegt ist, was von einer Basis aus erreichbar ist. -/
theorem FrameOk.occ_iff (hF : FrameOk P Γ L s E G) (s₂ : St) (x : Loc) :
    Occ Γ s₂ E G x ↔ ∃ y, (Γ.get y).isSome ∧ G y = none ∧ VFoot s₂ E y x := by
  constructor
  · rintro (⟨y, C, z, l, h1, h2, h3⟩ | ⟨κ, b, C, l, h1, h2, h3, h4⟩)
    · refine ⟨y, by simp [h1], ?_, l, Or.inl h2, h3⟩
      cases h : G y with
      | none => rfl
      | some e => obtain ⟨κ, C', h'⟩ := hF.ghost y e h; rw [h1] at h'; cases κ <;> cases h'
    · exact ⟨b, by simp [h1], h2, l, Or.inr h3, h4⟩
  · rintro ⟨y, hy, hg, hx⟩
    obtain ⟨⟨t, z⟩, ht⟩ := Option.isSome_iff_exists.mp hy
    have hv := hF.vars y t z ht
    cases t with
    | int =>
      obtain ⟨lb, hr, _⟩ := hx
      obtain ⟨v, h3, h4⟩ := hv
      rcases hr with hr | hr <;> rw [hr] at h3 <;> cases h3 <;>
        rcases h4 with ⟨h4, _⟩ | ⟨_, h4⟩ <;> cases h4
    | own C => left; exact ⟨y, by rw [← hF.vfoot_own s₂ ht]; exact hx⟩
    | ref C =>
      obtain ⟨rfl, _⟩ := hv
      right; exact ⟨.ro, y, by rw [← hF.vfoot_base s₂ (κ := .ro) ht hg]; exact hx⟩
    | mutb C =>
      obtain ⟨rfl, _⟩ := hv
      right; exact ⟨.mut, y, by rw [← hF.vfoot_base s₂ (κ := .mut) ht hg]; exact hx⟩
    | shared => exact hv.elim
    | weak => exact hv.elim

theorem FrameOk.res_iff (hF : FrameOk P Γ L s E G) (s₂ : St) (x : Loc) :
    Res Γ s₂ E G x ↔ ∃ y, Writer Γ G y ∧ VFoot s₂ E y x := by
  constructor
  · rintro (⟨y, C, z, l, h1, h2, h3⟩ | ⟨b, C, l, h1, h2, h3, h4⟩)
    · refine ⟨y, ⟨?_, Or.inl ⟨C, z, h1⟩⟩, l, Or.inl h2, h3⟩
      cases h : G y with
      | none => rfl
      | some e => obtain ⟨κ, C', h'⟩ := hF.ghost y e h; rw [h1] at h'; cases κ <;> cases h'
    · exact ⟨b, ⟨h2, Or.inr ⟨C, h1⟩⟩, l, Or.inr h3, h4⟩
  · rintro ⟨y, ⟨hg, ⟨C, z, h1⟩ | ⟨C, h1⟩⟩, hx⟩
    · left; exact ⟨y, by rw [← hF.vfoot_own s₂ h1]; exact hx⟩
    · right; exact ⟨y, by rw [← hF.vfoot_base s₂ (κ := .mut) h1 hg]; exact hx⟩

theorem FrameOk.res_occ (hF : FrameOk P Γ L s E G) {s₂ : St} {x : Loc} (h : Res Γ s₂ E G x) :
    Occ Γ s₂ E G x := by
  rcases h with h | ⟨b, hb⟩
  · exact Or.inl h
  · exact Or.inr ⟨.mut, b, hb⟩

theorem FrameOk.writer_res (hF : FrameOk P Γ L s E G) {s₂ : St} {B : Var} (hB : Writer Γ G B)
    {x : Loc} (hx : VFoot s₂ E B x) : Res Γ s₂ E G x :=
  (hF.res_iff s₂ x).mpr ⟨B, hB, hx⟩

/-- Ein schreibbarer Ort führt auf eine schreibbare Basis. -/
theorem LoanStruct.writable_canon {Γ : Ctx} {L : Loans} {G : Ghost} (hS : LoanStruct Γ L G) :
    ∀ (n : Nat) (q : Place), (∀ i a, G q.root = some (i, a) → i < n) →
    writable Γ q = true → writable Γ (canon G q) = true
  | 0, q, hn, hw => by
    cases hg : G q.root with
    | none =>
      have : (canon G q).root = q.root := by simp [canon_root, anc_none hg, Place.root]
      unfold writable at hw ⊢; rw [this]; exact hw
    | some e => exact absurd (hn e.1 e.2 hg) (Nat.not_lt_zero _)
  | n + 1, q, hn, hw => by
    cases hg : G q.root with
    | none =>
      have : (canon G q).root = q.root := by simp [canon_root, anc_none hg, Place.root]
      unfold writable at hw ⊢; rw [this]; exact hw
    | some e =>
      obtain ⟨i, a⟩ := e
      obtain ⟨κ, h, π, κy, C, hi, ha, hty, hm, hlt⟩ := hS.hold q.root i a hg
      have hκy : κy = .mut := by
        cases κy with
        | ro => simp [writable, Ctx.rootTy, hty, brw] at hw
        | «mut» => rfl
      have hh := hS.mutW i h (by rw [hi, hm hκy])
      have ih := LoanStruct.writable_canon hS n h (fun j b hj => by
        have := hlt j b hj; have := hn i a hg; omega) hh
      have : (canon G q).root = (canon G h).root := by
        simp [canon_root, anc_some hg, ha]
      unfold writable at ih ⊢; rw [this]; exact ih

theorem FrameOk.writer_of (hF : FrameOk P Γ L s E G) {q : Place} {o : Loc}
    (hres : Resolved P Γ s E G q o) (hw : writable Γ q = true) : Writer Γ G (canon G q).root := by
  obtain ⟨_, _, hg, hin, lb, _, _, hr, _, _⟩ := hres
  have hwc := hF.loans.writable_canon (L.length + 1) q (hF.loans.bound q) hw
  refine ⟨hg, ?_⟩
  obtain ⟨⟨t, z⟩, ht⟩ := Option.isSome_iff_exists.mp hin
  have hv := hF.vars _ t z ht
  cases t with
  | int =>
    obtain ⟨v, h3, h4⟩ := hv
    rcases hr with hr | hr <;> rw [hr] at h3 <;> cases h3 <;>
      rcases h4 with ⟨h4, _⟩ | ⟨_, h4⟩ <;> cases h4
  | own C => exact Or.inl ⟨C, z, ht⟩
  | ref C => simp [writable, Ctx.rootTy, ht] at hwc
  | mutb C => obtain ⟨rfl, _⟩ := hv; exact Or.inr ⟨C, ht⟩
  | shared => exact hv.elim
  | weak => exact hv.elim

/-- Wurzel und Basis eines kanonischen Orts. -/
theorem FrameOk.canon_base (hF : FrameOk P Γ L s E G) {q : Place} (hq : (Γ.get q.root).isSome) :
    (Γ.get (canon G q).root).isSome ∧ G (canon G q).root = none := by
  cases hg : G q.root with
  | none =>
    have : (canon G q).root = q.root := by simp [canon_root, anc_none hg, Place.root]
    rw [this]; exact ⟨hq, hg⟩
  | some e =>
    obtain ⟨i, a⟩ := e
    have : (canon G q).root = a.root := by simp [canon_root, anc_some hg]
    rw [this]; exact ⟨hF.ancIn q.root i a hg, hF.loans.base q.root i a hg⟩

theorem FrameOk.prot_base (hF : FrameOk P Γ L s E G) {c : Place} (hc : Prot L G c) :
    (Γ.get c.root).isSome ∧ G c.root = none ∧ ∃ x, target s E c = .ok x := by
  rcases hc with ⟨j, κ, q, hj, rfl⟩ | ⟨y, i, hy⟩
  · obtain ⟨h1, h2⟩ := hF.canon_base (hF.loans.roots j κ q hj)
    exact ⟨h1, h2, hF.loanOk j κ q hj⟩
  · refine ⟨hF.ancIn y i c hy, hF.loans.base y i c hy, ?_⟩
    obtain ⟨κ, C, hty⟩ := hF.ghost y _ hy
    have hv := hF.vars y _ true hty
    cases κ <;> simp only [brw, VarOk, RefOk, hy] at hv <;> obtain ⟨_, l, _, ht, _⟩ := hv <;>
      exact ⟨l, ht⟩

/-! ## Ein Ziel bleibt bei einer Änderung eines Objekts -/

theorem target_setCell {s : St} {E : Env} {o : Loc} {c : CName} {fs fs' : List (FName × Val)}
    {k : Option ShSt} (hc : s.cell o = some (.live c fs k)) {f : FName}
    (hne : ∀ g, g ≠ f → ownField fs' g = ownField fs g)
    {q : Place} {lb x : Loc} (hr : RootVal E q.root lb) (hreach : Reach s lb q.path x)
    (hno : ∀ ρ, Reach s lb ρ o → ¬ (ρ ++ [f] <+: q.path)) :
    target (s.setCell o (.live c fs' k)) E q = .ok x := by
  apply target_of_rootVal hr
  refine hreach.stable_edges ?_ (LiveAt.setCell hc hreach.live_end)
  intro ρ g y m h1 h2 h3
  refine Edge.setCell hc h3 ?_
  intro hy; subst hy
  apply hne
  intro hg; subst hg
  exact hno ρ h2 h1

end FCres
