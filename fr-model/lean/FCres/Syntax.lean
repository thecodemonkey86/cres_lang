/-!
# FCres: Syntax (Kalkül, Abschnitt 3.1)

Die Syntax folgt Abschnitt 3.1 des Kapitels „Ownership-Kernkalkül“. Dazu kommen wie in
Abschnitt 10 `print(e);` und die int-Operatoren `+`, `-` und `<`. Jede Anweisung und jeder
Ausdruck trägt die Zeile aus dem Quelltext; sie dient nur den Fehlermeldungen.

`replace(p.f, e)` und `p.f = e;` führen `p` und `f` getrennt.
-/

namespace FCres

abbrev Var := String
abbrev CName := String
abbrev FName := String
abbrev MName := String

/-- Borrow-Art `κ` und Modus `μ`: `ro` oder `mut`. -/
inductive Kind where
  | ro
  | mut
deriving DecidableEq, Repr, Inhabited

/-- Speichertypen `S ::= int | own C | shared C | weak C` und Parametertypen
`T ::= S | ref C | mut C`. -/
inductive Ty where
  | int
  | own (c : CName)
  | shared (c : CName)
  | weak (c : CName)
  | ref (c : CName)
  | mutb (c : CName)
deriving DecidableEq, Repr, Inhabited

/-- Ein Speichertyp `S`. -/
def Ty.storage : Ty → Bool
  | .ref _ => false
  | .mutb _ => false
  | _ => true

/-- `brw(ro, C) = ref C`, `brw(mut, C) = mut C`. -/
def brw : Kind → CName → Ty
  | .ro, c => .ref c
  | .mut, c => .mutb c

/-- Ort `p ::= x | p.f`. -/
inductive Place where
  | var (x : Var)
  | fld (p : Place) (f : FName)
deriving DecidableEq, Repr, Inhabited

/-- `wurzel(p)` -/
def Place.root : Place → Var
  | .var x => x
  | .fld p _ => p.root

/-- `p ⊑ q`: `p` ist Präfix von `q`. -/
def Place.pre (p : Place) : Place → Bool
  | .var y => p == .var y
  | .fld q f => p == .fld q f || p.pre q

def Place.isVar : Place → Bool
  | .var _ => true
  | .fld _ _ => false

def Place.toString : Place → String
  | .var x => x
  | .fld p f => p.toString ++ "." ++ f

inductive BinOp where
  | add
  | sub
  | lt
deriving DecidableEq, Repr, Inhabited

mutual
inductive Expr where
  | num (ln : Nat) (n : Int)
  | copy (ln : Nat) (p : Place)
  | move (ln : Nat) (x : Var)
  | new (ln : Nat) (c : CName) (as : Args)
  | share (ln : Nat) (e : Expr)
  | demote (ln : Nat) (e : Expr)
  /-- `replace(p.f, e)` -/
  | replace (ln : Nat) (p : Place) (f : FName) (e : Expr)
  /-- `p.m(b₁, …, bₙ)` -/
  | call (ln : Nat) (p : Place) (m : MName) (as : Args)
  | bin (ln : Nat) (op : BinOp) (a b : Expr)

/-- Argument `b ::= e | &κ p` -/
inductive Arg where
  | val (e : Expr)
  | brw (ln : Nat) (k : Kind) (p : Place)

inductive Args where
  | nil
  | cons (a : Arg) (as : Args)
end

mutual
inductive Stmt where
  | decl (ln : Nat) (t : Ty) (x : Var) (e : Expr)
  | asgV (ln : Nat) (x : Var) (e : Expr)
  /-- `p.f = e;` -/
  | asgF (ln : Nat) (p : Place) (f : FName) (e : Expr)
  | expr (ln : Nat) (e : Expr)
  | print (ln : Nat) (e : Expr)
  | ite (ln : Nat) (p : Place) (s₁ s₂ : Block)
  | while (ln : Nat) (p : Place) (s : Block)
  /-- `borrow x = &κ p { s̄ }` -/
  | borrow (ln : Nat) (x : Var) (k : Kind) (p : Place) (s : Block)
  /-- `upgrade x = p { s̄₁ } else { s̄₂ }` -/
  | upgrade (ln : Nat) (x : Var) (p : Place) (s₁ s₂ : Block)
  /-- `borrow x = p.m(b̄) { s̄ }` -/
  | bcall (ln : Nat) (x : Var) (p : Place) (m : MName) (as : Args) (s : Block)
  /-- `(S₁ x₁, …, Sₙ xₙ) = move y;` -/
  | unpack (ln : Nat) (xs : List (Ty × Var)) (y : Var)

inductive Block where
  | nil
  | cons (s : Stmt) (ss : Block)
end

/-- `return e;` oder `return &κ q;` -/
inductive Ret where
  | val (e : Expr)
  | brw (ln : Nat) (k : Kind) (q : Place)

structure Method where
  name : MName
  ret : Ty
  params : List (Ty × Var)
  mode : Kind
  body : Block
  retE : Ret
  ln : Nat

structure ClassDecl where
  name : CName
  base : Option CName
  fields : List (Ty × FName)
  methods : List Method
  dtor : Option Block
  ln : Nat

structure Program where
  classes : List ClassDecl
  main : Block

/-! ## Hilfsfunktionen auf der Syntax -/

/-- Der Empfänger einer Methode heißt im Kalkül `this`. -/
def thisVar : Var := "this"

def Args.toList : Args → List Arg
  | .nil => []
  | .cons a as => a :: as.toList

def Args.length : Args → Nat
  | .nil => 0
  | .cons _ as => as.length + 1

def Block.toList : Block → List Stmt
  | .nil => []
  | .cons s ss => s :: ss.toList

def Block.ofList : List Stmt → Block
  | [] => .nil
  | s :: ss => .cons s (Block.ofList ss)

def Args.ofList : List Arg → Args
  | [] => .nil
  | a :: as => .cons a (Args.ofList as)

/-- Die Variablen, die ein Block auf seiner obersten Ebene deklariert, in der Reihenfolge
der Deklaration. -/
def Block.decls : Block → List Var
  | .nil => []
  | .cons (.decl _ _ x _) ss => x :: ss.decls
  | .cons (.unpack _ xs _) ss => xs.map Prod.snd ++ ss.decls
  | .cons _ ss => ss.decls

/-! ## Klassentabelle

`felder(C)` und `methode(m, C)` wie in Featherweight Java: geerbte Felder zuerst, eigene
Methoden vor geerbten. Die Suche entlang der Basisklassen bricht nach so vielen Schritten ab,
wie es Klassen gibt; damit enden alle Funktionen auch bei einer zyklischen Tabelle. -/

namespace Program

def cls (P : Program) (c : CName) : Option ClassDecl :=
  P.classes.find? (fun k => k.name == c)

/-- Die Klasse und ihre Basisklassen, von der Klasse aufwärts. -/
def chainN (P : Program) : Nat → CName → List ClassDecl
  | 0, _ => []
  | n + 1, c =>
    match P.cls c with
    | none => []
    | some k =>
      match k.base with
      | none => [k]
      | some d => k :: P.chainN n d

def chain (P : Program) (c : CName) : List ClassDecl := P.chainN (P.classes.length + 1) c

/-- `felder(C)`: geerbte Felder zuerst, dann die eigenen. -/
def fields (P : Program) (c : CName) : List (Ty × FName) :=
  (P.chain c).reverse.flatMap ClassDecl.fields

def fieldTy (P : Program) (c : CName) (f : FName) : Option Ty :=
  ((P.fields c).find? (fun p => p.2 == f)).map Prod.fst

/-- `methode(m, C)`: die erste Klasse entlang der Basisklassen, die `m` deklariert. -/
def method (P : Program) (c : CName) (m : MName) : Option Method :=
  (P.chain c).findSome? (fun k => k.methods.find? (fun mt => mt.name == m))

/-- `C <: D` -/
def sub (P : Program) (c d : CName) : Bool := (P.chain c).any (fun k => k.name == d)

/-- Die Destruktoren von der Klasse aufwärts (V-14). -/
def dtors (P : Program) (c : CName) : List Block := (P.chain c).filterMap ClassDecl.dtor

end Program

/-- Untertypen: `C <: D` überträgt sich auf `own`, `shared`, `weak`, `ref` und `mut`. -/
def Program.subTy (P : Program) : Ty → Ty → Bool
  | .int, .int => true
  | .own c, .own d => P.sub c d
  | .shared c, .shared d => P.sub c d
  | .weak c, .weak d => P.sub c d
  | .ref c, .ref d => P.sub c d
  | .mutb c, .mutb d => P.sub c d
  | _, _ => false

end FCres
