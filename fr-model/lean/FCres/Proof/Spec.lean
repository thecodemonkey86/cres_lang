import FCres.Proof.Heap
import FCres.Proof.Static

/-!
# Die Aussagen der Hauptinduktion (Stufe C)

Für jede Auswertungsfunktion eine Aussage über einen Treibstoff `n`: Aus einer getypten Eingabe
und den Invarianten des Rahmens (`FrameOk`, `FrameC`) und des Heaps (`HeapC`) folgt, dass die
Auswertung nicht steckenbleibt (`Out.Safe`; `⚡` nur mit `Bolt.allowed`), und im Ergebnis gelten
die Invarianten wieder. Ein Schritt `Step` sagt dazu, was sich geändert haben darf:

* `unch` (Rahmenregel): Ein Objekt außerhalb von `Mod` bleibt bis auf Zähler und Sperrzustand
  (`Sim`). `Mod` sind die Ressourcen des Rahmens (`Res`: Bäume der `own`-Variablen und
  `mut`-Bereiche) und die ungesperrten Bereiche (`Free`), ohne die Bereiche der `ro`-Loans
  (`Frz`). Damit gilt Satz 5.2 für `ro`-Loans: Ihr Bereich bleibt.
* `incl`, `regs`: Die Ressourcen danach, der Ergebniswert und die Bereiche danach kommen aus den
  Ressourcen und Bereichen davor oder sind neu.
* `keep`: Klassen bleiben, Freigegebenes bleibt frei.
* `prot` (Lemma 5.4): Die Ziele der Loans und der Anker der Borrow-Variablen bleiben.
* `envB`, `lroots`: Borrow-Variablen und die Wurzeln der Loans behalten ihren Wert.

Der Zustand der wartenden Rahmen (`Outer`: Menge in Freigabe, ihre `sh`-Werte, ihre Sperren)
bleibt während der Auswertung fest.
-/

namespace FCres

set_option linter.unusedSectionVars false
variable [Bolt]

open LSet

section
variable (P : Program)

/-- Die Bereiche der `ro`-Loans. -/
def Frz (L : Loans) (G : Ghost) (s : St) (E : Env) : LSet :=
  fun x => ∃ (j : Nat) (q : Place) (o : Loc), L[j]? = some (.ro, q) ∧
    target s E (canon G q) = .ok o ∧ Foot s o x

/-- Was ein Rahmen ändern darf. -/
def Mod (Γ : Ctx) (L : Loans) (s : St) (E : Env) (G : Ghost) (o : Outer) : LSet :=
  fun x => (Res Γ s E G x ∨ Free s o.Z o.H x) ∧ ¬ Frz L G s E x

/-- Objekte außerhalb von `F` bleiben bis auf Zähler und Sperrzustand. -/
def Unch (s s' : St) (F : LSet) : Prop := ∀ x, x < s.heap.size → ¬ F x → Sim (s'.cell x) (s.cell x)

structure Step (Γ : Ctx) (L : Loans) (s : St) (E : Env) (G : Ghost) (o : Outer)
    (Γ' : Ctx) (L' : Loans) (s' : St) (E' : Env) (V : LSet) : Prop where
  frame : FrameOk P Γ' L' s' E' G
  frameC : FrameC Γ' L' s' E' G o
  unch : Unch s s' (Mod Γ L s E G o)
  incl : ∀ x, Res Γ' s' E' G x ∨ V x → Res Γ s E G x ∨ Free s o.Z o.H x ∨ s.heap.size ≤ x
  regs : ∀ x, Regs s' o.Z x → Regs s o.Z x ∨ Res Γ s E G x ∨ s.heap.size ≤ x
  free : ∀ x, Free s' o.Z o.H x → Free s o.Z o.H x ∨ Res Γ s E G x ∨ s.heap.size ≤ x
  keep : Keep s s'
  prot : ∀ c, Prot L G c → target s' E' c = target s E c
  envB : ∀ x κ C, Γ.get x = some (brw κ C, true) → E'.get x = E.get x
  /-- Die wörtlichen Wurzeln der Loans behalten ihren Wert. -/
  lroots : ∀ (j : Nat) (κ : Kind) (q : Place), L[j]? = some (κ, q) → E'.get q.root = E.get q.root
  /-- Die Wurzeln der Basen werden nicht `shared`. -/
  bk : ∀ b κ C lb, G b = none → Γ.get b = some (brw κ C, true) → E.get b = some (.ref lb) →
    Unsh s lb → Unsh s' lb

/-- Ein Wert, den `drop` freigeben darf, mit seinem Baum. -/
def DropOk (s : St) (v : Val) (V : LSet) : Prop := (v.weak ∧ V = emp) ∨ ∃ t, VT P s v t V

/-- Was jede Freigabe zusichert: Außerhalb des freigegebenen Baums `V` und der ungesperrten
Bereiche bleibt alles; die Invariante des Heaps gilt ohne den freigegebenen Wert; neue Bereiche
kommen aus `V` oder sind neu. -/
structure DPost (s : St) (Z : Loc → Bool) (X : Loc → Nat) (H : List Held) (V : LSet) (s' : St) : Prop where
  keep : Keep s s'
  unch : Unch s s' (uni V (Free s Z H))
  heap : HeapOk P s' Z X H
  regs : ∀ x, Regs s' Z x → Regs s Z x ∨ V x ∨ s.heap.size ≤ x

/-- Die Sperren `H` liegen auf Zellen, die `X` zählt. -/
def Pinned (H : List Held) (X : Loc → Nat) : Prop := ∀ h ∈ H, 0 < X h.1

inductive DropList (s : St) : List Val → LSet → Prop
  | nil : DropList s [] emp
  | cons {v : Val} {vs : List Val} {V W : LSet} : DropOk P s v V → DropList s vs W → Disj V W →
      DropList s (v :: vs) (uni V W)

/-- Die Werte der Argumente eines Aufrufs: Bäume für Werte, Ziele für Borrows. -/
inductive ArgVals (s : St) (E : Env) (G : Ghost) : List Ty → List Val → Loans → LSet → Prop
  | nil : ArgVals s E G [] [] [] emp
  | val {T : Ty} {v : Val} {Ts : List Ty} {vs : List Val} {Lb : Loans} {V W : LSet} :
      VT P s v T V → Disj V W → ArgVals s E G Ts vs Lb W →
      ArgVals s E G (T :: Ts) (v :: vs) Lb (uni V W)
  | brw {T : Ty} {k : Kind} {c : CName} {q : Place} {l : Loc} {Ts : List Ty} {vs : List Val}
      {Lb : Loans} {W : LSet} : P.subTy (brw k c) T = true → target s E (canon G q) = .ok l →
      (∃ cd fs k, s.cell l = some (.live cd fs k) ∧ P.sub cd c = true) →
      ArgVals s E G Ts vs Lb W → ArgVals s E G (T :: Ts) (.ref l :: vs) ((k, q) :: Lb) W

/-! ## Die Aussagen je Funktion -/

def SpecDrop (n : Nat) : Prop :=
  ∀ s v V Z X H, DropOk P s v V → Disj V (Foreign s Z) → HeapOk P s Z (fun l => X l + shc l v) H →
    Pinned H X → (drop P n s v).Safe (DPost P s Z X H V)

/-- Ein Objekt freigeben: `own` (ohne Zähler) oder `shared` mit Zähler 0. -/
def SpecDestroy (n : Nat) : Prop :=
  ∀ s l C F c fs k Z X H, s.cell l = some (.live c fs k) → (∀ e, k = some e → e.rc = 0) →
    ObjT P s l C F → Disj F (Foreign s Z) → HeapOk P s Z X H → Pinned H X →
    (destroy P n s l c).Safe (fun s' => DPost P s Z X H F s' ∧ s'.cell l = some .dead)

def SpecDtors (n : Nat) : Prop :=
  ∀ s l c fs k F bs Z X H, s.cell l = some (.live c fs k) → (∀ e, k = some e → e.rc = 0) →
    ObjT P s l c F → Disj F (Foreign s Z) → HeapOk P s Z X H → Pinned H X →
    (∀ b ∈ bs, ∃ k ∈ P.chain c, k.dtor = some b) →
    (runDtors P n s l bs).Safe (fun s' => DPost P s Z X H F s' ∧
      ∃ c' fs' k' F', s'.cell l = some (.live c' fs' k') ∧ (∀ e, k' = some e → e.rc = 0) ∧
        ObjT P s' l c F' ∧ (∀ x, F' x → F x ∨ Free s Z H x ∨ s.heap.size ≤ x) ∧
        Disj F' (Foreign s' Z))

def SpecDropAll (n : Nat) : Prop :=
  ∀ s vs F Z X H, DropList P s vs F → Disj F (Foreign s Z) → HeapOk P s Z (fun l => X l + lcnt l vs) H →
    Pinned H X → (dropAll P n s vs).Safe (DPost P s Z X H F)

def SpecDropVars (n : Nat) : Prop :=
  ∀ s E (xs : List Var) (VF : Var → LSet) (Z : Loc → Bool) (X : Loc → Nat) (H : List Held), (∀ x ∈ xs, DropOk P s ((E.get x).getD .bot) (VF x)) →
    (∀ x ∈ xs, ∀ y ∈ xs, x ≠ y → Disj (VF x) (VF y)) → (∀ x ∈ xs, Disj (VF x) (Foreign s Z)) →
    (E.map Prod.fst).Nodup → HeapOk P s Z (fun l => X l + cntE E l) H →
    (∀ h ∈ H, 0 < X h.1 ∨ ∃ y, y ∉ xs ∧ E.get y = some (.sh h.1)) →
    (dropVars P n s E xs).Safe (fun r => DPost P s Z (fun l => X l + cntE r.2 l) H
      (fun z => ∃ x ∈ xs, VF x z) r.1 ∧ (∀ y, r.2.get y = if y ∈ xs then some .bot else E.get y) ∧
      (r.2.map Prod.fst).Nodup)

/-- Das Ergebnis eines Ausdrucks. -/
def EPost (Γ : Ctx) (L : Loans) (s : St) (E : Env) (G : Ghost) (o : Outer) (S : Ty) (Γ' : Ctx)
    (r : Val × St × Env) : Prop :=
  ∃ V, Step P Γ L s E G o Γ' L r.2.1 r.2.2 V ∧ HeapC P L r.2.1 r.2.2 o (fun l => shc l r.1) ∧
    VT P r.2.1 r.1 S V ∧ Disj V (Occ Γ' r.2.1 r.2.2 G) ∧ Disj V (Foreign r.2.1 o.Z)

/-- `share` nur mit `⚡`: ohne `Bolt.allowed` (Satz 5.3) kommt kein `share` vor. -/
abbrev ShOkE (b : Bool) : Prop := Bolt.allowed ∨ b = true

def SpecE (n : Nat) : Prop :=
  ∀ Γ L e S Γ' s E G o, ExprTy P Γ L e S Γ' → ShOkE e.noSh → FrameOk P Γ L s E G →
    FrameC Γ L s E G o → HeapC P L s E o (fun _ => 0) →
    (evalE P n s E e).Safe (EPost P Γ L s E G o S Γ')

def SpecA (n : Nat) : Prop :=
  ∀ Γ L as Ts Γ' L' s E G o, ArgsTy P Γ L as Ts Γ' L' → ShOkE as.noSh → FrameOk P Γ L s E G →
    FrameC Γ L s E G o → HeapC P L s E o (fun _ => 0) →
    (evalArgs P n s E as).Safe (fun r => ∃ Lb W, L' = L ++ Lb ∧ r.2.2.2 = locksOf Lb r.2.2.1 ∧
      ArgVals P r.2.1 r.2.2.1 G Ts r.1 Lb W ∧ Disj W (Occ Γ' r.2.1 r.2.2.1 G) ∧
      Disj W (Foreign r.2.1 o.Z) ∧ Step P Γ L s E G o Γ' L' r.2.1 r.2.2.1 W ∧
      HeapC P L' r.2.1 r.2.2.1 o (fun l => lcnt l r.1))

/-- Das Ergebnis eines Aufrufs: ein Wert eines Speichertyps oder ein Borrow unterhalb des
Empfängers. -/
def RetOk (mt : Method) (Γ' : Ctx) (s' : St) (E' : Env) (G : Ghost) (o : Outer) (p : Place) (v : Val)
    (V : LSet) : Prop :=
  (mt.ret.storage = true → VT P s' v mt.ret V ∧ Disj V (Occ Γ' s' E' G) ∧ Disj V (Foreign s' o.Z)) ∧
  (∀ k c', mt.ret.brwKind = some (k, c') → V = emp ∧ ∃ l π, v = .ref l ∧
    target s' E' ((canon G p).app π) = .ok l ∧
    (∃ cd fs sk, s'.cell l = some (.live cd fs sk) ∧ P.sub cd c' = true) ∧ (k = .mut → mt.mode = .mut))

/-- Nach dem Aufruf hält der Aufrufer die Sperren des Empfängers und der Argumente. -/
def SpecCall (n : Nat) : Prop :=
  ∀ Γ L p m as τ c mt Γ' L'' s E G o, PlTy P Γ p τ → objOf τ p = some c → P.method c m = some mt →
    allowed Γ L mt.mode p = true → (mt.mode = .mut → writable Γ p = true) →
    ArgsTy P Γ (L ++ [(mt.mode, p)]) as (mt.params.map Prod.fst) Γ' L'' → ShOkE as.noSh →
    FrameOk P Γ L s E G → FrameC Γ L s E G o → HeapC P L s E o (fun _ => 0) →
    (evalCall P n s E p m as).Safe (fun r => ∃ Lb, L'' = L ++ [(mt.mode, p)] ++ Lb ∧
      r.2.2.2.1 = locksOf [(mt.mode, p)] r.2.2.1 ∧ r.2.2.2.2 = locksOf Lb r.2.2.1 ∧
      (∀ (j : Nat) (κ : Kind) (q : Place), (L ++ [(mt.mode, p)])[j]? = some (κ, q) →
        r.2.2.1.get q.root = E.get q.root) ∧
      ∃ V, Step P Γ L s E G o Γ' (L ++ [(mt.mode, p)]) r.2.1 r.2.2.1 V ∧
        HeapOk P r.2.1 o.Z (fun l => o.X l + cntE r.2.2.1 l + shc l r.1)
          (locksOf (L ++ [(mt.mode, p)] ++ Lb) r.2.2.1 ++ o.H) ∧
        target r.2.1 r.2.2.1 (canon G p) = target s E (canon G p) ∧
        RetOk P mt Γ' r.2.1 r.2.2.1 G o p r.1 V)

def SpecRet (n : Nat) : Prop :=
  ∀ Γ L e S Γ' s E G o, ExprTy P Γ L e S Γ' → ShOkE e.noSh → FrameOk P Γ L s E G →
    FrameC Γ L s E G o → HeapC P L s E o (fun _ => 0) →
    (evalRet P n s E (.val e)).Safe (EPost P Γ L s E G o S Γ')

/-- Das Ergebnis einer Anweisung. -/
def SPost (Γ : Ctx) (L : Loans) (s : St) (E : Env) (G : Ghost) (o : Outer) (Γ' : Ctx)
    (r : St × Env) : Prop :=
  Step P Γ L s E G o Γ' L r.1 r.2 emp ∧ HeapC P L r.1 r.2 o (fun _ => 0)

def SpecS (n : Nat) : Prop :=
  ∀ Γ L st Γ' s E G o, StmtTy P Γ L st Γ' → ShOkE st.noSh → FrameOk P Γ L s E G →
    FrameC Γ L s E G o → HeapC P L s E o (fun _ => 0) →
    (evalS P n s E st).Safe (SPost P Γ L s E G o Γ')

def SpecSeq (n : Nat) : Prop :=
  ∀ Γ L b Γ' s E G o, BlockTy P Γ L b Γ' → ShOkE b.noSh → FrameOk P Γ L s E G →
    FrameC Γ L s E G o → HeapC P L s E o (fun _ => 0) →
    (evalSeq P n s E b).Safe (SPost P Γ L s E G o Γ')

def SpecB (n : Nat) : Prop :=
  ∀ Γ L b Γ' s E G o, BlockTy P Γ L b Γ' → ShOkE b.noSh → FrameOk P Γ L s E G →
    FrameC Γ L s E G o → HeapC P L s E o (fun _ => 0) →
    (evalB P n s E b).Safe (SPost P Γ L s E G o (Γ.restrict Γ'))

structure AllSpec (n : Nat) : Prop where
  drop : SpecDrop P n
  destroy : SpecDestroy P n
  dtors : SpecDtors P n
  dropAll : SpecDropAll P n
  dropVars : SpecDropVars P n
  e : SpecE P n
  a : SpecA P n
  call : SpecCall P n
  ret : SpecRet P n
  s : SpecS P n
  seq : SpecSeq P n
  b : SpecB P n

theorem allSpec_zero : AllSpec P 0 := by
  refine ⟨?_, ?_, ?_, ?_, ?_, ?_, ?_, ?_, ?_, ?_, ?_, ?_⟩ <;>
    (simp only [SpecDrop, SpecDestroy, SpecDtors, SpecDropAll, SpecDropVars, SpecE, SpecA, SpecCall,
      SpecRet, SpecS, SpecSeq, SpecB]; intros) <;> exact Out.safe_oof

end

end FCres
