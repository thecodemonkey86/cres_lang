import Transfer.Match
import Transfer.Paths
import Transfer.Search

/-!
# Geschlossene Typen ohne die Prüfung

Zwei Verfahren nur für geschlossene Typen. Beide rechnen mit `matchC`, ohne Platzhalter und ohne zu
kürzen, und hängen nicht von `Check.lean` ab:

* `refute` sucht einen Weg zu etwas Verbotenem. Für Typ-Parameter, die offen bleiben, setzt es einige
  Beispiele ein. Was es ablehnt, ist nicht übertragbar (`refute_sound`).
* `tame` stellt fest, ob ein Typ nicht wächst und jede Klasse unter ihm festgelegt ist. Dann zählt
  `succT` alles auf, was ein Wert halten kann, und `settle` entscheidet die Relation.

Die Gegenproben (`mutants.py`) brauchen das: Was für ihre Programme gilt, darf nicht von der
Prüfung abhängen, die sie schwächen.
-/

namespace Transfer

variable {P : Program}

/-! ## Einschränkungen -/

/-- Kann die Belegung `f` die Einschränkungen von `d` erfüllen? -/
def allowedA (P : Program) {V : Type} (d : Decl) (f : Name → Ty V) : Bool :=
  d.params.all fun p => p.bounds.all fun b => meets P f (f p.name) b

theorem allowed_of {d : Decl} {h : Ty Name} {σ : Name → CTy} (ha : allowedA P d σ = true) : Allowed P d h σ := by
  simp only [allowedA, List.all_eq_true] at ha
  exact fun p hp b hb => ⟨σ, rfl, fun _ _ => rfl, ha p hp b hb⟩

/-- Die Einschränkungen von `d` nennen nur Typ-Parameter von `d` (sonst ist der Name unbekannt). -/
def Decl.scoped (d : Decl) : Bool :=
  d.params.all fun p => p.bounds.all fun b => match b with
    | .ty t => t.leaves.all (fun u => decide (u ∈ d.params.map (·.name)))
    | _ => true

theorem subst_on {V W : Type} {f g : V → Ty W} {t : Ty V} (h : ∀ v ∈ t.leaves, f v = g v) : t.subst f = t.subst g := by
  induction t using Ty.ind with
  | leaf q v => simp [h v (by simp [Ty.leaves])]
  | con q c ts ih =>
    simp only [Ty.subst_con]; congr 1
    exact List.map_congr_left (fun t ht => ih t ht (fun v hv => h v (by
      simp only [Ty.leaves]; exact Ty.mem_leavesL.2 ⟨t, ht, hv⟩)))

/-- Ob eine Belegung erlaubt ist, hängt nur von den Typ-Parametern der Klasse ab. -/
theorem allowedA_on {V : Type} {d : Decl} (hd : d.scoped = true) {f g : Name → Ty V}
    (h : ∀ u ∈ d.params.map (·.name), f u = g u) : allowedA P d f = allowedA P d g := by
  simp only [Decl.scoped, List.all_eq_true] at hd
  have all : ∀ {α : Type} {l : List α} {p q : α → Bool}, (∀ x ∈ l, p x = q x) → l.all p = l.all q := by
    intro α l p q h
    induction l with
    | nil => rfl
    | cons x l ih =>
      simp only [List.all_cons, h x List.mem_cons_self, ih (fun y hy => h y (List.mem_cons_of_mem _ hy))]
  unfold allowedA
  refine all (fun p hp => all (fun b hb => ?_))
  have hn := h p.name (List.mem_map_of_mem hp)
  have hb' := hd p hp b hb
  cases b with
  | ty t =>
    simp only [List.all_eq_true, decide_eq_true_eq] at hb'
    simp only [meets, hn, subst_on (fun v hv => h v (hb' v hv))]
  | transferable => rfl
  | copyable => simp only [meets, hn]
  | new => simp only [meets, hn]

theorem me_on {V : Type} {d : Decl} {f g : Name → Ty V} (h : ∀ u ∈ d.params.map (·.name), f u = g u) :
    d.me.subst f = d.me.subst g := subst_on (fun u hu => h u (by
  simp only [Decl.me, Ty.leaves] at hu
  obtain ⟨t, ht, hu⟩ := Ty.mem_leavesL.1 hu
  obtain ⟨p, hp, rfl⟩ := List.mem_map.1 ht
  simp only [Ty.leaves, List.mem_singleton] at hu
  subst hu; exact List.mem_map_of_mem hp))

theorem free_nil {d : Decl} {h : Ty Name} (hf : d.free h = []) : ∀ u ∈ d.params.map (·.name), u ∈ h.leaves := by
  intro u hu
  obtain ⟨p, hp, rfl⟩ := List.mem_map.1 hu
  have := List.filter_eq_nil_iff.1 hf p hp
  simpa using this

/-! ## Belegungen verlängern -/

theorem lookup_cons_self {V : Type} (u : Name) (a : Ty V) (s : Asg V) : List.lookup u ((u, a) :: s) = some a := by
  simp [List.lookup]
theorem lookup_cons_ne {V : Type} {u v : Name} (e : v ≠ u) (a : Ty V) (s : Asg V) :
    List.lookup v ((u, a) :: s) = s.lookup v := by
  simp [List.lookup, beq_eq_false_iff_ne.2 e]

theorem lookup_append {V : Type} (s s' : Asg V) (u : Name) :
    (s ++ s').lookup u = (s.lookup u).or (s'.lookup u) := by
  induction s with
  | nil => simp
  | cons p s ih =>
    obtain ⟨v, a⟩ := p
    by_cases e : u = v
    · subst e; simp [List.lookup]
    · rw [List.cons_append, lookup_cons_ne e, lookup_cons_ne e, ih]

theorem ext_append {V : Type} (s s' : Asg V) : Ext s (s ++ s') := fun u x h => by
  rw [lookup_append, h]; rfl

/-- Legt `h` alle Typ-Parameter fest, erfüllt die Belegung selbst die Einschränkungen. -/
theorem allowed_all {d : Decl} {h : Ty Name} {σ : Name → CTy} (hd : d.scoped = true) (hf : d.free h = [])
    (ha : Allowed P d h σ) : allowedA P d σ = true := by
  simp only [Decl.scoped, List.all_eq_true] at hd
  simp only [allowedA, List.all_eq_true]
  intro p hp b hb
  obtain ⟨σ', _, h2, hm⟩ := ha p hp b hb
  have hb' := hd p hp b hb
  cases b with
  | ty t =>
    simp only [List.all_eq_true, decide_eq_true_eq] at hb'
    simpa only [meets, subst_on (fun v hv => h2 v (free_nil hf v (hb' v hv)))] using hm
  | transferable => rfl
  | copyable => exact hm
  | new => exact hm

/-! ## Widerlegen -/

/-- Belegungen der Typ-Parameter `ps` mit Typen aus `cs`. -/
def fillings (cs : List CTy) : List Param → List (Asg Empty)
  | [] => [[]]
  | p :: ps => cs.flatMap fun c => (fillings cs ps).map ((p.name, c) :: ·)

/-- Belegungen, mit denen `d` unter `t` steht; für offene Typ-Parameter stehen Typen aus `cs`.
Klassen, bei denen einer davon die Einschränkung `Transferable` hat, bleiben weg. -/
def assignments (P : Program) (cs : List CTy) (d : Decl) (h : Ty Name) (t : CTy) : List (Asg Empty) :=
  if (d.free h).any (fun p => decide (Bound.transferable ∈ p.bounds)) then [] else
    ((matchC h t []).flatMap fun s => ((fillings cs (d.free h)).take 400).map (s ++ ·)).filter
      (fun s => allowedA P d s.get)

def heldC (P : Program) (cs : List CTy) (t : CTy) : Option (List CTy) :=
  if forbidden P t then none else
    match t with
    | .leaf _ v => v.elim
    | .con _ (.cls n) ts => some (P.fields t
        ++ P.flatMap fun d => (P.supers d.me).flatMap fun h =>
          (assignments P cs d h (.con false (.cls n) ts)).flatMap fun s => P.fields (d.me.subst s.get))
    | .con _ c ts => some (if c.structural then ts else [])

def succC (P : Program) (cs : List CTy) (L : Nat) (t : CTy) : Option (List CTy) :=
  (heldC P cs t).map (fun ts => (ts.filter (fun s => decide (s.depth ≤ L))).map Ty.strip)

/-- Sucht von `t` aus einen Typ, der nicht hinüber darf: `no`, wenn es einen gibt. -/
def refute (P : Program) (cs : List CTy) (L n : Nat) (t : CTy) : Out :=
  explore (succC P cs L) n [t.strip] [t.strip]

/-- Was `heldC` aufzählt, kann ein Wert halten. -/
theorem heldC_step {cs ts : List CTy} {t s : CTy} (h : heldC P cs t = some ts) (hs : s ∈ ts) : Step P [] t [] s := by
  unfold heldC at h
  split at h
  · cases h
  · split at h
    · rename_i v _; exact v.elim
    · rename_i n as _
      simp only [Option.some.injEq] at h; subst h
      rcases List.mem_append.1 hs with hs | hs
      · exact .field hs
      · simp only [List.mem_flatMap] at hs
        obtain ⟨d, hd, h, hh, σ, hσ, hs⟩ := hs
        unfold assignments at hσ
        split at hσ
        · exact absurd hσ List.not_mem_nil
        · rename_i hf
          simp only [List.mem_filter, List.mem_flatMap, List.mem_map] at hσ
          obtain ⟨⟨m, hm, f, _, rfl⟩, ha⟩ := hσ
          obtain ⟨_, hd', he⟩ := matchC_sound _ _ _ _ hm
          have := Step.below (S := []) (q := ‹Bool›) hd hh
            (by rw [subst_ext (ext_append m f) h hd', he]) (allowed_of ha) hs
          have hn : assumed d h (m ++ f).get = [] := by
            simp only [assumed, List.map_eq_nil_iff, List.filter_eq_nil_iff]
            intro p hp hb
            exact hf (List.any_eq_true.2 ⟨p, hp, hb⟩)
          rw [hn] at this; exact this
    · simp only [Option.some.injEq] at h; subst h
      split at hs
      · rename_i hc; exact .part hc hs
      · exact absurd hs List.not_mem_nil

/-- **Was `refute` ablehnt, ist nicht übertragbar.** -/
theorem refute_sound {cs : List CTy} {L n : Nat} {t : CTy} (h : refute P cs L n t = .no) : ¬ Transferable P t := by
  unfold refute at h
  obtain ⟨a, ha, b, hp, hb⟩ := explore_no h
  rw [List.mem_singleton.1 ha] at hp
  have key : ∀ {a b : CTy}, Path (succC P cs L) a b → succC P cs L b = none → Blocked P [] a := by
    intro a b hp hb
    induction hp with
    | refl a =>
      refine .here not_safe_nil ?_
      simp only [succC, Option.map_eq_none_iff] at hb
      unfold heldC at hb
      split at hb
      · assumption
      · split at hb
        · rename_i v _; exact v.elim
        · cases hb
        · cases hb
    | @step a x c more e hx _ ih =>
      simp only [succC, Option.map_eq_some_iff] at e
      obtain ⟨ts, h1, rfl⟩ := e
      simp only [List.mem_map, List.mem_filter] at hx
      obtain ⟨s, ⟨hs, _⟩, rfl⟩ := hx
      obtain ⟨m, hm⟩ := blocked_n (ih hb)
      exact .step not_safe_nil (heldC_step h1 hs) (n_blocked (hm.strip (Ty.strip_strip s)))
  intro ht
  obtain ⟨m, hm⟩ := blocked_n (key hp hb)
  exact ht (n_blocked (hm.strip (Ty.strip_strip t)))

/-! ## Typen, die nicht wachsen -/

theorem reach_strip {t x : CTy} (h : Reach P t x) : x.strip = x := by
  cases h <;> exact Ty.strip_strip _

def Program.pairs (P : Program) : List (Decl × Ty Name) := P.flatMap fun d => (P.supers d.me).map fun h => (d, h)

/-- Alle Typen, die ein Wert von `x` halten kann; `none`, wenn `x` tiefer als `L + 1` ist oder eine
Klasse unter `x` einen Typ-Parameter offen lässt. -/
def succT (P : Program) (L : Nat) (x : CTy) : Option (List CTy) :=
  if L + 1 < x.depth ∨ P.pairs.any (fun e => !(e.1.free e.2).isEmpty && !(matchC e.2 x []).isEmpty) then none else
    some (((match x with | .con _ _ ts => ts | .leaf _ v => v.elim) ++ P.fields x ++ P.pairs.flatMap fun e =>
      ((matchC e.2 x []).filter (fun s => allowedA P e.1 (Asg.get s))).flatMap fun s =>
        P.fields (e.1.me.subst (Asg.get s))).map Ty.strip)

/-- Erfüllt `t` die Voraussetzungen von `transfer_complete`, und reicht `L` für alle erreichbaren
Typen? -/
def tame (P : Program) (L n : Nat) (t : CTy) : Bool :=
  P.all Decl.scoped && explore (succT P L) n [t.strip] [t.strip] == .yes

theorem under_get {σ : Name → CTy} {s : Asg Empty} {u : Name} (h : Under σ s) (hs : (s.lookup u).isSome = true) :
    Asg.get s u = σ u := by
  obtain ⟨x, hx⟩ := Option.isSome_iff_exists.1 hs
  simp [Asg.get, hx, h u x hx]

theorem mem_pairs {d : Decl} {h : Ty Name} (hd : d ∈ P) (hh : h ∈ P.supers d.me) : (d, h) ∈ P.pairs :=
  List.mem_flatMap.2 ⟨d, hd, List.mem_map.2 ⟨h, hh, rfl⟩⟩

/-- Sagt `succT` etwas über `x`, legt `x` jede Klasse unter sich fest. -/
theorem succT_free {L : Nat} {x : CTy} {more : List CTy} (h : succT P L x = some more) {d : Decl} {t : Ty Name}
    (hd : d ∈ P) (ht : t ∈ P.supers d.me) {σ : Name → CTy} (he : t.subst σ = x) : d.free t = [] := by
  unfold succT at h
  split at h
  · cases h
  · rename_i hf
    obtain ⟨s', h1, _⟩ := matchC_complete σ t _ [] he (fun _ _ h => by simp at h)
    cases e : d.free t with
    | nil => rfl
    | cons p ps =>
      refine absurd (Or.inr (List.any_eq_true.2 ⟨(d, t), mem_pairs hd ht, ?_⟩)) hf
      cases e' : matchC t x [] with
      | nil => rw [e'] at h1; exact absurd h1 List.not_mem_nil
      | cons => simp [e]

theorem step_succT {L : Nat} {x s : CTy} {S' : List CTy} {more : List CTy} (hP : ∀ d ∈ P, d.scoped = true)
    (hx : x.strip = x) (h : succT P L x = some more) (hs : Step P [] x S' s) : s.strip ∈ more := by
  have hfree := fun {d t} (hd : d ∈ P) ht {σ} => succT_free h hd (t := t) ht (σ := σ)
  unfold succT at h
  split at h
  · cases h
  · simp only [Option.some.injEq] at h; subst h
    refine List.mem_map_of_mem ?_
    cases hs with
    | part hc hm => exact List.mem_append_left _ (List.mem_append_left _ hm)
    | field hm => exact List.mem_append_left _ (List.mem_append_right _ hm)
    | @below q n ts _ d h σ hd hh he ha hm =>
      have hq : false = q := by simpa [Ty.strip] using hx
      subst hq
      obtain ⟨s', h1, h2⟩ := matchC_complete σ h _ [] he (fun _ _ h => by simp at h)
      obtain ⟨_, hb, _⟩ := matchC_sound _ _ _ _ h1
      have hfree := hfree hd hh he
      have eq : ∀ u ∈ d.params.map (·.name), Asg.get s' u = σ u :=
        fun u hu => under_get h2 (hb u (free_nil hfree u hu))
      refine List.mem_append_right _ (List.mem_flatMap.2 ⟨(d, h), mem_pairs hd hh, List.mem_flatMap.2 ⟨s', ?_, ?_⟩⟩)
      · refine List.mem_filter.2 ⟨h1, ?_⟩
        rw [allowedA_on (hP d hd) eq]; exact allowed_all (hP d hd) hfree ha
      · rw [me_on eq]; exact hm

/-- Dann kommt auf dem Weg von `x` aus keine Annahme dazu. -/
theorem step_nil {L : Nat} {x s : CTy} {S' : List CTy} {more : List CTy} (hx : x.strip = x)
    (h : succT P L x = some more) (hs : Step P [] x S' s) : S' = [] := by
  cases hs with
  | part _ _ => rfl
  | field _ => rfl
  | @below q n ts _ d t σ hd hh he _ _ =>
    have hq : false = q := by simpa [Ty.strip] using hx
    subst hq
    simp [assumed, succT_free h hd hh he]

/-- Sagt `tame` ja, sind alle Voraussetzungen von `transfer_complete` erfüllt. -/
theorem tame_sound {L n : Nat} {t : CTy} (h : tame P L n t = true) :
    (∀ d ∈ P, d.scoped = true) ∧ Bounded P t ∧ Determined P t ∧ ∀ x, Reach P t x → x.depth ≤ L + 1 := by
  simp only [tame, Bool.and_eq_true, List.all_eq_true, beq_iff_eq] at h
  obtain ⟨hP, h⟩ := h
  obtain ⟨V, h1, h2⟩ := explore_yes h (fun _ h => h)
  have closed : ∀ x ∈ V, ∃ more, succT P L x = some more ∧ ∀ y ∈ more, y ∈ V :=
    fun x hx => h2 x hx (by by_cases e : x ∈ [t.strip] <;> simp [e])
  have hV : ∀ x, Reach P t x → x ∈ V := by
    intro x hx
    induction hx with
    | start => exact h1 _ List.mem_cons_self
    | step hr hs ih =>
      obtain ⟨more, e, hm⟩ := closed _ ih
      exact hm _ (step_succT hP (reach_strip hr) e hs)
  refine ⟨hP, ⟨V, hV⟩, fun x hx d hd h hh σ he => ?_, fun x hx => ?_⟩
  · obtain ⟨more, e, _⟩ := closed x (hV x hx)
    exact succT_free e hd hh he
  · obtain ⟨more, e, _⟩ := closed x (hV x hx)
    unfold succT at e
    split at e
    · cases e
    · rename_i hf; exact Nat.le_of_not_lt (fun h => hf (.inl h))

/-- Wie `succT`, und `none` auch für das Verbotene. -/
def succF (P : Program) (L : Nat) (x : CTy) : Option (List CTy) := if forbidden P x then none else succT P L x

/-- Entscheidet für einen Typ, für den `tame` ja sagt, ob er übertragbar ist. -/
def settle (P : Program) (L n : Nat) (t : CTy) : Bool :=
  P.all Decl.scoped && explore (succF P L) n [t.strip] [t.strip] == .yes

theorem settle_sound {L n : Nat} {t : CTy} (h : settle P L n t = true) : Transferable P t := by
  simp only [settle, Bool.and_eq_true, List.all_eq_true, beq_iff_eq] at h
  obtain ⟨hP, h⟩ := h
  obtain ⟨V, h1, h2⟩ := explore_yes h (fun _ h => h)
  have closed : ∀ x ∈ V, forbidden P x = false ∧ ∃ more, succT P L x = some more ∧ ∀ y ∈ more, y ∈ V := by
    intro x hx
    obtain ⟨more, e, hm⟩ := h2 x hx (by by_cases e : x ∈ [t.strip] <;> simp [e])
    unfold succF at e
    cases hf : forbidden P x with
    | true => simp [hf] at e
    | false => exact ⟨rfl, more, by simpa [hf] using e, hm⟩
  refine greatest (R := fun S x => S = [] ∧ x.strip ∈ V) ?_ ?_ [] t ⟨rfl, h1 _ List.mem_cons_self⟩
  · rintro S x ⟨_, hx⟩ _
    rw [forbidden_strip (Ty.strip_strip x).symm]; exact (closed _ hx).1
  · rintro S x S' s ⟨rfl, hx⟩ _ hs
    obtain ⟨more, e, hm⟩ := (closed _ hx).2
    have hs := hs.strip (Ty.strip_strip x).symm
    refine ⟨?_, hm _ (step_succT hP (Ty.strip_strip x) e hs)⟩
    exact step_nil (Ty.strip_strip x) e hs

end Transfer
