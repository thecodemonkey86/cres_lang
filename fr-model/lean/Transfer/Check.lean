import Transfer.Closed

/-!
# Die Prüfung

`check` beantwortet R-16.7 für einen Typ, der Typ-Parameter der prüfenden Methode enthalten darf.
Sie rechnet mit *Platzhaltern*: Ein Blatt `Know` steht für einen Typ, von dem nur ein Teil bekannt
ist. Platzhalter stehen

* für die Typ-Parameter der prüfenden Methode (R-16.8),
* für einen Typ-Parameter einer Klasse, den ihr Basistyp nicht festlegt (R-16.7/g), und
* für den Rest eines Typs, der tiefer ist als die Grenze `L` (R-16.7/k).

Ein Platzhalter passt zu jedem Kopf, den seine Einschränkungen zulassen. Die Prüfung verfolgt
damit mindestens jeden Weg der Relation; sie kann zu viel ablehnen, aber nicht zu viel annehmen
(`transfer_sound`). Ohne Platzhalter sind es genau ihre Wege (`transfer_complete`).
-/

namespace Transfer

/-- Was über den Typ bekannt ist, für den ein Platzhalter steht. -/
structure Know where
  /-- Typ-Parameter, für die er steht; ihre Einschränkungen erfüllt er -/
  ps : List Param := []
  /-- ein Wert von ihm gilt als übertragbar -/
  safe : Bool := false
  copy : Bool := false
  deriving DecidableEq, Repr, Inhabited

abbrev ATy := Ty Know

def top : ATy := .leaf false {}

/-- Kann der Platzhalter für den Typ `a` stehen? -/
def fits (P : Program) (k : Know) (a : ATy) : Bool :=
  k.ps.all fun p => p.bounds.all fun b => meets P (fun u => if u = p.name then a else top) a b

/-- Kann `k` (oder `k?`, wenn `q`) der Typ `a` sein, der kein Platzhalter ist? -/
def fitsQ (P : Program) (q : Bool) (k : Know) (a : ATy) : Bool :=
  if q then a.isNull && (fits P k a || fits P k a.strip) else fits P k a

/-- Was eine Belegung über die Platzhalter sagt: Der Kopf legt fest, wofür einer steht, oder zwei
stehen für denselben Typ. Davon hängt nur ab, was weiter als übertragbar gilt (`fixed`). -/
inductive Fact where
  | fix (ps : List Param)
  | same (ps : List Param)

/-! ## Zwei Typen an derselben Stelle -/

def Know.also (k k' : Know) : Know := { k with safe := k.safe || k'.safe, copy := k.copy || k'.copy }

def Know.join (k k' : Know) : Know :=
  { k.also k' with ps := k.ps ++ k'.ps.filter (fun p => !decide (p ∈ k.ps)) }

def meetLeaf (P : Program) (q : Bool) (k : Know) (q' : Bool) (k' : Know) : Option (ATy × List Fact) :=
  let f := if q = q' ∧ k = k' then [] else [Fact.same (k.ps ++ k'.ps)]
  match q, q' with
  | false, false => some (.leaf false (k.join k'), f)
  | true, true => some (.leaf true (k.also k'), f)
  | true, false => if fits P k' (.leaf true {}) then some (.leaf false (k'.also k), f) else none
  | false, true => if fits P k (.leaf true {}) then some (.leaf false (k.also k'), f) else none

mutual
/-- Was über einen Typ bekannt ist, der an beiden Stellen steht; `none`, wenn es keinen gibt. -/
def meet (P : Program) : ATy → ATy → Option (ATy × List Fact)
  | .leaf q k, .leaf q' k' => meetLeaf P q k q' k'
  | .leaf q k, .con q' c ts => if fitsQ P q k (.con q' c ts) then some (.con q' c ts, [.fix k.ps]) else none
  | .con q' c ts, .leaf q k => if fitsQ P q k (.con q' c ts) then some (.con q' c ts, [.fix k.ps]) else none
  | .con q c ts, .con q' c' ts' =>
    if q = q' ∧ c = c' then (meetL P ts ts').map (fun r => (.con q c r.1, r.2)) else none
def meetL (P : Program) : List ATy → List ATy → Option (List ATy × List Fact)
  | [], [] => some ([], [])
  | a :: as, b :: bs =>
    match meet P a b, meetL P as bs with
    | some (r, f), some (rs, f') => some (r :: rs, f ++ f')
    | _, _ => none
  | _, _ => none
end

/-! ## Belegungen -/

/-- Was für `U` stehen kann, damit `U` (oder `U?`, wenn `q`) der Typ `a` ist. Ist `a` ein
Platzhalter, kann er selbst nullbar sein; ohne `?` ist dann nur noch bekannt, was für Teile gilt. -/
def choicesA (P : Program) (q : Bool) (a : ATy) : List ATy :=
  if q then
    match a with
    | .leaf q' k =>
      let may := fits P k (.leaf true {})
      (if q' then [.leaf false k, .leaf true k] else if may then [.leaf false k] else [])
        ++ (if may ∧ k.ps ≠ [] then [.leaf false { k with ps := [] }] else [])
    | .con q' c ts => if q' then [.con false c ts, .con true c ts] else []
  else [a]

structure Found where
  s : Asg Know := []
  facts : List Fact := []

def bindA (P : Program) (u : Name) (a : ATy) (r : Found) : List Found :=
  match r.s.lookup u with
  | none => [{ r with s := (u, a) :: r.s }]
  | some b =>
    match meet P b a with
    | none => []
    | some (x, f) => [{ s := (u, x) :: r.s, facts := f ++ r.facts }]

/-- Was über die Teile bekannt ist, wenn ein Platzhalter die Form `c` hat (R-16.7/l). -/
def part (k : Know) (c : Con) : ATy :=
  .leaf false { safe := k.safe && c.structural, copy := k.copy && decide (c = .tup) }

mutual
def matchA (P : Program) : Ty Name → ATy → Found → List Found
  | .leaf q u, a, r => (choicesA P q a).flatMap (fun x => bindA P u x r)
  | .con q c hs, a, r => match a with
    | .leaf q' k =>
      if fitsQ P q' k ((Ty.con q c hs).subst (fun _ => top)) then
        matchAL P hs (hs.map (fun _ => part k c)) { r with facts := .fix k.ps :: r.facts } else []
    | .con q' c' as => if q = q' ∧ c = c' then matchAL P hs as r else []
def matchAL (P : Program) : List (Ty Name) → List ATy → Found → List Found
  | [], [], r => [r]
  | h :: hs, a :: as, r => (matchA P h a r).flatMap (matchAL P hs as)
  | _, _, _ => []
end

/-- Typ-Parameter, von denen die Belegung sagt, wofür sie stehen. Was über sie bekannt war, zählt
danach nicht mehr, sondern dieser Typ (R-16.7/o). -/
def fixed (F : List Fact) : List Param :=
  let start := F.flatMap fun f => match f with | .fix ps => ps | .same _ => []
  F.foldl (fun fx _ => F.foldl (fun fx f => match f with
    | .same ps => if ps.any (fun p => decide (p ∈ fx)) then fx ++ ps.filter (fun p => !decide (p ∈ fx)) else fx
    | .fix _ => fx) fx) start

def Know.weaken (fx : List Param) (k : Know) : Know :=
  if k.ps.any (fun p => decide (p ∈ fx)) then { k with safe := false } else k

def weaken (fx : List Param) (a : ATy) : ATy := a.subst (fun k => .leaf false (k.weaken fx))

/-- Der Platzhalter für einen Typ-Parameter mit seinen Einschränkungen. -/
def Param.know (p : Param) : Know :=
  { ps := [p], safe := decide (Bound.transferable ∈ p.bounds), copy := decide (Bound.copyable ∈ p.bounds) }

/-- Für den Typ-Parameter `p` steht `a`; dann erfüllt `a` auch die Einschränkungen von `p`
(R-16.7/n). `Transferable` sagt hier nichts (R-16.7/o). -/
def learn (p : Param) (a : ATy) : ATy :=
  match a with
  | .leaf false k =>
    if p.bounds = [] ∨ p ∈ k.ps then a else
      .leaf false { k with ps := k.ps ++ [p], copy := k.copy || decide (Bound.copyable ∈ p.bounds) }
  | _ => a

/-- Die Belegung aller Typ-Parameter von `d` zu einem Ergebnis von `matchA`. -/
def Decl.assign (d : Decl) (r : Found) : Asg Know :=
  let fx := fixed r.facts
  d.params.map fun p =>
    let p' := { p with owner := d.name }
    (p.name, match r.s.lookup p.name with
      | some a => learn p' (weaken fx a)
      | none => .leaf false p'.know)

/-- Die Belegung als Funktion; über einen Namen, den sie nicht kennt, ist nichts bekannt. -/
def Asg.getA (s : Asg Know) (u : Name) : ATy := (s.lookup u).getD top

/-- Kann die Belegung `f` die Einschränkungen von `d` erfüllen? Was eine von ihnen über einen
Typ-Parameter sagt, den `h` offen lässt, zählt nicht (R-16.7/g). -/
def Decl.allows (P : Program) (d : Decl) (h : Ty Name) (f : Name → ATy) : Bool :=
  d.params.all fun p => p.bounds.all fun b =>
    meets P (fun u => if u = p.name ∨ u ∈ h.leaves then f u else top) (f p.name) b

/-- Alle Belegungen, mit denen der Typ `h` über `d` der Typ `a` sein kann und die Einschränkungen
von `d` erfüllt sein können (R-16.7/i und /j). `match_sound` und `match_complete` sagen, dass
keine zu viel und keine zu wenig dasteht. -/
def Decl.matches (P : Program) (d : Decl) (h : Ty Name) (a : ATy) : List (Asg Know) :=
  ((matchA P h a {}).map d.assign).filter (fun s => d.allows P h s.getA)

/-- Typen der Felder aller Klassen unter `a`. -/
def belowA (P : Program) (a : ATy) : List ATy :=
  P.flatMap fun d => (P.supers d.me).flatMap fun h => (d.matches P h a).flatMap fun s =>
    P.fields (d.me.subst s.getA)

/-! ## Was ein Wert halten kann -/

/-- Die Typen, die ein Wert von `a` halten kann; `none`, wenn `a` selbst nicht hinüber darf. -/
def heldA (P : Program) (a : ATy) : Option (List ATy) :=
  match a with
  | .leaf _ k => if k.safe then some [] else none
  | .con _ c ts => match c with
    | .prim _ => some []
    | .vec | .arr _ | .tup => some ts
    | .shared => if copyableL P (·.copy) ts then some ts else none
    | .weak | .func | .alien => none
    | .cls _ => some (P.fields (.con false c ts) ++ belowA P (.con false c ts))

/-! ## Kürzen -/

mutual
/-- Alle Typen, aus denen `a` besteht, `a` selbst eingeschlossen. -/
def subs : ATy → List ATy
  | .leaf q k => [.leaf q k]
  | .con q c ts => .con q c ts :: subsL ts
def subsL : List ATy → List ATy
  | [] => []
  | t :: ts => subs t ++ subsL ts
end

mutual
/-- `a` mit einem Platzhalter für alles, was tiefer als `n` Stufen liegt. -/
def cut : Nat → ATy → ATy
  | _, .leaf q k => .leaf q k
  | 0, .con q c ts => if ts.isEmpty then .con q c ts else .leaf q { safe := true }
  | n + 1, .con q c ts => .con q c (cutL n ts)
def cutL : Nat → List ATy → List ATy
  | _, [] => []
  | n, t :: ts => cut n t :: cutL n ts
end

mutual
/-- Was `cut n` weglässt, mit allen Teilen. -/
def deep : Nat → ATy → List ATy
  | 0, a => subs a
  | _ + 1, .leaf .. => []
  | n + 1, .con _ _ ts => deepL n ts
def deepL : Nat → List ATy → List ATy
  | _, [] => []
  | n, t :: ts => deep n t ++ deepL n ts
end

/-- `a` auf `L + 1` Stufen gekürzt, dazu der Rest: Er muss mit allen seinen Teilen selbst
übertragbar sein (R-16.7/k). -/
def expand (L : Nat) (a : ATy) : List ATy :=
  if a.depth ≤ L + 1 then [a.strip] else (a :: deep (L + 1) a).map (fun x => (cut (L + 1) x).strip)

def succA (P : Program) (L : Nat) (a : ATy) : Option (List ATy) :=
  (heldA P a).map (fun ts => ts.flatMap (expand L))

/-- Der geprüfte Typ mit Platzhaltern für die Typ-Parameter `Γ` der prüfenden Methode. -/
def start (Γ : List Param) (t : Ty Name) : ATy :=
  t.subst fun u => match Γ.find? (fun p => p.name == u) with
    | some p => .leaf false p.know
    | none => top

/-- Ist `t` in generischem Code mit den Typ-Parametern `Γ` übertragbar? Typen zählen bis zur Tiefe
`L + 1`, besucht werden höchstens `n` Typen. -/
def check (P : Program) (Γ : List Param) (L n : Nat) (t : Ty Name) : Out :=
  let todo := expand L (start Γ t)
  explore (succA P L) n todo todo

end Transfer
