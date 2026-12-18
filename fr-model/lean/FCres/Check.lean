import FCres.Typing

/-!
# FCres: ausführbare Typprüfung

`check P` prüft ein Programm nach den Regeln aus `Typing.lean` und meldet beim ersten Fehler
die Regel und die Zeile. Die Prämissen einer Regel werden in der Reihenfolge geprüft, in der
sie im Kalkül stehen. `check_sound` in `FCres/Proof/CheckSound.lean` zeigt
`check P = .ok () → WellTyped P`.
-/

namespace FCres

structure Err where
  rule : String
  ln : Nat
  msg : String
deriving Repr

abbrev Chk := Except Err

def fail {α} (rule : String) (ln : Nat) (msg : String) : Chk α := .error ⟨rule, ln, msg⟩

def need (b : Bool) (rule : String) (ln : Nat) (msg : String) : Chk Unit :=
  if b then pure () else fail rule ln msg

def Kind.str : Kind → String
  | .ro => "ro"
  | .mut => "mut"

def Ty.str : Ty → String
  | .int => "int"
  | .own c => "own " ++ c
  | .shared c => "shared " ++ c
  | .weak c => "weak " ++ c
  | .ref c => "ref " ++ c
  | .mutb c => "mut " ++ c

/-- `Γ ⊢ p : τ` -/
def plTy (P : Program) (Γ : Ctx) (ln : Nat) : Place → Chk Ty
  | .var x =>
    match Γ.get x with
    | some (τ, true) => pure τ
    | some (_, false) => fail "O-Var" ln s!"{x} ist verschoben"
    | none => fail "O-Var" ln s!"{x} ist unbekannt"
  | .fld p f => do
    let τ ← plTy P Γ ln p
    match objOf τ p with
    | none => fail "O-Feld" ln s!"{p.toString} ist kein Objektort"
    | some c =>
      match P.fieldTy c f with
      | none => fail "O-Feld" ln s!"{c} hat kein Feld {f}"
      | some S => pure S

/-- `obj(p) = C` mit der Regel, die den Objektort verlangt. -/
def objPl (P : Program) (Γ : Ctx) (ln : Nat) (rule : String) (p : Place) : Chk CName := do
  let τ ← plTy P Γ ln p
  match objOf τ p with
  | some c => pure c
  | none => fail rule ln s!"{p.toString} ist kein Objektort"

def needSub (P : Program) (S T : Ty) (rule : String) (ln : Nat) : Chk Unit :=
  need (P.subTy S T) rule ln s!"{S.str} passt nicht zu {T.str}"

def needAllowed (Γ : Ctx) (L : Loans) (k : Kind) (p : Place) (rule : String) (ln : Nat) :
    Chk Unit :=
  need (allowed Γ L k p) rule ln s!"Zugriff {k.str} auf {p.toString} widerspricht einem Loan"

def needWritable (Γ : Ctx) (p : Place) (rule : String) (ln : Nat) : Chk Unit :=
  need (writable Γ p) rule ln s!"{p.toString} ist nicht schreibbar"

mutual
def chkE (P : Program) (Γ : Ctx) (L : Loans) : Expr → Chk (Ty × Ctx)
  | .num _ _ => pure (.int, Γ)
  | .copy ln p => do
    let S ← plTy P Γ ln p
    need S.copyable "R-5.2" ln s!"copy von {S.str}"
    needAllowed Γ L .ro p "R-5.2" ln
    pure (S, Γ)
  | .move ln x => do
    match Γ.get x with
    | some (S, true) =>
      need S.movable "R-5.3" ln s!"move von {S.str}"
      needAllowed Γ L .mut (.var x) "R-5.3" ln
      pure (S, Γ.set x (S, false))
    | some (_, false) => fail "R-5.3" ln s!"{x} ist verschoben"
    | none => fail "R-5.3" ln s!"{x} ist unbekannt"
  | .new ln c as => do
    need (P.cls c).isSome "R-5.4" ln s!"Klasse {c} ist unbekannt"
    let (Γ', _) ← chkArgs P Γ L as ((P.fields c).map Prod.fst) "R-5.4" ln
    pure (.own c, Γ')
  | .share ln e => do
    let (S, Γ') ← chkE P Γ L e
    match S with
    | .own c => pure (.shared c, Γ')
    | _ => fail "R-5.5" ln s!"share von {S.str}"
  | .demote ln e => do
    let (S, Γ') ← chkE P Γ L e
    match S with
    | .shared c => pure (.weak c, Γ')
    | _ => fail "R-5.6" ln s!"demote von {S.str}"
  | .replace ln p f e => do
    let (S', Γ') ← chkE P Γ L e
    let S ← plTy P Γ' ln (.fld p f)
    needSub P S' S "R-5.7" ln
    needWritable Γ' (.fld p f) "R-5.7" ln
    needAllowed Γ' L .mut (.fld p f) "R-5.7" ln
    pure (S, Γ')
  | .call ln p m as => do
    let c ← objPl P Γ ln "R-5.10" p
    match P.method c m with
    | none => fail "R-5.10" ln s!"{c} hat keine Methode {m}"
    | some mt =>
      need mt.ret.storage "R-5.24" ln s!"{m} liefert einen Borrow"
      needAllowed Γ L mt.mode p "R-5.10" ln
      if mt.mode = .mut then needWritable Γ p "R-5.10" ln
      let (Γ', _) ← chkArgs P Γ (L ++ [(mt.mode, p)]) as (mt.params.map Prod.fst) "R-5.10" ln
      pure (mt.ret, Γ')
  | .bin ln _ a b => do
    let (S₁, Γ₁) ← chkE P Γ L a
    need (S₁ == .int) "R-5.1" ln s!"{S₁.str} statt int"
    let (S₂, Γ₂) ← chkE P Γ₁ L b
    need (S₂ == .int) "R-5.1" ln s!"{S₂.str} statt int"
    pure (.int, Γ₂)

/-- Argumente gegen Parametertypen; `rule` ist die Regel des Aufrufs (für die Anzahl). -/
def chkArgs (P : Program) (Γ : Ctx) (L : Loans) :
    Args → List Ty → String → Nat → Chk (Ctx × Loans)
  | .nil, [], _, _ => pure (Γ, L)
  | .cons (.val e) as, T :: Ts, rule, ln => do
    let (S, Γ₁) ← chkE P Γ L e
    needSub P S T rule ln
    chkArgs P Γ₁ L as Ts rule ln
  | .cons (.brw ln' k p) as, T :: Ts, rule, ln => do
    -- erst die Art des Borrows gegen den Parameter, wie das Modell
    need ((brw k "").brwKind.map Prod.fst == T.brwKind.map Prod.fst) rule ln
      s!"Parameter verlangt {T.str}"
    let c ← objPl P Γ ln' "R-5.9" p
    needAllowed Γ L k p "R-5.9" ln'
    if k = .mut then needWritable Γ p "R-5.9" ln'
    needSub P (brw k c) T rule ln
    chkArgs P Γ (L ++ [(k, p)]) as Ts rule ln
  | _, _, rule, ln => fail rule ln "falsche Zahl von Argumenten"
end

/-- Der Ausdruck als Zuweisungsziel: der Typ einer `int`-Bedingung. -/
def condTy (P : Program) (Γ : Ctx) (L : Loans) (rule : String) (ln : Nat) (p : Place) :
    Chk Unit := do
  let S ← plTy P Γ ln p
  need (S == .int) rule ln s!"Bedingung vom Typ {S.str}"
  needAllowed Γ L .ro p rule ln

def unpackSubOk (P : Program) (c : CName) (xs : List (Ty × Var)) : Bool :=
  ((P.fields c).zip xs).all (fun e => P.subTy e.1.1 e.2.1)

mutual
def chkS (P : Program) (Γ : Ctx) (L : Loans) : Stmt → Chk Ctx
  | .decl ln t x e => do
    need t.storage "R-5.22" ln "kein Speichertyp"
    need (P.known t) "R-5.22" ln s!"unbekannte Klasse in {t.str}"
    need (Γ.fresh x) "R-5.11" ln s!"{x} ist schon deklariert"
    let (S, Γ') ← chkE P Γ L e
    needSub P S t "R-5.11" ln
    pure ((x, t, true) :: Γ')
  | .asgV ln x e => do
    match Γ.get x with
    | none => fail "O-Var" ln s!"{x} ist unbekannt"
    | some (t, _) =>
      need t.storage "R-5.12" ln s!"{x} hat keinen Speichertyp"
      let (S, Γ') ← chkE P Γ L e
      needSub P S t "R-5.12" ln
      needAllowed Γ L .mut (.var x) "R-5.12" ln
      pure (Γ'.set x (t, true))
  | .asgF ln p f e => do
    let (_, Γ') ← chkE P Γ L (.replace ln p f e)
    pure Γ'
  | .expr _ e => do
    let (_, Γ') ← chkE P Γ L e
    pure Γ'
  | .print ln e => do
    let (S, Γ') ← chkE P Γ L e
    need (S == .int) "R-5.1" ln s!"print von {S.str}"
    pure Γ'
  | .ite ln p s₁ s₂ => do
    condTy P Γ L "R-5.15" ln p
    let Γ₁ ← chkB P Γ L s₁
    let Γ₂ ← chkB P Γ L s₂
    pure (Γ.join Γ₁ Γ₂)
  | .while ln p s => do
    condTy P Γ L "R-5.16" ln p
    let Γ₁ ← chkB P Γ L s
    need (Γ.covers Γ₁) "R-5.16" ln "der Rumpf lässt eine Variable verschoben zurück"
    pure Γ
  | .borrow ln x k p s => do
    let c ← objPl P Γ ln "R-5.17" p
    needAllowed Γ L k p "R-5.17" ln
    if k = .mut then needWritable Γ p "R-5.17" ln
    need (Γ.fresh x) "R-5.17" ln s!"{x} ist schon deklariert"
    let Γ' ← chkB P ((x, brw k c, true) :: Γ) (L ++ [(k, p)]) s
    pure (Γ.restrict Γ')
  | .upgrade ln x p s₁ s₂ => do
    let S ← plTy P Γ ln p
    match S with
    | .weak c =>
      needAllowed Γ L .ro p "R-5.18" ln
      need (Γ.fresh x) "R-5.18" ln s!"{x} ist schon deklariert"
      let Γ₁ ← chkB P ((x, .shared c, true) :: Γ) L s₁
      let Γ₂ ← chkB P Γ L s₂
      pure (Γ.join Γ₁ Γ₂)
    | _ => fail "R-5.18" ln s!"upgrade von {S.str}"
  | .bcall ln x p m as s => do
    let c ← objPl P Γ ln "R-5.10" p
    match P.method c m with
    | none => fail "R-5.10" ln s!"{c} hat keine Methode {m}"
    | some mt =>
      match mt.ret.brwKind with
      | none => fail "R-5.24" ln s!"{m} liefert keinen Borrow"
      | some (k, c') =>
        needAllowed Γ L mt.mode p "R-5.10" ln
        if mt.mode = .mut then needWritable Γ p "R-5.10" ln
        let (Γ', _) ← chkArgs P Γ (L ++ [(mt.mode, p)]) as (mt.params.map Prod.fst) "R-5.10" ln
        need (Γ'.fresh x) "R-5.24" ln s!"{x} ist schon deklariert"
        let Γ'' ← chkB P ((x, brw k c', true) :: Γ') (L ++ [(mt.mode, p)]) s
        pure (Γ'.restrict Γ'')
  | .unpack ln xs y => do
    match Γ.get y with
    | some (.own c, true) =>
      needAllowed Γ L .mut (.var y) "R-5.25" ln
      need (P.dtors c).isEmpty "R-5.25" ln s!"{c} hat einen Destruktor"
      need ((P.fields c).length == xs.length) "R-5.25" ln "falsche Zahl von Variablen"
      need (xs.all (fun e => P.known e.1)) "R-5.22" ln "unbekannte Klasse"
      need (unpackSubOk P c xs) "R-5.25" ln "Feldtyp passt nicht"
      need (xs.all (fun e => e.1.storage && Γ.fresh e.2)) "R-5.25" ln "Variable schon deklariert"
      need (xs.map Prod.snd).Nodup "R-5.25" ln "Variablen nicht verschieden"
      pure (unpackCtx xs ++ Γ.set y (.own c, false))
    | some (_, false) => fail "O-Var" ln s!"{y} ist verschoben"
    | some (S, true) => fail "R-5.25" ln s!"Zerlegen von {S.str}"
    | none => fail "O-Var" ln s!"{y} ist unbekannt"

def chkB (P : Program) (Γ : Ctx) (L : Loans) : Block → Chk Ctx
  | .nil => pure Γ
  | .cons s ss => do
    let Γ₁ ← chkS P Γ L s
    chkB P Γ₁ L ss
end

def chkMethod (P : Program) (c : CName) (mt : Method) : Chk Unit := do
  need (decide mt.namesOk) "R-5.20" mt.ln "Parameternamen nicht verschieden"
  let Γ₁ ← chkB P (mt.ctx0 c) [] mt.body
  match mt.retE with
  | .val e =>
    need mt.ret.storage "R-5.23" mt.ln "Borrow-Methode ohne return &κ"
    let (S, _) ← chkE P Γ₁ [] e
    needSub P S mt.ret "R-5.20" mt.ln
  | .brw ln k q =>
    match mt.ret.brwKind with
    | none => fail "R-5.23" ln "return &κ nur in einer Borrow-Methode"
    | some (k', c') =>
      need (k == k') "R-5.23" ln "Borrow-Art passt nicht zum Ergebnis"
      need (q.root == thisVar) "R-5.23" ln "Borrow nicht von this"
      let c'' ← objPl P Γ₁ ln "R-5.23" q
      need (P.sub c'' c') "R-5.23" ln s!"{c''} ist keine Unterklasse von {c'}"
      need (k != .mut || mt.mode == .mut) "R-5.23" ln "&mut aus einer ro-Methode"

/-- Das erste Element, für das `p` nicht gilt, führt zum Fehler. -/
def needAll {α} (xs : List α) (p : α → Bool) (rule : String) (ln : α → Nat)
    (msg : α → String) : Chk Unit :=
  match xs.find? (fun a => !p a) with
  | none => pure ()
  | some a => fail rule (ln a) (msg a)

/-- Felder und Signaturen einer Klasse (Teil der wohlgeformten Klassentabelle). -/
def chkClassTable (P : Program) (k : ClassDecl) : Chk Unit := do
  need ((P.fields k.name).map Prod.snd).Nodup "R-5.22" k.ln s!"doppeltes Feld in {k.name}"
  need (k.fields.all (fun e => e.1.storage && P.known e.1)) "R-5.22" k.ln
    s!"Feld von {k.name} ohne Speichertyp oder mit unbekannter Klasse"
  need (k.methods.map Method.name).Nodup "R-5.22" k.ln s!"Methode in {k.name} doppelt"
  needAll k.methods (fun mt => P.known mt.ret && mt.params.all (fun e => P.known e.1))
    "R-5.22" Method.ln (fun mt => s!"unbekannte Klasse in der Signatur von {mt.name}")

/-- Die wohlgeformte Klassentabelle (Abschnitt 3.1, F-15). -/
def chkTable (P : Program) : Chk Unit := do
  need (P.classes.map ClassDecl.name).Nodup "R-5.22" 0 "Klassennamen nicht verschieden"
  needAll P.classes (fun k => match k.base with | none => true | some d => (P.cls d).isSome)
    "R-5.22" ClassDecl.ln (fun k => s!"unbekannte Basisklasse bei {k.name}")
  needAll P.classes (fun k => P.rootN P.classes.length k.name)
    "R-5.22" ClassDecl.ln (fun k => s!"zyklische Vererbung bei {k.name}")
  for k in P.classes do
    chkClassTable P k

def chkClass (P : Program) (k : ClassDecl) : Chk Unit := do
  for mt in k.methods do
    match k.base with
    | none => pure ()
    | some d =>
      match P.method d mt.name with
      | none => pure ()
      | some mt' => need (mt.sig == mt'.sig) "R-5.22" mt.ln s!"{mt.name} ändert die Signatur"
    chkMethod P k.name mt
  match k.dtor with
  | none => pure ()
  | some s => do let _ ← chkB P [(thisVar, .mutb k.name, true)] [] s

def check (P : Program) : Chk Unit := do
  chkTable P
  for k in P.classes do
    chkClass P k
  let _ ← chkB P [] [] P.main

end FCres
