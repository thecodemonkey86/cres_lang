import FCres.Proof.Table

/-!
# Stufe B, Bäume im Heap

Ein getypter Baum (`ObjT`) ist ein lebendes Objekt mit eindeutigem Besitzer (`k = –`), dessen
Felder nach `felder(C)` getypt sind; `own`-Felder zeigen auf disjunkte Teilbäume. Der Fußabdruck
`F` ist die Menge seiner Objekte. Dazu Wege entlang von `own`-Kanten (`Reach`), ihre Eindeutigkeit
in einem Baum und der Zusammenhang mit `ziel(p)`.
-/

namespace FCres

set_option linter.unusedSectionVars false
variable [Bolt]

open LSet

/-- `F ∪ {l}` -/
def LSet.ins (l : Loc) (F : LSet) : LSet := fun x => x = l ∨ F x

/-- Das Feld `f` hält `own o`. -/
def ownField (fs : List (FName × Val)) (f : FName) : Option Loc :=
  match fs.find? (fun e => e.1 == f) with
  | some (_, .own l) => some l
  | _ => none

def LiveAt (s : St) (l : Loc) : Prop := ∃ c fs k, s.cell l = some (.live c fs k)

/-- Kante `o --f--> o'`: `o` lebt und sein Feld `f` ist `own o'`. -/
def Edge (s : St) (o : Loc) (f : FName) (o' : Loc) : Prop :=
  ∃ c fs k, s.cell o = some (.live c fs k) ∧ ownField fs f = some o'

/-- Ein Weg von `l` entlang der Felder `π` nach `o`; alle Objekte darauf leben. -/
inductive Reach (s : St) : Loc → List FName → Loc → Prop
  | nil {l : Loc} : LiveAt s l → Reach s l [] l
  | cons {l : Loc} {f : FName} {m : Loc} {π : List FName} {o : Loc} :
      Edge s l f m → Reach s m π o → Reach s l (f :: π) o

/-- Die über `own`-Kanten von `l` erreichbaren Objekte. -/
def Foot (s : St) (l : Loc) : LSet := fun x => ∃ π, Reach s l π x

/-! ## Wege -/

theorem Edge.det {s : St} {o o₁ o₂ : Loc} {f : FName} (h₁ : Edge s o f o₁) (h₂ : Edge s o f o₂) :
    o₁ = o₂ := by
  obtain ⟨c, fs, k, hc, h1⟩ := h₁
  obtain ⟨c', fs', k', hc', h2⟩ := h₂
  rw [hc] at hc'; cases hc'
  rw [h1] at h2; cases h2; rfl

theorem Reach.live_start {s : St} {l o : Loc} {π : List FName} : Reach s l π o → LiveAt s l
  | .nil h => h
  | .cons ⟨c, fs, k, hc, _⟩ _ => ⟨c, fs, k, hc⟩

theorem Reach.live_end {s : St} {l o : Loc} {π : List FName} : Reach s l π o → LiveAt s o
  | .nil h => h
  | .cons _ h => h.live_end

theorem Reach.det {s : St} {l o₁ o₂ : Loc} {π : List FName} :
    Reach s l π o₁ → Reach s l π o₂ → o₁ = o₂
  | .nil _, .nil _ => rfl
  | .cons h₁ r₁, .cons h₂ r₂ => by
    have := h₁.det h₂; subst this; exact r₁.det r₂

theorem Reach.append {s : St} {l m o : Loc} {π ρ : List FName} :
    Reach s l π m → Reach s m ρ o → Reach s l (π ++ ρ) o
  | .nil _, h => h
  | .cons e r, h => .cons e (r.append h)

theorem Reach.split {s : St} {l o : Loc} : ∀ {π ρ : List FName}, Reach s l (π ++ ρ) o →
    ∃ m, Reach s l π m ∧ Reach s m ρ o
  | [], _, h => ⟨l, .nil h.live_start, h⟩
  | f :: π, ρ, .cons e r => by
    obtain ⟨m, h1, h2⟩ := Reach.split (π := π) r
    exact ⟨m, .cons e h1, h2⟩

theorem Reach.snoc {s : St} {l m o : Loc} {π : List FName} {f : FName} (h : Reach s l π m)
    (e : Edge s m f o) (ho : LiveAt s o) : Reach s l (π ++ [f]) o :=
  h.append (.cons e (.nil ho))

theorem Reach.unsnoc {s : St} {l o : Loc} {π : List FName} {f : FName}
    (h : Reach s l (π ++ [f]) o) : ∃ m, Reach s l π m ∧ Edge s m f o := by
  obtain ⟨m, h1, h2⟩ := Reach.split h
  cases h2 with
  | cons e r => cases r; exact ⟨m, h1, e⟩

theorem Foot.self {s : St} {l : Loc} (h : LiveAt s l) : Foot s l l := ⟨[], .nil h⟩

theorem Foot.trans {s : St} {l m x : Loc} (h₁ : Foot s l m) (h₂ : Foot s m x) : Foot s l x := by
  obtain ⟨π, h1⟩ := h₁; obtain ⟨ρ, h2⟩ := h₂; exact ⟨π ++ ρ, h1.append h2⟩

/-- Ein Weg bleibt erhalten, wenn die Objekte vor seinem Ende unverändert sind und das Ende
lebt. -/
theorem Reach.stable {s s' : St} {l o : Loc} : ∀ {π : List FName}, Reach s l π o →
    (∀ ρ y, ρ <+: π → ρ ≠ π → Reach s l ρ y → Sim (s'.cell y) (s.cell y)) → LiveAt s' o →
    Reach s' l π o
  | [], h, _, ho => by cases h; exact .nil ho
  | f :: π, .cons (m := m) e r, hu, ho => by
    obtain ⟨c, fs, k, hc, hf⟩ := e
    have hl : Sim (s'.cell l) (s.cell l) :=
      hu [] l (List.nil_prefix) (by simp) (.nil ⟨c, fs, k, hc⟩)
    rw [hc] at hl
    obtain ⟨k', hc', _⟩ := Sim.lv hl
    refine .cons ⟨c, fs, k', hc', hf⟩ ?_
    apply Reach.stable r _ ho
    intro ρ y h1 h2 h3
    exact hu (f :: ρ) y (List.prefix_cons_inj f |>.mpr h1) (by simpa using h2)
      (.cons ⟨c, fs, k, hc, hf⟩ h3)

/-! ## Ziele von Orten -/

theorem ownField_fieldVal {fs : List (FName × Val)} {f : FName} {o : Loc}
    (h : ownField fs f = some o) : fieldVal fs f = .ok (.own o) := by
  unfold ownField at h
  unfold fieldVal
  split at h
  · rename_i e he
    cases h; rw [he]
  · cases h

theorem liveLoc_ok {s : St} {l : Loc} (h : LiveAt s l) : liveLoc s l = .ok l := by
  obtain ⟨c, fs, k, h⟩ := h
  simp [liveLoc, h]

theorem liveCell_ok {s : St} {l : Loc} {c : CName} {fs : List (FName × Val)} {k : Option ShSt}
    (h : s.cell l = some (.live c fs k)) : liveCell s l = .ok (c, fs, k) := by
  simp [liveCell, h]

/-- `ziel(p)` folgt dem Weg `pfad(p)` vom Objekt der Wurzel. -/
theorem target_of_reach {s : St} {E : Env} {l : Loc} {p : Place}
    (hE : E.get p.root = some (.own l) ∨ E.get p.root = some (.ref l)) :
    ∀ {o : Loc}, Reach s l p.path o → target s E p = .ok o := by
  induction p with
  | var x =>
    intro o h
    cases h with
    | nil ho =>
      simp only [Place.root] at hE
      rcases hE with hE | hE <;>
        simp [target, envVal, hE, bind, Out.bind, liveLoc_ok ho]
  | fld p f ih =>
    intro o h
    simp only [Place.path] at h
    obtain ⟨m, hm, e⟩ := h.unsnoc
    have ho := (Reach.snoc hm e (by
      obtain ⟨m', r⟩ := Reach.split h
      exact r.2.live_end)).live_end
    have h1 := ih hE hm
    obtain ⟨c, fs, k, hc, hf⟩ := e
    simp only [target, h1, bind, Out.bind, liveCell_ok hc, ownField_fieldVal hf, liveLoc_ok ho]

/-! ## Getypte Bäume -/

/-- Das Objekt an `l` ist nicht `shared` (Wurzel eines `own`-Werts). -/
def Unsh (s : St) (l : Loc) : Prop := ∀ c fs k, s.cell l = some (.live c fs k) → k = none

/-- Ziel eines `shared`- oder `weak`-Werts: ein `shared`-Objekt der Klasse `C` (oder einer
Unterklasse) oder `†`. Bleibt unter `Keep`; dass das Ziel eines `shared`-Werts lebt, sagt der
Zähler (`HeapOk`). -/
def ShTgt (P : Program) (s : St) (l : Loc) (C : CName) : Prop :=
  (∃ c fs e, s.cell l = some (.live c fs (some e)) ∧ P.sub c C = true) ∨ s.cell l = some .dead

mutual
/-- Ein gespeicherter Wert vom Typ `t` mit dem Fußabdruck `F`. `shared`- und `weak`-Werte
besitzen nichts: leerer Fußabdruck. -/
inductive VT (P : Program) (s : St) : Val → Ty → LSet → Prop
  | int (n : Int) : VT P s (.int n) .int emp
  | own {l : Loc} {C : CName} {F : LSet} : ObjT P s l C F → Unsh s l → VT P s (.own l) (.own C) F
  | sh {l : Loc} {C : CName} : ShTgt P s l C → VT P s (.sh l) (.shared C) emp
  | wk {l : Loc} {C : CName} : ShTgt P s l C → VT P s (.wk l) (.weak C) emp

/-- Ein Objekt der Klasse `C` (oder einer Unterklasse) als Baum seiner `own`-Felder. Die Wurzel
darf `shared` sein (der Bereich eines `shared`-Objekts), die Objekte darunter nicht. -/
inductive ObjT (P : Program) (s : St) : Loc → CName → LSet → Prop
  | mk {l : Loc} {c : CName} {fs : List (FName × Val)} {k : Option ShSt} {C : CName} {F : LSet} :
      s.cell l = some (.live c fs k) → P.sub c C = true → (fs.map Prod.fst).Nodup →
      FT P s fs (P.fields c) F → ¬ F l → ObjT P s l C (ins l F)

inductive FT (P : Program) (s : St) : List (FName × Val) → List (Ty × FName) → LSet → Prop
  | nil : FT P s [] [] emp
  | cons {f : FName} {v : Val} {t : Ty} {fs : List (FName × Val)} {ts : List (Ty × FName)}
      {F₁ F₂ : LSet} :
      VT P s v t F₁ → FT P s fs ts F₂ → Disj F₁ F₂ → FT P s ((f, v) :: fs) ((t, f) :: ts) (uni F₁ F₂)
end

variable {P : Program}

theorem ShTgt.keep {s s' : St} {l : Loc} {C : CName} (hk : Keep s s') : ShTgt P s l C → ShTgt P s' l C
  | .inl ⟨c, fs, e, hc, hs⟩ => by
    rcases hk.shk l c fs e hc with h | ⟨fs', e', h⟩
    · exact .inr h
    · exact .inl ⟨c, fs', e', h, hs⟩
  | .inr h => .inr (hk.dead l h)

theorem ShTgt.sub {s : St} {l : Loc} {C D : CName} (hT : TableOk P) (hd : P.sub C D = true) :
    ShTgt P s l C → ShTgt P s l D
  | .inl ⟨c, fs, e, hc, hs⟩ => .inl ⟨c, fs, e, hc, Program.sub_trans hT hs hd⟩
  | .inr h => .inr h

theorem Unsh.sim {s s' : St} {l : Loc} (h : Unsh s l) (hs : Sim (s'.cell l) (s.cell l)) :
    Unsh s' l := by
  intro c fs k hc
  rw [hc] at hs
  cases hl : s.cell l with
  | none => rw [hl] at hs; simp [Sim] at hs
  | some cell =>
    rw [hl] at hs
    cases cell with
    | dead => cases k <;> simp [Sim, Cell.er] at hs
    | live c' fs' k' =>
      have := h c' fs' k' hl; subst this
      cases k <;> simp [Sim, Cell.er] at hs; rfl

theorem Unsh.of_cell {s : St} {l : Loc} {c : CName} {fs : List (FName × Val)}
    (h : s.cell l = some (.live c fs none)) : Unsh s l := by
  intro c' fs' k h'; rw [h] at h'; cases h'; rfl

theorem ObjT.mem {s : St} {l : Loc} {C : CName} {F : LSet} : ObjT P s l C F → F l
  | .mk .. => Or.inl rfl

mutual
theorem VT.frame {s s' : St} {v : Val} {t : Ty} {F : LSet} :
    VT P s v t F → (∀ l, F l → Sim (s'.cell l) (s.cell l)) → Keep s s' → VT P s' v t F
  | .int n, _, _ => .int n
  | .own h hu, hf, hk => .own (ObjT.frame h hf hk) (hu.sim (hf _ h.mem))
  | .sh h, _, hk => .sh (h.keep hk)
  | .wk h, _, hk => .wk (h.keep hk)

theorem ObjT.frame {s s' : St} {l : Loc} {C : CName} {F : LSet} :
    ObjT P s l C F → (∀ l, F l → Sim (s'.cell l) (s.cell l)) → Keep s s' → ObjT P s' l C F
  | .mk hc hs hn hf hl, h, hk => by
    have h0 := h _ (Or.inl rfl)
    rw [hc] at h0
    obtain ⟨k', hc', _⟩ := Sim.lv h0
    exact .mk hc' hs hn (FT.frame hf (fun x hx => h x (Or.inr hx)) hk) hl

theorem FT.frame {s s' : St} {fs : List (FName × Val)} {ts : List (Ty × FName)} {F : LSet} :
    FT P s fs ts F → (∀ l, F l → Sim (s'.cell l) (s.cell l)) → Keep s s' → FT P s' fs ts F
  | .nil, _, _ => .nil
  | .cons hv hf hd, h, hk =>
    .cons (VT.frame hv (fun x hx => h x (Or.inl hx)) hk) (FT.frame hf (fun x hx => h x (Or.inr hx)) hk) hd
end

theorem ObjT.cell {s : St} {l : Loc} {C : CName} {F : LSet} :
    ObjT P s l C F → ∃ c fs k, s.cell l = some (.live c fs k) ∧ P.sub c C = true
  | .mk hc hs _ _ _ => ⟨_, _, _, hc, hs⟩

/-- Die Wurzel eines `own`-Baums ist nicht `shared`. -/
theorem ObjT.cellN {s : St} {l : Loc} {C : CName} {F : LSet} (h : ObjT P s l C F) (hu : Unsh s l) :
    ∃ c fs, s.cell l = some (.live c fs none) ∧ P.sub c C = true := by
  obtain ⟨c, fs, k, hc, hs⟩ := h.cell
  have := hu c fs k hc; subst this; exact ⟨c, fs, hc, hs⟩

mutual
theorem VT.live {s : St} {v : Val} {t : Ty} {F : LSet} :
    VT P s v t F → ∀ l, F l → ∃ c fs k, s.cell l = some (.live c fs k)
  | .int _, _, h => h.elim
  | .own h _, l, hl => ObjT.live h l hl
  | .sh _, _, h => h.elim
  | .wk _, _, h => h.elim

theorem ObjT.live {s : St} {l₀ : Loc} {C : CName} {F : LSet} :
    ObjT P s l₀ C F → ∀ l, F l → ∃ c fs k, s.cell l = some (.live c fs k)
  | .mk hc _ _ hf _, l, h => by
    rcases h with rfl | h
    · exact ⟨_, _, _, hc⟩
    · exact FT.live hf l h

theorem FT.live {s : St} {fs : List (FName × Val)} {ts : List (Ty × FName)} {F : LSet} :
    FT P s fs ts F → ∀ l, F l → ∃ c fs k, s.cell l = some (.live c fs k)
  | .nil, _, h => h.elim
  | .cons hv hf _, l, h => by
    rcases h with h | h
    · exact VT.live hv l h
    · exact FT.live hf l h
end

theorem ObjT.liveAt {s : St} {l₀ : Loc} {C : CName} {F : LSet} (h : ObjT P s l₀ C F) {l : Loc}
    (hl : F l) : LiveAt s l := h.live l hl

theorem ObjT.lt {s : St} {l₀ : Loc} {C : CName} {F : LSet} (h : ObjT P s l₀ C F) {l : Loc}
    (hl : F l) : l < s.heap.size := by
  obtain ⟨c, fs, k, h⟩ := h.live l hl; exact St.cell_lt h

theorem VT.lt {s : St} {v : Val} {t : Ty} {F : LSet} (h : VT P s v t F) {l : Loc}
    (hl : F l) : l < s.heap.size := by
  obtain ⟨c, fs, k, h⟩ := h.live l hl; exact St.cell_lt h

mutual
theorem VT.det {s : St} {v : Val} {t t' : Ty} {F F' : LSet} :
    VT P s v t F → VT P s v t' F' → F = F'
  | .int _, .int _ => rfl
  | .own h _, .own h' _ => ObjT.det h h'
  | .sh _, .sh _ => rfl
  | .wk _, .wk _ => rfl

theorem ObjT.det {s : St} {l : Loc} {C C' : CName} {F F' : LSet} :
    ObjT P s l C F → ObjT P s l C' F' → F = F'
  | .mk hc _ _ hf _, .mk hc' _ _ hf' _ => by
    rw [hc] at hc'; cases hc'
    rw [FT.det hf hf']

theorem FT.det {s : St} {fs : List (FName × Val)} {ts ts' : List (Ty × FName)} {F F' : LSet} :
    FT P s fs ts F → FT P s fs ts' F' → F = F'
  | .nil, .nil => rfl
  | .cons hv hf _, .cons hv' hf' _ => by
    rw [VT.det hv hv', FT.det hf hf']
end

theorem ObjT.sub {s : St} {l : Loc} {C : CName} {F : LSet} (hT : TableOk P) {D : CName} :
    ObjT P s l C F → P.sub C D = true → ObjT P s l D F
  | .mk hc hs hn hf hl, hd => .mk hc (Program.sub_trans hT hs hd) hn hf hl

theorem VT.sub {s : St} {v : Val} {t t' : Ty} {F : LSet} (hT : TableOk P) :
    VT P s v t F → P.subTy t t' = true → VT P s v t' F
  | .int n, h => by cases t' <;> simp [Program.subTy] at h; exact .int n
  | .own (C := C) h hu, ht => by
    cases t' <;> simp [Program.subTy] at ht
    exact .own (h.sub hT ht) hu
  | .sh (C := C) h, ht => by
    cases t' <;> simp [Program.subTy] at ht
    exact .sh (h.sub hT ht)
  | .wk (C := C) h, ht => by
    cases t' <;> simp [Program.subTy] at ht
    exact .wk (h.sub hT ht)

/-- Ein `own`-Wert hat einen Baum mit nicht geteilter Wurzel. -/
theorem VT.own_inv {s : St} {l : Loc} {C : CName} {F : LSet} (h : VT P s (.own l) (.own C) F) :
    ObjT P s l C F ∧ Unsh s l := by
  cases h with
  | own hO hu => exact ⟨hO, hu⟩

/-! ## Felder -/

/-- Das erste Feld mit Namen `f` und sein Typ. -/
theorem FT.find {s : St} {f : FName} {e : FName × Val} :
    ∀ {fs : List (FName × Val)} {ts : List (Ty × FName)} {F : LSet}, FT P s fs ts F →
    fs.find? (fun e => e.1 == f) = some e →
    ∃ t Fv, ts.find? (fun p => p.2 == f) = some (t, f) ∧ e.1 = f ∧ VT P s e.2 t Fv ∧ Sub Fv F
  | _, _, _, .nil, he => by cases he
  | (f', v) :: fs, (t, _) :: ts, _, .cons (F₁ := F₁) hv hf _, he => by
    simp only [List.find?_cons] at he ⊢
    by_cases h1 : f' = f
    · subst h1
      simp only [beq_self_eq_true, Option.some.injEq] at he ⊢
      subst he
      exact ⟨t, F₁, rfl, rfl, hv, fun x hx => Or.inl hx⟩
    · have h2 : (f' == f) = false := by simp [h1]
      rw [h2] at he ⊢
      obtain ⟨t', Fv, h3, h4, h5, h6⟩ := FT.find hf he
      exact ⟨t', Fv, h3, h4, h5, fun x hx => Or.inr (h6 x hx)⟩

theorem find_of_mem_nodup {fs : List (FName × Val)} (hn : (fs.map Prod.fst).Nodup) {f : FName}
    {v : Val} (hm : (f, v) ∈ fs) : fs.find? (fun e => e.1 == f) = some (f, v) := by
  induction fs with
  | nil => cases hm
  | cons a as ih =>
    simp only [List.map_cons, List.nodup_cons] at hn
    simp only [List.find?_cons]
    rcases List.mem_cons.mp hm with rfl | hm
    · simp
    · have hne : a.1 ≠ f := by
        intro e; apply hn.1; rw [e]; exact List.mem_map_of_mem (f := Prod.fst) hm
      have : (a.1 == f) = false := by simp [hne]
      rw [this]; exact ih hn.2 hm

theorem ownField_mem {fs : List (FName × Val)} {f : FName} {o : Loc} (h : ownField fs f = some o) :
    (f, .own o) ∈ fs := by
  unfold ownField at h
  split at h
  · rename_i e he
    cases h
    have h1 := List.find?_some he
    have h2 := List.mem_of_find?_eq_some he
    simp only [beq_iff_eq] at h1
    rw [h1] at h2; exact h2
  · cases h

theorem ownField_of_mem {fs : List (FName × Val)} (hn : (fs.map Prod.fst).Nodup) {f : FName}
    {o : Loc} (h : (f, .own o) ∈ fs) : ownField fs f = some o := by
  unfold ownField; rw [find_of_mem_nodup hn h]

/-- Die Fußabdrücke zweier verschiedener Felder sind getrennt; jeder liegt im ganzen. -/
theorem FT.mem_sub {s : St} :
    ∀ {fs : List (FName × Val)} {ts : List (Ty × FName)} {F : LSet}, FT P s fs ts F →
    ∀ {f : FName} {v : Val}, (f, v) ∈ fs → ∃ t Fv, VT P s v t Fv ∧ Sub Fv F
  | _, _, _, .nil, _, _, hm => by cases hm
  | _, _, _, .cons (F₁ := F₁) hv hf _, _, _, hm => by
    rcases List.mem_cons.mp hm with he | hm
    · cases he; exact ⟨_, F₁, hv, fun x hx => Or.inl hx⟩
    · obtain ⟨t, Fv, h1, h2⟩ := FT.mem_sub hf hm
      exact ⟨t, Fv, h1, fun x hx => Or.inr (h2 x hx)⟩

theorem FT.mem_disj {s : St} :
    ∀ {fs : List (FName × Val)} {ts : List (Ty × FName)} {F : LSet}, FT P s fs ts F →
    (fs.map Prod.fst).Nodup →
    ∀ {f f' : FName} {v v' : Val} {t t' : Ty} {Fv Fv' : LSet}, (f, v) ∈ fs → (f', v') ∈ fs →
    f ≠ f' → VT P s v t Fv → VT P s v' t' Fv' → Disj Fv Fv'
  | _, _, _, .nil, _, _, _, _, _, _, _, _, _, hm, _, _, _, _ => by cases hm
  | _, _, _, .cons hv hf hd, hn, f, f', v, v', t, t', Fv, Fv', hm, hm', hne, h1, h2 => by
    simp only [List.map_cons, List.nodup_cons] at hn
    rcases List.mem_cons.mp hm with he | hm <;> rcases List.mem_cons.mp hm' with he' | hm'
    · cases he; cases he'; exact absurd rfl hne
    · cases he
      obtain ⟨_, Fw, hw, hsub⟩ := FT.mem_sub hf hm'
      rw [VT.det h1 hv, VT.det h2 hw]
      exact fun x a b => hd x a (hsub x b)
    · cases he'
      obtain ⟨_, Fw, hw, hsub⟩ := FT.mem_sub hf hm
      rw [VT.det h1 hw, VT.det h2 hv]
      exact fun x a b => hd x b (hsub x a)
    · exact FT.mem_disj hf hn.2 hm hm' hne h1 h2

/-- Das Feld zum ersten Typeintrag mit Namen `f`. -/
theorem FT.find_ty {s : St} {f : FName} {t : Ty} :
    ∀ {fs : List (FName × Val)} {ts : List (Ty × FName)} {F : LSet}, FT P s fs ts F →
    ts.find? (fun p => p.2 == f) = some (t, f) →
    ∃ v Fv, fs.find? (fun e => e.1 == f) = some (f, v) ∧ VT P s v t Fv ∧ Sub Fv F
  | _, _, _, .nil, he => by cases he
  | (f', v) :: fs, (t', _) :: ts, _, .cons (F₁ := F₁) hv hf _, he => by
    simp only [List.find?_cons] at he ⊢
    by_cases h1 : f' = f
    · subst h1
      simp only [beq_self_eq_true, Option.some.injEq, Prod.mk.injEq] at he ⊢
      obtain ⟨rfl, _⟩ := he
      exact ⟨v, F₁, ⟨trivial, rfl⟩, hv, fun x hx => Or.inl hx⟩
    · have h2 : (f' == f) = false := by simp [h1]
      rw [h2] at he ⊢
      obtain ⟨v', Fv, h3, h4, h5⟩ := FT.find_ty hf he
      exact ⟨v', Fv, h3, h4, fun x hx => Or.inr (h5 x hx)⟩

theorem fieldTy_find {P : Program} {c : CName} {f : FName} {t : Ty} (h : P.fieldTy c f = some t) :
    (P.fields c).find? (fun p => p.2 == f) = some (t, f) := by
  simp only [Program.fieldTy] at h
  cases he : (P.fields c).find? (fun p => p.2 == f) with
  | none => rw [he] at h; cases h
  | some e =>
    rw [he] at h
    simp only [Option.map_some, Option.some.injEq] at h
    have := List.find?_some he
    simp only [beq_iff_eq] at this
    obtain ⟨t', f'⟩ := e
    simp only at h this
    rw [h, this]

/-! ## Fußabdruck und Wege -/

theorem ObjT.child {s : St} {l : Loc} {C : CName} {F : LSet} (h : ObjT P s l C F) {f : FName}
    {m : Loc} (e : Edge s l f m) : ∃ C' Fm, ObjT P s m C' Fm ∧ Sub Fm F ∧ ¬ Fm l := by
  obtain ⟨c, fs, k, hc, ho⟩ := e
  cases h with
  | mk hc' _ hn hf hl =>
    rw [hc] at hc'; cases hc'
    obtain ⟨t, Fv, hv, hsub⟩ := FT.mem_sub hf (ownField_mem ho)
    cases hv with
    | own hO _ => exact ⟨_, Fv, hO, fun x hx => Or.inr (hsub x hx), fun h => hl (hsub _ h)⟩

mutual
theorem VT.foot_mp {s : St} {v : Val} {t : Ty} {F : LSet} :
    VT P s v t F → ∀ x, F x → ∃ m, v = .own m ∧ Foot s m x
  | .int _, _, hx => hx.elim
  | .own hO _, x, hx => ⟨_, rfl, ObjT.foot_mp hO x hx⟩
  | .sh _, _, hx => hx.elim
  | .wk _, _, hx => hx.elim

theorem ObjT.foot_mp {s : St} {l : Loc} {C : CName} {F : LSet} :
    ObjT P s l C F → ∀ x, F x → Foot s l x
  | .mk hc _ hn hf _, x, hx => by
    rcases hx with rfl | hx
    · exact Foot.self ⟨_, _, _, hc⟩
    · exact FT.foot_mp hc hn hf (fun _ _ hm => hm) x hx

theorem FT.foot_mp {s : St} {l : Loc} {c : CName} {fs₀ : List (FName × Val)} {k : Option ShSt}
    (hc : s.cell l = some (.live c fs₀ k)) (hn : (fs₀.map Prod.fst).Nodup) :
    ∀ {fs : List (FName × Val)} {ts : List (Ty × FName)} {F : LSet}, FT P s fs ts F →
    (∀ f v, (f, v) ∈ fs → (f, v) ∈ fs₀) → ∀ x, F x → Foot s l x
  | _, _, _, .nil, _, _, hx => hx.elim
  | (f, _) :: _, _, _, .cons hv hf _, hfs, x, hx => by
    rcases hx with hx | hx
    · obtain ⟨m, rfl, π, hr⟩ := VT.foot_mp hv x hx
      have he : Edge s l f m := ⟨c, fs₀, k, hc,
        ownField_of_mem hn (hfs f _ (List.mem_cons_self ..))⟩
      exact ⟨f :: π, .cons he hr⟩
    · exact FT.foot_mp hc hn hf (fun f' v' hm => hfs f' v' (List.mem_cons_of_mem _ hm)) x hx
end

theorem ObjT.foot_mpr {s : St} {l : Loc} {C : CName} {F : LSet} (h : ObjT P s l C F) :
    ∀ {π : List FName} {x : Loc}, Reach s l π x → F x
  | _, _, .nil _ => h.mem
  | _, _, .cons e r => by
    obtain ⟨C', Fm, hm, hsub, _⟩ := h.child e
    exact hsub _ (hm.foot_mpr r)

/-- Der Fußabdruck eines Baums ist die Menge der von der Wurzel erreichbaren Objekte. -/
theorem ObjT.foot {s : St} {l : Loc} {C : CName} {F : LSet} (h : ObjT P s l C F) :
    ∀ x, F x ↔ Foot s l x :=
  fun x => ⟨h.foot_mp x, fun ⟨_, r⟩ => h.foot_mpr r⟩

/-- Ein Teilbaum: Jedes erreichbare Objekt ist selbst ein getypter Baum im Fußabdruck. -/
theorem ObjT.subtree {s : St} {l : Loc} {C : CName} {F : LSet} (h : ObjT P s l C F) :
    ∀ {π : List FName} {x : Loc}, Reach s l π x → ∃ C' Fx, ObjT P s x C' Fx ∧ Sub Fx F
  | _, _, .nil _ => ⟨C, F, h, fun _ hx => hx⟩
  | _, _, .cons e r => by
    obtain ⟨C', Fm, hm, hsub, _⟩ := h.child e
    obtain ⟨C'', Fx, hx, hsub'⟩ := hm.subtree r
    exact ⟨C'', Fx, hx, fun y hy => hsub y (hsub' y hy)⟩

/-- In einem Baum führt höchstens ein Weg zu jedem Objekt. -/
theorem ObjT.path_unique {s : St} {l : Loc} {C : CName} {F : LSet} (h : ObjT P s l C F) :
    ∀ {π π' : List FName} {x : Loc}, Reach s l π x → Reach s l π' x → π = π'
  | _, _, _, .nil _, .nil _ => rfl
  | _, _, _, .nil _, .cons e r => by
    obtain ⟨_, Fm, hm, _, hl⟩ := h.child e
    exact absurd (hm.foot_mpr r) hl
  | _, _, _, .cons e r, .nil _ => by
    obtain ⟨_, Fm, hm, _, hl⟩ := h.child e
    exact absurd (hm.foot_mpr r) hl
  | _, _, _, .cons (f := f) (m := m) e r, .cons (f := f') (m := m') e' r' => by
    by_cases hf : f = f'
    · subst hf
      have := e.det e'; subst this
      obtain ⟨_, Fm, hm, _, _⟩ := h.child e
      rw [hm.path_unique r r']
    · exfalso
      obtain ⟨c, fs, k, hc, ho⟩ := e
      obtain ⟨c', fs', k', hc', ho'⟩ := e'
      rw [hc] at hc'; cases hc'
      cases h with
      | mk hc0 _ hn hf0 _ =>
        rw [hc] at hc0; cases hc0
        obtain ⟨_, Fm, hvm, _⟩ := FT.mem_sub hf0 (ownField_mem ho)
        obtain ⟨_, Fm', hvm', _⟩ := FT.mem_sub hf0 (ownField_mem ho')
        have hd := FT.mem_disj hf0 hn (ownField_mem ho) (ownField_mem ho') hf hvm hvm'
        cases hvm with
        | own hm _ =>
          cases hvm' with
          | own hm' _ => exact hd _ (hm.foot_mpr r) (hm'.foot_mpr r')

/-- Schneiden sich zwei Teilbäume eines Baums, ist einer der Wege Präfix des anderen. -/
theorem ObjT.overlap_prefix {s : St} {l : Loc} {C : CName} {F : LSet} (h : ObjT P s l C F)
    {π π' : List FName} {a b x : Loc} (ha : Reach s l π a) (hb : Reach s l π' b)
    (hxa : Foot s a x) (hxb : Foot s b x) : π <+: π' ∨ π' <+: π := by
  obtain ⟨ρ, r⟩ := hxa
  obtain ⟨ρ', r'⟩ := hxb
  have := h.path_unique (ha.append r) (hb.append r')
  rcases List.prefix_or_prefix_of_prefix (l₁ := π) (l₂ := π') (l₃ := π ++ ρ)
    (List.prefix_append _ _) (by rw [this]; exact List.prefix_append _ _) with h1 | h1
  · exact Or.inl h1
  · exact Or.inr h1

/-! ## Löcher

Ein Aufruf ändert die Teilbäume unter den Zielen seiner `mut`-Argumente (den Löchern); alles
andere im Baum des Aufrufers bleibt. Dann ist der Baum wieder getypt, mit den neuen Teilbäumen an
den Löchern. -/

/-- Die Objekte von `F`, die in keinem Loch liegen. -/
def Kept (s : St) (A : LSet) (H : Loc → Prop) (F : LSet) : LSet :=
  fun x => F x ∧ ∀ h, H h → A h → ¬ Foot s h x

/-- Der neue Fußabdruck: was bleibt, und die neuen Teilbäume an den Löchern in `F`. -/
def NewF (s : St) (A : LSet) (H : Loc → Prop) (R' : Loc → LSet) (F : LSet) : LSet :=
  fun x => Kept s A H F x ∨ ∃ h, H h ∧ A h ∧ F h ∧ R' h x

structure HoleHyp (P : Program) (s s' : St) (l₀ : Loc) (C₀ : CName) (A : LSet) (H : Loc → Prop)
    (R' : Loc → LSet) : Prop where
  tree : ObjT P s l₀ C₀ A
  unch : ∀ x, Kept s A H A x → Sim (s'.cell x) (s.cell x)
  keep : Keep s s'
  hole : ∀ h, H h → A h → ∀ C F, ObjT P s h C F → ObjT P s' h C (R' h)
  unsh : ∀ h, H h → A h → Unsh s h → Unsh s' h
  disjK : ∀ h, H h → A h → Disj (R' h) (Kept s A H A)
  disjR : ∀ h h', H h → H h' → A h → A h' → h ≠ h' → Disj (R' h) (R' h')
  nest : ∀ h h', H h → H h' → A h → A h' → h ≠ h' → ¬ Foot s h h'

theorem list_snoc_cases {α : Type} {a b ρ : List α} {f : α} (h : a ++ ρ = b ++ [f]) :
    ρ = [] ∨ ∃ ρ', ρ = ρ' ++ [f] ∧ a ++ ρ' = b := by
  rcases List.eq_nil_or_concat ρ with rfl | ⟨ρ', g, rfl⟩
  · exact Or.inl rfl
  · right
    rw [List.concat_eq_append, ← List.append_assoc] at h
    have := List.append_inj' h rfl
    simp only [List.cons.injEq, and_true] at this
    exact ⟨ρ', by rw [List.concat_eq_append, this.2], this.1⟩

section Holes

variable {s s' : St} {l₀ : Loc} {C₀ : CName} {A : LSet} {H : Loc → Prop} {R' : Loc → LSet}

theorem HoleHyp.anc_child (hh : HoleHyp P s s' l₀ C₀ A H R') {m m' : Loc} {f : FName}
    (hmA : A m) (hm : ¬ H m) (hanc : ∀ h, H h → A h → Foot s h m → h = m) (e : Edge s m f m') :
    ∀ h, H h → A h → Foot s h m' → h = m' := by
  intro h hH hA ⟨ρ, r⟩
  obtain ⟨πh, rh⟩ := (hh.tree.foot h).mp hA
  obtain ⟨πm, rm⟩ := (hh.tree.foot m).mp hmA
  have hm' : Reach s l₀ (πm ++ [f]) m' := rm.snoc e r.live_end
  have := hh.tree.path_unique (rh.append r) hm'
  rcases list_snoc_cases this with rfl | ⟨ρ', rfl, h2⟩
  · cases r; rfl
  · obtain ⟨x, r1, r2⟩ := Reach.split r
    have hx : Reach s l₀ (πh ++ ρ') x := rh.append r1
    rw [h2] at hx
    have := hx.det rm; subst this
    exact absurd (hanc h hH hA ⟨ρ', r1⟩ ▸ hH) hm

theorem NewF.uni {F₁ F₂ : LSet} : NewF s A H R' (uni F₁ F₂) = uni (NewF s A H R' F₁) (NewF s A H R' F₂) := by
  apply LSet.ext; intro x
  simp only [NewF, Kept, LSet.uni]
  constructor
  · rintro (⟨h1 | h1, h2⟩ | ⟨h, h1, h2, h3 | h3, h4⟩)
    · exact Or.inl (Or.inl ⟨h1, h2⟩)
    · exact Or.inr (Or.inl ⟨h1, h2⟩)
    · exact Or.inl (Or.inr ⟨h, h1, h2, h3, h4⟩)
    · exact Or.inr (Or.inr ⟨h, h1, h2, h3, h4⟩)
  · rintro ((⟨h1, h2⟩ | ⟨h, h1, h2, h3, h4⟩) | (⟨h1, h2⟩ | ⟨h, h1, h2, h3, h4⟩))
    · exact Or.inl ⟨Or.inl h1, h2⟩
    · exact Or.inr ⟨h, h1, h2, Or.inl h3, h4⟩
    · exact Or.inl ⟨Or.inr h1, h2⟩
    · exact Or.inr ⟨h, h1, h2, Or.inr h3, h4⟩

theorem NewF.emp : NewF s A H R' LSet.emp = LSet.emp := by
  apply LSet.ext; intro x
  simp only [NewF, Kept, LSet.emp]
  constructor
  · rintro (⟨h, _⟩ | ⟨_, _, _, h, _⟩) <;> exact h
  · intro h; exact h.elim

theorem NewF.sub {F : LSet} (hFA : Sub F A) (hh : HoleHyp P s s' l₀ C₀ A H R') {x : Loc}
    (hx : NewF s A H R' F x) : Kept s A H A x ∨ ∃ h, H h ∧ A h ∧ R' h x := by
  rcases hx with ⟨h1, h2⟩ | ⟨h, h1, h2, _, h4⟩
  · exact Or.inl ⟨hFA x h1, h2⟩
  · exact Or.inr ⟨h, h1, h2, h4⟩

/-- Zwei neue Fußabdrücke aus getrennten Teilen sind getrennt. -/
theorem NewF.disj (hh : HoleHyp P s s' l₀ C₀ A H R') {F₁ F₂ : LSet} (h1A : Sub F₁ A)
    (h2A : Sub F₂ A) (hd : Disj F₁ F₂) : Disj (NewF s A H R' F₁) (NewF s A H R' F₂) := by
  rintro x (⟨a1, a2⟩ | ⟨h, b1, b2, b3, b4⟩) (⟨c1, c2⟩ | ⟨h', d1, d2, d3, d4⟩)
  · exact hd x a1 c1
  · exact hh.disjK h' d1 d2 x d4 ⟨h1A x a1, a2⟩
  · exact hh.disjK h b1 b2 x b4 ⟨h2A x c1, c2⟩
  · by_cases e : h = h'
    · subst e; exact hd h b3 d3
    · exact hh.disjR h h' b1 d1 b2 d2 e x b4 d4

mutual
theorem VT.holes (_hh : HoleHyp P s s' l₀ C₀ A H R') {v : Val} {t : Ty} {F : LSet} :
    VT P s v t F → Sub F A → (∀ m, v = .own m → ∀ h, H h → A h → Foot s h m → h = m) →
    VT P s' v t (NewF s A H R' F)
  | .int n, _, _ => by rw [NewF.emp]; exact .int n
  | .own (l := m) hO hu, hFA, hanc => by
    refine .own (ObjT.holes _hh hO hFA (hanc _ rfl)) ?_
    by_cases hH : H m
    · exact _hh.unsh m hH (hFA m hO.mem) hu
    · exact hu.sim (_hh.unch m ⟨hFA m hO.mem, fun h h1 h2 h3 => hH (hanc _ rfl h h1 h2 h3 ▸ h1)⟩)
  | .sh h, _, _ => by rw [NewF.emp]; exact .sh (h.keep _hh.keep)
  | .wk h, _, _ => by rw [NewF.emp]; exact .wk (h.keep _hh.keep)

theorem ObjT.holes (hh : HoleHyp P s s' l₀ C₀ A H R') {m : Loc} {C : CName} {F : LSet} :
    ObjT P s m C F → Sub F A → (∀ h, H h → A h → Foot s h m → h = m) →
    ObjT P s' m C (NewF s A H R' F)
  | .mk (c := c) (fs := fs) (k := k) (F := Ff) hc hs hn hf hl, hFA, hanc => by
    have hO : ObjT P s m C (ins m Ff) := .mk hc hs hn hf hl
    have hmA : A m := hFA m (Or.inl rfl)
    by_cases hH : H m
    · -- ein Loch
      have e : NewF s A H R' (ins m Ff) = R' m := by
        apply LSet.ext; intro x
        constructor
        · rintro (⟨h1, h2⟩ | ⟨h, h1, h2, h3, h4⟩)
          · exact absurd ((hO.foot x).mp h1) (h2 m hH hmA)
          · by_cases e : h = m
            · subst e; exact h4
            · exact absurd ((hO.foot h).mp h3) (hh.nest m h hH h1 hmA h2 (Ne.symm e))
        · intro hx; exact Or.inr ⟨m, hH, hmA, Or.inl rfl, hx⟩
      rw [e]; exact hh.hole m hH hmA C _ hO
    · have hk : Kept s A H A m := ⟨hmA, fun h h1 h2 h3 => hH (hanc h h1 h2 h3 ▸ h1)⟩
      obtain ⟨k', hc', _⟩ : ∃ k', s'.cell m = some (.live c fs k') ∧ _ :=
        Sim.lv (by rw [← hc]; exact hh.unch m hk)
      have hf' := FT.holes hh hc hn hmA hH hanc hf (fun _ _ h => h)
        (fun x hx => hFA x (Or.inr hx))
      have e : NewF s A H R' (ins m Ff) = ins m (NewF s A H R' Ff) := by
        apply LSet.ext; intro x
        simp only [NewF, Kept, LSet.ins]
        constructor
        · rintro (⟨rfl | h1, h2⟩ | ⟨h, h1, h2, rfl | h3, h4⟩)
          · exact Or.inl rfl
          · exact Or.inr (Or.inl ⟨h1, h2⟩)
          · exact absurd h1 hH
          · exact Or.inr (Or.inr ⟨h, h1, h2, h3, h4⟩)
        · rintro (rfl | ⟨h1, h2⟩ | ⟨h, h1, h2, h3, h4⟩)
          · exact Or.inl ⟨Or.inl rfl, hk.2⟩
          · exact Or.inl ⟨Or.inr h1, h2⟩
          · exact Or.inr ⟨h, h1, h2, Or.inr h3, h4⟩
      rw [e]
      refine .mk hc' hs hn hf' ?_
      rintro (⟨h1, _⟩ | ⟨h, h1, h2, _, h4⟩)
      · exact hl h1
      · exact hh.disjK h h1 h2 m h4 hk

theorem FT.holes (hh : HoleHyp P s s' l₀ C₀ A H R') {m : Loc} {c : CName}
    {fs₀ : List (FName × Val)} {k : Option ShSt} (hc : s.cell m = some (.live c fs₀ k))
    (hn : (fs₀.map Prod.fst).Nodup)
    (hmA : A m) (hH : ¬ H m) (hanc : ∀ h, H h → A h → Foot s h m → h = m) :
    ∀ {fs : List (FName × Val)} {ts : List (Ty × FName)} {F : LSet}, FT P s fs ts F →
    (∀ f v, (f, v) ∈ fs → (f, v) ∈ fs₀) → Sub F A → FT P s' fs ts (NewF s A H R' F)
  | _, _, _, .nil, _, _ => by rw [NewF.emp]; exact .nil
  | (f, _) :: _, _, _, .cons (F₁ := F₁) (F₂ := F₂) hv hf hd, hfs, hFA => by
    rw [NewF.uni]
    have h1A : Sub F₁ A := fun x hx => hFA x (Or.inl hx)
    have h2A : Sub F₂ A := fun x hx => hFA x (Or.inr hx)
    refine .cons (VT.holes hh hv h1A ?_) (FT.holes hh hc hn hmA hH hanc hf
      (fun f' v' hm => hfs f' v' (List.mem_cons_of_mem _ hm)) h2A) (NewF.disj hh h1A h2A hd)
    rintro m' rfl
    exact hh.anc_child hmA hH hanc ⟨c, fs₀, k, hc,
      ownField_of_mem hn (hfs f _ (List.mem_cons_self ..))⟩
end

/-- Das Lochlemma für den ganzen Baum. -/
theorem HoleHyp.result (hh : HoleHyp P s s' l₀ C₀ A H R') : ObjT P s' l₀ C₀ (NewF s A H R' A) := by
  refine ObjT.holes hh hh.tree (fun _ h => h) ?_
  intro h hH hA ⟨ρ, r⟩
  obtain ⟨π, rh⟩ := (hh.tree.foot h).mp hA
  have := hh.tree.path_unique (rh.append r) (.nil r.live_end)
  rw [List.append_eq_nil_iff] at this
  obtain ⟨rfl, rfl⟩ := this
  cases rh; rfl

end Holes

/-! ## Ein Feld ersetzen -/

theorem setField_names (fs : List (FName × Val)) (f : FName) (v : Val) :
    (setField fs f v).map Prod.fst = fs.map Prod.fst := by
  induction fs with
  | nil => rfl
  | cons a as ih =>
    simp only [setField, List.map_cons] at ih ⊢
    rw [ih]
    by_cases h : a.1 = f
    · simp [h]
    · have : (a.1 == f) = false := by simp [h]
      simp [this]

theorem FT.setF {s s' : St} {f : FName} {w v' : Val} {t : Ty} {Fw V' : LSet} :
    ∀ {fs : List (FName × Val)} {ts : List (Ty × FName)} {F : LSet}, FT P s fs ts F →
    (fs.map Prod.fst).Nodup → fs.find? (fun e => e.1 == f) = some (f, w) →
    ts.find? (fun p => p.2 == f) = some (t, f) → VT P s w t Fw → VT P s' v' t V' →
    Disj V' (dif F Fw) → (∀ x, dif F Fw x → Sim (s'.cell x) (s.cell x)) → Keep s s' →
    FT P s' (setField fs f v') ts (uni (dif F Fw) V')
  | _, _, _, .nil, _, he, _, _, _, _, _, _ => by cases he
  | (f', v) :: fs, (t', _) :: ts, _, .cons (F₁ := F₁) (F₂ := F₂) hv hf hd, hn, he, ht, hw, hv', hdis, hfr, hk => by
    simp only [List.map_cons, List.nodup_cons] at hn
    simp only [List.find?_cons] at he ht
    simp only [setField, List.map_cons]
    by_cases h1 : f' = f
    · subst h1
      simp only [beq_self_eq_true, Option.some.injEq, Prod.mk.injEq] at he ht
      obtain ⟨_, rfl⟩ := he
      obtain ⟨rfl, _⟩ := ht
      have hF := VT.det hv hw
      subst hF
      have hrest : setField fs f' v' = fs := by
        have : ∀ e ∈ fs, (e.1 == f') = false := by
          intro e he'; simp only [beq_eq_false_iff_ne]; intro e'; apply hn.1; rw [← e']
          exact List.mem_map_of_mem he'
        exact (List.map_congr_left (fun e he' => by simp [this e he'])).trans (List.map_id _)
      simp only [beq_self_eq_true, if_true]
      rw [show List.map (fun e => if (e.1 == f') = true then (f', v') else e) fs = fs from hrest]
      have e : uni (dif (uni F₁ F₂) F₁) V' = uni V' F₂ := by
        apply LSet.ext; intro x
        simp only [LSet.uni, LSet.dif]
        constructor
        · rintro (⟨h1 | h1, h2⟩ | h1)
          · exact absurd h1 h2
          · exact Or.inr h1
          · exact Or.inl h1
        · rintro (h1 | h1)
          · exact Or.inr h1
          · exact Or.inl ⟨Or.inr h1, fun h2 => hd x h2 h1⟩
      rw [e]
      exact .cons hv' (FT.frame hf (fun x hx => hfr x ⟨Or.inr hx, fun h2 => hd x h2 hx⟩) hk)
        (fun x h1 h2 => hdis x h1 ⟨Or.inr h2, fun h3 => hd x h3 h2⟩)
    · have h2 : (f' == f) = false := by simp [h1]
      rw [h2] at he ht
      simp only [h2, Bool.false_eq_true, if_false]
      have hsub : Sub Fw F₂ := by
        obtain ⟨t'', Fv, _, _, h5, h6⟩ := FT.find hf he
        rw [VT.det hw h5]; exact h6
      have hv1 : VT P s' v t' F₁ :=
        VT.frame hv (fun x hx => hfr x ⟨Or.inl hx, fun h3 => hd x hx (hsub x h3)⟩) hk
      have ih := FT.setF hf hn.2 he ht hw hv' (fun x h3 h4 => hdis x h3 ⟨Or.inr h4.1, h4.2⟩)
        (fun x hx => hfr x ⟨Or.inr hx.1, hx.2⟩) hk
      have e : uni (dif (uni F₁ F₂) Fw) V' = uni F₁ (uni (dif F₂ Fw) V') := by
        apply LSet.ext; intro x
        simp only [LSet.uni, LSet.dif]
        constructor
        · rintro (⟨h3 | h3, h4⟩ | h3)
          · exact Or.inl h3
          · exact Or.inr (Or.inl ⟨h3, h4⟩)
          · exact Or.inr (Or.inr h3)
        · rintro (h3 | ⟨h3, h4⟩ | h3)
          · exact Or.inl ⟨Or.inl h3, fun h4 => hd x h3 (hsub x h4)⟩
          · exact Or.inl ⟨Or.inr h3, h4⟩
          · exact Or.inr h3
      rw [e]
      refine .cons hv1 ih (fun x h3 h4 => ?_)
      rcases h4 with ⟨h4, _⟩ | h4
      · exact hd x h3 h4
      · exact hdis x h4 ⟨Or.inl h3, fun h5 => hd x h3 (hsub x h5)⟩

/-- Ein Feld eines Objekts ersetzen: Der Teilbaum des alten Werts geht, der des neuen kommt. -/
theorem ObjT.setField {s : St} {o : Loc} {C : CName} {F : LSet} (h : ObjT P s o C F)
    {c : CName} {fs : List (FName × Val)} {k : Option ShSt} (hc : s.cell o = some (.live c fs k))
    {f : FName} {w v' : Val} {t : Ty} {Fw V' : LSet} (he : fs.find? (fun e => e.1 == f) = some (f, w))
    (ht : P.fieldTy c f = some t) (hw : VT P s w t Fw) (hv' : VT P s v' t V')
    (hdis : Disj V' F) :
    ObjT P (s.setCell o (.live c (FCres.setField fs f v') k)) o C (uni (dif F Fw) V') := by
  cases h with
  | mk hc0 hs hn hf hl =>
    rename_i Ff
    rw [hc] at hc0; cases hc0
    have hlt : o < s.heap.size := St.cell_lt hc
    have hfr : ∀ x, x ≠ o → (s.setCell o (.live c (FCres.setField fs f v') k)).cell x = s.cell x :=
      fun x hx => St.cell_setCell_ne (Ne.symm hx)
    have hk : Keep s (s.setCell o (.live c (FCres.setField fs f v') k)) :=
      Keep.setLive hc (fun e h => ⟨e, h, id⟩)
    have ht' : (P.fields c).find? (fun p => p.2 == f) = some (t, f) := by
      obtain ⟨t', Fv, h1, _, h3, _⟩ := FT.find hf he
      simp only [Program.fieldTy, h1, Option.map_some, Option.some.injEq] at ht
      subst ht; exact h1
    have hv'' : VT P (s.setCell o (.live c (FCres.setField fs f v') k)) v' t V' :=
      VT.frame hv' (fun x hx => Sim.of_eq (hfr x (fun e => hdis x hx (e ▸ Or.inl rfl)))) hk
    have hf' := FT.setF hf hn he ht' hw hv''
      (fun x h1 h2 => hdis x h1 (Or.inr h2.1))
      (fun x hx => Sim.of_eq (hfr x (fun e => hl (e ▸ hx.1)))) hk
    have hsub : Sub Fw Ff := by
      obtain ⟨t'', Fv, _, _, h5, h6⟩ := FT.find hf he
      rw [VT.det hw h5]; exact h6
    have e : uni (dif (ins o Ff) Fw) V' = ins o (uni (dif Ff Fw) V') := by
      apply LSet.ext; intro x
      simp only [LSet.uni, LSet.dif, LSet.ins]
      constructor
      · rintro (⟨rfl | h1, h2⟩ | h1)
        · exact Or.inl rfl
        · exact Or.inr (Or.inl ⟨h1, h2⟩)
        · exact Or.inr (Or.inr h1)
      · rintro (rfl | ⟨h1, h2⟩ | h1)
        · exact Or.inl ⟨Or.inl rfl, fun h2 => hl (hsub _ h2)⟩
        · exact Or.inl ⟨Or.inr h1, h2⟩
        · exact Or.inr h1
    rw [e]
    refine .mk (St.cell_setCell_self hlt) hs (by rw [setField_names]; exact hn) hf' ?_
    rintro (⟨h1, _⟩ | h1)
    · exact hl h1
    · exact hdis o h1 (Or.inl rfl)

/-! ## Wege nach einer Änderung -/

/-- Ein Weg bleibt, wenn jede seiner Kanten bleibt und sein Ende lebt. -/
theorem Reach.stable_edges {s s' : St} {l o : Loc} : ∀ {π : List FName}, Reach s l π o →
    (∀ ρ g y m, ρ ++ [g] <+: π → Reach s l ρ y → Edge s y g m → Edge s' y g m) → LiveAt s' o →
    Reach s' l π o
  | [], h, _, ho => by cases h; exact .nil ho
  | f :: π, .cons (m := m) e r, he, ho => by
    have hl : LiveAt s l := by obtain ⟨c, fs, k, hc, _⟩ := e; exact ⟨c, fs, k, hc⟩
    refine .cons (he [] f l m (by simp) (.nil hl) e) ?_
    · apply Reach.stable_edges r _ ho
      intro ρ g y m' h1 h2 h3
      exact he (f :: ρ) g y m' (by simpa using h1) (.cons e h2) h3

theorem ownField_setField_ne {fs : List (FName × Val)} {f g : FName} {v : Val} (h : g ≠ f) :
    ownField (FCres.setField fs f v) g = ownField fs g := by
  unfold ownField
  congr 1
  induction fs with
  | nil => rfl
  | cons a as ih =>
    simp only [FCres.setField, List.map_cons, List.find?_cons] at ih ⊢
    by_cases ha : a.1 = f
    · have h1 : (a.1 == f) = true := by simp [ha]
      have h2 : (f == g) = false := by simp; exact fun e => h e.symm
      have h3 : (a.1 == g) = false := by simp [ha]; exact fun e => h e.symm
      simp only [h1, if_true, h2, h3]; exact ih
    · have h1 : (a.1 == f) = false := by simp [ha]
      simp only [h1, Bool.false_eq_true, if_false]
      cases (a.1 == g)
      · exact ih
      · rfl

theorem Edge.setCell {s : St} {o : Loc} {c : CName} {fs fs' : List (FName × Val)} {k : Option ShSt}
    (hc : s.cell o = some (.live c fs k)) {y : Loc} {g : FName} {m : Loc} (e : Edge s y g m)
    (hg : y = o → ownField fs' g = ownField fs g) : Edge (s.setCell o (.live c fs' k)) y g m := by
  obtain ⟨c', fs'', k', hc', hf⟩ := e
  by_cases hy : y = o
  · subst hy
    rw [hc] at hc'; cases hc'
    exact ⟨c, fs', k, St.cell_setCell_self (St.cell_lt hc), by rw [hg rfl]; exact hf⟩
  · exact ⟨c', fs'', k', by rw [St.cell_setCell_ne (Ne.symm hy)]; exact hc', hf⟩

theorem LiveAt.setCell {s : St} {o : Loc} {c : CName} {fs fs' : List (FName × Val)} {k : Option ShSt}
    (hc : s.cell o = some (.live c fs k)) {y : Loc} (h : LiveAt s y) :
    LiveAt (s.setCell o (.live c fs' k)) y := by
  obtain ⟨c', fs'', k', h⟩ := h
  by_cases hy : y = o
  · subst hy; exact ⟨c, fs', k, St.cell_setCell_self (St.cell_lt hc)⟩
  · exact ⟨c', fs'', k', by rw [St.cell_setCell_ne (Ne.symm hy)]; exact h⟩

end FCres
