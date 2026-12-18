import FCres.Proof.Write

/-!
# Stufe C: Zähler, Sperren und geteilte Bereiche

Die Invariante für `shared`-Objekte (Kalkül, Abschnitt 6.2), wie sie die Probe (`Probe/Count`,
`Probe/Locks`) erprobt hat:

* **Zähler** (`cnt`): Die Werte `sh ℓ` in den Feldern lebender Zellen außerhalb der Menge `Z`
  (Zellen, deren Felder gerade freigegeben werden) und außerhalb des Heaps (`T`: Variablen der
  Rahmen, Zwischenwerte) sind höchstens `rc`. Eine untere Schranke reicht.
* **Sperren**: Der Sperrzustand jeder `shared`-Zelle gibt genau die gehaltenen Sperren wieder
  (`Agree`). Die Sperren eines Rahmens sind die seiner Loans mit `shared`-Wurzel (`locksOf`).
* **Bereiche**: Jede aktive `shared`-Zelle (lebend, `rc > 0`, nicht in `Z`) hat einen Baum, ihren
  Bereich (`Foot`); die Bereiche sind paarweise getrennt (`HeapOk`). Ein Rahmen hält seine
  `own`-Bäume außerhalb aller Bereiche und Basen entweder außerhalb oder in einem Bereich, den ein
  wartender Rahmen gesperrt hat (`FrameC`).
-/

namespace FCres

set_option linter.unusedSectionVars false
variable [Bolt]

open LSet

/-! ## Summen ohne Mathlib -/

def sumTo (f : Nat → Nat) : Nat → Nat
  | 0 => 0
  | n + 1 => sumTo f n + f n

theorem sumTo_congr {f g : Nat → Nat} : ∀ {n : Nat}, (∀ i, i < n → f i = g i) → sumTo f n = sumTo g n
  | 0, _ => rfl
  | n + 1, h => by
    simp only [sumTo]
    rw [sumTo_congr (fun i hi => h i (Nat.lt_succ_of_lt hi)), h n (Nat.lt_succ_self n)]

theorem sumTo_le {f g : Nat → Nat} : ∀ {n : Nat}, (∀ i, i < n → f i ≤ g i) → sumTo f n ≤ sumTo g n
  | 0, _ => Nat.le_refl _
  | n + 1, h => by
    simp only [sumTo]
    exact Nat.add_le_add (sumTo_le (fun i hi => h i (Nat.lt_succ_of_lt hi))) (h n (Nat.lt_succ_self n))

/-- Ändert sich `f` nur an `j`, ändert sich die Summe um den Unterschied an `j`. -/
theorem sumTo_update {f g : Nat → Nat} {j : Nat} :
    ∀ {n : Nat}, j < n → (∀ i, i < n → i ≠ j → f i = g i) → sumTo f n + g j = sumTo g n + f j
  | 0, hj, _ => absurd hj (Nat.not_lt_zero _)
  | n + 1, hj, h => by
    simp only [sumTo]
    by_cases e : j = n
    · subst e
      rw [sumTo_congr (fun i hi => h i (Nat.lt_succ_of_lt hi) (Nat.ne_of_lt hi))]
      omega
    · have hj' : j < n := by omega
      have ih := sumTo_update hj' (fun i hi hne => h i (Nat.lt_succ_of_lt hi) hne)
      have hn := h n (Nat.lt_succ_self n) (Ne.symm e)
      omega

/-! ## Zählen -/

/-- Ein Wert `sh ℓ` zählt bei `ℓ`. -/
def shc (l : Loc) : Val → Nat
  | .sh m => if m = l then 1 else 0
  | _ => 0

def lcnt (l : Loc) : List Val → Nat
  | [] => 0
  | v :: vs => shc l v + lcnt l vs

theorem lcnt_append (l : Loc) : ∀ (vs ws : List Val), lcnt l (vs ++ ws) = lcnt l vs + lcnt l ws
  | [], _ => by simp [lcnt]
  | v :: vs, ws => by simp only [List.cons_append, lcnt, lcnt_append l vs ws]; omega

theorem lcnt_reverse (l : Loc) : ∀ (vs : List Val), lcnt l vs.reverse = lcnt l vs
  | [] => rfl
  | v :: vs => by
    rw [List.reverse_cons, lcnt_append, lcnt_reverse l vs]; simp only [lcnt]; omega

theorem shc_sh_self (l : Loc) : shc l (.sh l) = 1 := by simp [shc]

theorem shc_sh_ne {l m : Loc} (h : m ≠ l) : shc l (.sh m) = 0 := by simp [shc, h]

theorem shc_of_not_sh {v : Val} (h : ∀ m, v ≠ .sh m) (l : Loc) : shc l v = 0 := by
  cases v <;> simp [shc] at h ⊢

theorem shc_weak {v : Val} (h : v.weak) (l : Loc) : shc l v = 0 := by
  cases v <;> simp_all [shc, Val.weak]

/-- Die `sh`-Werte einer Umgebung. -/
def cntE (E : Env) (l : Loc) : Nat := lcnt l (E.map Prod.snd)

/-- Beitrag der Zelle `i` zum Zähler von `l`; Zellen in `Z` zählen nicht. -/
def ccnt (s : St) (Z : Loc → Bool) (l : Loc) (i : Loc) : Nat :=
  if Z i then 0 else
    match s.cell i with
    | some (.live _ fs _) => lcnt l (fs.map Prod.snd)
    | _ => 0

/-- Die `sh`-Werte im Heap. -/
def cnt (s : St) (Z : Loc → Bool) (l : Loc) : Nat := sumTo (ccnt s Z l) s.heap.size

theorem ccnt_set_ne {s : St} {Z : Loc → Bool} {l j i : Loc} {c : Cell} (h : j ≠ i) :
    ccnt (s.setCell j c) Z l i = ccnt s Z l i := by
  simp only [ccnt, St.cell_setCell_ne h]

/-- Eine Zelle mit denselben Feldern ändert keinen Zähler. -/
theorem cnt_set_same {s : St} {Z : Loc → Bool} {j : Loc} {c : CName} {fs : List (FName × Val)}
    {k k' : Option ShSt} (hj : s.cell j = some (.live c fs k)) (m : Loc) :
    cnt (s.setCell j (.live c fs k')) Z m = cnt s Z m := by
  simp only [cnt, St.size_setCell]
  apply sumTo_congr
  intro i hi
  by_cases e : j = i
  · subst e; simp only [ccnt, St.cell_setCell_self (St.cell_lt hj), hj]
  · exact ccnt_set_ne e

/-- Eine lebende Zelle außerhalb von `Z` mit neuen Feldern. -/
theorem cnt_set_live {s : St} {Z : Loc → Bool} {j : Loc} {c c' : CName} {fs fs' : List (FName × Val)}
    {k k' : Option ShSt} (hj : s.cell j = some (.live c fs k)) (hZ : Z j = false) (m : Loc) :
    cnt (s.setCell j (.live c' fs' k')) Z m + lcnt m (fs.map Prod.snd) =
      cnt s Z m + lcnt m (fs'.map Prod.snd) := by
  have hlt := St.cell_lt hj
  have := sumTo_update (f := ccnt (s.setCell j (.live c' fs' k')) Z m) (g := ccnt s Z m) hlt
    (fun i _ hne => ccnt_set_ne (Ne.symm hne))
  simp only [cnt, St.size_setCell]
  have h1 : ccnt (s.setCell j (.live c' fs' k')) Z m j = lcnt m (fs'.map Prod.snd) := by
    simp [ccnt, hZ, St.cell_setCell_self hlt]
  have h2 : ccnt s Z m j = lcnt m (fs.map Prod.snd) := by simp [ccnt, hZ, hj]
  rw [h1, h2] at this
  omega

/-- `j` in die Freigabe nehmen: Die Felder von `j` wandern aus `cnt` in den äußeren Anteil. -/
theorem cnt_zomb {s : St} {Z : Loc → Bool} {j : Loc} {c : CName} {fs : List (FName × Val)}
    {k : Option ShSt} (hj : s.cell j = some (.live c fs k)) (hZ : Z j = false) (m : Loc) :
    cnt s Z m = cnt s (fun i => Z i || i == j) m + lcnt m (fs.map Prod.snd) := by
  have hlt := St.cell_lt hj
  have := sumTo_update (f := ccnt s (fun i => Z i || i == j) m) (g := ccnt s Z m) hlt (by
    intro i _ hne
    simp only [ccnt]
    have : (i == j) = false := by simp [hne]
    simp [this])
  simp only [cnt]
  have h1 : ccnt s (fun i => Z i || i == j) m j = 0 := by simp [ccnt]
  have h2 : ccnt s Z m j = lcnt m (fs.map Prod.snd) := by simp [ccnt, hZ, hj]
  rw [h1, h2] at this
  omega

/-- Eine Zelle aus `Z` auf `†` setzen ändert keinen Zähler gegenüber `Z ∪ {j}`. -/
theorem cnt_dead {s : St} {Z : Loc → Bool} {j : Loc} (m : Loc) :
    cnt (s.setCell j .dead) Z m = cnt s (fun i => Z i || i == j) m := by
  simp only [cnt, St.size_setCell]
  apply sumTo_congr
  intro i hi
  by_cases e : j = i
  · subst e
    simp [ccnt, St.cell_setCell_self hi]
  · rw [ccnt_set_ne e]
    have : (i == j) = false := by simp; exact fun h => e h.symm
    simp [ccnt, this]

/-- Eine Zelle in `Z` auf `†` setzen ändert keinen Zähler. -/
theorem cnt_dead_Z {s : St} {Z : Loc → Bool} {j : Loc} (hZ : Z j = true) (m : Loc) :
    cnt (s.setCell j .dead) Z m = cnt s Z m := by
  rw [cnt_dead]
  simp only [cnt]
  apply sumTo_congr
  intro i _
  by_cases e : i = j
  · subst e; simp [ccnt, hZ]
  · have : (i == j) = false := by simp [e]
    simp [ccnt, this]

theorem cnt_mono_Z {s : St} {Z Z' : Loc → Bool} (h : ∀ i, Z i = true → Z' i = true) (m : Loc) :
    cnt s Z' m ≤ cnt s Z m := by
  apply sumTo_le
  intro i _
  simp only [ccnt]
  cases hz : Z i
  · cases Z' i <;> simp
  · simp [h i hz]

/-- Eine neue Zelle. -/
theorem cnt_push {s : St} {Z : Loc → Bool} (hZ : Z s.heap.size = false) (c : CName)
    (fs : List (FName × Val)) (k : Option ShSt) (m : Loc) :
    cnt ({ s with heap := s.heap.push (.live c fs k) } : St) Z m = cnt s Z m + lcnt m (fs.map Prod.snd) := by
  simp only [cnt, Array.size_push, sumTo]
  have h1 : sumTo (ccnt ({ s with heap := s.heap.push (.live c fs k) } : St) Z m) s.heap.size =
      sumTo (ccnt s Z m) s.heap.size := by
    apply sumTo_congr
    intro i hi
    simp only [ccnt, St.cell_push, Nat.ne_of_lt hi, ite_false]
  rw [h1]
  simp [ccnt, St.cell_push, hZ]

/-- Ändert sich nur die Zelle `j` und das nur an Zähler und Sperrzustand, bleiben die Zähler. -/
theorem cnt_congr {s s' : St} {Z : Loc → Bool} (hsz : s'.heap.size = s.heap.size)
    (h : ∀ i, i < s.heap.size → Z i = false → Sim (s'.cell i) (s.cell i)) (m : Loc) :
    cnt s' Z m = cnt s Z m := by
  simp only [cnt, hsz]
  apply sumTo_congr
  intro i hi
  simp only [ccnt]
  cases hz : Z i
  · have hs := h i hi hz
    simp only [ite_false, Bool.false_eq_true]
    cases h1 : s.cell i with
    | none =>
      rw [h1] at hs
      have : s'.cell i = none := by
        cases h2 : s'.cell i <;> rw [h2] at hs <;> simp_all [Sim]
      rw [this]
    | some c =>
      rw [h1] at hs
      cases c with
      | dead => rw [Sim.dd hs]
      | live c fs k =>
        obtain ⟨k', h2, _⟩ := Sim.lv hs
        rw [h2]
  · simp

theorem List.map_eq_self' {α : Type} {f : α → α} : ∀ {l : List α}, (∀ a ∈ l, f a = a) → l.map f = l
  | [], _ => rfl
  | a :: l, h => by
    simp only [List.map_cons]
    rw [h a List.mem_cons_self, List.map_eq_self' (fun b hb => h b (List.mem_cons_of_mem _ hb))]

/-- Die Felder nach `setField`. -/
theorem lcnt_setField (m : Loc) {f : FName} {v : Val} :
    ∀ {fs : List (FName × Val)}, (fs.map Prod.fst).Nodup → ∀ {w : Val},
      fs.find? (fun e => e.1 == f) = some (f, w) →
      lcnt m ((setField fs f v).map Prod.snd) + shc m w = lcnt m (fs.map Prod.snd) + shc m v
  | [], _, _, h => by simp at h
  | (g, u) :: fs, hnd, w, h => by
    simp only [List.map_cons, List.nodup_cons] at hnd
    by_cases hg : g = f
    · subst hg
      simp only [List.find?_cons, beq_self_eq_true] at h
      cases h
      have hrest : setField fs g v = fs := by
        unfold setField
        apply List.map_eq_self'
        intro e he
        have : e.1 ≠ g := fun h => hnd.1 (List.mem_map.mpr ⟨e, he, h⟩)
        simp [this]
      simp only [setField, List.map_cons, beq_self_eq_true, ite_true, lcnt] at hrest ⊢
      rw [show (fs.map fun e => if (e.1 == g) = true then (g, v) else e) = fs from hrest]
      omega
    · have hgf : (g == f) = false := by simp [hg]
      simp only [List.find?_cons, hgf] at h
      have ih := lcnt_setField m (v := v) hnd.2 h
      simp only [setField, List.map_cons, hgf, Bool.false_eq_true, ite_false, lcnt] at ih ⊢
      omega

/-- Umgebungen ohne doppelte Variablen. -/
theorem cntE_set {E : Env} (hnd : (E.map Prod.fst).Nodup) (x : Var) (v : Val) (m : Loc) :
    cntE (E.set x v) m + shc m ((E.get x).getD .bot) = cntE E m + shc m v := by
  unfold Env.set cntE Env.get
  split
  · rename_i hany
    induction E with
    | nil => simp at hany
    | cons e E ih =>
      obtain ⟨y, u⟩ := e
      simp only [List.map_cons, List.nodup_cons] at hnd
      by_cases hy : y = x
      · subst hy
        have hrest : E.map (fun e => if (e.1 == y) = true then (y, v) else e) = E := by
          apply List.map_eq_self'
          intro e he
          have : e.1 ≠ y := fun h => hnd.1 (List.mem_map.mpr ⟨e, he, h⟩)
          simp [this]
        simp only [List.map_cons, beq_self_eq_true, ite_true, List.find?_cons, Option.map_some,
          Option.getD_some, lcnt]
        rw [hrest]; omega
      · have hyx : (y == x) = false := by simp [hy]
        have hany' : (E.any fun e => e.1 == x) = true := by
          simp only [List.any_cons, hyx, Bool.false_or] at hany; exact hany
        have := ih hnd.2 hany'
        simp only [List.map_cons, hyx, Bool.false_eq_true, ite_false, lcnt, List.find?_cons] at this ⊢
        omega
  · rename_i hany
    have hf : E.find? (fun e => e.1 == x) = none := by
      rw [List.find?_eq_none]
      intro e he h
      exact hany (List.any_eq_true.mpr ⟨e, he, h⟩)
    simp [hf, lcnt, shc]
    omega

theorem envNd_set {E : Env} (hnd : (E.map Prod.fst).Nodup) (x : Var) (v : Val) :
    ((E.set x v).map Prod.fst).Nodup := by
  unfold Env.set
  split
  · have : (E.map fun e => if (e.1 == x) = true then (x, v) else e).map Prod.fst = E.map Prod.fst := by
      rw [List.map_map]
      apply List.map_congr_left
      intro e _
      by_cases h : e.1 = x <;> simp [h]
    rw [this]; exact hnd
  · rename_i hany
    simp only [List.map_cons, List.nodup_cons]
    refine ⟨fun h => hany ?_, hnd⟩
    obtain ⟨e, he, rfl⟩ := List.mem_map.mp h
    exact List.any_eq_true.mpr ⟨e, he, by simp⟩

/-! ## Sperren -/

def isRo : Kind → Nat
  | .ro => 1
  | .mut => 0

def isMut : Kind → Nat
  | .ro => 0
  | .mut => 1

def rcnt (H : List Held) (l : Loc) : Nat := (H.map fun h => if h.1 = l then isRo h.2 else 0).sum
def wcnt (H : List Held) (l : Loc) : Nat := (H.map fun h => if h.1 = l then isMut h.2 else 0).sum

@[simp] theorem rcnt_nil (l : Loc) : rcnt [] l = 0 := rfl
@[simp] theorem wcnt_nil (l : Loc) : wcnt [] l = 0 := rfl
theorem rcnt_cons (h : Held) (H : List Held) (l : Loc) :
    rcnt (h :: H) l = (if h.1 = l then isRo h.2 else 0) + rcnt H l := by simp [rcnt]
theorem wcnt_cons (h : Held) (H : List Held) (l : Loc) :
    wcnt (h :: H) l = (if h.1 = l then isMut h.2 else 0) + wcnt H l := by simp [wcnt]
theorem rcnt_append (A B : List Held) (l : Loc) : rcnt (A ++ B) l = rcnt A l + rcnt B l := by
  simp [rcnt, List.sum_append]
theorem wcnt_append (A B : List Held) (l : Loc) : wcnt (A ++ B) l = wcnt A l + wcnt B l := by
  simp [wcnt, List.sum_append]

/-- Ein Platz in der Liste der Sperren zählt. -/
theorem cnt_pos_of_mem {H : List Held} {l : Loc} {κ : Kind} (h : (l, κ) ∈ H) :
    0 < rcnt H l + wcnt H l := by
  induction H with
  | nil => simp at h
  | cons e H ih =>
    simp only [rcnt_cons, wcnt_cons]
    rcases List.mem_cons.mp h with h | h
    · subst h; cases κ <;> simp [isRo, isMut] <;> omega
    · have := ih h; omega

theorem mem_of_cnt_pos {H : List Held} {l : Loc} (h : 0 < rcnt H l + wcnt H l) : ∃ κ, (l, κ) ∈ H := by
  induction H with
  | nil => simp at h
  | cons e H ih =>
    simp only [rcnt_cons, wcnt_cons] at h
    by_cases he : e.1 = l
    · exact ⟨e.2, by rw [← he]; exact List.mem_cons_self⟩
    · simp only [he, ite_false, Nat.zero_add] at h
      obtain ⟨κ, hκ⟩ := ih h
      exact ⟨κ, List.mem_cons_of_mem _ hκ⟩

/-- `β` gibt `r` lesende und `w` schreibende Sperren wieder. -/
def Agree : Lock → Nat → Nat → Prop
  | .free, r, w => r = 0 ∧ w = 0
  | .reading n, r, w => r = n ∧ 0 < n ∧ w = 0
  | .writing, r, w => r = 0 ∧ w = 1

theorem agree_unique {b b' : Lock} {r w : Nat} (h : Agree b r w) (h' : Agree b' r w) : b = b' := by
  cases b <;> cases b' <;> simp only [Agree] at h h' <;> first | rfl | omega | (congr 1; omega)

theorem agree_acquire {b : Lock} {r w : Nat} {k : Kind} (hok : lockOk k b = true) (h : Agree b r w) :
    Agree (b.acquire k) (r + isRo k) (w + isMut k) := by
  cases k <;> cases b <;> simp_all [lockOk, Lock.acquire, Agree, isRo, isMut] <;> omega

theorem agree_release {b : Lock} {r w : Nat} {k : Kind} (h : Agree b (r + isRo k) (w + isMut k)) :
    ∃ b', b.release k = some b' ∧ Agree b' r w := by
  cases k <;> cases b <;> simp only [Agree, isRo, isMut] at h
  · omega
  · rename_i n
    obtain ⟨h1, h2, h3⟩ := h
    subst h1
    cases r with
    | zero => exact ⟨.free, rfl, by simp [Agree]; omega⟩
    | succ m => exact ⟨.reading (m + 1), rfl, by simp [Agree]; omega⟩
  · omega
  · omega
  · omega
  · exact ⟨.free, rfl, by simp [Agree]; omega⟩

/-- Ohne Sperre ist der Zustand frei. -/
theorem agree_free {b : Lock} (h : Agree b 0 0) : b = .free := agree_unique h (by simp [Agree])

/-- Eine schreibende Sperre ist die einzige. -/
theorem agree_mut_only {b : Lock} {H : List Held} {l : Loc} (h : Agree b (rcnt H l) (wcnt H l))
    (hm : (l, Kind.mut) ∈ H) : rcnt H l = 0 ∧ wcnt H l = 1 := by
  have hpos : 0 < wcnt H l := by
    clear h
    induction H with
    | nil => simp at hm
    | cons e H ih =>
      simp only [wcnt_cons]
      rcases List.mem_cons.mp hm with h | h
      · subst h; simp [isMut]; omega
      · have := ih h; omega
  cases b <;> simp only [Agree] at h <;> omega

/-- Zwei Sperren auf derselben Zelle, eine davon schreibend, widersprechen `Agree`. -/
theorem agree_two {b : Lock} {A B : List Held} {l : Loc} {κ : Kind}
    (h : Agree b (rcnt (A ++ B) l) (wcnt (A ++ B) l)) (hA : (l, Kind.mut) ∈ A) (hB : (l, κ) ∈ B) :
    False := by
  have h1 := agree_mut_only h (List.mem_append_left _ hA)
  have h2 := cnt_pos_of_mem hB
  have h3 := cnt_pos_of_mem (H := A) hA
  have : 0 < wcnt A l := by
    clear h h1 h2 h3
    induction A with
    | nil => simp at hA
    | cons e A ih =>
      simp only [wcnt_cons]
      rcases List.mem_cons.mp hA with h | h
      · subst h; simp [isMut]; omega
      · have := ih h; omega
  rw [rcnt_append, wcnt_append] at h1
  omega

/-- Die Sperren der Loans mit `shared`-Wurzel, in der Reihenfolge der Loans. -/
def lockOf (E : Env) (e : Kind × Place) : Option Held :=
  match E.get e.2.root with
  | some (.sh l) => some (l, e.1)
  | _ => none

def locksOf (L : Loans) (E : Env) : List Held := L.filterMap (lockOf E)

theorem locksOf_append (L L' : Loans) (E : Env) :
    locksOf (L ++ L') E = locksOf L E ++ locksOf L' E := by
  simp [locksOf, List.filterMap_append]

theorem locksOf_nil (E : Env) : locksOf [] E = [] := rfl

theorem locksOf_congr {L : Loans} {E E' : Env}
    (h : ∀ (j : Nat) (κ : Kind) (q : Place), L[j]? = some (κ, q) → E'.get q.root = E.get q.root) :
    locksOf L E' = locksOf L E := by
  induction L with
  | nil => rfl
  | cons e L ih =>
    simp only [locksOf, List.filterMap_cons] at ih ⊢
    have h0 : lockOf E' e = lockOf E e := by
      obtain ⟨κ, q⟩ := e
      simp only [lockOf, h 0 κ q rfl]
    rw [h0, ih (fun j κ q hj => h (j + 1) κ q hj)]

theorem mem_locksOf {L : Loans} {E : Env} {h : Held} :
    h ∈ locksOf L E ↔ ∃ (j : Nat) (q : Place), L[j]? = some (h.2, q) ∧ E.get q.root = some (.sh h.1) := by
  induction L with
  | nil => simp [locksOf]
  | cons e L ih =>
    simp only [locksOf, List.filterMap_cons] at ih ⊢
    obtain ⟨κ, q⟩ := e
    constructor
    · intro hm
      cases hl : lockOf E (κ, q) with
      | none =>
        rw [hl] at hm
        obtain ⟨j, q', h1, h2⟩ := ih.mp hm
        exact ⟨j + 1, q', h1, h2⟩
      | some h' =>
        rw [hl] at hm
        rcases List.mem_cons.mp hm with rfl | hm
        · simp only [lockOf] at hl
          split at hl <;> simp at hl
          rename_i l hq
          obtain ⟨rfl, rfl⟩ := hl
          exact ⟨0, q, rfl, hq⟩
        · obtain ⟨j, q', h1, h2⟩ := ih.mp hm
          exact ⟨j + 1, q', h1, h2⟩
    · rintro ⟨j, q', h1, h2⟩
      cases j with
      | zero =>
        simp only [List.getElem?_cons_zero, Option.some.injEq, Prod.mk.injEq] at h1
        obtain ⟨hk, hq⟩ := h1
        have : lockOf E (κ, q) = some h := by
          subst hk; subst hq; simp [lockOf, h2]
        rw [this]; exact List.mem_cons_self
      | succ j =>
        have := ih.mpr ⟨j, q', h1, h2⟩
        cases lockOf E (κ, q) with
        | none => exact this
        | some _ => exact List.mem_cons_of_mem _ this

/-! ## Bereiche -/

/-- Eine aktive `shared`-Zelle: lebend, Zähler positiv, nicht in der Freigabe. -/
def Active (s : St) (Z : Loc → Bool) (l : Loc) : Prop :=
  Z l = false ∧ ∃ c fs rc b, s.cell l = some (.live c fs (some ⟨rc + 1, b⟩))

/-- Die Bereiche aller aktiven `shared`-Zellen. -/
def Regs (s : St) (Z : Loc → Bool) : LSet := fun x => ∃ l, Active s Z l ∧ Foot s l x

/-- Die Bereiche, auf die `H` keine Sperre hält. -/
def Free (s : St) (Z : Loc → Bool) (H : List Held) : LSet :=
  fun x => ∃ l, Active s Z l ∧ (∀ κ, (l, κ) ∉ H) ∧ Foot s l x

/-- Was kein Rahmen besitzt: Bereiche und Zellen in der Freigabe. -/
def Foreign (s : St) (Z : Loc → Bool) : LSet := fun x => Regs s Z x ∨ Z x = true

theorem Free.regs {s : St} {Z : Loc → Bool} {H : List Held} {x : Loc} (h : Free s Z H x) :
    Regs s Z x := by
  obtain ⟨l, h1, _, h3⟩ := h; exact ⟨l, h1, h3⟩

theorem Free.mono {s : St} {Z : Loc → Bool} {H H' : List Held} (hH : ∀ h ∈ H, h ∈ H') {x : Loc}
    (h : Free s Z H' x) : Free s Z H x := by
  obtain ⟨l, h1, h2, h3⟩ := h
  exact ⟨l, h1, fun κ hm => h2 κ (hH _ hm), h3⟩

theorem Active.live {s : St} {Z : Loc → Bool} {l : Loc} (h : Active s Z l) : LiveAt s l := by
  obtain ⟨_, c, fs, rc, b, hc⟩ := h; exact ⟨c, fs, _, hc⟩

theorem Active.self {s : St} {Z : Loc → Bool} {l : Loc} (h : Active s Z l) : Regs s Z l :=
  ⟨l, h, Foot.self h.live⟩

/-! ## Die Invariante des Heaps -/

/-- Die Invariante für Zähler, Sperren und Bereiche; `T` zählt die `sh`-Werte außerhalb des
Heaps, `H` sind alle gehaltenen Sperren. -/
structure HeapOk (P : Program) (s : St) (Z : Loc → Bool) (T : Loc → Nat) (H : List Held) : Prop where
  count : ∀ l, 0 < cnt s Z l + T l → Z l = false ∧
    ∃ c fs rc b, s.cell l = some (.live c fs (some ⟨rc, b⟩)) ∧ cnt s Z l + T l ≤ rc
  tree : ∀ l, Active s Z l → ∃ c fs k F, s.cell l = some (.live c fs k) ∧ ObjT P s l c F
  disj : ∀ l l', l ≠ l' → Active s Z l → Active s Z l' → Disj (Foot s l) (Foot s l')
  agree : ∀ l c fs rc b, s.cell l = some (.live c fs (some ⟨rc, b⟩)) → Agree b (rcnt H l) (wcnt H l)
  held : ∀ h ∈ H, Active s Z h.1
  zomb : ∀ l, Z l = true → (∃ c fs k, s.cell l = some (.live c fs k) ∧ ∀ e, k = some e → e.rc = 0) ∧
    ¬ Regs s Z l
  nob : ¬ Bolt.allowed → ∀ l c fs e, s.cell l ≠ some (.live c fs (some e))

/-- Was ein laufender Rahmen von den wartenden weiß: die Menge in Freigabe, deren `sh`-Werte und
deren Sperren. -/
structure Outer where
  Z : Loc → Bool
  X : Loc → Nat
  H : List Held
  /-- Die Ziele der Basen, die in gesperrten Bereichen liegen dürfen; alle anderen Basen bleiben
  von den Bereichen getrennt. -/
  B : Loc → Prop

/-- Die Bedingungen eines Rahmens an Bereiche und Sperren. -/
structure FrameC (Γ : Ctx) (L : Loans) (s : St) (E : Env) (G : Ghost) (o : Outer) : Prop where
  envNd : (E.map Prod.fst).Nodup
  own : ∀ y C z l, Γ.get y = some (.own C, z) → E.get y = some (.own l) → Disj (Foot s l) (Foreign s o.Z)
  base : ∀ y κ C z lb, G y = none → Γ.get y = some (brw κ C, z) → E.get y = some (.ref lb) →
    Disj (Foot s lb) (Foreign s o.Z) ∨
      ∃ l κ', Active s o.Z l ∧ Foot s l lb ∧ (l, κ') ∈ o.H ∧ (κ = .mut → κ' = .mut)
  opin : ∀ h ∈ o.H, 0 < o.X h.1
  bfree : ∀ y κ C z lb, G y = none → Γ.get y = some (brw κ C, z) → E.get y = some (.ref lb) →
    ¬ o.B lb → Disj (Foot s lb) (Foreign s o.Z)

/-- Die Invariante des Heaps aus der Sicht eines Rahmens, mit `W` Zwischenwerten. -/
def HeapC (P : Program) (L : Loans) (s : St) (E : Env) (o : Outer) (W : Loc → Nat) : Prop :=
  HeapOk P s o.Z (fun l => o.X l + cntE E l + W l) (locksOf L E ++ o.H)

/-! ## Hilfssätze -/

variable {P : Program}

theorem HeapOk.shared_of_sh {s : St} {Z : Loc → Bool} {T : Loc → Nat} {H : List Held}
    (hH : HeapOk P s Z T H) {l : Loc} (hT : 0 < T l) :
    Z l = false ∧ ∃ c fs rc b, s.cell l = some (.live c fs (some ⟨rc + 1, b⟩)) := by
  obtain ⟨hz, c, fs, rc, b, hc, hle⟩ := hH.count l (by omega)
  obtain ⟨r, rfl⟩ : ∃ r, rc = r + 1 := ⟨rc - 1, by omega⟩
  exact ⟨hz, c, fs, r, b, hc⟩

theorem HeapOk.active_of_sh {s : St} {Z : Loc → Bool} {T : Loc → Nat} {H : List Held}
    (hH : HeapOk P s Z T H) {l : Loc} (hT : 0 < T l) : Active s Z l :=
  hH.shared_of_sh hT

theorem HeapOk.mono_T {s : St} {Z : Loc → Bool} {T T' : Loc → Nat} {H : List Held}
    (hH : HeapOk P s Z T H) (hT : ∀ l, T' l ≤ T l) : HeapOk P s Z T' H := by
  refine ⟨fun l hl => ?_, hH.tree, hH.disj, hH.agree, hH.held, hH.zomb, hH.nob⟩
  by_cases h0 : 0 < cnt s Z l + T l
  · obtain ⟨hz, c, fs, rc, b, hc, hle⟩ := hH.count l h0
    exact ⟨hz, c, fs, rc, b, hc, by have := hT l; omega⟩
  · have := hT l; omega

theorem HeapOk.congr_T {s : St} {Z : Loc → Bool} {T T' : Loc → Nat} {H : List Held}
    (hH : HeapOk P s Z T H) (hT : ∀ l, T' l = T l) : HeapOk P s Z T' H :=
  hH.mono_T (fun l => Nat.le_of_eq (hT l))

theorem HeapOk.congr_H {s : St} {Z : Loc → Bool} {T : Loc → Nat} {H H' : List Held}
    (hH : HeapOk P s Z T H) (hr : ∀ l, rcnt H' l = rcnt H l) (hw : ∀ l, wcnt H' l = wcnt H l)
    (hm : ∀ h ∈ H', ∃ κ, (h.1, κ) ∈ H) : HeapOk P s Z T H' := by
  refine ⟨hH.count, hH.tree, hH.disj, fun l c fs rc b hc => by rw [hr, hw]; exact hH.agree l c fs rc b hc,
    fun h hh => ?_, hH.zomb, hH.nob⟩
  obtain ⟨κ, hκ⟩ := hm h hh
  exact hH.held (h.1, κ) hκ

/-- Ein `sh`-Wert einer Variablen zählt. -/
theorem cntE_pos {E : Env} {x : Var} {l : Loc} (h : E.get x = some (.sh l)) : 0 < cntE E l := by
  unfold Env.get at h
  unfold cntE
  induction E with
  | nil => simp at h
  | cons e E ih =>
    simp only [List.find?_cons] at h
    simp only [List.map_cons, lcnt]
    split at h
    · simp at h; rw [h]; simp [shc]; omega
    · have := ih h; omega

/-- Was eine `shared`-Variable hält, lebt (die Form `ShOk` aus `Frame.lean`). -/
theorem HeapOk.shOk {s : St} {Z : Loc → Bool} {T : Loc → Nat} {H : List Held}
    (hH : HeapOk P s Z T H) {E : Env} (hT : ∀ l, cntE E l ≤ T l) : ShOk P s E := by
  intro x l hx
  have hpos : 0 < T l := Nat.lt_of_lt_of_le (cntE_pos hx) (hT l)
  obtain ⟨hz, c, fs, rc, b, hc⟩ := hH.shared_of_sh hpos
  obtain ⟨c', fs', k', F, hc', hO⟩ := hH.tree l ⟨hz, c, fs, rc, b, hc⟩
  rw [hc] at hc'; cases hc'
  exact ⟨c, fs, _, F, hc, hO⟩

theorem HeapC.shOk {L : Loans} {s : St} {E : Env} {o : Outer} {W : Loc → Nat}
    (hH : HeapC P L s E o W) : ShOk P s E :=
  HeapOk.shOk hH (fun l => by omega)

/-- Ohne `⚡` gibt es keine `shared`-Zelle; eine `shared`-Wurzel erlaubt `⚡`. -/
theorem HeapOk.bolt {s : St} {Z : Loc → Bool} {T : Loc → Nat} {H : List Held}
    (hH : HeapOk P s Z T H) {l : Loc} {c : CName} {fs : List (FName × Val)} {e : ShSt}
    (hc : s.cell l = some (.live c fs (some e))) : Bolt.allowed :=
  Classical.byContradiction fun hb => hH.nob hb l c fs e hc

/-! ## Bereiche unter Änderungen -/

/-- Bleiben alle Zellen bis auf Zähler und Sperrzustand, bleiben die Bereiche. -/
theorem foot_allSim {s s' : St} (h : ∀ x, Sim (s'.cell x) (s.cell x)) (l : Loc) :
    Foot s' l = Foot s l := by
  funext w; apply propext; constructor
  · rintro ⟨π, r⟩; exact ⟨π, foot_same' (fun w _ => Sim.symm (h w)) r⟩
  · rintro ⟨π, r⟩; exact ⟨π, foot_same' (fun w _ => h w) r⟩

/-- Ein gesperrter Bereich liegt außerhalb von `A` und den ungesperrten Bereichen und bleibt. -/
theorem HeapOk.foot_locked {s : St} {Z : Loc → Bool} {T : Loc → Nat} {H : List Held}
    (hH : HeapOk P s Z T H) {s' : St} {A : LSet}
    (hu : ∀ x, x < s.heap.size → ¬ (A x ∨ Free s Z H x) → Sim (s'.cell x) (s.cell x))
    (hA : Disj A (Regs s Z)) (hk : Keep s s') {m : Loc} {κ : Kind} (hm : (m, κ) ∈ H) :
    Foot s' m = Foot s m := by
  have hact := hH.held _ hm
  obtain ⟨c, fs, k, F, _, hO⟩ := hH.tree m hact
  refine foot_same hO (fun w hw => hu w (hO.lt hw) ?_) hk
  have hwf : Foot s m w := (hO.foot w).mp hw
  rintro (h | ⟨m', ha', hun, hw'⟩)
  · exact hA w h ⟨m, hact, hwf⟩
  · have hne : m' ≠ m := fun e => hun κ (e ▸ hm)
    exact hH.disj m' m hne ha' hact w hw' hwf

/-- Neue ungesperrte Bereiche kommen aus alten ungesperrten Bereichen, aus `A` oder sind neu. -/
theorem Free.back {s : St} {Z : Loc → Bool} {T : Loc → Nat} {H : List Held}
    (hH : HeapOk P s Z T H) {s' : St} {T' : Loc → Nat} (hH' : HeapOk P s' Z T' H) {A : LSet}
    (hu : ∀ x, x < s.heap.size → ¬ (A x ∨ Free s Z H x) → Sim (s'.cell x) (s.cell x))
    (hA : Disj A (Regs s Z)) (hk : Keep s s')
    (hregs : ∀ x, Regs s' Z x → Regs s Z x ∨ A x ∨ s.heap.size ≤ x) :
    ∀ x, Free s' Z H x → Free s Z H x ∨ A x ∨ s.heap.size ≤ x := by
  intro x hx
  obtain ⟨m, ha, hun, hxm⟩ := hx
  rcases hregs x ⟨m, ha, hxm⟩ with ⟨m', ha', hxm'⟩ | h | h
  · by_cases hl : ∃ κ, (m', κ) ∈ H
    · obtain ⟨κ, hκ⟩ := hl
      have he := hH.foot_locked hu hA hk hκ
      have hxm'' : Foot s' m' x := by rw [he]; exact hxm'
      have hne : m ≠ m' := fun e => hun κ (e ▸ hκ)
      exact (hH'.disj m m' hne ha (hH'.held _ hκ) x hxm hxm'').elim
    · exact Or.inl ⟨m', ha', fun κ hκ => hl ⟨κ, hκ⟩, hxm'⟩
  · exact Or.inr (Or.inl h)
  · exact Or.inr (Or.inr h)

/-- Den Zähler einer Zelle ändern (Sperrzustand bleibt). -/
theorem HeapOk.setRc {s : St} {Z : Loc → Bool} {T : Loc → Nat} {H : List Held}
    (hH : HeapOk P s Z T H) {l : Loc} {c : CName} {fs : List (FName × Val)} {rc : Nat} {b : Lock}
    (hc : s.cell l = some (.live c fs (some ⟨rc, b⟩))) (hZ : Z l = false) {T' : Loc → Nat} {rc' : Nat}
    (hT : ∀ m, m ≠ l → T' m = T m) (hle : cnt s Z l + T' l ≤ rc') (hrc : 0 < rc' → 0 < rc)
    (hheld : ∀ h ∈ H, h.1 = l → 0 < rc') :
    HeapOk P (s.setCell l (.live c fs (some ⟨rc', b⟩))) Z T' H := by
  have hlt := St.cell_lt hc
  obtain ⟨s', hs'⟩ : ∃ s', s' = s.setCell l (.live c fs (some ⟨rc', b⟩)) := ⟨_, rfl⟩
  rw [← hs']
  have hsim : ∀ x, Sim (s'.cell x) (s.cell x) := by
    intro x
    rw [hs']
    by_cases e : x = l
    · subst e; rw [St.cell_setCell_self hlt, hc]; exact Sim.setSh
    · rw [St.cell_setCell_ne (Ne.symm e)]; exact Sim.refl _
  have hcnt : ∀ m, cnt s' Z m = cnt s Z m := fun m => by rw [hs']; exact cnt_set_same hc m
  have hkeep : Keep s s' := by
    rw [hs']
    exact Keep.setLive hc (fun e he => by
      cases he
      refine ⟨⟨rc', b⟩, rfl, fun h0 => ?_⟩
      simp only at h0 ⊢
      cases Nat.eq_zero_or_pos rc' with
      | inl h => exact h
      | inr h => have := hrc h; omega)
  have hcl : s'.cell l = some (.live c fs (some ⟨rc', b⟩)) := by rw [hs']; exact St.cell_setCell_self hlt
  have hne : ∀ m, m ≠ l → s'.cell m = s.cell m := fun m e => by
    rw [hs']; exact St.cell_setCell_ne (Ne.symm e)
  have hact : ∀ m, Active s' Z m → Active s Z m := by
    rintro m ⟨hz, c', fs', r, b', hm⟩
    refine ⟨hz, ?_⟩
    by_cases e : m = l
    · subst e; rw [hcl] at hm; cases hm
      obtain ⟨r', rfl⟩ : ∃ r', rc = r' + 1 := ⟨rc - 1, by have := hrc (by omega); omega⟩
      exact ⟨c, fs, r', b, hc⟩
    · rw [hne m e] at hm; exact ⟨c', fs', r, b', hm⟩
  have hfoot := foot_allSim hsim
  have hregs : ∀ x, Regs s' Z x → Regs s Z x := by
    rintro x ⟨m, ha, hx⟩; exact ⟨m, hact m ha, by rw [← hfoot]; exact hx⟩
  refine ⟨fun m hm => ?_, fun m ha => ?_, fun m m' hmm ha ha' => ?_, fun m c' fs' r b' hm => ?_,
    fun h hh => ?_, fun m hm => ?_, fun hb => ?_⟩
  · rw [hcnt] at hm ⊢
    by_cases e : m = l
    · subst e; exact ⟨hZ, c, fs, rc', b, hcl, hle⟩
    · rw [hT m e] at hm ⊢
      obtain ⟨hz, c', fs', r, b', hm', hle'⟩ := hH.count m hm
      exact ⟨hz, c', fs', r, b', by rw [hne m e]; exact hm', hle'⟩
  · obtain ⟨c', fs', k', F, hm, hO⟩ := hH.tree m (hact m ha)
    obtain ⟨k'', hm', _⟩ := Sim.lv (by rw [← hm]; exact hsim m : Sim (s'.cell m) (some (.live c' fs' k')))
    exact ⟨c', fs', k'', F, hm', hO.frame (fun x _ => hsim x) hkeep⟩
  · rw [hfoot, hfoot]; exact hH.disj m m' hmm (hact m ha) (hact m' ha')
  · by_cases e : m = l
    · subst e; rw [hcl] at hm; cases hm; exact hH.agree _ c fs rc b hc
    · rw [hne m e] at hm; exact hH.agree m c' fs' r b' hm
  · obtain ⟨hz, c', fs', r, b', hm⟩ := hH.held h hh
    refine ⟨hz, ?_⟩
    by_cases e : h.1 = l
    · rw [e, hcl]
      rw [e, hc] at hm; cases hm
      obtain ⟨r', hr'⟩ : ∃ r', rc' = r' + 1 := ⟨rc' - 1, by have := hheld h hh e; omega⟩
      rw [hr']; exact ⟨c, fs, r', b, rfl⟩
    · rw [hne _ e]; exact ⟨c', fs', r, b', hm⟩
  · have hml : m ≠ l := fun e => by rw [e, hZ] at hm; cases hm
    obtain ⟨h1, h2⟩ := hH.zomb m hm
    exact ⟨by rw [hne m hml]; exact h1, fun h => h2 (hregs m h)⟩
  · exact fun l' c' fs' e' _ => hb (hH.bolt hc)

/-- Eine Zelle, deren Felder freigegeben werden, wandert in `Z`. -/
theorem HeapOk.zombAdd {s : St} {Z : Loc → Bool} {X : Loc → Nat} {H : List Held}
    (hH : HeapOk P s Z X H) {l : Loc} {c : CName} {fs : List (FName × Val)} {k : Option ShSt}
    (hc : s.cell l = some (.live c fs k)) (hk : ∀ e, k = some e → e.rc = 0) (hZ : Z l = false)
    (hR : ¬ Regs s Z l) :
    HeapOk P s (fun i => Z i || i == l) (fun m => X m + lcnt m (fs.map Prod.snd).reverse) H := by
  have hna : ∀ m, Active s (fun i => Z i || i == l) m → Active s Z m := by
    rintro m ⟨hz, h⟩
    exact ⟨by simp at hz; exact hz.1, h⟩
  have hnl : ¬ Active s Z l := by
    rintro ⟨_, c', fs', r, b, hc'⟩
    rw [hc] at hc'; cases hc'
    have := hk _ rfl; simp at this
  have hact : ∀ m, Active s Z m → Active s (fun i => Z i || i == l) m := by
    intro m ha
    have hml : m ≠ l := fun e => hnl (e ▸ ha)
    exact ⟨by simp [ha.1, hml], ha.2⟩
  have hregs : ∀ x, Regs s (fun i => Z i || i == l) x → Regs s Z x := by
    rintro x ⟨m, ha, hx⟩; exact ⟨m, hna m ha, hx⟩
  refine ⟨fun m hm => ?_, fun m ha => hH.tree m (hna m ha), fun m m' hmm ha ha' =>
    hH.disj m m' hmm (hna m ha) (hna m' ha'), hH.agree, fun h hh => hact _ (hH.held h hh),
    fun m hm => ?_, hH.nob⟩
  · have hs := cnt_zomb hc hZ m
    rw [lcnt_reverse] at hm ⊢
    have hm' : 0 < cnt s Z m + X m := by omega
    obtain ⟨hz, c', fs', rc, b, hm'', hle⟩ := hH.count m hm'
    have hml : m ≠ l := by
      intro e; subst e; rw [hc] at hm''; cases hm''
      have := hk _ rfl; simp at this; omega
    exact ⟨by simp [hz, hml], c', fs', rc, b, hm'', by omega⟩
  · by_cases e : m = l
    · subst e
      exact ⟨⟨c, fs, k, hc, hk⟩, fun h => hR (hregs m h)⟩
    · have hz : Z m = true := by simp [e] at hm; exact hm
      obtain ⟨h1, h2⟩ := hH.zomb m hz
      exact ⟨h1, fun h => h2 (hregs m h)⟩

theorem keep_kill {s : St} {l : Loc} {c : CName} {fs : List (FName × Val)} {k : Option ShSt}
    (hc : s.cell l = some (.live c fs k)) : Keep s (s.setCell l .dead) := by
  have hlt := St.cell_lt hc
  refine ⟨by simp, fun x c' fs' k' h => ?_, fun x h => ?_, fun x c' fs' e h => ?_,
    fun x c' fs' b h => ?_⟩
  · by_cases hx : x = l
    · subst hx; left; exact St.cell_setCell_self hlt
    · right; exact ⟨fs', k', by rw [St.cell_setCell_ne (Ne.symm hx)]; exact h⟩
  · by_cases hx : x = l
    · subst hx; exact St.cell_setCell_self hlt
    · rw [St.cell_setCell_ne (Ne.symm hx)]; exact h
  · by_cases hx : x = l
    · subst hx; left; exact St.cell_setCell_self hlt
    · right; exact ⟨fs', e, by rw [St.cell_setCell_ne (Ne.symm hx)]; exact h⟩
  · by_cases hx : x = l
    · subst hx; left; exact St.cell_setCell_self hlt
    · right; exact ⟨fs', b, by rw [St.cell_setCell_ne (Ne.symm hx)]; exact h⟩

/-- Die Zelle aus `Z ∪ {l}` auf `†` setzen. -/
theorem HeapOk.kill {s : St} {Z : Loc → Bool} {X : Loc → Nat} {H : List Held} {l : Loc}
    (hH : HeapOk P s (fun i => Z i || i == l) X H) (hZ : Z l = false) (hc : LiveAt s l) :
    HeapOk P (s.setCell l .dead) Z X H := by
  obtain ⟨c, fs, k, hc⟩ := hc
  have hlt := St.cell_lt hc
  obtain ⟨s', hs'⟩ : ∃ s', s' = s.setCell l .dead := ⟨_, rfl⟩
  rw [← hs']
  have hcl : s'.cell l = some .dead := by rw [hs']; exact St.cell_setCell_self hlt
  have hne : ∀ m, m ≠ l → s'.cell m = s.cell m := fun m e => by
    rw [hs']; exact St.cell_setCell_ne (Ne.symm e)
  have hkeep : Keep s s' := by rw [hs']; exact keep_kill hc
  have hZl : (fun i => Z i || i == l) l = true := by simp
  have hlR := (hH.zomb l hZl).2
  have hZ' : ∀ m, m ≠ l → (Z m || m == l) = Z m := fun m e => by simp [e]
  have hact : ∀ m, Active s' Z m → Active s (fun i => Z i || i == l) m ∧ m ≠ l := by
    rintro m ⟨hz, c', fs', r, b, hm⟩
    have hml : m ≠ l := fun e => by subst e; rw [hcl] at hm; cases hm
    rw [hne m hml] at hm
    exact ⟨⟨by simp [hz, hml], c', fs', r, b, hm⟩, hml⟩
  have hfoot : ∀ m, Active s (fun i => Z i || i == l) m → Foot s' m = Foot s m := by
    intro m ha
    obtain ⟨c', fs', k', F, _, hO⟩ := hH.tree m ha
    refine foot_same hO (fun w hw => ?_) hkeep
    have hwl : w ≠ l := fun e => hlR ⟨m, ha, e ▸ (hO.foot w).mp hw⟩
    exact Sim.of_eq (hne w hwl)
  have hregs : ∀ x, Regs s' Z x → Regs s (fun i => Z i || i == l) x := by
    rintro x ⟨m, ha, hx⟩
    obtain ⟨ha', _⟩ := hact m ha
    exact ⟨m, ha', by rw [← hfoot m ha']; exact hx⟩
  refine ⟨fun m hm => ?_, fun m ha => ?_, fun m m' hmm ha ha' => ?_, fun m c' fs' r b hm => ?_,
    fun h hh => ?_, fun m hm => ?_, fun hb => ?_⟩
  · have e1 : cnt s' Z m = cnt s (fun i => Z i || i == l) m := by rw [hs']; exact cnt_dead m
    rw [e1] at hm ⊢
    obtain ⟨hz, c', fs', r, b, hm', hle⟩ := hH.count m hm
    have hml : m ≠ l := fun e => by subst e; simp at hz
    exact ⟨by rw [← hZ' m hml]; exact hz, c', fs', r, b, by rw [hne m hml]; exact hm', hle⟩
  · obtain ⟨ha', hml⟩ := hact m ha
    obtain ⟨c', fs', k', F, hm, hO⟩ := hH.tree m ha'
    refine ⟨c', fs', k', F, by rw [hne m hml]; exact hm, hO.frame (fun w hw => ?_) hkeep⟩
    have hwl : w ≠ l := fun e => hlR ⟨m, ha', e ▸ (hO.foot w).mp hw⟩
    exact Sim.of_eq (hne w hwl)
  · obtain ⟨ha1, _⟩ := hact m ha
    obtain ⟨ha2, _⟩ := hact m' ha'
    rw [hfoot m ha1, hfoot m' ha2]; exact hH.disj m m' hmm ha1 ha2
  · have hml : m ≠ l := fun e => by subst e; rw [hcl] at hm; cases hm
    rw [hne m hml] at hm; exact hH.agree m c' fs' r b hm
  · obtain ⟨hz, c', fs', r, b, hm⟩ := hH.held h hh
    have hml : h.1 ≠ l := fun e => by rw [e] at hz; simp at hz
    exact ⟨by rw [← hZ' _ hml]; exact hz, c', fs', r, b, by rw [hne _ hml]; exact hm⟩
  · have hml : m ≠ l := fun e => by rw [e, hZ] at hm; cases hm
    obtain ⟨h1, h2⟩ := hH.zomb m (by rw [hZ' m hml]; exact hm)
    exact ⟨by rw [hne m hml]; exact h1, fun h => h2 (hregs m h)⟩
  · intro m c' fs' e hm
    by_cases hml : m = l
    · subst hml; rw [hcl] at hm; cases hm
    · rw [hne m hml] at hm; exact hH.nob hb m c' fs' e hm

theorem HeapOk.regs_kill {s : St} {Z : Loc → Bool} {X : Loc → Nat} {H : List Held} {l : Loc}
    (hH : HeapOk P s (fun i => Z i || i == l) X H) (hc : LiveAt s l) {x : Loc}
    (hx : Regs (s.setCell l .dead) Z x) : Regs s (fun i => Z i || i == l) x := by
  obtain ⟨c, fs, k, hc⟩ := hc
  have hlt := St.cell_lt hc
  have hlR := (hH.zomb l (by simp)).2
  obtain ⟨m, ⟨hz, c', fs', r, b, hm⟩, hxm⟩ := hx
  have hml : m ≠ l := fun e => by subst e; rw [St.cell_setCell_self hlt] at hm; cases hm
  rw [St.cell_setCell_ne (Ne.symm hml)] at hm
  have ha : Active s (fun i => Z i || i == l) m := ⟨by simp [hz, hml], c', fs', r, b, hm⟩
  obtain ⟨c'', fs'', k'', F, _, hO⟩ := hH.tree m ha
  have hf : Foot (s.setCell l .dead) m = Foot s m := by
    refine foot_same hO (fun w hw => ?_) (keep_kill hc)
    have hwl : w ≠ l := fun e => hlR ⟨m, ha, e ▸ (hO.foot w).mp hw⟩
    exact Sim.of_eq (St.cell_setCell_ne (Ne.symm hwl))
  exact ⟨m, ha, by rw [← hf]; exact hxm⟩

theorem Foot.of_prefix {s : St} {l x y : Loc} {π ρ : List FName} (hπ : Reach s l π x)
    (hρ : ρ <+: π) (hy : Reach s l ρ y) : Foot s y x := by
  obtain ⟨τ, rfl⟩ := hρ
  obtain ⟨m, h1, h2⟩ := Reach.split hπ
  have := h1.det hy; subst this
  exact ⟨τ, h2⟩

/-- Ein gesperrter Bereich bleibt auf dem Weg zu einem Objekt außerhalb von `A`, wenn `A` nach
unten abgeschlossen ist. -/
theorem HeapOk.reach_locked {s : St} {Z : Loc → Bool} {T : Loc → Nat} {H H₀ : List Held}
    (hH : HeapOk P s Z T H) (h0 : ∀ h ∈ H₀, h ∈ H) {s' : St} {A : LSet}
    (hu : ∀ x, x < s.heap.size → ¬ (A x ∨ Free s Z H₀ x) → Sim (s'.cell x) (s.cell x))
    (hAc : ∀ y z, A y → Foot s y z → A z) {m : Loc} {κ : Kind} (hm : (m, κ) ∈ H₀)
    {π : List FName} {x : Loc} (hx : Reach s m π x) (hxA : ¬ A x) : Reach s' m π x := by
  have hact := hH.held _ (h0 _ hm)
  have hnot : ∀ y, Foot s m y → Foot s y x → ¬ (A y ∨ Free s Z H₀ y) := by
    rintro y hy hyx (h | ⟨m', ha', hun, hy'⟩)
    · exact hxA (hAc y x h hyx)
    · have hne : m' ≠ m := fun e => hun κ (e ▸ hm)
      exact hH.disj m' m hne ha' hact y hy' hy
  have hlt : ∀ y, Foot s m y → y < s.heap.size := by
    rintro y ⟨ρ, r⟩; obtain ⟨c, fs, k, hc⟩ := r.live_end; exact St.cell_lt hc
  refine hx.stable (fun ρ y hρ _ hy => hu y (hlt y ⟨ρ, hy⟩) (hnot y ⟨ρ, hy⟩ (Foot.of_prefix hx hρ hy)))
    (hx.live_end.sim (hu x (hlt x ⟨π, hx⟩) (hnot x ⟨π, hx⟩ (Foot.self hx.live_end))))

/-- Wie `Free.back`, mit einer nach unten abgeschlossenen Menge `A` und den Sperren `H₀ ⊆ H`. -/
theorem Free.back' {s : St} {Z : Loc → Bool} {T : Loc → Nat} {H H₀ : List Held}
    (hH : HeapOk P s Z T H) {s' : St} {T' : Loc → Nat} {H' : List Held} (hH' : HeapOk P s' Z T' H')
    (h0 : ∀ h ∈ H₀, h ∈ H) (h0' : ∀ h ∈ H₀, h ∈ H') {A : LSet}
    (hu : ∀ x, x < s.heap.size → ¬ (A x ∨ Free s Z H₀ x) → Sim (s'.cell x) (s.cell x))
    (hAc : ∀ y z, A y → Foot s y z → A z)
    (hregs : ∀ x, Regs s' Z x → Regs s Z x ∨ A x ∨ s.heap.size ≤ x) :
    ∀ x, Free s' Z H₀ x → Free s Z H₀ x ∨ A x ∨ s.heap.size ≤ x := by
  intro x hx
  obtain ⟨m, ha, hun, hxm⟩ := hx
  rcases hregs x ⟨m, ha, hxm⟩ with ⟨m', ha', hxm'⟩ | h | h
  · by_cases hxA : A x
    · exact Or.inr (Or.inl hxA)
    by_cases hl : ∃ κ, (m', κ) ∈ H₀
    · obtain ⟨κ, hκ⟩ := hl
      obtain ⟨π, r⟩ := hxm'
      have r' := hH.reach_locked h0 hu hAc hκ r hxA
      have hne : m ≠ m' := fun e => hun κ (e ▸ hκ)
      exact (hH'.disj m m' hne ha (hH'.held _ (h0' _ hκ)) x hxm ⟨π, r'⟩).elim
    · exact Or.inl ⟨m', ha', fun κ hκ => hl ⟨κ, hκ⟩, hxm'⟩
  · exact Or.inr (Or.inl h)
  · exact Or.inr (Or.inr h)

/-- Den Sperrzustand einer Zelle ändern (Zähler bleibt). -/
theorem HeapOk.setLock {s : St} {Z : Loc → Bool} {T : Loc → Nat} {H : List Held}
    (hH : HeapOk P s Z T H) {l : Loc} {c : CName} {fs : List (FName × Val)} {rc : Nat} {b b' : Lock}
    (hc : s.cell l = some (.live c fs (some ⟨rc, b⟩))) {H' : List Held}
    (hcnt : ∀ m, m ≠ l → rcnt H' m = rcnt H m ∧ wcnt H' m = wcnt H m)
    (hag : Agree b' (rcnt H' l) (wcnt H' l)) (hheld : ∀ h ∈ H', Active s Z h.1) :
    HeapOk P (s.setCell l (.live c fs (some ⟨rc, b'⟩))) Z T H' := by
  have hlt := St.cell_lt hc
  obtain ⟨s', hs'⟩ : ∃ s', s' = s.setCell l (.live c fs (some ⟨rc, b'⟩)) := ⟨_, rfl⟩
  rw [← hs']
  have hcl : s'.cell l = some (.live c fs (some ⟨rc, b'⟩)) := by rw [hs']; exact St.cell_setCell_self hlt
  have hne : ∀ m, m ≠ l → s'.cell m = s.cell m := fun m e => by
    rw [hs']; exact St.cell_setCell_ne (Ne.symm e)
  have hsim : ∀ x, Sim (s'.cell x) (s.cell x) := by
    intro x
    by_cases e : x = l
    · subst e; rw [hcl, hc]; exact Sim.setSh
    · rw [hne x e]; exact Sim.refl _
  have hc' : ∀ m, cnt s' Z m = cnt s Z m := fun m => by rw [hs']; exact cnt_set_same hc m
  have hkeep : Keep s s' := by
    rw [hs']; exact Keep.setLive hc (fun e he => by cases he; exact ⟨⟨rc, b'⟩, rfl, id⟩)
  have hact : ∀ m, Active s' Z m ↔ Active s Z m := by
    intro m
    by_cases e : m = l
    · subst e
      constructor
      · rintro ⟨hz, c', fs', r, b'', hm⟩; rw [hcl] at hm; cases hm; exact ⟨hz, c, fs, r, b, hc⟩
      · rintro ⟨hz, c', fs', r, b'', hm⟩; rw [hc] at hm; cases hm; exact ⟨hz, c, fs, r, b', hcl⟩
    · simp only [Active, hne m e]
  have hfoot := foot_allSim hsim
  have hregs : ∀ x, Regs s' Z x ↔ Regs s Z x := by
    intro x; constructor
    · rintro ⟨m, ha, hx⟩; exact ⟨m, (hact m).mp ha, by rw [← hfoot]; exact hx⟩
    · rintro ⟨m, ha, hx⟩; exact ⟨m, (hact m).mpr ha, by rw [hfoot]; exact hx⟩
  refine ⟨fun m hm => ?_, fun m ha => ?_, fun m m' hmm ha ha' => ?_, fun m c' fs' r b'' hm => ?_,
    fun h hh => (hact _).mpr (hheld h hh), fun m hm => ?_, fun hb => fun l' c' fs' e' _ => hb (hH.bolt hc)⟩
  · rw [hc'] at hm ⊢
    obtain ⟨hz, c', fs', r, b'', hm', hle⟩ := hH.count m hm
    by_cases e : m = l
    · subst e; rw [hc] at hm'; cases hm'; exact ⟨hz, c, fs, rc, b', hcl, hle⟩
    · exact ⟨hz, c', fs', r, b'', by rw [hne m e]; exact hm', hle⟩
  · obtain ⟨c', fs', k', F, hm, hO⟩ := hH.tree m ((hact m).mp ha)
    obtain ⟨k'', hm', _⟩ := Sim.lv (by rw [← hm]; exact hsim m : Sim (s'.cell m) (some (.live c' fs' k')))
    exact ⟨c', fs', k'', F, hm', hO.frame (fun x _ => hsim x) hkeep⟩
  · rw [hfoot, hfoot]; exact hH.disj m m' hmm ((hact m).mp ha) ((hact m').mp ha')
  · by_cases e : m = l
    · subst e; rw [hcl] at hm; cases hm; exact hag
    · rw [hne m e] at hm
      obtain ⟨h1, h2⟩ := hcnt m e
      rw [h1, h2]; exact hH.agree m c' fs' r b'' hm
  · obtain ⟨h1, h2⟩ := hH.zomb m hm
    refine ⟨?_, fun h => h2 ((hregs m).mp h)⟩
    by_cases e : m = l
    · subst e; obtain ⟨c'', fs'', k'', h3, h4⟩ := h1; rw [hc] at h3; cases h3
      exact ⟨c, fs, _, hcl, fun e' he => by cases he; exact h4 ⟨rc, b⟩ rfl⟩
    · rw [hne m e]; exact h1

end FCres
