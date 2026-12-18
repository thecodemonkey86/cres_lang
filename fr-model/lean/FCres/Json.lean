import Lean.Data.Json
import FCres.Syntax

/-!
# Einlesen des Syntaxbaums als JSON

`fr-model/fcres/to_json.py` schreibt den Syntaxbaum, den der Python-Parser liefert. Der Parser
ist nicht Gegenstand der Prüfung; geprüft werden Typregeln und Auswertung.
-/

namespace FCres.Json

open Lean (Json)

abbrev R := Except String

def str (j : Json) (k : String) : R String := do (← j.getObjVal? k).getStr?
def nat (j : Json) (k : String) : R Nat := do (← j.getObjVal? k).getNat?
def arr (j : Json) (k : String) : R (Array Json) := do (← j.getObjVal? k).getArr?

def kind (s : String) : R Kind :=
  match s with
  | "ro" => pure .ro
  | "mut" => pure .mut
  | _ => throw s!"Art {s}"

def ty (j : Json) : R Ty := do
  let k ← str j "k"
  match k with
  | "int" => pure .int
  | "own" => return .own (← str j "c")
  | "shared" => return .shared (← str j "c")
  | "weak" => return .weak (← str j "c")
  | "ref" => return .ref (← str j "c")
  | "mut" => return .mutb (← str j "c")
  | _ => throw s!"Typ {k}"

def place (j : Json) : R Place := do
  let a ← j.getArr?
  let names ← a.toList.mapM (fun x => x.getStr?)
  match names with
  | [] => throw "leerer Ort"
  | x :: fs => pure (fs.foldl Place.fld (.var x))

/-- Ein Ort `p.f`, getrennt in `p` und `f`. -/
def placeField (j : Json) : R (Place × FName) := do
  match ← place j with
  | .fld p f => pure (p, f)
  | .var _ => throw "Ort ohne Feld"

def binop (s : String) : R BinOp :=
  match s with
  | "+" => pure .add
  | "-" => pure .sub
  | "<" => pure .lt
  | _ => throw s!"Operator {s}"

mutual
partial def expr (j : Json) : R Expr := do
  let t ← str j "t"
  let ln ← nat j "ln"
  match t with
  | "num" => return .num ln (← (← j.getObjVal? "v").getInt?)
  | "copy" => return .copy ln (← place (← j.getObjVal? "p"))
  | "move" => return .move ln (← str j "x")
  | "new" => return .new ln (← str j "c") (← args (← arr j "args"))
  | "share" => return .share ln (← expr (← j.getObjVal? "e"))
  | "demote" => return .demote ln (← expr (← j.getObjVal? "e"))
  | "replace" =>
    let (p, f) ← placeField (← j.getObjVal? "p")
    return .replace ln p f (← expr (← j.getObjVal? "e"))
  | "call" => return .call ln (← place (← j.getObjVal? "p")) (← str j "m") (← args (← arr j "args"))
  | "bin" =>
    let op ← binop (← str j "op")
    let a ← expr (← j.getObjVal? "a")
    let b ← expr (← j.getObjVal? "b")
    return .bin ln op a b
  | _ => throw s!"Ausdruck {t}"

partial def arg (j : Json) : R Arg := do
  if (← str j "t") == "brw" then
    return .brw (← nat j "ln") (← kind (← str j "k")) (← place (← j.getObjVal? "p"))
  else return .val (← expr j)

partial def args (a : Array Json) : R Args := do
  return Args.ofList (← a.toList.mapM arg)
end

def tyVar (j : Json) : R (Ty × String) := do
  let a ← j.getArr?
  match a.toList with
  | [t, x] => return (← ty t, ← x.getStr?)
  | _ => throw "Paar erwartet"

mutual
partial def stmt (j : Json) : R Stmt := do
  let s ← str j "s"
  let ln ← nat j "ln"
  match s with
  | "decl" =>
    let t ← ty (← j.getObjVal? "ty")
    return .decl ln t (← str j "x") (← expr (← j.getObjVal? "e"))
  | "asgV" => return .asgV ln (← str j "x") (← expr (← j.getObjVal? "e"))
  | "asgF" =>
    let (p, f) ← placeField (← j.getObjVal? "p")
    return .asgF ln p f (← expr (← j.getObjVal? "e"))
  | "expr" => return .expr ln (← expr (← j.getObjVal? "e"))
  | "print" => return .print ln (← expr (← j.getObjVal? "e"))
  | "if" =>
    let p ← place (← j.getObjVal? "p")
    let a ← block (← arr j "a")
    return .ite ln p a (← block (← arr j "b"))
  | "while" => return .while ln (← place (← j.getObjVal? "p")) (← block (← arr j "body"))
  | "borrow" =>
    let x ← str j "x"
    let k ← kind (← str j "k")
    let p ← place (← j.getObjVal? "p")
    return .borrow ln x k p (← block (← arr j "body"))
  | "upgrade" =>
    let x ← str j "x"
    let p ← place (← j.getObjVal? "p")
    let a ← block (← arr j "a")
    return .upgrade ln x p a (← block (← arr j "b"))
  | "bcall" =>
    match ← expr (← j.getObjVal? "call") with
    | .call _ p m as => return .bcall ln (← str j "x") p m as (← block (← arr j "body"))
    | _ => throw "borrow ohne Aufruf"
  | "unpack" => return .unpack ln (← (← arr j "xs").toList.mapM tyVar) (← str j "y")
  | _ => throw s!"Anweisung {s}"

partial def block (a : Array Json) : R Block := do
  return Block.ofList (← a.toList.mapM stmt)
end

def ret (j : Json) : R Ret := do
  if (← str j "t") == "brw" then
    return .brw (← nat j "ln") (← kind (← str j "k")) (← place (← j.getObjVal? "p"))
  else return .val (← expr j)

def method (j : Json) : R Method := do
  return {
    name := ← str j "name"
    ret := ← ty (← j.getObjVal? "ret")
    params := ← (← arr j "params").toList.mapM tyVar
    mode := ← kind (← str j "mode")
    body := ← block (← arr j "body")
    retE := ← ret (← j.getObjVal? "ret_expr")
    ln := ← nat j "ln" }

def classDecl (j : Json) : R ClassDecl := do
  let base ← j.getObjVal? "base"
  let dtor ← j.getObjVal? "dtor"
  let base ← (if base.isNull then pure none else some <$> base.getStr?)
  let dtor ← (if dtor.isNull then pure none else do some <$> block (← dtor.getArr?))
  return {
    name := ← str j "name"
    base := base
    fields := (← (← arr j "fields").toList.mapM tyVar)
    methods := ← (← arr j "methods").toList.mapM method
    dtor := dtor
    ln := ← nat j "ln" }

def program (j : Json) : R Program := do
  return { classes := ← (← arr j "classes").toList.mapM classDecl, main := ← block (← arr j "main") }

def parse (s : String) : R Program := do
  program (← Lean.Json.parse s)

end FCres.Json
