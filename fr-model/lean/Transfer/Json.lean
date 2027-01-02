import Lean.Data.Json
import Transfer.Judge

/-!
# Einlesen der Programme als JSON

`fr-model/transfer/to_json.py` schreibt Klassentabelle und Fragen. Ein Typ ist `[q, form, name?,
args…]`: `q` ist 1 für `T?`, `form` nennt den Konstruktor; eine Einschränkung ist ein Typ oder
einer der Texte `Transferable`, `Copyable`, `new()`.
-/

namespace Transfer.Json

open Lean (Json)

abbrev R := Except String

partial def ty (j : Json) : R (Ty Name) := do
  let a ← j.getArr?
  let q := (← (a.getD 0 .null).getNat?) = 1
  let form ← (a.getD 1 .null).getStr?
  let name : R Name := (a.getD 2 .null).getStr?
  let args (n : Nat) : R (List (Ty Name)) := (a.toList.drop n).mapM ty
  match form with
  | "param" => return .leaf q (← name)
  | "prim" => return .con q (.prim (← name)) []
  | "class" => return .con q (.cls (← name)) (← args 3)
  | "array" => return .con q (.arr (← (a.getD 2 .null).getNat?)) (← args 3)
  | "vector" => return .con q .vec (← args 2)
  | "tuple" => return .con q .tup (← args 2)
  | "shared" => return .con q .shared (← args 2)
  | "weak" => return .con q .weak (← args 2)
  | "func" => return .con q .func (← args 2)
  | _ => throw s!"Form {form}"

def bound (j : Json) : R Bound :=
  match j with
  | .str "Transferable" => pure .transferable
  | .str "Copyable" => pure .copyable
  | .str "new()" => pure .new
  | _ => return .ty (← ty j)

def arr (j : Json) (k : String) : R (List Json) := do return (← (← j.getObjVal? k).getArr?).toList

def param (owner : Name) (j : Json) : R Param := do
  return { owner, name := (← (← j.getObjVal? "name").getStr?), bounds := ← (← arr j "bounds").mapM bound }

def decl (j : Json) : R Decl := do
  let name ← (← j.getObjVal? "name").getStr?
  let kind ← match ← (← j.getObjVal? "kind").getStr? with
    | "class" => pure Kind.cls
    | "mixin" => pure Kind.mixin
    | "enum" => pure Kind.enum
    | k => throw s!"Art {k}"
  return { name, kind, params := ← (← arr j "params").mapM (param name), supers := ← (← arr j "supers").mapM ty,
           fields := ← (← arr j "fields").mapM ty, new := ← (← j.getObjVal? "new").getBool? }

/-- Eine Frage: Typ-Parameter der prüfenden Methode und der Typ. -/
abbrev Query := List Param × Ty Name

def parse (s : String) : R (Program × List Query) := do
  let j ← Lean.Json.parse s
  let P ← (← arr j "decls").mapM decl
  let qs ← (← arr j "queries").mapM fun q => do
    return (← (← arr q "params").mapM (param ""), ← ty (← q.getObjVal? "type"))
  return (P, qs)

end Transfer.Json
