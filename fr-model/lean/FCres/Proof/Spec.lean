import FCres.Proof.Write
import FCres.Proof.Static

/-!
# Stufe B, die Aussagen der Hauptinduktion

Für jede Auswertungsfunktion eine Aussage über einen Treibstoff `n`: Aus einer getypten Eingabe
und der Invariante des Rahmens folgt, dass die Auswertung weder steckenbleibt noch `⚡` liefert
(`Out.Safe`), und im Ergebnis gilt wieder die Invariante. Ein Schritt `Step` sagt dazu, was sich
geändert haben darf:

* `unch` (Rahmenregel): Ein Objekt außerhalb von `Mod` bleibt unverändert. `Mod` sind die
  Ressourcen des Rahmens (`Res`: Bäume der `own`-Variablen und `mut`-Bereiche) ohne die Bereiche
  der `ro`-Loans (`Frz`). Damit gilt Satz 5.2 für `ro`-Loans: Ihr Bereich bleibt unverändert.
* `incl`: Die Ressourcen danach und der Ergebniswert kommen aus den Ressourcen davor oder sind neu.
* `keep`: Klassen bleiben, Freigegebenes bleibt frei.
* `prot` (Lemma 5.4): Die Ziele der Loans und der Anker der Borrow-Variablen bleiben.
* `envB`: Borrow-Variablen behalten ihren Wert.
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
def Mod (Γ : Ctx) (L : Loans) (s : St) (E : Env) (G : Ghost) : LSet :=
  fun x => Res Γ s E G x ∧ ¬ Frz L G s E x

/-- Objekte außerhalb von `F` bleiben. -/
def Unch (s s' : St) (F : LSet) : Prop := ∀ x, x < s.heap.size → ¬ F x → s'.cell x = s.cell x

structure Step (Γ : Ctx) (L : Loans) (s : St) (E : Env) (G : Ghost)
    (Γ' : Ctx) (L' : Loans) (s' : St) (E' : Env) (V : LSet) : Prop where
  frame : FrameOk P Γ' L' s' E' G
  unch : Unch s s' (Mod Γ L s E G)
  incl : ∀ x, Res Γ' s' E' G x ∨ V x → Res Γ s E G x ∨ s.heap.size ≤ x
  keep : Keep s s'
  prot : ∀ c, Prot L G c → target s' E' c = target s E c
  envB : ∀ x κ C, Γ.get x = some (brw κ C, true) → E'.get x = E.get x

/-- Ein Wert, den `drop` freigeben darf, mit seinem Baum. -/
def DropOk (s : St) (v : Val) (V : LSet) : Prop := (v.weak ∧ V = emp) ∨ ∃ t, VT P s v t V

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
      (∃ cd fs, s.cell l = some (.live cd fs none) ∧ P.sub cd c = true) →
      ArgVals s E G Ts vs Lb W → ArgVals s E G (T :: Ts) (.ref l :: vs) ((k, q) :: Lb) W

/-! ## Die Aussagen je Funktion -/

def SpecDrop (n : Nat) : Prop :=
  ∀ s v V, DropOk P s v V → (drop P n s v).Safe (fun s' => Keep s s' ∧ Unch s s' V)

def SpecDestroy (n : Nat) : Prop :=
  ∀ s l C F c fs, s.cell l = some (.live c fs none) → ObjT P s l C F →
    (destroy P n s l c).Safe (fun s' => Keep s s' ∧ Unch s s' F)

def SpecDtors (n : Nat) : Prop :=
  ∀ s l c fs F bs, s.cell l = some (.live c fs none) → ObjT P s l c F →
    (∀ b ∈ bs, ∃ k ∈ P.chain c, k.dtor = some b) →
    (runDtors P n s l bs).Safe (fun s' => Keep s s' ∧ Unch s s' F ∧
      ∃ F', ObjT P s' l c F' ∧ ∀ x, F' x → F x ∨ s.heap.size ≤ x)

def SpecDropAll (n : Nat) : Prop :=
  ∀ s vs F, DropList P s vs F → (dropAll P n s vs).Safe (fun s' => Keep s s' ∧ Unch s s' F)

def SpecDropVars (n : Nat) : Prop :=
  ∀ s E (xs : List Var) (VF : Var → LSet), (∀ x ∈ xs, DropOk P s ((E.get x).getD .bot) (VF x)) →
    (∀ x ∈ xs, ∀ y ∈ xs, x ≠ y → Disj (VF x) (VF y)) →
    (dropVars P n s E xs).Safe (fun r => Keep s r.1 ∧ Unch s r.1 (fun z => ∃ x ∈ xs, VF x z) ∧
      ∀ y, r.2.get y = if y ∈ xs then some .bot else E.get y)

/-- Das Ergebnis eines Ausdrucks. -/
def EPost (Γ : Ctx) (L : Loans) (s : St) (E : Env) (G : Ghost) (S : Ty) (Γ' : Ctx)
    (r : Val × St × Env) : Prop :=
  ∃ V, Step P Γ L s E G Γ' L r.2.1 r.2.2 V ∧ VT P r.2.1 r.1 S V ∧ Disj V (Occ Γ' r.2.1 r.2.2 G)

def SpecE (n : Nat) : Prop :=
  ∀ Γ L e S Γ' s E G, ExprTy P Γ L e S Γ' → e.noSh = true → FrameOk P Γ L s E G →
    (evalE P n s E e).Safe (EPost P Γ L s E G S Γ')

def SpecA (n : Nat) : Prop :=
  ∀ Γ L as Ts Γ' L' s E G, ArgsTy P Γ L as Ts Γ' L' → as.noSh = true → FrameOk P Γ L s E G →
    (evalArgs P n s E as).Safe (fun r => ∃ Lb W, L' = L ++ Lb ∧ r.2.2.2 = [] ∧
      ArgVals P r.2.1 r.2.2.1 G Ts r.1 Lb W ∧ Disj W (Occ Γ' r.2.1 r.2.2.1 G) ∧
      Step P Γ L s E G Γ' L' r.2.1 r.2.2.1 W)

/-- Das Ergebnis eines Aufrufs: ein Wert eines Speichertyps oder ein Borrow unterhalb des
Empfängers. -/
def RetOk (mt : Method) (Γ' : Ctx) (s' : St) (E' : Env) (G : Ghost) (p : Place) (v : Val)
    (V : LSet) : Prop :=
  (mt.ret.storage = true → VT P s' v mt.ret V ∧ Disj V (Occ Γ' s' E' G)) ∧
  (∀ k c', mt.ret.brwKind = some (k, c') → V = emp ∧ ∃ l π, v = .ref l ∧
    target s' E' ((canon G p).app π) = .ok l ∧
    (∃ cd fs, s'.cell l = some (.live cd fs none) ∧ P.sub cd c' = true) ∧ (k = .mut → mt.mode = .mut))

def SpecCall (n : Nat) : Prop :=
  ∀ Γ L p m as τ c mt Γ' L'' s E G, PlTy P Γ p τ → objOf τ p = some c → P.method c m = some mt →
    allowed Γ L mt.mode p = true → (mt.mode = .mut → writable Γ p = true) →
    ArgsTy P Γ (L ++ [(mt.mode, p)]) as (mt.params.map Prod.fst) Γ' L'' → as.noSh = true →
    FrameOk P Γ L s E G →
    (evalCall P n s E p m as).Safe (fun r => r.2.2.2.1 = [] ∧ r.2.2.2.2 = [] ∧
      ∃ V, Step P Γ L s E G Γ' (L ++ [(mt.mode, p)]) r.2.1 r.2.2.1 V ∧
        target r.2.1 r.2.2.1 (canon G p) = target s E (canon G p) ∧
        RetOk P mt Γ' r.2.1 r.2.2.1 G p r.1 V)

def SpecRet (n : Nat) : Prop :=
  ∀ Γ L e S Γ' s E G, ExprTy P Γ L e S Γ' → e.noSh = true → FrameOk P Γ L s E G →
    (evalRet P n s E (.val e)).Safe (EPost P Γ L s E G S Γ')

def SpecS (n : Nat) : Prop :=
  ∀ Γ L st Γ' s E G, StmtTy P Γ L st Γ' → st.noSh = true → FrameOk P Γ L s E G →
    (evalS P n s E st).Safe (fun r => Step P Γ L s E G Γ' L r.1 r.2 emp)

def SpecSeq (n : Nat) : Prop :=
  ∀ Γ L b Γ' s E G, BlockTy P Γ L b Γ' → b.noSh = true → FrameOk P Γ L s E G →
    (evalSeq P n s E b).Safe (fun r => Step P Γ L s E G Γ' L r.1 r.2 emp)

def SpecB (n : Nat) : Prop :=
  ∀ Γ L b Γ' s E G, BlockTy P Γ L b Γ' → b.noSh = true → FrameOk P Γ L s E G →
    (evalB P n s E b).Safe (fun r => Step P Γ L s E G (Γ.restrict Γ') L r.1 r.2 emp)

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
