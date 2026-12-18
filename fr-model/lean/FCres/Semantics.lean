import FCres.Syntax

/-!
# FCres: Auswertung (Kalkül, Abschnitt 5)

Die Big-Step-Regeln aus Abschnitt 5.4 als Interpreter mit Treibstoff (Amin und Rompf,
POPL 2017). Jede Funktion bekommt den Treibstoff `n` und ruft sich selbst mit `n - 1` auf; ist
er verbraucht, ist der Ausgang `oof`. Die vier Ausgänge:

* `ok`: ein Ergebnis;
* `bErr`: `⚡`, ein Sperrkonflikt (`BorrowError`, V-1); er bricht die Auswertung ab;
* `stuck`: ein Fehlerzustand nach Abschnitt 5.1, mit Grund: Zugriff auf eine Adresse mit
  `H(ℓ) = †`, Freigabe einer solchen Adresse, Lesen eines Ortes mit Wert `⊥`; dazu alles, wofür
  keine Regel passt (unbekannte Variable, fehlendes Feld, falscher Wert);
* `oof`: der Treibstoff ist verbraucht.

Der Rahmenstapel steckt in der Rekursion: Ein Aufruf wertet den Rumpf in einem neuen Rahmen aus
und kehrt danach zum Rahmen des Aufrufers zurück.
-/

namespace FCres

abbrev Loc := Nat

/-- `v ::= n | own ℓ | sh ℓ | wk ℓ | ref ℓ | ⊥` -/
inductive Val where
  | int (n : Int)
  | own (l : Loc)
  | sh (l : Loc)
  | wk (l : Loc)
  | ref (l : Loc)
  | bot
deriving DecidableEq, Repr, Inhabited

/-- `β ∈ {frei, lesend(n), schreibend}` -/
inductive Lock where
  | free
  | reading (n : Nat)
  | writing
deriving DecidableEq, Repr, Inhabited

/-- `k = ⟨rc, β⟩` bei `shared`-Objekten. -/
structure ShSt where
  rc : Nat
  lk : Lock
deriving DecidableEq, Repr, Inhabited

/-- `H(ℓ) = ⟨C, F, k⟩` oder `†`; `k = none` ist `–`. -/
inductive Cell where
  | live (c : CName) (fs : List (FName × Val)) (k : Option ShSt)
  | dead
deriving DecidableEq, Repr, Inhabited

abbrev Env := List (Var × Val)

def Env.get (E : Env) (x : Var) : Option Val := (E.find? (fun e => e.1 == x)).map Prod.snd

def Env.set (E : Env) (x : Var) (v : Val) : Env :=
  if E.any (fun e => e.1 == x) then E.map (fun e => if e.1 == x then (x, v) else e)
  else (x, v) :: E

structure St where
  heap : Array Cell
  out : Array Int

def St.init : St := ⟨#[], #[]⟩

def St.cell (s : St) (l : Loc) : Option Cell := s.heap[l]?

def St.setCell (s : St) (l : Loc) (c : Cell) : St := { s with heap := s.heap.set! l c }

inductive Out (α : Type) where
  | ok (a : α)
  | bErr
  | stuck (why : String)
  | oof
deriving Repr, Inhabited

def Out.bind {α β} : Out α → (α → Out β) → Out β
  | .ok a, f => f a
  | .bErr, _ => .bErr
  | .stuck w, _ => .stuck w
  | .oof, _ => .oof

instance : Monad Out where
  pure := .ok
  bind := Out.bind

def stuck {α} (why : String) : Out α := .stuck why

/-! ## Zugriffe auf Heap, Rahmen und Orte (Abschnitt 5.2) -/

/-- Ein lebendes Objekt; `†` und unbekannte Adressen sind Fehlerzustände. -/
def liveCell (s : St) (l : Loc) : Out (CName × List (FName × Val) × Option ShSt) :=
  match s.cell l with
  | some (.live c fs k) => .ok (c, fs, k)
  | some .dead => stuck s!"Zugriff auf † ({l})"
  | none => stuck s!"unbekannte Adresse {l}"

def fieldVal (fs : List (FName × Val)) (f : FName) : Out Val :=
  match fs.find? (fun e => e.1 == f) with
  | some (_, v) => .ok v
  | none => stuck s!"kein Feld {f}"

def setField (fs : List (FName × Val)) (f : FName) (v : Val) : List (FName × Val) :=
  fs.map (fun e => if e.1 == f then (f, v) else e)

def envVal (E : Env) (x : Var) : Out Val :=
  match E.get x with
  | some v => .ok v
  | none => stuck s!"unbekannte Variable {x}"

/-- Eine Adresse, die auf ein lebendes Objekt zeigen muss. -/
def liveLoc (s : St) (l : Loc) : Out Loc :=
  match s.cell l with
  | some (.live _ _ _) => .ok l
  | some .dead => stuck s!"Zugriff auf † ({l})"
  | none => stuck s!"unbekannte Adresse {l}"

/-- `ziel(p)` -/
def target (s : St) (E : Env) : Place → Out Loc
  | .var x => do
    match ← envVal E x with
    | .own l => liveLoc s l
    | .sh l => liveLoc s l
    | .ref l => liveLoc s l
    | .bot => stuck s!"{x} ist ⊥"
    | _ => stuck s!"{x} zeigt auf kein Objekt"
  | .fld p f => do
    let l ← target s E p
    let (_, fs, _) ← liveCell s l
    match ← fieldVal fs f with
    | .own l' => liveLoc s l'
    | .bot => stuck s!"{(Place.fld p f).toString} ist ⊥"
    | _ => stuck s!"{(Place.fld p f).toString} ist kein own-Feld"

/-- `wert(p)`; das Lesen von `⊥` ist ein Fehlerzustand. -/
def value (s : St) (E : Env) : Place → Out Val
  | .var x => do
    match ← envVal E x with
    | .bot => stuck s!"{x} ist ⊥"
    | v => .ok v
  | .fld p f => do
    let l ← target s E p
    let (_, fs, _) ← liveCell s l
    match ← fieldVal fs f with
    | .bot => stuck s!"{(Place.fld p f).toString} ist ⊥"
    | v => .ok v

/-- Die Adresse der `shared`-Wurzel von `p`, falls es eine gibt. -/
def sharedRoot (E : Env) (p : Place) : Option Loc :=
  match E.get p.root with
  | some (.sh l) => some l
  | _ => none

def lockOk : Kind → Lock → Bool
  | .ro, .writing => false
  | .ro, _ => true
  | .mut, .free => true
  | .mut, _ => false

/-- Prüfung über `shared`-Wurzeln: `ro` verlangt `β ≠ schreibend`, `mut` verlangt `β = frei`. -/
def checkAccess (s : St) (E : Env) (p : Place) (k : Kind) : Out Unit :=
  match sharedRoot E p with
  | none => .ok ()
  | some l => do
    let (_, _, sk) ← liveCell s l
    match sk with
    | some ⟨_, b⟩ => if lockOk k b then .ok () else .bErr
    | none => stuck s!"{l} ist kein shared-Objekt"

def Lock.acquire : Kind → Lock → Lock
  | .ro, .reading n => .reading (n + 1)
  | .ro, _ => .reading 1
  | .mut, _ => .writing

def Lock.release : Kind → Lock → Option Lock
  | .ro, .reading 1 => some .free
  | .ro, .reading (n + 2) => some (.reading (n + 1))
  | .mut, .writing => some .free
  | _, _ => none

/-- Eine Sperre: Adresse und Art, damit `freigabe` sie aufheben kann. -/
abbrev Held := Loc × Kind

/-- `sperre(p, κ)`: nach der Prüfung `β` setzen; bei anderen Wurzeln nichts. -/
def lockPl (s : St) (E : Env) (p : Place) (k : Kind) : Out (St × List Held) :=
  match sharedRoot E p with
  | none => .ok (s, [])
  | some l => do
    let (c, fs, sk) ← liveCell s l
    match sk with
    | some ⟨rc, b⟩ =>
      if lockOk k b then .ok (s.setCell l (.live c fs (some ⟨rc, b.acquire k⟩)), [(l, k)])
      else .bErr
    | none => stuck s!"{l} ist kein shared-Objekt"

/-- `freigabe`: eine Sperre aufheben. -/
def unlock1 (s : St) (h : Held) : Out St := do
  let (c, fs, sk) ← liveCell s h.1
  match sk with
  | some ⟨rc, b⟩ =>
    match b.release h.2 with
    | some b' => .ok (s.setCell h.1 (.live c fs (some ⟨rc, b'⟩)))
    | none => stuck s!"Sperre von {h.1} passt nicht"
  | none => stuck s!"{h.1} ist kein shared-Objekt"

/-- Sperren in umgekehrter Reihenfolge aufheben. -/
def unlockAll (s : St) : List Held → Out St
  | [] => .ok s
  | h :: hs => do
    let s' ← unlockAll s hs
    unlock1 s' h

/-- Lesen einer Bedingung oder eines `weak`-Ortes: Pfade durch ein `shared`-Objekt prüfen den
Sperrzustand. -/
def readPl (s : St) (E : Env) (p : Place) : Out Val := do
  if p.isVar then pure () else checkAccess s E p .ro
  value s E p

def binop : BinOp → Int → Int → Int
  | .add, a, b => a + b
  | .sub, a, b => a - b
  | .lt, a, b => if a < b then 1 else 0

/-- Die Variablen eines Rahmens am Ende eines Aufrufs, in umgekehrter Reihenfolge:
erst die Lokalen des Rumpfs, dann die Parameter, zuletzt `this`. -/
def frameVars (mt : Method) : List Var :=
  (thisVar :: mt.params.map Prod.snd ++ mt.body.decls).reverse

/-! ## Auswertung -/

section
variable (P : Program)

mutual
/-- `drop(v)` (Abschnitt 5.3) -/
def drop : Nat → St → Val → Out St
  | 0, _, _ => .oof
  | n + 1, s, .own l => do
    let (c, _, k) ← liveCell s l
    match k with
    | none => destroy n s l c
    | some _ => stuck s!"own auf das shared-Objekt {l}"
  | n + 1, s, .sh l => do
    let (c, fs, k) ← liveCell s l
    match k with
    | some ⟨rc + 1, b⟩ =>
      let s' := s.setCell l (.live c fs (some ⟨rc, b⟩))
      if rc = 0 then destroy n s' l c else .ok s'
    | _ => stuck s!"Zähler von {l} ist 0"
  | _ + 1, s, _ => .ok s

/-- Destruktoren von der Klasse aufwärts mit `this = ref ℓ`, dann die Felder in umgekehrter
Reihenfolge, dann `H(ℓ) := †` (V-7, V-14). -/
def destroy : Nat → St → Loc → CName → Out St
  | 0, _, _, _ => .oof
  | n + 1, s, l, c => do
    let s₁ ← runDtors n s l (P.dtors c)
    let (_, fs, _) ← liveCell s₁ l
    let s₂ ← dropAll n s₁ (fs.map Prod.snd).reverse
    let _ ← liveCell s₂ l
    .ok (s₂.setCell l .dead)

def runDtors : Nat → St → Loc → List Block → Out St
  | 0, _, _, _ => .oof
  | _ + 1, s, _, [] => .ok s
  | n + 1, s, l, b :: bs => do
    let (s₁, _) ← evalB n s [(thisVar, .ref l)] b
    runDtors n s₁ l bs

def dropAll : Nat → St → List Val → Out St
  | 0, _, _ => .oof
  | _ + 1, s, [] => .ok s
  | n + 1, s, v :: vs => do
    let s₁ ← drop n s v
    dropAll n s₁ vs

/-- Variablen am Blockende freigeben; danach sind sie `⊥`. -/
def dropVars : Nat → St → Env → List Var → Out (St × Env)
  | 0, _, _, _ => .oof
  | _ + 1, s, E, [] => .ok (s, E)
  | n + 1, s, E, x :: xs => do
    let s₁ ← drop n s ((E.get x).getD .bot)
    dropVars n s₁ (E.set x .bot) xs

/-- `H, E ⊢ e ⇓ v ⊣ H', E'` -/
def evalE : Nat → St → Env → Expr → Out (Val × St × Env)
  | 0, _, _, _ => .oof
  | _ + 1, s, E, .num _ k => .ok (.int k, s, E)
  | _ + 1, s, E, .copy _ p => do
    if p.isVar then pure () else checkAccess s E p .ro
    let v ← value s E p
    match v with
    | .sh l =>
      let (c, fs, k) ← liveCell s l
      match k with
      | some ⟨rc, b⟩ => .ok (v, s.setCell l (.live c fs (some ⟨rc + 1, b⟩)), E)
      | none => stuck s!"{l} ist kein shared-Objekt"
    | _ => .ok (v, s, E)
  | _ + 1, s, E, .move _ x => do
    match ← envVal E x with
    | .bot => stuck s!"{x} ist ⊥"
    | v => .ok (v, s, E.set x .bot)
  | n + 1, s, E, .new _ c as => do
    let (vs, s₁, E₁, _) ← evalArgs n s E as
    let fns := (P.fields c).map Prod.snd
    if fns.length = vs.length then
      .ok (.own s₁.heap.size, { s₁ with heap := s₁.heap.push (.live c (fns.zip vs) none) }, E₁)
    else stuck s!"new {c}: falsche Zahl von Werten"
  | n + 1, s, E, .share _ e => do
    let (v, s₁, E₁) ← evalE n s E e
    match v with
    | .own l =>
      let (c, fs, k) ← liveCell s₁ l
      match k with
      | none => .ok (.sh l, s₁.setCell l (.live c fs (some ⟨1, .free⟩)), E₁)
      | some _ => stuck s!"share eines shared-Objekts {l}"
    | _ => stuck "share ohne own-Wert"
  | n + 1, s, E, .demote _ e => do
    let (v, s₁, E₁) ← evalE n s E e
    match v with
    | .sh l =>
      let s₂ ← drop n s₁ (.sh l)
      .ok (.wk l, s₂, E₁)
    | _ => stuck "demote ohne shared-Wert"
  | n + 1, s, E, .replace _ p f e => do
    let (v, s₁, E₁) ← evalE n s E e
    checkAccess s₁ E₁ (.fld p f) .mut
    let l ← target s₁ E₁ p
    let (c, fs, k) ← liveCell s₁ l
    let old ← fieldVal fs f
    .ok (old, s₁.setCell l (.live c (setField fs f v) k), E₁)
  | n + 1, s, E, .call _ p m as => do
    let (v, s₁, E₁, h₀, hs) ← evalCall n s E p m as
    let s₂ ← unlockAll s₁ (h₀ ++ hs)
    .ok (v, s₂, E₁)
  | n + 1, s, E, .bin _ op a b => do
    let (va, s₁, E₁) ← evalE n s E a
    let (vb, s₂, E₂) ← evalE n s₁ E₁ b
    match va, vb with
    | .int x, .int y => .ok (.int (binop op x y), s₂, E₂)
    | _, _ => stuck "Operator ohne int"

/-- Argumente von links nach rechts: Ausdrücke zu Werten, `&κ q` nach `sperre(q, κ)` zu
`ref ziel(q)`. Liefert die Sperren in der Reihenfolge, in der sie gesetzt wurden. -/
def evalArgs : Nat → St → Env → Args → Out (List Val × St × Env × List Held)
  | 0, _, _, _ => .oof
  | _ + 1, s, E, .nil => .ok ([], s, E, [])
  | n + 1, s, E, .cons (.val e) as => do
    let (v, s₁, E₁) ← evalE n s E e
    let (vs, s₂, E₂, hs) ← evalArgs n s₁ E₁ as
    .ok (v :: vs, s₂, E₂, hs)
  | n + 1, s, E, .cons (.brw _ k q) as => do
    let (s₁, h) ← lockPl s E q k
    let l ← target s₁ E q
    let (vs, s₂, E₂, hs) ← evalArgs n s₁ E as
    .ok (.ref l :: vs, s₂, E₂, h ++ hs)

/-- E-Aufruf ohne das Aufheben der Sperren: `ℓ = ziel(p)`, Methode nach der Klasse von `H(ℓ)`,
`sperre(p, μ)`, Argumente, neuer Rahmen, Rumpf, `return`, die Variablen des Rahmens in
umgekehrter Reihenfolge freigeben. Die Sperren gibt der Aufrufer frei, bei
`borrow x = p.m(b̄)` die des Empfängers erst am Ende des Blocks. -/
def evalCall : Nat → St → Env → Place → MName → Args →
    Out (Val × St × Env × List Held × List Held)
  | 0, _, _, _, _, _ => .oof
  | n + 1, s, E, p, m, as => do
    let l ← target s E p
    let (c, _, _) ← liveCell s l
    match P.method c m with
    | none => stuck s!"{c} hat keine Methode {m}"
    | some mt =>
      let (s₁, h₀) ← lockPl s E p mt.mode
      let (vs, s₂, E₁, hs) ← evalArgs n s₁ E as
      if mt.params.length = vs.length then
        let F : Env := (thisVar, .ref l) :: (mt.params.map Prod.snd).zip vs
        let (s₃, F₁) ← evalSeq n s₂ F mt.body
        let (v, s₄, F₂) ← evalRet n s₃ F₁ mt.retE
        let (s₅, _) ← dropVars n s₄ F₂ (frameVars mt)
        .ok (v, s₅, E₁, h₀, hs)
      else stuck s!"{m}: falsche Zahl von Argumenten"

/-- `return e;` oder `return &κ q;` (zu `ref ziel(q)`) -/
def evalRet : Nat → St → Env → Ret → Out (Val × St × Env)
  | 0, _, _, _ => .oof
  | n + 1, s, E, .val e => evalE n s E e
  | _ + 1, s, E, .brw _ _ q => do
    let l ← target s E q
    .ok (.ref l, s, E)

/-- `H, E ⊢ s ⇓ H', E'` -/
def evalS : Nat → St → Env → Stmt → Out (St × Env)
  | 0, _, _, _ => .oof
  | n + 1, s, E, .decl _ _ x e => do
    let (v, s₁, E₁) ← evalE n s E e
    .ok (s₁, E₁.set x v)
  | n + 1, s, E, .asgV _ x e => do
    let (v, s₁, E₁) ← evalE n s E e
    let old ← envVal E₁ x
    let s₂ ← drop n s₁ old
    .ok (s₂, E₁.set x v)
  | n + 1, s, E, .asgF ln p f e => do
    let (old, s₁, E₁) ← evalE n s E (.replace ln p f e)
    let s₂ ← drop n s₁ old
    .ok (s₂, E₁)
  | n + 1, s, E, .expr _ e => do
    let (v, s₁, E₁) ← evalE n s E e
    let s₂ ← drop n s₁ v
    .ok (s₂, E₁)
  | n + 1, s, E, .print _ e => do
    let (v, s₁, E₁) ← evalE n s E e
    match v with
    | .int k => .ok ({ s₁ with out := s₁.out.push k }, E₁)
    | _ => stuck "print ohne int"
  | n + 1, s, E, .ite _ p s₁ s₂ => do
    match ← readPl s E p with
    | .int k => if k ≠ 0 then evalB n s E s₁ else evalB n s E s₂
    | _ => stuck "Bedingung ohne int"
  | n + 1, s, E, .while ln p b => do
    match ← readPl s E p with
    | .int k =>
      if k ≠ 0 then do
        let (s₁, E₁) ← evalB n s E b
        evalS n s₁ E₁ (.while ln p b)
      else .ok (s, E)
    | _ => stuck "Bedingung ohne int"
  | n + 1, s, E, .borrow _ x k p b => do
    let (s₁, hs) ← lockPl s E p k
    let l ← target s₁ E p
    let (s₂, E₂) ← evalB n s₁ (E.set x (.ref l)) b
    let s₃ ← unlockAll s₂ hs
    .ok (s₃, E₂)
  | n + 1, s, E, .upgrade _ x p b₁ b₂ => do
    match ← readPl s E p with
    | .wk l =>
      match s.cell l with
      | some (.live c fs (some ⟨rc, b⟩)) =>
        if rc > 0 then do
          let s₁ := s.setCell l (.live c fs (some ⟨rc + 1, b⟩))
          let (s₂, E₂) ← evalB n s₁ (E.set x (.sh l)) b₁
          let (s₃, E₃) ← dropVars n s₂ E₂ [x]
          .ok (s₃, E₃)
        else evalB n s E b₂
      | some .dead => evalB n s E b₂
      | _ => stuck s!"upgrade auf {l} ohne shared-Objekt"
    | _ => stuck "upgrade ohne weak-Wert"
  | n + 1, s, E, .bcall _ x p m as b => do
    let (v, s₁, E₁, h₀, hs) ← evalCall n s E p m as
    match v with
    | .ref l =>
      -- die Sperren der Argumente enden mit dem Aufruf, die des Empfängers mit dem Block
      let s₂ ← unlockAll s₁ hs
      let (s₃, E₃) ← evalB n s₂ (E₁.set x (.ref l)) b
      let s₄ ← unlockAll s₃ h₀
      .ok (s₄, E₃)
    | _ => stuck "borrow x = p.m(…) ohne Borrow-Ergebnis"
  | n + 1, s, E, .unpack _ xs y => do
    match ← envVal E y with
    | .own l =>
      let (c, _, k) ← liveCell s l
      match k with
      | none =>
        -- F-14 (Freigabe bis C): Hält `y` ein Objekt einer Unterklasse von C, laufen erst die
        -- Destruktoren seiner Klasse aufwärts (C und seine Basisklassen haben keinen), dann
        -- werden die Felder hinter denen von C rückwärts freigegeben; die Felder von C gehen
        -- an x̄, und `H(ℓ) := †`.
        let s₁ ← runDtors n s l (P.dtors c)
        let (_, fs, _) ← liveCell s₁ l
        if xs.length ≤ fs.length then
          let s₂ ← dropAll n s₁ ((fs.drop xs.length).map Prod.snd).reverse
          let (_, fs₂, _) ← liveCell s₂ l
          let E₁ := (xs.zip fs₂).foldl (fun E' e => E'.set e.1.2 e.2.2) E
          .ok (s₂.setCell l .dead, E₁.set y .bot)
        else stuck "Zerlegen: falsche Zahl von Variablen"
      | some _ => stuck s!"Zerlegen des shared-Objekts {l}"
    | _ => stuck s!"{y} ist kein own-Wert"

/-- Anweisungen nacheinander, ohne Freigabe am Ende. -/
def evalSeq : Nat → St → Env → Block → Out (St × Env)
  | 0, _, _, _ => .oof
  | _ + 1, s, E, .nil => .ok (s, E)
  | n + 1, s, E, .cons st ss => do
    let (s₁, E₁) ← evalS n s E st
    evalSeq n s₁ E₁ ss

/-- E-Block: am Ende die im Block deklarierten Variablen in umgekehrter Reihenfolge
freigeben. -/
def evalB : Nat → St → Env → Block → Out (St × Env)
  | 0, _, _, _ => .oof
  | n + 1, s, E, b => do
    let (s₁, E₁) ← evalSeq n s E b
    dropVars n s₁ E₁ b.decls.reverse
end

/-- Das Programm ausführen: der Hauptblock in einem leeren Rahmen. -/
def run (fuel : Nat) : Out St := do
  let (s, _) ← evalB P fuel St.init [] P.main
  .ok s

end

end FCres
