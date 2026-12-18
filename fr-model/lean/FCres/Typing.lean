import FCres.Syntax

/-!
# FCres: Typregeln (Kalkül, Abschnitte 3.2 und 4)

`WellTyped P` ist eine induktive Relation mit einem Konstruktor je Regel; der Name trägt die
Nummer der Regel (`R_5_9_brw` ist R-5.9). Die Hilfsbegriffe aus Abschnitt 3.2 (Umgebung,
Wurzel und Präfix, Objektorte, Schreibrecht, Loans, Überlappung, `erlaubt_L`, Vereinigung)
sind ausführbare Funktionen; die Regeln verwenden sie als Prämissen `… = true`.

Eine Umgebung `Γ` ist eine Liste von Einträgen `(x, τ, z)`; `z = true` ist `●` (verfügbar),
`z = false` ist `○` (verschoben). `Γ, x ↦ (τ, z)` hängt vorn an, `Γ[x ↦ (τ, z)]` ersetzt den
Eintrag. Nach Abschnitt 3.1 sind alle Variablennamen eines Methodenrumpfs verschieden.
-/

namespace FCres

abbrev Ctx := List (Var × Ty × Bool)
abbrev Loans := List (Kind × Place)

namespace Ctx

def get (Γ : Ctx) (x : Var) : Option (Ty × Bool) :=
  (Γ.find? (fun e => e.1 == x)).map Prod.snd

/-- `Γ[x ↦ v]` -/
def set (Γ : Ctx) (x : Var) (v : Ty × Bool) : Ctx :=
  Γ.map (fun e => if e.1 == x then (x, v) else e)

def avail (Γ : Ctx) (x : Var) : Bool :=
  match Γ.get x with
  | some (_, z) => z
  | none => false

/-- `(Γ₁ ⊔ Γ₂)|dom(Γ)`: der Zustand ist `●` nur, wenn er in beiden Zweigen `●` ist. -/
def join (Γ Γ₁ Γ₂ : Ctx) : Ctx :=
  Γ.map (fun e => (e.1, e.2.1, Γ₁.avail e.1 && Γ₂.avail e.1))

/-- `Γ₁|dom(Γ)` -/
def restrict (Γ Γ₁ : Ctx) : Ctx :=
  Γ.map (fun e => (e.1, e.2.1, Γ₁.avail e.1))

/-- `Γ₁ ⊒ Γ`: jede in `Γ` verfügbare Variable ist in `Γ₁` verfügbar. -/
def covers (Γ Γ₁ : Ctx) : Bool :=
  Γ.all (fun e => !e.2.2 || Γ₁.avail e.1)

def fresh (Γ : Ctx) (x : Var) : Bool := (Γ.get x).isNone

/-- Der Typ der Wurzel, unabhängig vom Zustand. -/
def rootTy (Γ : Ctx) (x : Var) : Option Ty := (Γ.get x).map Prod.fst

end Ctx

/-- `obj(p) = C` für einen Ort vom Typ `τ`: `own C`, `ref C`, `mut C`, oder `shared C`, wenn
der Ort eine Variable ist (V-2). -/
def objOf : Ty → Place → Option CName
  | .own c, _ => some c
  | .ref c, _ => some c
  | .mutb c, _ => some c
  | .shared c, p => if p.isVar then some c else none
  | _, _ => none

/-- Ortstypisierung `Γ ⊢ p : τ` (O-Var, O-Feld). -/
inductive PlTy (P : Program) (Γ : Ctx) : Place → Ty → Prop
  | O_Var {x τ} : Γ.get x = some (τ, true) → PlTy P Γ (.var x) τ
  | O_Feld {p τ c f S} : PlTy P Γ p τ → objOf τ p = some c → P.fieldTy c f = some S →
      PlTy P Γ (.fld p f) S

/-- `schreibbar(p)`: die Wurzel hat nicht den Typ `ref C`. -/
def writable (Γ : Ctx) (p : Place) : Bool :=
  match Γ.rootTy p.root with
  | some (.ref _) => false
  | _ => true

def rootShared (Γ : Ctx) (x : Var) : Bool :=
  match Γ.rootTy x with
  | some (.shared _) => true
  | _ => false

/-- `p ⋈ q` -/
def overlap (Γ : Ctx) (p q : Place) : Bool :=
  p.root == q.root && (p.pre q || q.pre p || rootShared Γ p.root)

/-- `erlaubt_L(κ, p)` -/
def allowed (Γ : Ctx) (L : Loans) (k : Kind) (p : Place) : Bool :=
  L.all (fun l => !overlap Γ p l.2 || (k == .ro && l.1 == .ro))

/-- Werte, die `copy` kopiert: `int`, `shared C`, `weak C` (R-5.2). -/
def Ty.copyable : Ty → Bool
  | .int => true
  | .shared _ => true
  | .weak _ => true
  | _ => false

/-- Werte, die `move` überträgt: `own C`, `shared C` (R-5.3). -/
def Ty.movable : Ty → Bool
  | .own _ => true
  | .shared _ => true
  | _ => false

/-- Der Borrow-Typ eines Ergebnisses `brw(κ, C')`. -/
def Ty.brwKind : Ty → Option (Kind × CName)
  | .ref c => some (.ro, c)
  | .mutb c => some (.mut, c)
  | _ => none

mutual
/-- `Γ; L ⊢ e : S ⊣ Γ'` -/
inductive ExprTy (P : Program) : Ctx → Loans → Expr → Ty → Ctx → Prop
  | R_5_1_num {Γ L ln n} : ExprTy P Γ L (.num ln n) .int Γ
  | R_5_2_copy {Γ L ln p S} : PlTy P Γ p S → S.copyable = true → allowed Γ L .ro p = true →
      ExprTy P Γ L (.copy ln p) S Γ
  | R_5_3_move {Γ L ln x S} : Γ.get x = some (S, true) → S.movable = true →
      allowed Γ L .mut (.var x) = true → ExprTy P Γ L (.move ln x) S (Γ.set x (S, false))
  | R_5_4_new {Γ L ln c as Γ' L'} : (P.cls c).isSome = true →
      ArgsTy P Γ L as ((P.fields c).map Prod.fst) Γ' L' → ExprTy P Γ L (.new ln c as) (.own c) Γ'
  | R_5_5_share {Γ L ln e c Γ'} : ExprTy P Γ L e (.own c) Γ' →
      ExprTy P Γ L (.share ln e) (.shared c) Γ'
  | R_5_6_demote {Γ L ln e c Γ'} : ExprTy P Γ L e (.shared c) Γ' →
      ExprTy P Γ L (.demote ln e) (.weak c) Γ'
  | R_5_7_replace {Γ L ln p f e S' S Γ'} : ExprTy P Γ L e S' Γ' → PlTy P Γ' (.fld p f) S →
      P.subTy S' S = true → writable Γ' (.fld p f) = true → allowed Γ' L .mut (.fld p f) = true →
      ExprTy P Γ L (.replace ln p f e) S Γ'
  | R_5_10_call {Γ L ln p m as τ c mt Γ' L'} : PlTy P Γ p τ → objOf τ p = some c →
      P.method c m = some mt → mt.ret.storage = true → allowed Γ L mt.mode p = true →
      (mt.mode = .mut → writable Γ p = true) →
      ArgsTy P Γ (L ++ [(mt.mode, p)]) as (mt.params.map Prod.fst) Γ' L' →
      ExprTy P Γ L (.call ln p m as) mt.ret Γ'
  | bin {Γ L ln op a b Γ₁ Γ₂} : ExprTy P Γ L a .int Γ₁ → ExprTy P Γ₁ L b .int Γ₂ →
      ExprTy P Γ L (.bin ln op a b) .int Γ₂

/-- `Γ; L ⊢ b̄ : T̄ ⊣ Γ'; L'`, von links nach rechts. -/
inductive ArgsTy (P : Program) : Ctx → Loans → Args → List Ty → Ctx → Loans → Prop
  | nil {Γ L} : ArgsTy P Γ L .nil [] Γ L
  | R_5_8_val {Γ L e S T as Ts Γ₁ Γ' L'} : ExprTy P Γ L e S Γ₁ → P.subTy S T = true →
      ArgsTy P Γ₁ L as Ts Γ' L' → ArgsTy P Γ L (.cons (.val e) as) (T :: Ts) Γ' L'
  | R_5_9_brw {Γ L ln k p τ c T as Ts Γ' L'} : PlTy P Γ p τ → objOf τ p = some c →
      allowed Γ L k p = true → (k = .mut → writable Γ p = true) → P.subTy (brw k c) T = true →
      ArgsTy P Γ (L ++ [(k, p)]) as Ts Γ' L' → ArgsTy P Γ L (.cons (.brw ln k p) as) (T :: Ts) Γ' L'
end

/-! ## Wohlgeformte Klassentabelle

Abschnitt 3.1 setzt eine wohlgeformte Klassentabelle voraus (präzisiert am 18.12.2026, F-15):
Klassennamen verschieden, jede Basisklasse bekannt, keine zyklische Vererbung, die Feldnamen
in `felder(C)` verschieden, die Methodennamen einer Klasse verschieden, und jede Klasse in
einem Typ bekannt. -/

/-- Die Klasse eines Typs ist bekannt. -/
def Program.known (P : Program) : Ty → Bool
  | .int => true
  | .own c => (P.cls c).isSome
  | .shared c => (P.cls c).isSome
  | .weak c => (P.cls c).isSome
  | .ref c => (P.cls c).isSome
  | .mutb c => (P.cls c).isSome

/-- Die Kette der Basisklassen erreicht nach höchstens `n` Schritten eine Klasse ohne Basis. -/
def Program.rootN (P : Program) : Nat → CName → Bool
  | 0, _ => false
  | n + 1, c =>
    match P.cls c with
    | none => false
    | some k =>
      match k.base with
      | none => true
      | some d => P.rootN n d

structure TableOk (P : Program) : Prop where
  names : (P.classes.map ClassDecl.name).Nodup
  base : ∀ k ∈ P.classes, ∀ d, k.base = some d → (P.cls d).isSome = true
  acyclic : ∀ k ∈ P.classes, P.rootN P.classes.length k.name = true
  fields : ∀ k ∈ P.classes, ((P.fields k.name).map Prod.snd).Nodup
  fieldTys : ∀ k ∈ P.classes, ∀ e ∈ k.fields, e.1.storage = true ∧ P.known e.1 = true
  methods : ∀ k ∈ P.classes, (k.methods.map Method.name).Nodup
  sigTys : ∀ k ∈ P.classes, ∀ mt ∈ k.methods,
    P.known mt.ret = true ∧ ∀ e ∈ mt.params, P.known e.1 = true

/-- Die Einträge, die das Zerlegen `(S₁ x₁, …, Sₙ xₙ) = move y;` neu bindet. -/
def unpackCtx (xs : List (Ty × Var)) : Ctx := (xs.map (fun e => (e.2, e.1, true))).reverse

mutual
/-- `Γ; L ⊢ s ⊣ Γ'` -/
inductive StmtTy (P : Program) : Ctx → Loans → Stmt → Ctx → Prop
  | R_5_11_decl {Γ L ln t x e S Γ'} : t.storage = true → P.known t = true → Γ.fresh x = true →
      ExprTy P Γ L e S Γ' → P.subTy S t = true → StmtTy P Γ L (.decl ln t x e) ((x, t, true) :: Γ')
  | R_5_12_asgV {Γ L ln x e t z S Γ'} : Γ.get x = some (t, z) → t.storage = true →
      ExprTy P Γ L e S Γ' → P.subTy S t = true → allowed Γ L .mut (.var x) = true →
      StmtTy P Γ L (.asgV ln x e) (Γ'.set x (t, true))
  | R_5_13_asgF {Γ L ln p f e S Γ'} : ExprTy P Γ L (.replace ln p f e) S Γ' →
      StmtTy P Γ L (.asgF ln p f e) Γ'
  | R_5_14_expr {Γ L ln e S Γ'} : ExprTy P Γ L e S Γ' → StmtTy P Γ L (.expr ln e) Γ'
  | print {Γ L ln e Γ'} : ExprTy P Γ L e .int Γ' → StmtTy P Γ L (.print ln e) Γ'
  | R_5_15_if {Γ L ln p s₁ s₂ Γ₁ Γ₂} : PlTy P Γ p .int → allowed Γ L .ro p = true →
      BlockTy P Γ L s₁ Γ₁ → BlockTy P Γ L s₂ Γ₂ → StmtTy P Γ L (.ite ln p s₁ s₂) (Γ.join Γ₁ Γ₂)
  | R_5_16_while {Γ L ln p s Γ₁} : PlTy P Γ p .int → allowed Γ L .ro p = true →
      BlockTy P Γ L s Γ₁ → Γ.covers Γ₁ = true → StmtTy P Γ L (.while ln p s) Γ
  | R_5_17_borrow {Γ L ln x k p s τ c Γ'} : PlTy P Γ p τ → objOf τ p = some c →
      allowed Γ L k p = true → (k = .mut → writable Γ p = true) → Γ.fresh x = true →
      BlockTy P ((x, brw k c, true) :: Γ) (L ++ [(k, p)]) s Γ' →
      StmtTy P Γ L (.borrow ln x k p s) (Γ.restrict Γ')
  | R_5_18_upgrade {Γ L ln x p s₁ s₂ c Γ₁ Γ₂} : PlTy P Γ p (.weak c) →
      allowed Γ L .ro p = true → Γ.fresh x = true →
      BlockTy P ((x, .shared c, true) :: Γ) L s₁ Γ₁ → BlockTy P Γ L s₂ Γ₂ →
      StmtTy P Γ L (.upgrade ln x p s₁ s₂) (Γ.join Γ₁ Γ₂)
  | R_5_24_bcall {Γ L ln x p m as s τ c mt k c' Γ' L' Γ''} : PlTy P Γ p τ →
      objOf τ p = some c → P.method c m = some mt → mt.ret.brwKind = some (k, c') →
      allowed Γ L mt.mode p = true → (mt.mode = .mut → writable Γ p = true) →
      ArgsTy P Γ (L ++ [(mt.mode, p)]) as (mt.params.map Prod.fst) Γ' L' → Γ'.fresh x = true →
      BlockTy P ((x, brw k c', true) :: Γ') (L ++ [(mt.mode, p)]) s Γ'' →
      StmtTy P Γ L (.bcall ln x p m as s) (Γ'.restrict Γ'')
  | R_5_25_unpack {Γ L ln xs y c} : Γ.get y = some (.own c, true) →
      allowed Γ L .mut (.var y) = true → P.dtors c = [] →
      (P.fields c).length = xs.length →
      xs.all (fun e => P.known e.1) = true →
      ((P.fields c).zip xs).all (fun e => P.subTy e.1.1 e.2.1) = true →
      xs.all (fun e => e.1.storage && Γ.fresh e.2) = true → (xs.map Prod.snd).Nodup →
      StmtTy P Γ L (.unpack ln xs y) (unpackCtx xs ++ Γ.set y (.own c, false))

/-- `Γ; L ⊢ s̄ ⊣ Γ'` (R-5.19) -/
inductive BlockTy (P : Program) : Ctx → Loans → Block → Ctx → Prop
  | nil {Γ L} : BlockTy P Γ L .nil Γ
  | R_5_19_seq {Γ L s ss Γ₁ Γ'} : StmtTy P Γ L s Γ₁ → BlockTy P Γ₁ L ss Γ' →
      BlockTy P Γ L (.cons s ss) Γ'
end

/-! ## Methoden, Klassen, Programm -/

/-- `Γ₀ = this ↦ (brw(μ, C), ●), x₁ ↦ (T₁, ●), …` -/
def Method.ctx0 (c : CName) (mt : Method) : Ctx :=
  (thisVar, brw mt.mode c, true) :: mt.params.map (fun e => (e.2, e.1, true))

abbrev Method.namesOk (mt : Method) : Prop :=
  (thisVar :: mt.params.map Prod.snd).Nodup

inductive MethodOk (P : Program) (c : CName) : Method → Prop
  | R_5_20_method {mt Γ₁ e S Γ₂} : mt.ret.storage = true → mt.namesOk →
      BlockTy P (mt.ctx0 c) [] mt.body Γ₁ → mt.retE = .val e → ExprTy P Γ₁ [] e S Γ₂ →
      P.subTy S mt.ret = true → MethodOk P c mt
  | R_5_23_bmethod {mt Γ₁ k c' ln q τ c''} : mt.ret.brwKind = some (k, c') → mt.namesOk →
      BlockTy P (mt.ctx0 c) [] mt.body Γ₁ → mt.retE = .brw ln k q → q.root = thisVar →
      PlTy P Γ₁ q τ → objOf τ q = some c'' → P.sub c'' c' = true → (k = .mut → mt.mode = .mut) →
      MethodOk P c mt

/-- R-5.21 -/
def DtorOk (P : Program) (c : CName) (s : Block) : Prop :=
  ∃ Γ', BlockTy P [(thisVar, .mutb c, true)] [] s Γ'

/-- Gleiche Signatur: Ergebnis, Parametertypen, Modus (R-5.22). -/
def Method.sig (mt : Method) : Ty × List Ty × Kind := (mt.ret, mt.params.map Prod.fst, mt.mode)

structure ClassOk (P : Program) (k : ClassDecl) : Prop where
  methods : ∀ mt ∈ k.methods, MethodOk P k.name mt
  dtor : ∀ s, k.dtor = some s → DtorOk P k.name s
  /-- R-5.22 -/
  R_5_22_override : ∀ d, k.base = some d → ∀ mt ∈ k.methods, ∀ mt',
    P.method d mt.name = some mt' → mt.sig = mt'.sig

/-- Das ganze Programm: alle Klassen und der Hauptblock. -/
structure WellTyped (P : Program) : Prop where
  table : TableOk P
  classes : ∀ k ∈ P.classes, ClassOk P k
  main : ∃ Γ', BlockTy P [] [] P.main Γ'

end FCres
