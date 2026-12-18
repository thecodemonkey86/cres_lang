import FCres.Proof.Basic

/-!
# Probe M57 (a): Zähler mit äußerem Anteil

Ein Fragment nur aus `shared`-Objekten, deren Felder `int`, `sh`, `wk` oder `⊥` halten. `dropS`,
`destroyS` und `dropAllS` folgen `drop`, `destroy` und `dropAll` aus `Semantics.lean`, ohne
Destruktoren: Der Zähler sinkt, bei 0 werden die Felder freigegeben (Kaskade über `sh`-Kanten,
auch bei Zyklen), dann wird die Zelle `†`.

Die Invariante zählt die Werte `sh ℓ` in den Feldern lebender Zellen (`cnt`) und außerhalb des
Heaps (`X`: Rahmen, Zwischenwerte, wartende Rahmen). Verlangt ist nur `cnt + X ≤ rc`, also eine
untere Schranke. Zellen, deren Felder gerade freigegeben werden, stehen in `Z` und zählen nicht:
`destroy` liest die Felder und gibt sie frei, während die Zelle noch lebt und die Werte noch
enthält; ohne `Z` würden sie doppelt gezählt, und nach der Kaskade zeigten sie auf `†`.

Bewiesen ist: Unter der Invariante bleibt `dropS` nie stecken und erhält sie (`drop_safe`).
-/

namespace FCres.Probe.Count

open FCres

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

/-- Beitrag der Zelle `i` zum Zähler von `l`; Zellen in `Z` zählen nicht. -/
def ccnt (s : St) (Z : Loc → Bool) (l : Loc) (i : Loc) : Nat :=
  if Z i then 0 else
    match s.cell i with
    | some (.live _ fs _) => lcnt l (fs.map Prod.snd)
    | _ => 0

def cnt (s : St) (Z : Loc → Bool) (l : Loc) : Nat := sumTo (ccnt s Z l) s.heap.size

/-! ## Das Fragment -/

/-- Erlaubte Feldwerte; `sh` wird über die Zählung geprüft, `wk` zeigt auf eine angelegte Zelle. -/
def okV (s : St) : Val → Prop
  | .int _ => True
  | .sh _ => True
  | .wk l => l < s.heap.size
  | .bot => True
  | _ => False

def one (v : Val) (l : Loc) : Nat := shc l v

structure Inv (s : St) (Z : Loc → Bool) (X : Loc → Nat) : Prop where
  fields : ∀ i c fs k, Z i = false → s.cell i = some (.live c fs k) → ∀ v ∈ fs.map Prod.snd, okV s v
  count : ∀ l, 0 < cnt s Z l + X l →
    Z l = false ∧ ∃ c fs rc b, s.cell l = some (.live c fs (some ⟨rc, b⟩)) ∧ cnt s Z l + X l ≤ rc

/-- Was jede Freigabe zusichert: gleiche Größe, Zellen in `Z` unberührt, kein Zähler wächst, und
jede lebende `shared`-Zelle danach war vorher eine mit demselben Sperrzustand (für Probe (b)). -/
structure Post (s : St) (Z : Loc → Bool) (s' : St) : Prop where
  size : s'.heap.size = s.heap.size
  zomb : ∀ i, Z i = true → s'.cell i = s.cell i
  mono : ∀ l, cnt s' Z l ≤ cnt s Z l
  back : ∀ l c fs rc b, s'.cell l = some (.live c fs (some ⟨rc, b⟩)) →
    ∃ fs₀ rc₀, s.cell l = some (.live c fs₀ (some ⟨rc₀, b⟩))

theorem Post.refl (s : St) (Z : Loc → Bool) : Post s Z s :=
  ⟨rfl, fun _ _ => rfl, fun _ => Nat.le_refl _, fun _ _ fs rc _ h => ⟨fs, rc, h⟩⟩

theorem Post.trans {s₁ s₂ s₃ : St} {Z : Loc → Bool} (h₁ : Post s₁ Z s₂) (h₂ : Post s₂ Z s₃) :
    Post s₁ Z s₃ :=
  ⟨h₂.size.trans h₁.size, fun i hi => (h₂.zomb i hi).trans (h₁.zomb i hi),
    fun l => Nat.le_trans (h₂.mono l) (h₁.mono l),
    fun l c fs rc b h => by
      obtain ⟨fs₁, rc₁, h'⟩ := h₂.back l c fs rc b h
      exact h₁.back l c fs₁ rc₁ b h'⟩

mutual
def dropS : Nat → St → Val → Out St
  | 0, _, _ => .oof
  | n + 1, s, .sh l => do
    let (c, fs, k) ← liveCell s l
    match k with
    | some ⟨rc + 1, b⟩ =>
      let s' := s.setCell l (.live c fs (some ⟨rc, b⟩))
      if rc = 0 then destroyS n s' l else .ok s'
    | _ => stuck s!"Zähler von {l} ist 0"
  | _ + 1, _, .own _ => stuck "own im Fragment"
  | _ + 1, _, .ref _ => stuck "ref im Fragment"
  | _ + 1, s, _ => .ok s

def destroyS : Nat → St → Loc → Out St
  | 0, _, _ => .oof
  | n + 1, s, l => do
    let (_, fs, _) ← liveCell s l
    let s₂ ← dropAllS n s (fs.map Prod.snd).reverse
    let _ ← liveCell s₂ l
    .ok (s₂.setCell l .dead)

def dropAllS : Nat → St → List Val → Out St
  | 0, _, _ => .oof
  | _ + 1, s, [] => .ok s
  | n + 1, s, v :: vs => do
    let s₁ ← dropS n s v
    dropAllS n s₁ vs
end

/-! ## Hilfssätze -/

theorem liveCell_of {s : St} {l : Loc} {c : CName} {fs : List (FName × Val)} {k : Option ShSt}
    (h : s.cell l = some (.live c fs k)) : liveCell s l = .ok (c, fs, k) := by
  simp [liveCell, h]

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

theorem okV_size {s s' : St} (h : s'.heap.size = s.heap.size) {v : Val} : okV s v → okV s' v := by
  cases v <;> simp [okV, h]

/-- `j` in die Freigabe nehmen: Die Felder von `j` wandern aus `cnt` in den äußeren Anteil. -/
theorem cnt_zomb {s : St} {Z : Loc → Bool} {j : Loc} {c : CName} {fs : List (FName × Val)}
    {k : Option ShSt} (hj : s.cell j = some (.live c fs k)) (hZ : Z j = false) (m : Loc) :
    cnt s Z m = cnt s (fun i => Z i || i == j) m + lcnt m (fs.map Prod.snd) := by
  have hlt := St.cell_lt hj
  have := @sumTo_update (ccnt s (fun i => Z i || i == j) m) (ccnt s Z m) j _ hlt (by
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

theorem cnt_mono_Z {s : St} {Z Z' : Loc → Bool} (h : ∀ i, Z i = true → Z' i = true) (m : Loc) :
    cnt s Z' m ≤ cnt s Z m := by
  apply sumTo_le
  intro i _
  simp only [ccnt]
  cases hz : Z i
  · cases Z' i <;> simp
  · simp [h i hz]

/-! ## Die Sätze -/

variable [Bolt]

def SpecDrop (n : Nat) : Prop :=
  ∀ s Z X v, Inv s Z (fun m => X m + one v m) → okV s v →
    (dropS n s v).Safe (fun s' => Inv s' Z X ∧ Post s Z s')

def SpecDestroy (n : Nat) : Prop :=
  ∀ s Z X l c fs b, Inv s Z X → s.cell l = some (.live c fs (some ⟨0, b⟩)) → Z l = false →
    cnt s Z l + X l = 0 →
    (destroyS n s l).Safe (fun s' => Inv s' Z X ∧ Post s Z s' ∧ s'.cell l = some .dead)

def SpecDropAll (n : Nat) : Prop :=
  ∀ s Z X vs, Inv s Z (fun m => X m + lcnt m vs) → (∀ v ∈ vs, okV s v) →
    (dropAllS n s vs).Safe (fun s' => Inv s' Z X ∧ Post s Z s')

theorem spec_drop_succ {n : Nat} (hD : SpecDestroy n) : SpecDrop (n + 1) := by
  intro s Z X v hI hv
  cases v with
  | int k => exact ⟨by simpa [one, shc] using hI, Post.refl s Z⟩
  | bot => exact ⟨by simpa [one, shc] using hI, Post.refl s Z⟩
  | wk l => exact ⟨by simpa [one, shc] using hI, Post.refl s Z⟩
  | own l => exact hv.elim
  | ref l => exact hv.elim
  | sh l =>
    have hpos : 0 < cnt s Z l + (X l + one (.sh l) l) := by simp [one, shc]; omega
    obtain ⟨hZl, c, fs, rc, b, hc, hle⟩ := hI.count l hpos
    simp only [one, shc, ite_true] at hle
    obtain ⟨r, rfl⟩ : ∃ r, rc = r + 1 := ⟨rc - 1, by omega⟩
    simp only [dropS, bind, Out.bind, liveCell_of hc]
    -- der neue Zustand
    have hlt := St.cell_lt hc
    have hcnt := cnt_set_same (Z := Z) (k' := some ⟨r, b⟩) hc
    have hI' : Inv (s.setCell l (.live c fs (some ⟨r, b⟩))) Z X := by
      refine ⟨fun i c' fs' k' hz hi v hv' => ?_, fun m hm => ?_⟩
      · rw [St.cell_setCell] at hi
        have hv'' : okV s v := by
          by_cases e : l = i
          · subst e; simp [hlt] at hi; obtain ⟨rfl, rfl, -⟩ := hi
            exact hI.fields l c fs _ hz hc v hv'
          · simp only [e, ite_false] at hi; exact hI.fields i c' fs' k' hz hi v hv'
        exact okV_size (St.size_setCell _ _ _) hv''
      · rw [hcnt] at hm ⊢
        by_cases e : m = l
        · subst e
          refine ⟨hZl, c, fs, r, b, St.cell_setCell_self hlt, by omega⟩
        · have hm' : 0 < cnt s Z m + (X m + one (.sh l) m) := by omega
          obtain ⟨hz, c', fs', rc', b', hc', hle'⟩ := hI.count m hm'
          refine ⟨hz, c', fs', rc', b', by rw [St.cell_setCell_ne (Ne.symm e)]; exact hc', ?_⟩
          have : one (.sh l) m = 0 := by simp [one, shc, Ne.symm e]
          omega
    have hP : Post s Z (s.setCell l (.live c fs (some ⟨r, b⟩))) := by
      refine ⟨St.size_setCell _ _ _, fun i hi => ?_, fun m => by rw [hcnt]; exact Nat.le_refl _,
        fun i c' fs' rc' b' hi => ?_⟩
      · have : l ≠ i := fun e => by subst e; rw [hZl] at hi; cases hi
        exact St.cell_setCell_ne this
      · by_cases e : l = i
        · subst e; rw [St.cell_setCell_self hlt] at hi; cases hi; exact ⟨fs, r + 1, hc⟩
        · rw [St.cell_setCell_ne e] at hi; exact ⟨fs', rc', hi⟩
    by_cases hr : r = 0
    · subst hr
      simp only [ite_true]
      have h0 : cnt (s.setCell l (.live c fs (some ⟨0, b⟩))) Z l + X l = 0 := by
        rw [hcnt]; omega
      exact (hD _ Z X l c fs b hI' (St.cell_setCell_self hlt) hZl h0).mono
        (fun s' ⟨h1, h2, _⟩ => ⟨h1, hP.trans h2⟩)
    · simp only [hr, ite_false]
      exact ⟨hI', hP⟩

theorem spec_destroy_succ {n : Nat} (hA : SpecDropAll n) : SpecDestroy (n + 1) := by
  intro s Z X l c fs b hI hc hZl h0
  simp only [destroyS, bind, Out.bind, liveCell_of hc]
  obtain ⟨Z', hZ'⟩ : ∃ Z' : Loc → Bool, Z' = fun i => Z i || i == l := ⟨_, rfl⟩
  have hZ'l : Z' l = true := by simp [hZ']
  have hsplit := cnt_zomb (Z := Z) hc hZl
  rw [← hZ'] at hsplit
  -- die Felder von `l` wandern in den äußeren Anteil
  have hI' : Inv s Z' (fun m => X m + lcnt m (fs.map Prod.snd).reverse) := by
    refine ⟨fun i c' fs' k' hz hi v hv => ?_, fun m hm => ?_⟩
    · have : Z i = false := by simp [hZ'] at hz; exact hz.1
      exact hI.fields i c' fs' k' this hi v hv
    · rw [lcnt_reverse] at hm ⊢
      have hm' : 0 < cnt s Z m + X m := by rw [hsplit m]; omega
      obtain ⟨hz, c', fs', rc', b', hc', hle⟩ := hI.count m hm'
      have hml : m ≠ l := by intro e; subst e; omega
      refine ⟨by simp [hZ', hz, hml], c', fs', rc', b', hc', ?_⟩
      rw [hsplit m] at hle; omega
  have hok : ∀ v ∈ (fs.map Prod.snd).reverse, okV s v := fun v hv =>
    hI.fields l c fs _ hZl hc v (List.mem_reverse.mp hv)
  refine Out.Safe.bind ((hA s Z' X _ hI' hok).mono ?_)
  rintro s₂ ⟨hI₂, hP₂⟩
  have hc₂ : s₂.cell l = some (.live c fs (some ⟨0, b⟩)) := (hP₂.zomb l hZ'l).trans hc
  simp only [liveCell_of hc₂]
  have hlt₂ := St.cell_lt hc₂
  have hcnt₃ : ∀ m, cnt (s₂.setCell l .dead) Z m = cnt s₂ Z' m := fun m => by
    rw [hZ']; exact cnt_dead m
  refine ⟨⟨fun i c' fs' k' hz hi v hv => ?_, fun m hm => ?_⟩,
    ⟨?_, fun i hi => ?_, fun m => ?_, fun i c' fs' rc' b' hi => ?_⟩, ?_⟩
  · by_cases e : l = i
    · subst e; rw [St.cell_setCell_self hlt₂] at hi; cases hi
    · rw [St.cell_setCell_ne e] at hi
      have hz' : Z' i = false := by simp [hZ', hz]; exact fun h => e h.symm
      exact okV_size (St.size_setCell _ _ _) (hI₂.fields i c' fs' k' hz' hi v hv)
  · rw [hcnt₃] at hm ⊢
    obtain ⟨hz, c', fs', rc', b', hc', hle⟩ := hI₂.count m hm
    have hml : m ≠ l := by intro e; subst e; rw [hZ'l] at hz; cases hz
    refine ⟨by simp [hZ'] at hz; exact hz.1, c', fs', rc', b', ?_, hle⟩
    rw [St.cell_setCell_ne (Ne.symm hml)]; exact hc'
  · rw [St.size_setCell]; exact hP₂.size
  · have hil : l ≠ i := fun e => by subst e; rw [hZl] at hi; cases hi
    rw [St.cell_setCell_ne hil]
    exact hP₂.zomb i (by simp [hZ', hi])
  · rw [hcnt₃]
    exact Nat.le_trans (hP₂.mono m) (cnt_mono_Z (fun i h => by simp [hZ', h]) m)
  · by_cases e : l = i
    · subst e; rw [St.cell_setCell_self hlt₂] at hi; cases hi
    · rw [St.cell_setCell_ne e] at hi; exact hP₂.back i c' fs' rc' b' hi
  · exact St.cell_setCell_self hlt₂

theorem spec_dropAll_succ {n : Nat} (hD : SpecDrop n) (hA : SpecDropAll n) : SpecDropAll (n + 1) := by
  intro s Z X vs hI hok
  cases vs with
  | nil => exact ⟨by simpa [lcnt] using hI, Post.refl s Z⟩
  | cons v vs =>
    simp only [dropAllS]
    have hI1 : Inv s Z (fun m => (X m + lcnt m vs) + one v m) := by
      have e : (fun m => (X m + lcnt m vs) + one v m) = (fun m => X m + lcnt m (v :: vs)) := by
        funext m; simp only [lcnt, one]; omega
      rw [e]; exact hI
    refine Out.Safe.bind ((hD s Z _ v hI1 (hok v (List.mem_cons_self))).mono ?_)
    rintro s₁ ⟨hI₁, hP₁⟩
    have hok₁ : ∀ w ∈ vs, okV s₁ w := fun w hw => okV_size hP₁.size (hok w (List.mem_cons_of_mem _ hw))
    exact (hA s₁ Z X vs hI₁ hok₁).mono (fun s' ⟨h1, h2⟩ => ⟨h1, hP₁.trans h2⟩)

theorem all_spec : ∀ n, SpecDrop n ∧ SpecDestroy n ∧ SpecDropAll n
  | 0 => ⟨fun _ _ _ _ _ _ => trivial, fun _ _ _ _ _ _ _ _ _ _ _ => trivial,
      fun _ _ _ _ _ _ => trivial⟩
  | n + 1 =>
    have ⟨hD, hX, hA⟩ := all_spec n
    ⟨spec_drop_succ hX, spec_destroy_succ hA, spec_dropAll_succ hD hA⟩

/-- **Probe (a).** Unter der Zählinvariante bleibt die Freigabe eines Werts nie stecken, auch
über Zyklen aus `sh`-Kanten, und erhält die Invariante mit dem um den Wert verringerten äußeren
Anteil. -/
theorem drop_safe (n : Nat) {s : St} {Z : Loc → Bool} {X : Loc → Nat} {v : Val}
    (hI : Inv s Z (fun m => X m + one v m)) (hv : okV s v) :
    (dropS n s v).Safe (fun s' => Inv s' Z X) :=
  ((all_spec n).1 s Z X v hI hv).mono (fun _ h => h.1)

end FCres.Probe.Count
