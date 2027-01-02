/-!
# Typen und Klassentabelle (M71, Spezifikation R-16.7 und R-16.8)

Ein Typ ist ein Blatt oder ein Typkonstruktor mit Argumenten. Woraus die Blätter bestehen, sagt
der Parameter `V`:

* `Ty Name`: Typen im Programmtext. Die Blätter sind Typ-Parameter.
* `Ty Empty` (`CTy`): geschlossene Typen. Es gibt keine Blätter.
* `Ty Know` (`ATy`): Typen, mit denen die Prüfung rechnet. Ein Blatt ist ein Platzhalter mit dem,
  was über den Typ bekannt ist, für den er steht (`Check.lean`).

Ob ein Typ nullbar ist, steht als Merker am Typ. Zweimal `?` gibt es deshalb nicht, und
`U?? = U?` (R-6.20) gilt von selbst (`Ty.null_null`).
-/

namespace Transfer

abbrev Name := String

/-- Typkonstruktoren. `alien` ist eine Klasse, die nicht zum Programm gehört: Über sie ist nur
bekannt, dass sie jede Einschränkung erfüllt, die eine Klasse erfüllen kann, auch `Equatable<i32>`
(R-16.7/g). Handle-Typen (Kapitel 15) und die Klassen der Bibliothek ohne Felder sind Klassen ohne
Felder, nicht `prim`. -/
inductive Con where
  | prim (n : Name)
  | cls (n : Name)
  | vec
  | arr (n : Nat)
  | tup
  | shared
  | weak
  | func
  | alien
  deriving DecidableEq, Repr, Inhabited

inductive Ty (V : Type) where
  | leaf (q : Bool) (v : V)
  | con (q : Bool) (c : Con) (args : List (Ty V))
  deriving Repr

/-- Geschlossene Typen. -/
abbrev CTy := Ty Empty

namespace Ty

variable {V W X : Type}

mutual
theorem ind_ty {P : Ty V → Prop} (leaf : ∀ q v, P (.leaf q v))
    (con : ∀ q c ts, (∀ t ∈ ts, P t) → P (.con q c ts)) : ∀ t, P t
  | .leaf q v => leaf q v
  | .con q c ts => con q c ts (ind_list leaf con ts)
theorem ind_list {P : Ty V → Prop} (leaf : ∀ q v, P (.leaf q v))
    (con : ∀ q c ts, (∀ t ∈ ts, P t) → P (.con q c ts)) : ∀ ts : List (Ty V), ∀ t ∈ ts, P t
  | [] => fun _ h => absurd h List.not_mem_nil
  | t :: ts => fun x h => by
    rcases List.mem_cons.1 h with h | h
    · exact h ▸ ind_ty leaf con t
    · exact ind_list leaf con ts x h
end

/-- Induktion über Typen: Für die Argumente eines Konstruktors gilt die Annahme je Element. -/
@[elab_as_elim]
theorem ind {P : Ty V → Prop} (leaf : ∀ q v, P (.leaf q v))
    (con : ∀ q c ts, (∀ t ∈ ts, P t) → P (.con q c ts)) (t : Ty V) : P t := ind_ty leaf con t

/-! ## Gleichheit -/

mutual
def beq [DecidableEq V] : Ty V → Ty V → Bool
  | .leaf q v, .leaf q' v' => q == q' && decide (v = v')
  | .con q c ts, .con q' c' ts' => q == q' && decide (c = c') && beqL ts ts'
  | _, _ => false
def beqL [DecidableEq V] : List (Ty V) → List (Ty V) → Bool
  | [], [] => true
  | t :: ts, t' :: ts' => beq t t' && beqL ts ts'
  | _, _ => false
end

mutual
theorem beq_iff [DecidableEq V] : ∀ a b : Ty V, beq a b = true ↔ a = b
  | .leaf q v, .leaf q' v' => by simp [beq]
  | .con q c ts, .con q' c' ts' => by simp [beq, beqL_iff ts ts', and_assoc]
  | .leaf .., .con .. => by simp [beq]
  | .con .., .leaf .. => by simp [beq]
theorem beqL_iff [DecidableEq V] : ∀ as bs : List (Ty V), beqL as bs = true ↔ as = bs
  | [], [] => by simp [beqL]
  | a :: as, b :: bs => by simp [beqL, beq_iff a b, beqL_iff as bs]
  | [], _ :: _ => by simp [beqL]
  | _ :: _, [] => by simp [beqL]
end

instance [DecidableEq V] : DecidableEq (Ty V) := fun a b =>
  if h : beq a b = true then isTrue ((beq_iff a b).1 h) else isFalse (fun e => h ((beq_iff a b).2 e))

/-! ## Nullbarkeit -/

/-- `T?`, wenn `b` gilt, sonst `T`. -/
def orq (b : Bool) : Ty V → Ty V
  | .leaf q v => .leaf (q || b) v
  | .con q c ts => .con (q || b) c ts

/-- Der Typ `T?`. -/
def null (t : Ty V) : Ty V := t.orq true

def isNull : Ty V → Bool
  | .leaf q _ => q
  | .con q _ _ => q

def isCls : Ty V → Bool
  | .con _ (.cls _) _ => true
  | _ => false

/-- `T` ohne `?`. -/
def strip : Ty V → Ty V
  | .leaf _ v => .leaf false v
  | .con _ c ts => .con false c ts

/-- R-6.20: `T??` ist `T?`. -/
theorem null_null (t : Ty V) : t.null.null = t.null := by cases t <;> simp [null, orq]

@[simp] theorem orq_false (t : Ty V) : t.orq false = t := by cases t <;> simp [orq]
@[simp] theorem orq_orq (t : Ty V) (a b : Bool) : (t.orq a).orq b = t.orq (a || b) := by
  cases t <;> simp [orq, Bool.or_assoc]
@[simp] theorem strip_orq (t : Ty V) (b : Bool) : (t.orq b).strip = t.strip := by cases t <;> rfl
@[simp] theorem strip_strip (t : Ty V) : t.strip.strip = t.strip := by cases t <;> rfl
@[simp] theorem isNull_orq (t : Ty V) (b : Bool) : (t.orq b).isNull = (t.isNull || b) := by
  cases t <;> rfl
@[simp] theorem isNull_strip (t : Ty V) : t.strip.isNull = false := by cases t <;> rfl
theorem strip_orq_isNull (t : Ty V) : t.strip.orq t.isNull = t := by
  cases t <;> simp [strip, orq, isNull]
theorem strip_of_not_null {t : Ty V} (h : t.isNull = false) : t.strip = t := by
  cases t <;> simp_all [strip, isNull]
theorem orq_of_null {t : Ty V} (h : t.isNull = true) (b : Bool) : t.orq b = t := by
  cases t <;> simp_all [orq, isNull]

/-! ## Einsetzen -/

mutual
/-- Für jedes Blatt `v` wird `f v` eingesetzt. -/
def subst (f : V → Ty W) : Ty V → Ty W
  | .leaf q v => (f v).orq q
  | .con q c ts => .con q c (substL f ts)
def substL (f : V → Ty W) : List (Ty V) → List (Ty W)
  | [] => []
  | t :: ts => subst f t :: substL f ts
end

@[simp] theorem substL_eq (f : V → Ty W) : ∀ ts, substL f ts = ts.map (subst f)
  | [] => rfl
  | t :: ts => by simp [substL, substL_eq f ts]

@[simp] theorem subst_leaf (f : V → Ty W) (q : Bool) (v : V) :
    subst f (.leaf q v) = (f v).orq q := by simp [subst]
@[simp] theorem subst_con (f : V → Ty W) (q : Bool) (c : Con) (ts : List (Ty V)) :
    subst f (.con q c ts) = .con q c (ts.map (subst f)) := by simp [subst]

theorem subst_orq (f : V → Ty W) (t : Ty V) (b : Bool) : (t.orq b).subst f = (t.subst f).orq b := by
  cases t with
  | leaf q v => show (f v).orq (q || b) = ((f v).orq q).orq b; simp
  | con q c ts => simp [orq]
theorem subst_strip_con (f : V → Ty W) (q : Bool) (c : Con) (ts : List (Ty V)) :
    (Ty.con q c ts).strip.subst f = ((Ty.con q c ts).subst f).strip := by simp [strip]

theorem subst_subst (f : V → Ty W) (g : W → Ty X) (t : Ty V) :
    (t.subst f).subst g = t.subst (fun v => (f v).subst g) := by
  induction t using ind with
  | leaf q v => simp [subst_orq]
  | con q c ts ih => simp only [subst_con, List.map_map]; congr 1; exact List.map_congr_left ih

theorem subst_congr {f g : V → Ty W} (t : Ty V) (h : ∀ v, f v = g v) : t.subst f = t.subst g := by
  have : f = g := funext h
  rw [this]

/-- Ein geschlossener Typ als Typ über anderen Blättern. -/
def lift (t : CTy) : Ty V := t.subst (fun v => v.elim)

mutual
/-- Blätter eines Typs, von links nach rechts. -/
def leaves : Ty V → List V
  | .leaf _ v => [v]
  | .con _ _ ts => leavesL ts
def leavesL : List (Ty V) → List V
  | [] => []
  | t :: ts => leaves t ++ leavesL ts
end

theorem mem_leavesL {v : V} : ∀ {ts : List (Ty V)}, v ∈ leavesL ts ↔ ∃ t ∈ ts, v ∈ leaves t
  | [] => by simp [leavesL]
  | t :: ts => by simp [leavesL, mem_leavesL (ts := ts)]

mutual
/-- Tiefe: wie viele Konstruktoren mit Argumenten ineinander stehen. -/
def depth : Ty V → Nat
  | .leaf .. => 0
  | .con _ _ ts => depthL ts
def depthL : List (Ty V) → Nat
  | [] => 0
  | t :: ts => max (depth t + 1) (depthL ts)
end

mutual
def size : Ty V → Nat
  | .leaf .. => 1
  | .con _ _ ts => sizeL ts + 1
def sizeL : List (Ty V) → Nat
  | [] => 0
  | t :: ts => size t + sizeL ts
end

theorem size_le_sizeL {t : Ty V} : ∀ {ts : List (Ty V)}, t ∈ ts → t.size ≤ sizeL ts
  | _ :: ts, h => by
    rcases List.mem_cons.1 h with h | h
    · subst h; simp [sizeL]
    · have := size_le_sizeL (ts := ts) h; simp only [sizeL]; omega

end Ty

/-- Der fremde Typ. Auch ein Typ-Parameter, den eine Deklaration nicht kennt, zählt als fremd. Eine
Klasse, die in der Tabelle fehlt, gilt dagegen als Klasse ohne Felder: Was ein Programm benutzt, muss
darin stehen (`Json.lean`, `fr-model/transfer/to_json.py`). -/
def alien {V : Type} : Ty V := .con false .alien []

/-! ## Klassentabelle -/

inductive Kind where
  | cls
  | mixin
  | enum
  deriving DecidableEq, Repr

/-- Eine Einschränkung (R-7.23 bis R-7.29). -/
inductive Bound where
  | ty (t : Ty Name)
  | transferable
  | copyable
  | new
  deriving Repr, DecidableEq

structure Param where
  /-- Deklaration, zu der der Typ-Parameter gehört; nur zum Unterscheiden gleicher Namen -/
  owner : Name := ""
  name : Name
  bounds : List Bound := []
  deriving Repr, DecidableEq

structure Decl where
  name : Name
  kind : Kind := .cls
  params : List Param := []
  /-- Basisklasse und importierte Mixins -/
  supers : List (Ty Name) := []
  /-- Typen der Felder; bei einem Enum die seiner Daten -/
  fields : List (Ty Name) := []
  /-- erfüllt `new()`: nicht abstrakt und mit einem sichtbaren Konstruktor ohne Parameter (R-7.25) -/
  new : Bool := true
  deriving Repr

abbrev Program := List Decl

/-- Eine Belegung von Typ-Parametern. -/
abbrev Asg (V : Type) := List (Name × Ty V)

def Asg.get {V : Type} (s : Asg V) (u : Name) : Ty V := (s.lookup u).getD alien

variable {V W : Type}

/-- Der Typ der Deklaration über ihren eigenen Typ-Parametern. -/
def Decl.me (d : Decl) : Ty Name := .con false (.cls d.name) (d.params.map (fun p => .leaf false p.name))

def Program.find (P : Program) (n : Name) : Option Decl := List.find? (fun d => d.name == n) P

/-- Die Deklaration eines Klassentyps mit ihren Typargumenten. -/
def Program.at (P : Program) : Ty V → Option (Decl × Asg V)
  | .con _ (.cls n) ts => (P.find n).map (fun d => (d, (d.params.map (·.name)).zip ts))
  | _ => none

/-- Basisklasse und Mixins, die die Deklaration selbst nennt, mit eingesetzten Typargumenten. Ein
Typ-Parameter oder ein Typ ohne Deklaration steht dort nie (R-7.12, R-7.20). -/
def Program.direct (P : Program) (t : Ty V) : List (Ty V) :=
  match P.at t with
  | some (d, s) => (d.supers.filter Ty.isCls).map (Ty.subst s.get)
  | none => []

/-- Alle Typen über `t`, höchstens `n` Stufen weit. -/
def Program.supersN (P : Program) : Nat → Ty V → List (Ty V)
  | 0, _ => []
  | n + 1, t => (P.direct t).flatMap (fun s => s :: P.supersN n s)

/-- Alle Typen über `t`: Basisklassen und Mixins, auch mittelbare. Eine Kette ohne Zyklus hat
höchstens so viele Stufen, wie es Deklarationen gibt. -/
def Program.supers (P : Program) (t : Ty V) : List (Ty V) := P.supersN P.length t

def Program.own (P : Program) (t : Ty V) : List (Ty V) :=
  match P.at t with
  | some (d, s) => d.fields.map (Ty.subst s.get)
  | none => []

/-- Typen aller Felder eines Werts der Klasse, auch der geerbten. -/
def Program.fields (P : Program) (t : Ty V) : List (Ty V) := (t :: P.supers t).flatMap P.own

/-! ## Einschränkungen

Ein Blatt ist ein Typ, von dem nur bekannt ist, ob er nullbar ist. Die Funktionen sagen dann, ob
er die Einschränkung erfüllen kann; `copyable` fragt für ein Blatt `v` den Wert `b v`. Für
geschlossene Typen gibt es keine Blätter, und die Antwort ist genau. -/

mutual
/-- Können beide derselbe Typ sein? -/
def compat : Ty V → Ty V → Bool
  | .con q c ts, .con q' c' ts' => q == q' && decide (c = c') && compatL ts ts'
  | _, _ => true
def compatL : List (Ty V) → List (Ty V) → Bool
  | [], [] => true
  | t :: ts, t' :: ts' => compat t t' && compatL ts ts'
  | _, _ => false
end

def Program.plainEnum (P : Program) (n : Name) : Bool :=
  (P.find n).any (fun d => d.kind == .enum && d.fields.isEmpty)

mutual
/-- R-5.26 -/
def copyable (P : Program) (b : V → Bool) : Ty V → Bool
  | .leaf _ v => b v
  | .con _ c ts => match c with
    | .prim _ | .shared | .weak => true
    | .tup => copyableL P b ts
    | .cls n => P.plainEnum n
    | _ => false
def copyableL (P : Program) (b : V → Bool) : List (Ty V) → Bool
  | [] => true
  | t :: ts => copyable P b t && copyableL P b ts
end

mutual
/-- Erfüllt `t` die Einschränkung `m` oder `m<t>` für `Comparable`, `Equatable` und `Hashable`?
Das können auch Werte ohne Klasse (R-4.42, R-4.50). `k` ist die Zahl der Typargumente von `m`. -/
def builtin (P : Program) (m : Name) (k : Nat) : Ty V → Bool
  | .leaf q _ => !q
  | .con q c ts => !q && match c with
    | .prim n => m != "Comparable" || n != "bool"
    | .shared | .tup => builtinL P m k ts
    | .cls n =>
      if P.plainEnum n then m != "Comparable" else
        (.con q c ts :: P.supers (.con q c ts)).any
          (compat (.con false (.cls m) (List.replicate k (.con q c ts))))
    | .alien => true
    | _ => false
def builtinL (P : Program) (m : Name) (k : Nat) : List (Ty V) → Bool
  | [] => true
  | t :: ts => builtin P m k t && builtinL P m k ts
end

def isBuiltin (m : Name) : Bool := m == "Comparable" || m == "Equatable" || m == "Hashable"

/-- Erfüllt `a` den Typ `b` als Einschränkung (R-7.23)? -/
def meetsTy (P : Program) (a b : Ty V) : Bool :=
  match a, b with
  | .leaf q _, _ => !q
  | .con .., .leaf .. => true
  | .con q c ts, .con _ (.cls m) bs =>
    !q && (decide (c = .alien)
      || (isBuiltin m && bs.all (compat (.con q c ts)) && builtin P m bs.length (.con q c ts))
      || (.con q c ts :: P.supers (.con q c ts)).any (compat b))
  | _, _ => false

/-- R-7.25: eine Klasse mit einem Konstruktor ohne Parameter -/
def meetsNew (P : Program) : Ty V → Bool
  | .leaf q _ => !q
  | .con q c _ => !q && match c with
    | .alien => true
    | .cls n => (P.find n).any (fun d => d.kind == .cls && d.new)
    | _ => false

/-- Erfüllt `t` die Einschränkung? In ihr stehen die Typ-Parameter für `f`. `Transferable`
schließt nichts aus (F-55, F-56). -/
def meets (P : Program) (f : Name → Ty V) (t : Ty V) : Bound → Bool
  | .ty b => meetsTy P t (b.subst f)
  | .transferable => true
  | .copyable => copyable P (fun _ => true) t
  | .new => meetsNew P t

end Transfer
