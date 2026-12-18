/-!
# Probe M56 (d): Satz 5.1 im Spielzeugfragment

Fragment von FCres mit `int`, `own C`, Feldern, `copy`, `move`, `new`,
Deklaration, Zuweisung an Variable und Feld und Ausdrucksanweisung; ohne
Aufruf, Borrow, Destruktor, `if`, `while` und `shared`. Bewiesen wird:
Eine wohlgetypte Anweisungsfolge bleibt bei keinem Treibstoff stecken
(Kalkül, Satz 5.1), und die Invariante gilt danach wieder.

Darstellung (Probe (c)): Heap als Funktion `Loc → Cell` mit `free`, `live`
und `dead` (`†`) und einem Zähler für die nächste freie Adresse; Rahmen als
Funktion `Var → Option Val`; Fußabdrücke (die über `own`-Kanten besessenen
Objekte) als Prädikate `Loc → Prop`, je Variable gegeben durch eine
Zuordnung `F`. Die Invariante ersetzt I-1 bis I-3 des Kalküls: Die Bäume
der Variablen sind disjunkt und wohlgetypt, verfügbare Variablen sind nicht
`⊥`.
-/
namespace FCres.Toy

abbrev Loc := Nat
abbrev ClassId := Nat
abbrev Var := String

inductive Ty where
  | int
  | own (c : ClassId)
  deriving DecidableEq, Repr

inductive Val where
  | int (n : Int)
  | own (l : Loc)
  | bot
  deriving DecidableEq, Repr

inductive Cell where
  | free
  | live (c : ClassId) (fs : List Val)
  | dead
  deriving Repr

abbrev Heap := Loc → Cell
abbrev Env := Var → Option Val
abbrev Ctx := Var → Option (Ty × Bool)

def upd (H : Heap) (l : Loc) (c : Cell) : Heap := fun l' => if l' = l then c else H l'
def setE (E : Env) (x : Var) (v : Val) : Env := fun y => if y = x then some v else E y
def setC (Γ : Ctx) (x : Var) (tz : Ty × Bool) : Ctx := fun y => if y = x then some tz else Γ y

inductive Out (α : Type) where
  | ok (a : α)
  | stuck
  | oof

def Out.spec {α : Type} (P : α → Prop) : Out α → Prop
  | .ok a => P a
  | .stuck => False
  | .oof => True

def Out.bind {α β : Type} : Out α → (α → Out β) → Out β
  | .ok a, k => k a
  | .stuck, _ => .stuck
  | .oof, _ => .oof

theorem Out.spec.mono {α : Type} {o : Out α} {P Q : α → Prop}
    (h : o.spec P) (hk : ∀ a, P a → Q a) : o.spec Q := by
  cases o with
  | ok a => exact hk a h
  | stuck => exact h
  | oof => trivial

theorem Out.spec_bind {α β : Type} {o : Out α} {k : α → Out β} {P : α → Prop} {Q : β → Prop}
    (h : o.spec P) (hk : ∀ a, P a → (k a).spec Q) : (o.bind k).spec Q := by
  cases o with
  | ok a => exact hk a h
  | stuck => exact h
  | oof => trivial

/-! ## Mengen von Adressen -/

abbrev LSet := Loc → Prop
def emp : LSet := fun _ => False
def sing (l : Loc) : LSet := fun x => x = l
def uni (A B : LSet) : LSet := fun x => A x ∨ B x
def dif (A B : LSet) : LSet := fun x => A x ∧ ¬ B x
def Disj (A B : LSet) : Prop := ∀ x, A x → ¬ B x
def Sub (A B : LSet) : Prop := ∀ x, A x → B x

theorem lset_ext {A B : LSet} (h : ∀ x, A x ↔ B x) : A = B := funext fun x => propext (h x)

/-! ## Syntax und Auswertung -/

inductive Place where
  | var (x : Var)
  | fld (p : Place) (i : Nat)

def Place.root : Place → Var
  | .var x => x
  | .fld p _ => p.root

inductive Expr where
  | num (k : Int)
  | copy (p : Place)
  | move (x : Var)
  | new (c : ClassId) (args : List Expr)

inductive Stmt where
  | decl (t : Ty) (x : Var) (e : Expr)
  | asgV (x : Var) (e : Expr)
  | asgF (p : Place) (i : Nat) (e : Expr)
  | expr (e : Expr)

structure St where
  H : Heap
  nx : Nat
  E : Env

def liveAt (H : Heap) (l : Loc) : Bool :=
  match H l with
  | .live _ _ => true
  | _ => false

/-- `ziel(p)` nach Abschnitt 5.2. -/
def target (H : Heap) (E : Env) : Place → Option Loc
  | .var x =>
    match E x with
    | some (.own l) => if liveAt H l then some l else none
    | _ => none
  | .fld p i =>
    match target H E p with
    | some l =>
      match H l with
      | .live _ fs =>
        match fs[i]? with
        | some (.own l') => if liveAt H l' then some l' else none
        | _ => none
      | _ => none
    | none => none

/-- `wert(p)` nach Abschnitt 5.2. -/
def value (H : Heap) (E : Env) : Place → Option Val
  | .var x => E x
  | .fld p i =>
    match target H E p with
    | some l =>
      match H l with
      | .live _ fs => fs[i]?
      | _ => none
    | none => none

mutual
def drop : Nat → Heap → Val → Out Heap
  | 0, _, _ => .oof
  | n + 1, H, .own l =>
    match H l with
    | .live _ fs =>
      (dropList n H fs.reverse).bind fun H' =>
        match H' l with
        | .live _ _ => .ok (upd H' l .dead)
        | _ => .stuck
    | _ => .stuck
  | _ + 1, H, .int _ => .ok H
  | _ + 1, H, .bot => .ok H
  termination_by n _ _ => (n, 0)

def dropList : Nat → Heap → List Val → Out Heap
  | _, H, [] => .ok H
  | n, H, v :: vs => (drop n H v).bind fun H' => dropList n H' vs
  termination_by n _ vs => (n, vs.length + 1)
end

mutual
def evalE : Nat → St → Expr → Out (Val × St)
  | 0, _, _ => .oof
  | _ + 1, s, .num k => .ok (.int k, s)
  | _ + 1, s, .copy p =>
    match value s.H s.E p with
    | some .bot => .stuck
    | some v => .ok (v, s)
    | none => .stuck
  | _ + 1, s, .move x =>
    match s.E x with
    | some .bot => .stuck
    | some v => .ok (v, { s with E := setE s.E x .bot })
    | none => .stuck
  | n + 1, s, .new c args =>
    (evalArgs n s args).bind fun r =>
      .ok (.own r.2.nx, { r.2 with H := upd r.2.H r.2.nx (.live c r.1), nx := r.2.nx + 1 })
  termination_by n _ _ => (n, 0)

def evalArgs : Nat → St → List Expr → Out (List Val × St)
  | _, s, [] => .ok ([], s)
  | n, s, e :: es =>
    (evalE n s e).bind fun r1 =>
      (evalArgs n r1.2 es).bind fun r2 => .ok (r1.1 :: r2.1, r2.2)
  termination_by n _ es => (n, es.length + 1)
end

/-- Ergebnis von `drop` als neuer Zustand. -/
def dropSt (n : Nat) (s : St) (v : Val) : Out St :=
  (drop n s.H v).bind fun H' => .ok { s with H := H' }

/-- Zuweisung an ein Feld nach dem Auswerten der rechten Seite (E-Ersetzen). -/
def assignField (n : Nat) (s : St) (p : Place) (i : Nat) (v : Val) : Out St :=
  match target s.H s.E p with
  | some l =>
    match s.H l with
    | .live c fs =>
      match fs[i]? with
      | some old => dropSt n { s with H := upd s.H l (.live c (fs.set i v)) } old
      | none => .stuck
    | _ => .stuck
  | none => .stuck

/-- Zuweisung an eine Variable: erst setzen, dann den alten Wert freigeben. -/
def assignVar (n : Nat) (s : St) (x : Var) (v : Val) : Out St :=
  match s.E x with
  | some old => dropSt n { s with E := setE s.E x v } old
  | none => .stuck

def evalS (n : Nat) (s : St) : Stmt → Out St
  | .decl _ x e => (evalE n s e).bind fun r => .ok { r.2 with E := setE r.2.E x r.1 }
  | .asgV x e => (evalE n s e).bind fun r => assignVar n r.2 x r.1
  | .asgF p i e => (evalE n s e).bind fun r => assignField n r.2 p i r.1
  | .expr e => (evalE n s e).bind fun r => dropSt n r.2 r.1

def evalSeq (n : Nat) : St → List Stmt → Out St
  | s, [] => .ok s
  | s, st :: sts => (evalS n s st).bind fun s1 => evalSeq n s1 sts

/-! ## Typen (R-5.1 bis R-5.14, eingeschränkt) -/

variable (ct : ClassId → List Ty)

inductive PT (Γ : Ctx) : Place → Ty → Prop
  | var {x : Var} {t : Ty} : Γ x = some (t, true) → PT Γ (.var x) t
  | fld {p : Place} {c : ClassId} {i : Nat} {t : Ty} :
      PT Γ p (.own c) → (ct c)[i]? = some t → PT Γ (.fld p i) t

mutual
inductive ExprTy : Ctx → Expr → Ty → Ctx → Prop
  | num {Γ : Ctx} {k : Int} : ExprTy Γ (.num k) .int Γ
  | copy {Γ : Ctx} {p : Place} : PT ct Γ p .int → ExprTy Γ (.copy p) .int Γ
  | move {Γ : Ctx} {x : Var} {c : ClassId} :
      Γ x = some (.own c, true) → ExprTy Γ (.move x) (.own c) (setC Γ x (.own c, false))
  | new {Γ Γ' : Ctx} {c : ClassId} {args : List Expr} :
      ArgsTy Γ args (ct c) Γ' → ExprTy Γ (.new c args) (.own c) Γ'

inductive ArgsTy : Ctx → List Expr → List Ty → Ctx → Prop
  | nil {Γ : Ctx} : ArgsTy Γ [] [] Γ
  | cons {Γ Γ₁ Γ₂ : Ctx} {e : Expr} {t : Ty} {es : List Expr} {ts : List Ty} :
      ExprTy Γ e t Γ₁ → ArgsTy Γ₁ es ts Γ₂ → ArgsTy Γ (e :: es) (t :: ts) Γ₂
end

inductive StmtTy : Ctx → Stmt → Ctx → Prop
  | decl {Γ Γ₁ : Ctx} {t : Ty} {x : Var} {e : Expr} :
      Γ x = none → ExprTy ct Γ e t Γ₁ → StmtTy Γ (.decl t x e) (setC Γ₁ x (t, true))
  | asgV {Γ Γ₁ : Ctx} {t : Ty} {z : Bool} {x : Var} {e : Expr} :
      Γ x = some (t, z) → ExprTy ct Γ e t Γ₁ → StmtTy Γ (.asgV x e) (setC Γ₁ x (t, true))
  | asgF {Γ Γ₁ : Ctx} {t : Ty} {p : Place} {i : Nat} {e : Expr} :
      ExprTy ct Γ e t Γ₁ → PT ct Γ₁ (.fld p i) t → StmtTy Γ (.asgF p i e) Γ₁
  | expr {Γ Γ₁ : Ctx} {t : Ty} {e : Expr} :
      ExprTy ct Γ e t Γ₁ → StmtTy Γ (.expr e) Γ₁

inductive SeqTy : Ctx → List Stmt → Ctx → Prop
  | nil {Γ : Ctx} : SeqTy Γ [] Γ
  | cons {Γ Γ₁ Γ₂ : Ctx} {st : Stmt} {sts : List Stmt} :
      StmtTy ct Γ st Γ₁ → SeqTy Γ₁ sts Γ₂ → SeqTy Γ (st :: sts) Γ₂

/-! ## Bäume im Heap -/

mutual
inductive VT (H : Heap) : Val → Ty → LSet → Prop
  | int (n : Int) : VT H (.int n) .int emp
  | own {l : Loc} {c : ClassId} {fs : List Val} {S : LSet} :
      H l = .live c fs → FT H fs (ct c) S → ¬ S l → VT H (.own l) (.own c) (uni (sing l) S)

inductive FT (H : Heap) : List Val → List Ty → LSet → Prop
  | nil : FT H [] [] emp
  | cons {v : Val} {t : Ty} {S₁ : LSet} {vs : List Val} {ts : List Ty} {S₂ : LSet} :
      VT H v t S₁ → FT H vs ts S₂ → Disj S₁ S₂ → FT H (v :: vs) (t :: ts) (uni S₁ S₂)
end

inductive DT (H : Heap) : List Val → LSet → Prop
  | nil : DT H [] emp
  | cons {v : Val} {t : Ty} {S₁ : LSet} {vs : List Val} {S₂ : LSet} :
      VT ct H v t S₁ → DT H vs S₂ → Disj S₁ S₂ → DT H (v :: vs) (uni S₁ S₂)

/-- Wert einer Variablen: ein Baum, oder `⊥` bei einer verschobenen. -/
def VTb (H : Heap) (v : Val) (t : Ty) (S : LSet) (z : Bool) : Prop :=
  VT ct H v t S ∨ (z = false ∧ v = .bot ∧ S = emp)

structure Inv (Γ : Ctx) (s : St) (T : LSet) (F : Var → LSet) : Prop where
  fresh : ∀ l, s.nx ≤ l → s.H l = .free
  tmp_lt : ∀ l, T l → l < s.nx
  vars : ∀ x t z, Γ x = some (t, z) → ∃ v, s.E x = some v ∧ VTb ct s.H v t (F x) z
  disj : ∀ x y, x ≠ y → (Γ x).isSome → (Γ y).isSome → Disj (F x) (F y)
  tmp : ∀ x, (Γ x).isSome → Disj (F x) T

/-! ## Eigenschaften der Bäume -/

mutual
theorem VT.frame {H H' : Heap} {v : Val} {t : Ty} {S : LSet} :
    VT ct H v t S → (∀ l, S l → H' l = H l) → VT ct H' v t S
  | .int n, _ => .int n
  | .own hl hf hn, h =>
    .own (by rw [h _ (Or.inl rfl)]; exact hl) (FT.frame hf (fun l hm => h l (Or.inr hm))) hn

theorem FT.frame {H H' : Heap} {vs : List Val} {ts : List Ty} {S : LSet} :
    FT ct H vs ts S → (∀ l, S l → H' l = H l) → FT ct H' vs ts S
  | .nil, _ => .nil
  | .cons hv hf hd, h =>
    .cons (VT.frame hv (fun l hm => h l (Or.inl hm))) (FT.frame hf (fun l hm => h l (Or.inr hm))) hd
end

theorem DT.frame {H H' : Heap} {vs : List Val} {S : LSet} :
    DT ct H vs S → (∀ l, S l → H' l = H l) → DT ct H' vs S
  | .nil, _ => .nil
  | .cons hv hd hj, h =>
    .cons (VT.frame ct hv (fun l hm => h l (Or.inl hm))) (DT.frame hd (fun l hm => h l (Or.inr hm))) hj

mutual
theorem VT.live {H : Heap} {v : Val} {t : Ty} {S : LSet} :
    VT ct H v t S → ∀ l, S l → ∃ c fs, H l = .live c fs
  | .int _, _, h => h.elim
  | .own (c := c) (fs := fs) hl hf _, l, h => by
    rcases h with h | h
    · exact ⟨c, fs, by rw [h]; exact hl⟩
    · exact FT.live hf l h

theorem FT.live {H : Heap} {vs : List Val} {ts : List Ty} {S : LSet} :
    FT ct H vs ts S → ∀ l, S l → ∃ c fs, H l = .live c fs
  | .nil, _, h => h.elim
  | .cons hv hf _, l, h => by
    rcases h with h | h
    · exact VT.live hv l h
    · exact FT.live hf l h
end

mutual
theorem VT.det {H : Heap} {v : Val} {t t' : Ty} {S S' : LSet} :
    VT ct H v t S → VT ct H v t' S' → t = t' ∧ S = S'
  | .int _, .int _ => ⟨rfl, rfl⟩
  | .own hl hf _, .own hl' hf' _ => by
    rw [hl] at hl'
    cases hl'
    obtain ⟨_, h⟩ := FT.det hf hf'
    exact ⟨rfl, by rw [h]⟩

theorem FT.det {H : Heap} {vs : List Val} {ts ts' : List Ty} {S S' : LSet} :
    FT ct H vs ts S → FT ct H vs ts' S' → ts = ts' ∧ S = S'
  | .nil, .nil => ⟨rfl, rfl⟩
  | .cons hv hf _, .cons hv' hf' _ => by
    obtain ⟨h1, h2⟩ := VT.det hv hv'
    obtain ⟨h3, h4⟩ := FT.det hf hf'
    exact ⟨by rw [h1, h3], by rw [h2, h4]⟩
end

theorem VT.lt {H : Heap} {nx : Nat} {v : Val} {t : Ty} {S : LSet}
    (h : VT ct H v t S) (hf : ∀ l, nx ≤ l → H l = .free) : ∀ l, S l → l < nx := by
  intro l hl
  obtain ⟨c, fs, he⟩ := VT.live ct h l hl
  refine Nat.lt_of_not_le (fun hle => ?_)
  rw [hf l hle] at he
  cases he

theorem VTb.lt {H : Heap} {nx : Nat} {v : Val} {t : Ty} {S : LSet} {z : Bool}
    (h : VTb ct H v t S z) (hf : ∀ l, nx ≤ l → H l = .free) : ∀ l, S l → l < nx := by
  rcases h with h | ⟨_, _, rfl⟩
  · exact VT.lt ct h hf
  · intro l hl; exact hl.elim

theorem VTb.frame {H H' : Heap} {v : Val} {t : Ty} {S : LSet} {z : Bool} :
    VTb ct H v t S z → (∀ l, S l → H' l = H l) → VTb ct H' v t S z
  | .inl h, hf => .inl (VT.frame ct h hf)
  | .inr h, _ => .inr h

theorem FT.get {H : Heap} {vs : List Val} {ts : List Ty} {S : LSet} :
    FT ct H vs ts S → ∀ {i : Nat} {t : Ty}, ts[i]? = some t →
      ∃ w Sw, vs[i]? = some w ∧ VT ct H w t Sw ∧ Sub Sw S
  | .nil, _, _, h => by simp at h
  | .cons (v := v) (S₁ := S₁) hv _ _, 0, _, h => by
    simp only [List.getElem?_cons_zero, Option.some.injEq] at h
    subst h
    exact ⟨v, S₁, rfl, hv, fun x hx => Or.inl hx⟩
  | .cons _ hf _, i + 1, _, h => by
    simp only [List.getElem?_cons_succ] at h
    obtain ⟨w, Sw, h1, h2, h3⟩ := FT.get hf h
    exact ⟨w, Sw, by simpa using h1, h2, fun x hx => Or.inr (h3 x hx)⟩

theorem FT.getv {H : Heap} {vs : List Val} {ts : List Ty} {S : LSet} :
    FT ct H vs ts S → ∀ {i : Nat} {w : Val}, vs[i]? = some w →
      ∃ t Sw, ts[i]? = some t ∧ VT ct H w t Sw ∧ Sub Sw S
  | .nil, _, _, h => by simp at h
  | .cons (t := t) (S₁ := S₁) hv _ _, 0, _, h => by
    simp only [List.getElem?_cons_zero, Option.some.injEq] at h
    subst h
    exact ⟨t, S₁, rfl, hv, fun x hx => Or.inl hx⟩
  | .cons _ hf _, i + 1, _, h => by
    simp only [List.getElem?_cons_succ] at h
    obtain ⟨t, Sw, h1, h2, h3⟩ := FT.getv hf h
    exact ⟨t, Sw, by simpa using h1, h2, fun x hx => Or.inr (h3 x hx)⟩

/-- Ein Feld ersetzen: Der Baum des Felds wird gegen einen neuen getauscht. -/
theorem FT.set {H H' : Heap} {vs : List Val} {ts : List Ty} {S : LSet} :
    FT ct H vs ts S → ∀ {j : Nat} {w w' : Val} {tj : Ty} {Sw Sw' : LSet},
      vs[j]? = some w → VT ct H w tj Sw → VT ct H' w' tj Sw' → Disj Sw' (dif S Sw) →
      (∀ l, dif S Sw l → H' l = H l) →
      FT ct H' (vs.set j w') ts (uni (dif S Sw) Sw')
  | .nil, _, _, _, _, _, _, h, _, _, _, _ => by simp at h
  | .cons (S₁ := S₁) (S₂ := S₂) hv hf hd, 0, _, _, _, _, Sw', h, hw, hw', hdis, hfr => by
    simp only [List.getElem?_cons_zero, Option.some.injEq] at h
    subst h
    obtain ⟨rfl, rfl⟩ := VT.det ct hv hw
    have hf' := FT.frame ct hf (fun l hl => hfr l ⟨Or.inr hl, fun h1 => hd l h1 hl⟩)
    have e : uni (dif (uni S₁ S₂) S₁) Sw' = uni Sw' S₂ := by
      apply lset_ext; intro x
      simp only [uni, dif]
      constructor
      · rintro (⟨h1 | h1, h2⟩ | h1)
        · exact absurd h1 h2
        · exact Or.inr h1
        · exact Or.inl h1
      · rintro (h1 | h1)
        · exact Or.inr h1
        · exact Or.inl ⟨Or.inr h1, fun h2 => hd x h2 h1⟩
    rw [List.set_cons_zero, e]
    exact .cons hw' hf' (fun x h1 h2 => hdis x h1 ⟨Or.inr h2, fun h3 => hd x h3 h2⟩)
  | .cons (S₁ := S₁) (S₂ := S₂) hv hf hd, j + 1, _, _, _, Sw, Sw', h, hw, hw', hdis, hfr => by
    simp only [List.getElem?_cons_succ] at h
    -- Der Baum des Felds liegt im Rest.
    have hsub : Sub Sw S₂ := by
      obtain ⟨_, _, _, h2, h3⟩ := FT.getv ct hf h
      obtain ⟨_, rfl⟩ := VT.det ct hw h2
      exact h3
    have hv' : VT ct H' _ _ S₁ :=
      VT.frame ct hv (fun l hl => hfr l ⟨Or.inl hl, fun h2 => hd l hl (hsub l h2)⟩)
    have ih := FT.set hf h hw hw' (fun x h1 h2 => hdis x h1 ⟨Or.inr h2.1, h2.2⟩)
      (fun l hl => hfr l ⟨Or.inr hl.1, hl.2⟩)
    have e : uni (dif (uni S₁ S₂) Sw) Sw' = uni S₁ (uni (dif S₂ Sw) Sw') := by
      apply lset_ext; intro x
      simp only [uni, dif]
      constructor
      · rintro (⟨h1 | h1, h2⟩ | h1)
        · exact Or.inl h1
        · exact Or.inr (Or.inl ⟨h1, h2⟩)
        · exact Or.inr (Or.inr h1)
      · rintro (h1 | ⟨h1, h2⟩ | h1)
        · exact Or.inl ⟨Or.inl h1, fun h2 => hd x h1 (hsub x h2)⟩
        · exact Or.inl ⟨Or.inr h1, h2⟩
        · exact Or.inr h1
    rw [List.set_cons_succ, e]
    refine .cons hv' ih (fun x h1 h2 => ?_)
    rcases h2 with ⟨h2, _⟩ | h2
    · exact hd x h1 h2
    · exact hdis x h2 ⟨Or.inl h1, fun h3 => hd x h1 (hsub x h3)⟩


theorem list_set_self {α : Type} : ∀ (l : List α) (i : Nat) (a : α), l[i]? = some a → l.set i a = l
  | [], _, _, h => by simp at h
  | _ :: _, 0, _, h => by simp at h; simp [h]
  | b :: l, i + 1, a, h => by
    simp only [List.getElem?_cons_succ] at h
    simp [list_set_self l i a h]

/-! ## Freigabe -/

/-- Nach der Freigabe sind genau die Objekte aus `S` freigegeben. -/
def Killed (H H' : Heap) (S : LSet) : Prop :=
  ∀ l, (S l → H' l = .dead) ∧ (¬ S l → H' l = H l)

theorem DT.snoc {H : Heap} {vs : List Val} {S₁ : LSet} {v : Val} {t : Ty} {S₂ : LSet} :
    DT ct H vs S₁ → VT ct H v t S₂ → Disj S₁ S₂ → DT ct H (vs ++ [v]) (uni S₁ S₂)
  | .nil, hv, _ => by
    have e : uni emp S₂ = uni S₂ emp :=
      lset_ext fun x => by simp only [uni, emp]; exact ⟨fun h => h.elim (fun h => h.elim) Or.inl, fun h => h.elim Or.inr (fun h => h.elim)⟩
    rw [e]
    exact DT.cons hv .nil (fun _ _ h => h)
  | .cons (S₁ := Sa) (S₂ := Sb) hv' hd hj, hv, hdis => by
    have h1 : Disj Sb S₂ := fun x hx => hdis x (Or.inr hx)
    have h2 : Disj Sa (uni Sb S₂) := by
      intro x hx hm
      rcases hm with h | h
      · exact hj x hx h
      · exact hdis x (Or.inl hx) h
    have e : uni (uni Sa Sb) S₂ = uni Sa (uni Sb S₂) :=
      lset_ext fun x => by simp only [uni]; exact or_assoc
    rw [e, List.cons_append]
    exact DT.cons hv' (DT.snoc hd hv h1) h2

theorem FT.reverse {H : Heap} {vs : List Val} {ts : List Ty} {S : LSet} :
    FT ct H vs ts S → DT ct H vs.reverse S
  | .nil => .nil
  | .cons (S₁ := S₁) (S₂ := S₂) hv hf hd => by
    have e : uni S₁ S₂ = uni S₂ S₁ := lset_ext fun x => by simp only [uni]; exact or_comm
    rw [e, List.reverse_cons]
    exact DT.snoc ct (FT.reverse hf) hv (fun x h1 h2 => hd x h2 h1)

theorem dropList_of_drop (n : Nat)
    (hdrop : ∀ {H : Heap} {v : Val} {t : Ty} {S : LSet},
      VT ct H v t S → (drop n H v).spec (Killed H · S)) :
    ∀ {H : Heap} {vs : List Val} {S : LSet},
      DT ct H vs S → (dropList n H vs).spec (Killed H · S)
  | H, _, _, .nil => by
    rw [dropList]; intro l; exact ⟨fun h => h.elim, fun _ => rfl⟩
  | H, _, _, .cons (S₁ := S₁) (S₂ := S₂) (vs := vs) hv hd hj => by
    rw [dropList]
    refine Out.spec_bind (hdrop hv) (fun H' h => ?_)
    have hd' : DT ct H' vs S₂ := DT.frame ct hd (fun l hl => (h l).2 (fun h1 => hj l h1 hl))
    refine Out.spec.mono (dropList_of_drop n hdrop hd') (fun H'' ih l => ⟨fun hl => ?_, fun hl => ?_⟩)
    · rcases hl with hl | hl
      · rw [(ih l).2 (fun h2 => hj l hl h2)]; exact (h l).1 hl
      · exact (ih l).1 hl
    · rw [(ih l).2 (fun h2 => hl (Or.inr h2)), (h l).2 (fun h1 => hl (Or.inl h1))]

/-- Die Freigabe eines Besitzbaums bleibt nie stecken und gibt genau seine
Objekte frei. -/
theorem drop_tree : ∀ (n : Nat) {H : Heap} {v : Val} {t : Ty} {S : LSet},
    VT ct H v t S → (drop n H v).spec (Killed H · S)
  | 0, _, _, _, _, _ => by rw [drop]; trivial
  | n + 1, H, _, _, _, .int k => by
    rw [drop]
    intro l; exact ⟨fun h => h.elim, fun _ => rfl⟩
  | n + 1, H, _, _, _, .own (l := l) (fs := fs) (S := S) hl hf hn => by
    rw [drop]
    simp only [hl]
    refine Out.spec_bind (dropList_of_drop ct n (drop_tree n) (FT.reverse ct hf)) (fun H' ih => ?_)
    have hl' : H' l = H l := (ih l).2 hn
    simp only [hl', hl, Out.spec]
    intro l'
    simp only [upd]
    by_cases he : l' = l
    · subst he; exact ⟨fun _ => by simp, fun h => absurd (Or.inl rfl) h⟩
    · simp only [he, ite_false]
      refine ⟨fun h => ?_, fun h => (ih l').2 (fun h2 => h (Or.inr h2))⟩
      rcases h with h | h
      · exact absurd h he
      · exact (ih l').1 h

theorem drop_VTb (n : Nat) {H : Heap} {v : Val} {t : Ty} {S : LSet} {z : Bool} :
    VTb ct H v t S z → (drop n H v).spec (Killed H · S)
  | .inl h => drop_tree ct n h
  | .inr ⟨_, hv, hS⟩ => by
    subst hv; subst hS
    cases n with
    | zero => rw [drop]; trivial
    | succ n => rw [drop]; intro l; exact ⟨fun h => h.elim, fun _ => rfl⟩

/-! ## Invariante: Hilfssätze -/

theorem Inv.subT {Γ : Ctx} {s : St} {T T' : LSet} {F : Var → LSet}
    (h : Inv ct Γ s T F) (hs : Sub T' T) : Inv ct Γ s T' F where
  fresh := h.fresh
  tmp_lt := fun l hl => h.tmp_lt l (hs l hl)
  vars := h.vars
  disj := h.disj
  tmp := fun x hx y h1 h2 => h.tmp x hx y h1 (hs y h2)

theorem PT.root_avail {Γ : Ctx} : ∀ {p : Place} {t : Ty}, PT ct Γ p t → ∃ t0, Γ p.root = some (t0, true)
  | _, _, .var h => ⟨_, h⟩
  | _, _, .fld hp _ => by have h := PT.root_avail hp; exact h

theorem VT.own_live {H : Heap} {l : Loc} {t : Ty} {S : LSet} :
    VT ct H (.own l) t S → ∃ c fs, H l = .live c fs
  | .own hl _ _ => ⟨_, _, hl⟩

theorem VT.own_inv {H : Heap} {v : Val} {c : ClassId} {S : LSet} :
    VT ct H v (.own c) S → ∃ l, v = .own l
  | .own _ _ _ => ⟨_, rfl⟩

theorem target_var {H : Heap} {E : Env} {x : Var} {l : Loc} {c : ClassId} {fs : List Val}
    (hE : E x = some (.own l)) (hl : H l = .live c fs) : target H E (.var x) = some l := by
  simp [target, hE, liveAt, hl]

/-- Ein Ort, der getypt ist, hat einen Wert mit Baum im Baum seiner Wurzel. -/
theorem place_ok {Γ : Ctx} {s : St} {T : LSet} {F : Var → LSet} (hI : Inv ct Γ s T F) :
    ∀ {p : Place} {t : Ty}, PT ct Γ p t →
      ∃ v Sp, value s.H s.E p = some v ∧ VT ct s.H v t Sp ∧ Sub Sp (F p.root) ∧
        ∀ l, v = .own l → target s.H s.E p = some l
  | _, _, .var (x := x) h => by
    obtain ⟨v, hE, hv⟩ := hI.vars x _ _ h
    rcases hv with hv | ⟨h1, _, _⟩
    · refine ⟨v, F x, hE, hv, fun _ h => h, ?_⟩
      intro l hvl
      subst hvl
      obtain ⟨_, _, hl⟩ := VT.own_live ct hv
      exact target_var hE hl
    · cases h1
  | _, _, .fld (p := p) (i := i) hp hc => by
    obtain ⟨v, Sp, hval, hvt, hsub, htgt⟩ := place_ok hI hp
    cases hvt with
    | @own l0 c0 fs Sf hl hf hn =>
      have ht := htgt l0 rfl
      obtain ⟨w, Sw, hw, hvw, hsw⟩ := FT.get ct hf hc
      refine ⟨w, Sw, ?_, hvw, fun x hx => hsub x (Or.inr (hsw x hx)), ?_⟩
      · simp [value, ht, hl, hw]
      · intro l' hwl
        subst hwl
        obtain ⟨_, _, hl'⟩ := VT.own_live ct hvw
        simp [target, ht, hl, hw, liveAt, hl']

/-- Eine Änderung im Baum eines Orts ändert den Baum seiner Wurzel ebenso. -/
theorem lift {Γ : Ctx} {s : St} {T : LSet} {F : Var → LSet} (hI : Inv ct Γ s T F) {H1 : Heap} :
    ∀ {p : Place} {t : Ty} {w : Val} {Sw Sw' : LSet}, PT ct Γ p t →
      value s.H s.E p = some w → VT ct s.H w t Sw → VT ct H1 w t Sw' →
      (∀ l, ¬ Sw l → H1 l = s.H l) → Disj Sw' (dif (F p.root) Sw) →
      ∀ {v0 : Val} {t0 : Ty} {z0 : Bool}, s.E p.root = some v0 → Γ p.root = some (t0, z0) →
        VT ct H1 v0 t0 (uni (dif (F p.root) Sw) Sw')
  | _, _, _, Sw, Sw', .var (x := x) h, hval, hw, hw', _, _, v0, t0, z0, hE, hG => by
    simp only [value] at hval
    simp only [Place.root] at hE hG
    rw [hval] at hE; cases hE
    rw [h] at hG; cases hG
    obtain ⟨v, hE2, hv⟩ := hI.vars x _ _ h
    rw [hval] at hE2; cases hE2
    rcases hv with hv | ⟨h1, _, _⟩
    · obtain ⟨_, rfl⟩ := VT.det ct hw hv
      have e : uni (dif (F x) (F x)) Sw' = Sw' :=
        lset_ext fun y => ⟨fun h => h.elim (fun h => absurd h.1 h.2) id, Or.inr⟩
      show VT ct H1 _ _ (uni (dif (F x) (F x)) Sw')
      rw [e]; exact hw'
    · cases h1
  | _, _, w, Sw, Sw', .fld (p := p) (c := c) (i := i) hp hc, hval, hw, hw', hfr, hdis, v0, t0, z0, hE, hG => by
    obtain ⟨v, Sp, hvalp, hvt, hsub, htgt⟩ := place_ok ct hI hp
    cases hvt with
    | @own l0 c0 fs Sf hl hf hn =>
      have ht := htgt l0 rfl
      have hfs : fs[i]? = some w := by simpa [value, ht, hl] using hval
      obtain ⟨w2, Sw2, hw2, hvw2, hsw2⟩ := FT.get ct hf hc
      rw [hfs] at hw2; cases hw2
      obtain ⟨_, rfl⟩ := VT.det ct hw hvw2
      have hroot : p.root = (Place.fld p i).root := rfl
      have hl0F : F p.root l0 := hsub l0 (Or.inl rfl)
      have hnl0 : ¬ Sw l0 := fun h => hn (hsw2 l0 h)
      have hf' := FT.set ct hf hfs hw hw'
        (fun x h1 h2 => hdis x h1 ⟨hsub x (Or.inr h2.1), h2.2⟩)
        (fun l h => hfr l h.2)
      rw [list_set_self fs i w hfs] at hf'
      have hnew : VT ct H1 (.own l0) (.own c) (uni (sing l0) (uni (dif Sf Sw) Sw')) := by
        refine .own (by rw [hfr l0 hnl0]; exact hl) hf' ?_
        rintro (h | h)
        · exact hn h.1
        · exact hdis l0 h ⟨hl0F, hnl0⟩
      have ih := lift hI hp hvalp (.own hl hf hn) hnew
        (fun l h => hfr l (fun h2 => h (Or.inr (hsw2 l h2))))
        (by
          intro x h1 h2
          rcases h1 with h1 | h1 | h1
          · exact h2.2 (Or.inl h1)
          · exact h2.2 (Or.inr h1.1)
          · exact hdis x h1 ⟨h2.1, fun h3 => h2.2 (Or.inr (hsw2 x h3))⟩)
        hE hG
      have e : uni (dif (F p.root) (uni (sing l0) Sf)) (uni (sing l0) (uni (dif Sf Sw) Sw')) =
          uni (dif (F p.root) Sw) Sw' := by
        apply lset_ext; intro x
        simp only [uni, dif, sing]
        constructor
        · rintro (⟨h1, h2⟩ | h1 | ⟨h1, h2⟩ | h1)
          · exact Or.inl ⟨h1, fun h3 => h2 (Or.inr (hsw2 x h3))⟩
          · subst h1; exact Or.inl ⟨hl0F, hnl0⟩
          · exact Or.inl ⟨hsub x (Or.inr h1), h2⟩
          · exact Or.inr h1
        · rintro (⟨h1, h2⟩ | h1)
          · by_cases h3 : x = l0
            · exact Or.inr (Or.inl h3)
            · by_cases h4 : Sf x
              · exact Or.inr (Or.inr (Or.inl ⟨h4, h2⟩))
              · exact Or.inl ⟨h1, fun h5 => h5.elim h3 h4⟩
          · exact Or.inr (Or.inr (Or.inr h1))
      show VT ct H1 v0 t0 (uni (dif (F p.root) Sw) Sw')
      rw [← e]
      exact ih

/-! ## Ausdrücke -/

mutual
theorem ExprTy.dom {Γ Γ' : Ctx} {e : Expr} {t : Ty} :
    ExprTy ct Γ e t Γ' → ∀ x, (Γ' x).map Prod.fst = (Γ x).map Prod.fst
  | .num, _ => rfl
  | .copy _, _ => rfl
  | .move (x := x) h, y => by
    simp only [setC]
    by_cases hy : y = x
    · subst hy; simp [h]
    · simp [hy]
  | .new h, y => ArgsTy.dom h y

theorem ArgsTy.dom {Γ Γ' : Ctx} {es : List Expr} {ts : List Ty} :
    ArgsTy ct Γ es ts Γ' → ∀ x, (Γ' x).map Prod.fst = (Γ x).map Prod.fst
  | .nil, _ => rfl
  | .cons h1 h2, y => by rw [ArgsTy.dom h2 y, ExprTy.dom h1 y]
end

theorem isSome_of_dom {Γ Γ' : Ctx} {x : Var} (h : ∀ x, (Γ' x).map Prod.fst = (Γ x).map Prod.fst) :
    (Γ x).isSome = true → (Γ' x).isSome = true := by
  intro hs
  have := h x
  cases h1 : Γ x <;> cases h2 : Γ' x <;> simp_all

def EPost (Γ' : Ctx) (s : St) (T : LSet) (t : Ty) (r : Val × St) : Prop :=
  ∃ F' Sv, VT ct r.2.H r.1 t Sv ∧ Inv ct Γ' r.2 (uni T Sv) F' ∧ Disj T Sv ∧
    (∀ l, l < s.nx → r.2.H l = s.H l) ∧ s.nx ≤ r.2.nx

def APost (Γ' : Ctx) (s : St) (T : LSet) (ts : List Ty) (r : List Val × St) : Prop :=
  ∃ F' Sv, FT ct r.2.H r.1 ts Sv ∧ Inv ct Γ' r.2 (uni T Sv) F' ∧ Disj T Sv ∧
    (∀ l, l < s.nx → r.2.H l = s.H l) ∧ s.nx ≤ r.2.nx

theorem uni_emp (T : LSet) : Sub (uni T emp) T := fun _ h => h.elim id (fun h => h.elim)

theorem args_of_expr (n : Nat)
    (hE : ∀ {Γ : Ctx} {e : Expr} {t : Ty} {Γ' : Ctx} {s : St} {T : LSet} {F : Var → LSet},
      ExprTy ct Γ e t Γ' → Inv ct Γ s T F → (evalE n s e).spec (EPost ct Γ' s T t)) :
    ∀ (es : List Expr) {Γ : Ctx} {ts : List Ty} {Γ' : Ctx} {s : St} {T : LSet} {F : Var → LSet},
      ArgsTy ct Γ es ts Γ' → Inv ct Γ s T F → (evalArgs n s es).spec (APost ct Γ' s T ts)
  | [], _, _, _, s, T, F, h, hI => by
    cases h
    rw [evalArgs]
    exact ⟨F, emp, .nil, hI.subT ct (uni_emp T), fun _ _ h => h, fun _ _ => rfl, Nat.le_refl _⟩
  | e :: es, _, _, _, s, T, F, h, hI => by
    cases h with
    | cons he has =>
      rw [evalArgs]
      refine Out.spec_bind (hE he hI) (fun r ⟨F1, Sv, hv, hI1, hd1, hfr1, hle1⟩ => ?_)
      refine Out.spec_bind (args_of_expr n hE es has hI1)
        (fun r2 ⟨F2, Svs, hvs, hI2, hd2, hfr2, hle2⟩ => ?_)
      refine ⟨F2, uni Sv Svs, .cons (VT.frame ct hv (fun l hl => hfr2 l (hI1.tmp_lt l (Or.inr hl))))
        hvs (fun x h1 h2 => hd2 x (Or.inr h1) h2), ?_, ?_, ?_, Nat.le_trans hle1 hle2⟩
      · have e : uni (uni T Sv) Svs = uni T (uni Sv Svs) :=
          lset_ext fun x => by simp only [uni]; exact or_assoc
        rw [← e]; exact hI2
      · intro x h1 h2
        rcases h2 with h2 | h2
        · exact hd1 x h1 h2
        · exact hd2 x (Or.inl h1) h2
      · intro l hl
        rw [hfr2 l (Nat.lt_of_lt_of_le hl hle1), hfr1 l hl]

theorem expr_ok : ∀ (n : Nat) {Γ : Ctx} {e : Expr} {t : Ty} {Γ' : Ctx} {s : St} {T : LSet}
    {F : Var → LSet}, ExprTy ct Γ e t Γ' → Inv ct Γ s T F → (evalE n s e).spec (EPost ct Γ' s T t)
  | 0, _, _, _, _, _, _, _, _, _ => by rw [evalE]; trivial
  | n + 1, _, _, _, _, s, T, F, .num, hI => by
    rw [evalE]
    exact ⟨F, emp, .int _, hI.subT ct (uni_emp T), fun _ _ h => h, fun _ _ => rfl, Nat.le_refl _⟩
  | n + 1, _, _, _, _, s, T, F, .copy hp, hI => by
    obtain ⟨v, Sp, hval, hvt, _, _⟩ := place_ok ct hI hp
    cases hvt with
    | int k =>
      rw [evalE]
      simp only [hval]
      exact ⟨F, emp, .int _, hI.subT ct (uni_emp T), fun _ _ h => h, fun _ _ => rfl, Nat.le_refl _⟩
  | n + 1, Γ, _, _, _, s, T, F, .move (x := x) (c := c) hx, hI => by
    obtain ⟨v, hEx, hv⟩ := hI.vars x _ _ hx
    rcases hv with hv | ⟨h1, _, _⟩
    · obtain ⟨l, rfl⟩ := VT.own_inv ct hv
      rw [evalE]
      simp only [hEx]
      refine ⟨fun y => if y = x then emp else F y, F x, hv, ?_, ?_, fun _ _ => rfl, Nat.le_refl _⟩
      · refine ⟨hI.fresh, ?_, ?_, ?_, ?_⟩
        · intro l' hl'
          rcases hl' with hl' | hl'
          · exact hI.tmp_lt l' hl'
          · exact VT.lt ct hv hI.fresh l' hl'
        · intro y t z hy
          simp only [setC] at hy
          by_cases he : y = x
          · subst he
            simp only [ite_true, Option.some.injEq, Prod.mk.injEq] at hy
            obtain ⟨rfl, rfl⟩ := hy
            exact ⟨.bot, by simp [setE], .inr ⟨rfl, rfl, by simp⟩⟩
          · simp only [he, ite_false] at hy
            obtain ⟨v', h1, h2⟩ := hI.vars y t z hy
            exact ⟨v', by simp [setE, he, h1], by simpa [he] using h2⟩
        · intro y y' hne hy hy'
          simp only [setC] at hy hy'
          by_cases h1 : y = x
          · subst h1; intro _ h; simp [emp] at h
          · by_cases h2 : y' = x
            · subst h2; intro _ _ h; simp [emp] at h
            · simp only [h1, h2, ite_false] at hy hy' ⊢
              exact hI.disj y y' hne hy hy'
        · intro y hy
          simp only [setC] at hy
          by_cases h1 : y = x
          · subst h1; intro _ h; simp [emp] at h
          · simp only [h1, ite_false] at hy ⊢
            intro l h2 h3
            rcases h3 with h3 | h3
            · exact hI.tmp y hy l h2 h3
            · exact hI.disj y x h1 hy (by simp [hx]) l h2 h3
      · exact fun l h1 h2 => hI.tmp x (by simp [hx]) l h2 h1
    · cases h1
  | n + 1, Γ, _, _, Γ', s, T, F, .new (c := c) (args := args) ha, hI => by
    rw [evalE]
    refine Out.spec_bind (args_of_expr ct n (expr_ok n) args ha hI)
      (fun ⟨vs, s1⟩ ⟨F1, Svs, hfs, hI1, hd, hfr, hle⟩ => ?_)
    have hlt : ∀ l, Svs l → l < s1.nx := fun l hl => hI1.tmp_lt l (Or.inr hl)
    have hne : ∀ l, l < s1.nx → upd s1.H s1.nx (.live c vs) l = s1.H l :=
      fun l hl => by simp [upd, Nat.ne_of_lt hl]
    refine ⟨F1, uni (sing s1.nx) Svs, ?_, ?_, ?_, ?_, Nat.le_succ_of_le hle⟩
    · refine .own (by simp [upd]) (FT.frame ct hfs (fun l hl => hne l (hlt l hl))) ?_
      exact fun h => Nat.lt_irrefl _ (hlt _ h)
    · refine ⟨?_, ?_, ?_, hI1.disj, ?_⟩
      · intro l hl
        simp only [upd, ite_eq_right (Nat.ne_of_gt (Nat.lt_of_succ_le hl))]
        exact hI1.fresh l (Nat.le_of_succ_le hl)
      · intro l hl
        rcases hl with hl | hl | hl
        · exact Nat.lt_succ_of_lt (hI1.tmp_lt l (Or.inl hl))
        · simp only [sing] at hl; subst hl; exact Nat.lt_succ_self _
        · exact Nat.lt_succ_of_lt (hlt l hl)
      · intro y t z hy
        obtain ⟨v', h1, h2⟩ := hI1.vars y t z hy
        exact ⟨v', h1, VTb.frame ct h2 (fun l hl => hne l (VTb.lt ct h2 hI1.fresh l hl))⟩
      · intro y hy l h1 h2
        rcases h2 with h2 | h2 | h2
        · exact hI1.tmp y hy l h1 (Or.inl h2)
        · simp only [sing] at h2; subst h2
          obtain ⟨t, z, hyz⟩ : ∃ t z, Γ' y = some (t, z) := by
            cases hg : Γ' y with
            | none => simp [hg] at hy
            | some p => exact ⟨p.1, p.2, rfl⟩
          obtain ⟨_, _, h3⟩ := hI1.vars y t z hyz
          exact Nat.lt_irrefl _ (VTb.lt ct h3 hI1.fresh _ h1)
        · exact hI1.tmp y hy l h1 (Or.inr h2)
    · intro l h1 h2
      rcases h2 with h2 | h2
      · simp only [sing] at h2; subst h2
        exact Nat.lt_irrefl _ (Nat.lt_of_lt_of_le (hI.tmp_lt _ h1) hle)
      · exact hd l h1 h2
    · intro l hl
      exact (hne l (Nat.lt_of_lt_of_le hl hle)).trans (hfr l hl)


/-! ## Anweisungen -/

theorem VT.own_dest {H : Heap} {l : Loc} {c : ClassId} {S : LSet} :
    VT ct H (.own l) (.own c) S →
      ∃ fs Sf, H l = .live c fs ∧ FT ct H fs (ct c) Sf ∧ ¬ Sf l ∧ S = uni (sing l) Sf
  | .own hl hf hn => ⟨_, _, hl, hf, hn, rfl⟩

/-- Nach dem Setzen einer Variablen und dem Freigeben der Objekte `K`. -/
theorem Inv.assign {Γ : Ctx} {s : St} {F : Var → LSet} {Sv K : LSet} {x : Var} {v : Val}
    {t : Ty} {H' : Heap}
    (hI : Inv ct Γ s (uni emp Sv) F) (hv : VT ct s.H v t Sv)
    (hk : Killed s.H H' K) (hK : ∀ l, K l → l < s.nx)
    (hKx : ∀ y, y ≠ x → (Γ y).isSome → Disj (F y) K) (hKv : Disj Sv K) :
    Inv ct (setC Γ x (t, true)) { s with E := setE s.E x v, H := H' } emp
      (fun y => if y = x then Sv else F y) where
  fresh := fun l hl => by
    have hnK : ¬ K l := fun h => Nat.lt_irrefl _ (Nat.lt_of_lt_of_le (hK l h) hl)
    exact ((hk l).2 hnK).trans (hI.fresh l hl)
  tmp_lt := fun _ h => h.elim
  vars := by
    intro y t' z hy
    simp only [setC] at hy
    by_cases he : y = x
    · subst he
      simp only [ite_true, Option.some.injEq, Prod.mk.injEq] at hy
      obtain ⟨rfl, rfl⟩ := hy
      refine ⟨v, by simp [setE], .inl ?_⟩
      rw [ite_eq_left rfl]
      exact VT.frame ct hv (fun l hl => (hk l).2 (hKv l hl))
    · simp only [he, ite_false] at hy
      obtain ⟨v', h1, h2⟩ := hI.vars y t' z hy
      refine ⟨v', by simp [setE, he, h1], ?_⟩
      simp only [he, ite_false]
      exact VTb.frame ct h2 (fun l hl => (hk l).2 (hKx y he (by simp [hy]) l hl))
  disj := by
    intro y y' hne hy hy'
    simp only [setC] at hy hy'
    by_cases h1 : y = x
    · subst h1
      have h2 : y' ≠ y := fun h => hne h.symm
      simp only [h2, ite_false] at hy'
      simp only [ite_true, h2, ite_false]
      exact fun l a b => hI.tmp y' hy' l b (Or.inr a)
    · by_cases h2 : y' = x
      · subst h2
        simp only [h1, ite_false] at hy
        simp only [h1, ite_false, ite_true]
        exact fun l a b => hI.tmp y hy l a (Or.inr b)
      · simp only [h1, h2, ite_false] at hy hy' ⊢
        exact hI.disj y y' hne hy hy'
  tmp := fun _ _ _ _ h => h

theorem Inv.kill {Γ : Ctx} {s : St} {F : Var → LSet} {T K : LSet} {H' : Heap}
    (hI : Inv ct Γ s T F) (hk : Killed s.H H' K) (hK : ∀ l, K l → l < s.nx)
    (hdis : ∀ x, (Γ x).isSome → Disj (F x) K) : Inv ct Γ { s with H := H' } emp F where
  fresh := fun l hl => by
    have hnK : ¬ K l := fun h => Nat.lt_irrefl _ (Nat.lt_of_lt_of_le (hK l h) hl)
    exact ((hk l).2 hnK).trans (hI.fresh l hl)
  tmp_lt := fun _ h => h.elim
  vars := by
    intro y t z hy
    obtain ⟨v', h1, h2⟩ := hI.vars y t z hy
    exact ⟨v', h1, VTb.frame ct h2 (fun l hl => (hk l).2 (hdis y (by simp [hy]) l hl))⟩
  disj := hI.disj
  tmp := fun _ _ _ _ h => h

theorem stmt_ok (n : Nat) {Γ Γ' : Ctx} {st : Stmt} {s : St} {F : Var → LSet} :
    StmtTy ct Γ st Γ' → Inv ct Γ s emp F → (evalS n s st).spec (fun s' => ∃ F', Inv ct Γ' s' emp F')
  | .decl _ he, hI => by
    rw [evalS]
    refine Out.spec_bind (expr_ok ct n he hI) (fun ⟨v, s1⟩ ⟨F1, Sv, hv, hI1, _, _, _⟩ => ?_)
    dsimp only at hv hI1
    have hk : Killed s1.H s1.H emp := fun _ => ⟨fun h => h.elim, fun _ => rfl⟩
    exact ⟨_, Inv.assign ct hI1 hv hk (fun _ h => h.elim) (fun _ _ _ _ _ h => h) (fun _ _ h => h)⟩
  | .asgV (Γ₁ := Γ₁) (t := t) (x := x) hx he, hI => by
    rw [evalS]
    refine Out.spec_bind (expr_ok ct n he hI) (fun ⟨v, s1⟩ ⟨F1, Sv, hv, hI1, _, _, _⟩ => ?_)
    dsimp only at hv hI1
    have hdom := ExprTy.dom ct he x
    rw [hx] at hdom
    obtain ⟨z1, hx1⟩ : ∃ z1, Γ₁ x = some (t, z1) := by
      cases h : Γ₁ x with
      | none => rw [h] at hdom; simp at hdom
      | some p => rw [h] at hdom; simp at hdom; exact ⟨p.2, by rw [← hdom]⟩
    have hxs : (Γ₁ x).isSome := by rw [hx1]; rfl
    obtain ⟨old, hold, hob⟩ := hI1.vars x _ _ hx1
    show (assignVar n s1 x v).spec _
    unfold assignVar
    simp only [hold]
    unfold dropSt
    refine Out.spec_bind (drop_VTb ct n hob) (fun H2 hk => ?_)
    exact ⟨_, Inv.assign ct hI1 hv hk (VTb.lt ct hob hI1.fresh)
      (fun y hy hys => hI1.disj y x hy hys hxs)
      (fun l h1 h2 => hI1.tmp x hxs l h2 (Or.inr h1))⟩
  | .expr he, hI => by
    rw [evalS]
    refine Out.spec_bind (expr_ok ct n he hI) (fun ⟨v, s1⟩ ⟨F1, Sv, hv, hI1, _, _, _⟩ => ?_)
    dsimp only at hv hI1
    show (dropSt n s1 v).spec _
    unfold dropSt
    refine Out.spec_bind (drop_tree ct n hv) (fun H2 hk => ?_)
    exact ⟨F1, Inv.kill ct hI1 hk (fun l hl => hI1.tmp_lt l (Or.inr hl))
      (fun y hy l h1 h2 => hI1.tmp y hy l h1 (Or.inr h2))⟩
  | .asgF (Γ₁ := Γ₁) (t := t) (p := p) (i := i) he hpt, hI => by
    rw [evalS]
    refine Out.spec_bind (expr_ok ct n he hI) (fun ⟨v, s1⟩ ⟨F1, Sv, hv, hI1, _, _, _⟩ => ?_)
    dsimp only at hv hI1
    show (assignField n s1 p i v).spec _
    cases hpt with
    | @fld _ c _ _ hp hc =>
      obtain ⟨w, Sp, hval, hvt, hsub, htgt⟩ := place_ok ct hI1 hp
      obtain ⟨l, rfl⟩ := VT.own_inv ct hvt
      have ht := htgt l rfl
      obtain ⟨fs, Sf, hl, hf, hn, rfl⟩ := VT.own_dest ct hvt
      obtain ⟨old, So, hold, hvo, hso⟩ := FT.get ct hf hc
      obtain ⟨t0, hroot⟩ := PT.root_avail ct hp
      have hrs : (Γ₁ p.root).isSome := by simp [hroot]
      have hlF : F1 p.root l := hsub l (Or.inl rfl)
      have hSvF : Disj Sv (F1 p.root) := fun x h1 h2 => hI1.tmp _ hrs x h2 (Or.inr h1)
      have hlnx : l < s1.nx := VT.lt ct hvt hI1.fresh l (Or.inl rfl)
      let H1 := upd s1.H l (.live c (fs.set i v))
      have hagree : ∀ l', l' ≠ l → H1 l' = s1.H l' := fun l' h => by simp [H1, upd, h]
      have hvH1 : VT ct H1 v t Sv :=
        VT.frame ct hv (fun l' h => hagree l' (fun he => hSvF l' h (he ▸ hlF)))
      have hf1 := FT.set ct (H' := H1) hf hold hvo hvH1
        (fun x h1 h2 => hSvF x h1 (hsub x (Or.inr h2.1)))
        (fun l' h => hagree l' (fun he => hn (he ▸ h.1)))
      have hobj : VT ct H1 (.own l) (.own c) (uni (sing l) (uni (dif Sf So) Sv)) := by
        refine .own (by simp [H1, upd]) hf1 ?_
        rintro (h | h)
        · exact hn h.1
        · exact hSvF l h hlF
      obtain ⟨v0, hE0, hv0b⟩ := hI1.vars _ _ _ hroot
      have hrt := lift ct hI1 (H1 := H1) hp hval hvt hobj
        (fun l' h => hagree l' (fun he => h (he ▸ Or.inl rfl)))
        (by
          intro x h1 h2
          rcases h1 with h1 | ⟨h1, _⟩ | h1
          · exact h2.2 (Or.inl h1)
          · exact h2.2 (Or.inr h1)
          · exact hSvF x h1 h2.1)
        hE0 hroot
      unfold assignField
      simp only [ht, hl, hold]
      unfold dropSt
      have hvo1 : VT ct H1 old t So :=
        VT.frame ct hvo (fun l' h => hagree l' (fun he => hn (he ▸ hso l' h)))
      refine Out.spec_bind (drop_tree ct n hvo1) (fun H2 hk => ?_)
      -- Die Wurzel bekommt den neuen Baum, alle anderen behalten ihren.
      let R := uni (dif (F1 p.root) (uni (sing l) Sf)) (uni (sing l) (uni (dif Sf So) Sv))
      have hRSo : Disj R So := by
        intro x h1 h2
        rcases h1 with ⟨_, h1⟩ | h1 | ⟨_, h1⟩ | h1
        · exact h1 (Or.inr (hso x h2))
        · simp only [sing] at h1; subst h1; exact hn (hso _ h2)
        · exact h1 h2
        · exact hSvF x h1 (hsub x (Or.inr (hso x h2)))
      have hH2 : ∀ l', ¬ So l' → l' ≠ l → H2 l' = s1.H l' :=
        fun l' h1 h2 => ((hk l').2 h1).trans (hagree l' h2)
      refine ⟨fun y => if y = p.root then R else F1 y, ?_, fun _ h => h.elim, ?_, ?_, fun _ _ _ _ h => h⟩
      · intro l' hl'
        have h1 : ¬ So l' := fun h => Nat.lt_irrefl _
          (Nat.lt_of_lt_of_le (VT.lt ct hvo hI1.fresh l' h) hl')
        have h2 : l' ≠ l := fun h => Nat.lt_irrefl _ (Nat.lt_of_lt_of_le (h ▸ hlnx) hl')
        exact (hH2 l' h1 h2).trans (hI1.fresh l' hl')
      · intro y t' z hy
        by_cases he : y = p.root
        · subst he
          rw [hroot] at hy
          simp only [Option.some.injEq, Prod.mk.injEq] at hy
          obtain ⟨rfl, rfl⟩ := hy
          refine ⟨v0, hE0, .inl ?_⟩
          simp only [ite_true]
          exact VT.frame ct hrt (fun l' h => (hk l').2 (hRSo l' h))
        · obtain ⟨v', h1, h2⟩ := hI1.vars y t' z hy
          have hys : (Γ₁ y).isSome := by simp [hy]
          refine ⟨v', h1, ?_⟩
          simp only [he, ite_false]
          refine VTb.frame ct h2 (fun l' h => ?_)
          have hd := hI1.disj y p.root he hys hrs l' h
          exact hH2 l' (fun h3 => hd (hsub l' (Or.inr (hso l' h3))))
            (fun h3 => hd (h3 ▸ hlF))
      · intro y y' hne hy hy'
        have hR : ∀ y, y ≠ p.root → (Γ₁ y).isSome → Disj R (F1 y) := by
          intro y h1 h2 x h3 h4
          have hd := hI1.disj p.root y (fun h => h1 h.symm) hrs h2
          rcases h3 with ⟨h3, _⟩ | h3 | ⟨h3, _⟩ | h3
          · exact hd x h3 h4
          · simp only [sing] at h3; subst h3; exact hd _ hlF h4
          · exact hd x (hsub x (Or.inr h3)) h4
          · exact hI1.tmp y h2 x h4 (Or.inr h3)
        by_cases h1 : y = p.root
        · have h2 : y' ≠ p.root := fun h => hne (h1.trans h.symm)
          simp only [h1, h2, ite_eq_left, ite_eq_right, not_false_eq_true]
          exact hR y' h2 hy'
        · by_cases h2 : y' = p.root
          · simp only [h1, h2, ite_eq_left, ite_eq_right, not_false_eq_true]
            exact fun x a b => hR y h1 hy x b a
          · simp only [h1, h2, ite_eq_right, not_false_eq_true]
            exact hI1.disj y y' hne hy hy'

theorem seq_ok (n : Nat) : ∀ {Γ Γ' : Ctx} {sts : List Stmt} {s : St} {F : Var → LSet},
    SeqTy ct Γ sts Γ' → Inv ct Γ s emp F →
      (evalSeq n s sts).spec (fun s' => ∃ F', Inv ct Γ' s' emp F')
  | _, _, _, s, F, .nil, hI => by rw [evalSeq]; exact ⟨F, hI⟩
  | _, _, _, s, F, .cons hst hseq, hI => by
    rw [evalSeq]
    exact Out.spec_bind (stmt_ok ct n hst hI) (fun _ ⟨_, hI1⟩ => seq_ok n hseq hI1)

def St.init : St := ⟨fun _ => .free, 0, fun _ => none⟩

theorem Inv.init : Inv ct (fun _ => none) St.init emp (fun _ => emp) where
  fresh := fun _ _ => rfl
  tmp_lt := fun _ h => h.elim
  vars := fun _ _ _ h => by cases h
  disj := fun _ _ _ h => by cases h
  tmp := fun _ h => by cases h

/-- Satz 5.1 im Spielzeugfragment: Ein wohlgetyptes Programm bleibt bei
keinem Treibstoff stecken. -/
theorem safety (n : Nat) {sts : List Stmt} {Γ' : Ctx}
    (h : SeqTy ct (fun _ => none) sts Γ') : evalSeq n St.init sts ≠ .stuck := by
  have hs := seq_ok ct n h (Inv.init ct)
  intro he
  rw [he] at hs
  exact hs

end FCres.Toy

#print axioms FCres.Toy.safety

namespace FCres.Toy

/-! ## Ausführen: ein kleines Programm -/

/-- Klasse 0: `(int, own 1)`, Klasse 1: `(int)`. -/
def demoCt : ClassId → List Ty
  | 0 => [.int, .own 1]
  | _ => [.int]

/-- `own C0 x = new C0(1, new C1(2)); x.1 = new C1(3); own C0 y = move x; y.0 = 7; y = new C0(4, new C1(5));` -/
def demo : List Stmt :=
  [ .decl (.own 0) "x" (.new 0 [.num 1, .new 1 [.num 2]]),
    .asgF (.var "x") 1 (.new 1 [.num 3]),
    .decl (.own 0) "y" (.move "x"),
    .asgF (.var "y") 0 (.num 7),
    .asgV "y" (.new 0 [.num 4, .new 1 [.num 5]]) ]

def summary : Out St → String
  | .ok s =>
    let cells := (List.range s.nx).map fun l =>
      match s.H l with
      | .live c fs => s!"{l}:C{c}{repr fs}"
      | .dead => s!"{l}:†"
      | .free => s!"{l}:-"
    s!"ok {cells}"
  | .stuck => "stuck"
  | .oof => "oof"

#eval summary (evalSeq 100 St.init demo)

end FCres.Toy
