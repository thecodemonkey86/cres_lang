import FCres.Probe.Count

/-!
# Probe M57 (b): Sperren als Geisterzustand

Die Sperren aller Rahmen stehen in einer Liste `H : List Held`: vorn die des laufenden Rahmens,
dahinter die der wartenden Rahmen (der äußere Anteil). Die Invariante `LInv` verlangt, dass der
Sperrzustand `β` jeder lebenden `shared`-Zelle genau die Zahl der gehaltenen Sperren wiedergibt
(`Agree`). Weil `Agree` den Zustand eindeutig bestimmt, stellt das Aufheben der eigenen Sperren
den alten Zustand her, gleich was dazwischen geschah.

Bewiesen sind, mit den Funktionen `lockPl`, `unlock1` und `unlockAll` aus `Semantics.lean`:

* `lockPl_spec`: `sperre(p, κ)` bleibt nie stecken; sie liefert `⚡` oder eine Sperre mehr;
* `unlockAll_spec`: das Aufheben der eigenen Sperren bleibt nie stecken;
* `block_restores`: Sperre, beliebiger Block, der die Invariante erhält, Aufheben: danach gilt die
  Invariante mit den alten Sperren, und jeder Sperrzustand ist der alte (E-Borrow, E-Aufruf);
* `drop_keeps_locks`: die Freigabe aus Probe (a) erhält `LInv`, wenn jede gesperrte Zelle im
  äußeren Anteil gezählt ist (I-5: eine `shared`-Variable unter einem Loan hält sie).
-/

namespace FCres.Probe.Locks

open FCres FCres.Probe.Count

variable [Bolt]

/-- `⚡` ist erlaubt (Probe (d)). -/
def Out.SafeE {α} (Q : α → Prop) : Out α → Prop
  | .ok a => Q a
  | .bErr => True
  | .stuck _ => False
  | .oof => True

theorem Out.SafeE.bind {α β} {x : Out α} {f : α → Out β} {Q : β → Prop}
    (h : Out.SafeE (fun a => Out.SafeE Q (f a)) x) : Out.SafeE Q (x >>= f) := by
  cases x <;> exact h

theorem Out.SafeE.mono {α} {x : Out α} {Q R : α → Prop} (h : Out.SafeE Q x)
    (hm : ∀ a, Q a → R a) : Out.SafeE R x := by
  cases x with
  | ok a => exact hm a h
  | _ => exact h

theorem Out.Safe.toE {α} {x : Out α} {Q : α → Prop} (h : x.Safe Q) : Out.SafeE Q x := by
  cases x <;> first | exact h | exact h.elim | trivial

/-! ## Zählen der Sperren -/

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

/-! ## Die Invariante -/

/-- Gesperrte Zellen leben und sind `shared`; jeder Sperrzustand stimmt mit `H` überein. -/
structure LInv (s : St) (H : List Held) : Prop where
  held : ∀ l, 0 < rcnt H l + wcnt H l → ∃ c fs rc b, s.cell l = some (.live c fs (some ⟨rc, b⟩))
  agree : ∀ l c fs rc b, s.cell l = some (.live c fs (some ⟨rc, b⟩)) → Agree b (rcnt H l) (wcnt H l)

/-- Ein Zustand mit denselben Sperrzuständen: Was dort `shared` und lebendig ist, war es vorher mit
demselben `β`, und was gesperrt ist, lebt noch. -/
theorem LInv.rely {s s' : St} {H : List Held} (hL : LInv s H)
    (hback : ∀ l c fs rc b, s'.cell l = some (.live c fs (some ⟨rc, b⟩)) →
      ∃ c₀ fs₀ rc₀, s.cell l = some (.live c₀ fs₀ (some ⟨rc₀, b⟩)))
    (hlive : ∀ l, 0 < rcnt H l + wcnt H l → ∃ c fs rc b, s'.cell l = some (.live c fs (some ⟨rc, b⟩))) :
    LInv s' H :=
  ⟨hlive, fun l c fs rc b h => by
    obtain ⟨c₀, fs₀, rc₀, h₀⟩ := hback l c fs rc b h
    exact hL.agree l c₀ fs₀ rc₀ b h₀⟩

/-! ## Sperren und Aufheben -/

theorem liveCell_of' {s : St} {l : Loc} {c : CName} {fs : List (FName × Val)} {k : Option ShSt}
    (h : s.cell l = some (.live c fs k)) : liveCell s l = .ok (c, fs, k) := by
  simp [liveCell, h]

/-- `sperre(p, κ)`: Wurzel ohne `sh` nichts; sonst `⚡` oder eine Sperre mehr. -/
theorem lockPl_spec {s : St} {E : Env} {p : Place} {k : Kind} {H : List Held} (hL : LInv s H)
    (hroot : ∀ l, sharedRoot E p = some l → ∃ c fs rc b, s.cell l = some (.live c fs (some ⟨rc, b⟩))) :
    Out.SafeE (fun r : St × List Held => LInv r.1 (r.2 ++ H) ∧ r.2.length ≤ 1 ∧
      ∀ l c fs rc b, r.1.cell l = some (.live c fs (some ⟨rc, b⟩)) →
        ∃ b₀, s.cell l = some (.live c fs (some ⟨rc, b₀⟩))) (lockPl s E p k) := by
  unfold lockPl
  split
  · exact ⟨hL, by simp, fun l c fs rc b h => ⟨b, h⟩⟩
  · rename_i l hr
    obtain ⟨c, fs, rc, b, hc⟩ := hroot l hr
    simp only [bind, Out.bind, liveCell_of' hc]
    by_cases hok : lockOk k b = true
    · simp only [hok, ite_true]
      have hlt := St.cell_lt hc
      refine ⟨⟨fun m hm => ?_, fun m c' fs' rc' b' hm => ?_⟩, by simp, fun m c' fs' rc' b' hm => ?_⟩
      · by_cases e : l = m
        · subst e; exact ⟨c, fs, rc, _, St.cell_setCell_self hlt⟩
        · rw [St.cell_setCell_ne e]
          simp only [List.singleton_append, rcnt_cons, wcnt_cons, e, ite_false, Nat.zero_add] at hm
          exact hL.held m hm
      · by_cases e : l = m
        · subst e
          rw [St.cell_setCell_self hlt] at hm; cases hm
          simp only [List.singleton_append, rcnt_cons, wcnt_cons, ite_true]
          have := agree_acquire hok (hL.agree l c fs rc b hc)
          rw [Nat.add_comm (isRo k), Nat.add_comm (isMut k)]; exact this
        · rw [St.cell_setCell_ne e] at hm
          simp only [List.singleton_append, rcnt_cons, wcnt_cons, e, ite_false, Nat.zero_add]
          exact hL.agree m c' fs' rc' b' hm
      · by_cases e : l = m
        · subst e; rw [St.cell_setCell_self hlt] at hm; cases hm; exact ⟨b, hc⟩
        · rw [St.cell_setCell_ne e] at hm; exact ⟨b', hm⟩
    · simp only [Bool.not_eq_true] at hok
      simp only [hok]
      trivial

theorem unlock1_spec {s : St} {h : Held} {H : List Held} (hL : LInv s (h :: H)) :
    (unlock1 s h).Safe (fun s' => LInv s' H ∧
      ∀ l c fs rc b, s'.cell l = some (.live c fs (some ⟨rc, b⟩)) →
        ∃ b₀, s.cell l = some (.live c fs (some ⟨rc, b₀⟩))) := by
  obtain ⟨l, k⟩ := h
  have hpos : 0 < rcnt ((l, k) :: H) l + wcnt ((l, k) :: H) l := by
    cases k <;> simp [rcnt_cons, wcnt_cons, isRo, isMut] <;> omega
  obtain ⟨c, fs, rc, b, hc⟩ := hL.held l hpos
  have hag := hL.agree l c fs rc b hc
  simp only [rcnt_cons, wcnt_cons, ite_true] at hag
  rw [Nat.add_comm (isRo k), Nat.add_comm (isMut k)] at hag
  obtain ⟨b', hrel, hag'⟩ := agree_release hag
  simp only [unlock1, bind, Out.bind, liveCell_of' hc, hrel]
  have hlt := St.cell_lt hc
  refine ⟨⟨fun m hm => ?_, fun m c' fs' rc' b'' hm => ?_⟩, fun m c' fs' rc' b'' hm => ?_⟩
  · by_cases e : l = m
    · subst e; exact ⟨c, fs, rc, b', St.cell_setCell_self hlt⟩
    · rw [St.cell_setCell_ne e]
      exact hL.held m (by simp [rcnt_cons, wcnt_cons, e]; exact hm)
  · by_cases e : l = m
    · subst e; rw [St.cell_setCell_self hlt] at hm; cases hm; exact hag'
    · rw [St.cell_setCell_ne e] at hm
      have := hL.agree m c' fs' rc' b'' hm
      simp only [rcnt_cons, wcnt_cons, e, ite_false, Nat.zero_add] at this
      exact this
  · by_cases e : l = m
    · subst e; rw [St.cell_setCell_self hlt] at hm; cases hm; exact ⟨b, hc⟩
    · rw [St.cell_setCell_ne e] at hm; exact ⟨b'', hm⟩

/-- Die eigenen Sperren `hs` aufheben (in umgekehrter Reihenfolge, wie `unlockAll`). -/
theorem unlockAll_spec : ∀ {s : St} {hs H : List Held}, LInv s (hs ++ H) →
    (unlockAll s hs).Safe (fun s' => LInv s' H ∧
      ∀ l c fs rc b, s'.cell l = some (.live c fs (some ⟨rc, b⟩)) →
        ∃ b₀, s.cell l = some (.live c fs (some ⟨rc, b₀⟩)))
  | s, [], H, hL => ⟨hL, fun _ _ _ _ b h => ⟨b, h⟩⟩
  | s, h :: hs, H, hL => by
    simp only [unlockAll]
    -- `unlockAll` hebt erst `hs` auf, dann `h`; die Liste der Sperren ist eine Multimenge
    have hL' : LInv s (hs ++ (h :: H)) := by
      have er : ∀ l, rcnt (hs ++ h :: H) l = rcnt ((h :: hs) ++ H) l := fun l => by
        simp only [rcnt_append, rcnt_cons, List.cons_append]; omega
      have ew : ∀ l, wcnt (hs ++ h :: H) l = wcnt ((h :: hs) ++ H) l := fun l => by
        simp only [wcnt_append, wcnt_cons, List.cons_append]; omega
      exact ⟨fun l hl => hL.held l (by rw [← er, ← ew]; exact hl),
        fun l c fs rc b hc => by rw [er, ew]; exact hL.agree l c fs rc b hc⟩
    refine Out.Safe.bind ((unlockAll_spec hL').mono ?_)
    rintro s₁ ⟨hL₁, hb₁⟩
    refine (unlock1_spec hL₁).mono ?_
    rintro s₂ ⟨hL₂, hb₂⟩
    refine ⟨hL₂, fun l c fs rc b h₂ => ?_⟩
    obtain ⟨b₁, h₁⟩ := hb₂ l c fs rc b h₂
    exact hb₁ l c fs rc b₁ h₁

/-- **Probe (b).** E-Borrow im Kleinen: Sperre über eine `shared`-Wurzel, ein Block, der die
Invariante mit den Sperren des Rahmens erhält, dann das Aufheben. Danach gilt die Invariante mit
den alten Sperren, und jede Zelle, die vorher und nachher lebt und `shared` ist, hat ihren alten
Sperrzustand. -/
theorem block_restores {s : St} {E : Env} {p : Place} {k : Kind} {H : List Held}
    (body : St → Out St)
    (hbody : ∀ s₁ G, LInv s₁ G → Out.SafeE (fun s₂ => LInv s₂ G) (body s₁))
    (hL : LInv s H)
    (hroot : ∀ l, sharedRoot E p = some l → ∃ c fs rc b, s.cell l = some (.live c fs (some ⟨rc, b⟩))) :
    Out.SafeE (fun s₃ => LInv s₃ H ∧
      ∀ l c fs rc b c' fs' rc' b', s.cell l = some (.live c fs (some ⟨rc, b⟩)) →
        s₃.cell l = some (.live c' fs' (some ⟨rc', b'⟩)) → b' = b)
      (do let (s₁, hs) ← lockPl s E p k; let s₂ ← body s₁; unlockAll s₂ hs) := by
  refine Out.SafeE.bind ((lockPl_spec (k := k) hL hroot).mono ?_)
  rintro ⟨s₁, hs⟩ ⟨hL₁, -, -⟩
  refine Out.SafeE.bind ((hbody s₁ _ hL₁).mono ?_)
  intro s₂ hL₂
  refine (Out.Safe.toE (unlockAll_spec hL₂)).mono ?_
  rintro s₃ ⟨hL₃, -⟩
  refine ⟨hL₃, fun l c fs rc b c' fs' rc' b' h h₃ => ?_⟩
  exact agree_unique (hL₃.agree l c' fs' rc' b' h₃) (hL.agree l c fs rc b h)

/-! ## Mit Probe (a): Freigabe und Sperren -/

/-- **Probe (a) und (b) zusammen.** Ist jede gesperrte Zelle im äußeren Anteil `X` gezählt (eine
`shared`-Variable unter einem Loan hält sie, I-5), dann erhält die Freigabe eines Werts die
Sperrinvariante: Keine gesperrte Zelle wird freigegeben, und kein Sperrzustand ändert sich. -/
theorem drop_keeps_locks (n : Nat) {s : St} {Z : Loc → Bool} {X : Loc → Nat} {v : Val}
    {H : List Held} (hI : Inv s Z (fun m => X m + one v m)) (hv : okV s v) (hL : LInv s H)
    (hX : ∀ l, 0 < rcnt H l + wcnt H l → 0 < X l) :
    (dropS n s v).Safe (fun s' => Inv s' Z X ∧ LInv s' H) := by
  refine ((all_spec n).1 s Z X v hI hv).mono ?_
  rintro s' ⟨hI', hP⟩
  refine ⟨hI', hL.rely (fun l c fs rc b h => ?_) (fun l hl => ?_)⟩
  · obtain ⟨fs₀, rc₀, h₀⟩ := hP.back l c fs rc b h
    exact ⟨c, fs₀, rc₀, h₀⟩
  · obtain ⟨-, c, fs, rc, b, hc, -⟩ := hI'.count l (by have := hX l hl; omega)
    exact ⟨c, fs, rc, b, hc⟩

end FCres.Probe.Locks
