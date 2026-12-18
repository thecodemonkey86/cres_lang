import FCres.Semantics
import FCres.Typing

/-!
# Stufe B, Grundlagen

Sicherer Ausgang (`Out.Safe`), Adressmengen, Heap und Rahmen, Pfade von Orten. Alles hier ist
allgemein; die Sätze über wohlgetypte Programme stehen in `Safety.lean`.
-/

namespace FCres

set_option linter.unusedSectionVars false

/-! ## Ausgänge -/

/-- Ob `⚡` als sicherer Ausgang zählt (M57): `allowed := True` für den allgemeinen Satz 5.1,
`allowed := False` für Satz 5.3. Als Typklasse, damit die Aussagen ihn nicht ausschreiben. -/
class Bolt where
  allowed : Prop

/-- Ein Ausgang ist sicher, wenn er nicht `stuck` ist und `⚡` nur, wo `Bolt.allowed` gilt; ein
Ergebnis erfüllt `Q`. Verbrauchter Treibstoff ist sicher. -/
def Out.Safe [Bolt] {α} (Q : α → Prop) : Out α → Prop
  | .ok a => Q a
  | .bErr => Bolt.allowed
  | .stuck _ => False
  | .oof => True

section
variable [Bolt]

theorem Out.bind_def {α β} (x : Out α) (f : α → Out β) : (x >>= f) = Out.bind x f := rfl

theorem Out.Safe.bind {α β} {x : Out α} {f : α → Out β} {Q : β → Prop}
    (h : x.Safe (fun a => (f a).Safe Q)) : (x >>= f).Safe Q := by
  rw [Out.bind_def]; cases x <;> exact h

theorem Out.Safe.mono {α} {x : Out α} {Q R : α → Prop} (h : x.Safe Q) (hm : ∀ a, Q a → R a) :
    x.Safe R := by
  cases x <;> simp_all [Out.Safe]

theorem Out.Safe.seq {α β} {x : Out α} {f : α → Out β} {Q₁ : α → Prop} {Q : β → Prop}
    (h₁ : x.Safe Q₁) (h₂ : ∀ a, Q₁ a → (f a).Safe Q) : (x >>= f).Safe Q :=
  Out.Safe.bind (h₁.mono h₂)

theorem Out.Safe.seqB {α β} {x : Out α} {f : α → Out β} {Q₁ : α → Prop} {Q : β → Prop}
    (h₁ : x.Safe Q₁) (h₂ : ∀ a, Q₁ a → (f a).Safe Q) : (Out.bind x f).Safe Q :=
  Out.Safe.bind (h₁.mono h₂)

theorem Out.Safe.ok {α} {a : α} {Q : α → Prop} (h : Q a) : (Out.ok a).Safe Q := h

theorem Out.Safe.pure {α} {a : α} {Q : α → Prop} (h : Q a) : (pure a : Out α).Safe Q := h

theorem Out.safe_ok_iff {α} {a : α} {Q : α → Prop} : (Out.ok a).Safe Q ↔ Q a := Iff.rfl

theorem Out.safe_oof {α} {Q : α → Prop} : (Out.oof : Out α).Safe Q := trivial

@[simp] theorem Out.ok_bind {α β} (a : α) (f : α → Out β) : (Out.ok a >>= f) = f a := rfl

@[simp] theorem Out.pure_bind {α β} (a : α) (f : α → Out β) : ((pure a : Out α) >>= f) = f a := rfl

@[simp] theorem Out.pure_eq {α} (a : α) : (pure a : Out α) = .ok a := rfl

theorem Out.bind_eq_ok {α β} {x : Out α} {f : α → Out β} {b : β} :
    (x >>= f) = .ok b ↔ ∃ a, x = .ok a ∧ f a = .ok b := by
  rw [Out.bind_def]; cases x <;> simp [Out.bind]

end

/-! ## Adressmengen -/

abbrev LSet := Loc → Prop

namespace LSet
def emp : LSet := fun _ => False
def sing (l : Loc) : LSet := fun x => x = l
def uni (A B : LSet) : LSet := fun x => A x ∨ B x
def dif (A B : LSet) : LSet := fun x => A x ∧ ¬ B x
def Disj (A B : LSet) : Prop := ∀ x, A x → B x → False
def Sub (A B : LSet) : Prop := ∀ x, A x → B x
end LSet

open LSet

theorem LSet.ext {A B : LSet} (h : ∀ x, A x ↔ B x) : A = B := funext fun x => propext (h x)

theorem LSet.Disj.symm {A B : LSet} (h : Disj A B) : Disj B A := fun x hb ha => h x ha hb

theorem LSet.Disj.mono {A B A' B' : LSet} (h : Disj A B) (ha : Sub A' A) (hb : Sub B' B) :
    Disj A' B' := fun x h1 h2 => h x (ha x h1) (hb x h2)

theorem LSet.disj_emp (A : LSet) : Disj A emp := fun _ _ h => h

theorem LSet.disj_uni {A B C : LSet} : Disj A (uni B C) ↔ Disj A B ∧ Disj A C := by
  constructor
  · intro h; exact ⟨fun x ha hb => h x ha (Or.inl hb), fun x ha hc => h x ha (Or.inr hc)⟩
  · rintro ⟨h1, h2⟩ x ha (hb | hc)
    · exact h1 x ha hb
    · exact h2 x ha hc

/-! ## Heap -/

namespace St

theorem cell_setCell (s : St) (l l' : Loc) (c : Cell) :
    (s.setCell l c).cell l' = if l = l' then (if l < s.heap.size then some c else none)
      else s.cell l' := by
  simp only [setCell, cell, Array.set!]
  exact Array.getElem?_setIfInBounds

theorem cell_setCell_self {s : St} {l : Loc} {c : Cell} (h : l < s.heap.size) :
    (s.setCell l c).cell l = some c := by
  rw [cell_setCell]; simp [h]

theorem cell_setCell_ne {s : St} {l l' : Loc} {c : Cell} (h : l ≠ l') :
    (s.setCell l c).cell l' = s.cell l' := by
  rw [cell_setCell]; simp [h]

@[simp] theorem size_setCell (s : St) (l : Loc) (c : Cell) :
    (s.setCell l c).heap.size = s.heap.size := by
  simp [setCell, Array.set!]

theorem cell_lt {s : St} {l : Loc} {c : Cell} (h : s.cell l = some c) : l < s.heap.size := by
  simp only [cell] at h
  rcases Nat.lt_or_ge l s.heap.size with h' | h'
  · exact h'
  · rw [Array.getElem?_eq_none h'] at h; cases h

theorem cell_push (s : St) (c : Cell) (l : Loc) :
    ({ s with heap := s.heap.push c } : St).cell l =
      if l = s.heap.size then some c else s.cell l := by
  simp only [cell]
  exact Array.getElem?_push

@[simp] theorem cell_out (s : St) (o : Array Int) (l : Loc) :
    ({ s with out := o } : St).cell l = s.cell l := rfl

end St

/-- Ein lebendes Objekt an `l`. -/
def Liv (s : St) (l : Loc) : Prop := ∃ c fs k, s.cell l = some (.live c fs k)

/-- Klassen lebender Objekte bleiben, freigegebene bleiben frei, ein `shared`-Objekt bleibt
`shared`, der Heap wächst nur. -/
structure Keep (s s' : St) : Prop where
  size : s.heap.size ≤ s'.heap.size
  live : ∀ l c fs k, s.cell l = some (.live c fs k) →
    s'.cell l = some .dead ∨ ∃ fs' k', s'.cell l = some (.live c fs' k')
  dead : ∀ l, s.cell l = some .dead → s'.cell l = some .dead
  shk : ∀ l c fs e, s.cell l = some (.live c fs (some e)) →
    s'.cell l = some .dead ∨ ∃ fs' e', s'.cell l = some (.live c fs' (some e'))
  /-- Ein Zähler 0 bleibt 0: Das Objekt wird gerade freigegeben. -/
  z0 : ∀ l c fs b, s.cell l = some (.live c fs (some ⟨0, b⟩)) →
    s'.cell l = some .dead ∨ ∃ fs' b', s'.cell l = some (.live c fs' (some ⟨0, b'⟩))

theorem Keep.refl (s : St) : Keep s s :=
  ⟨Nat.le_refl _, fun _ _ fs k h => Or.inr ⟨fs, k, h⟩, fun _ h => h,
    fun _ _ fs e h => Or.inr ⟨fs, e, h⟩, fun _ _ fs b h => Or.inr ⟨fs, b, h⟩⟩

theorem Keep.trans {s₁ s₂ s₃ : St} (h₁ : Keep s₁ s₂) (h₂ : Keep s₂ s₃) : Keep s₁ s₃ := by
  refine ⟨Nat.le_trans h₁.size h₂.size, fun l c fs k h => ?_, fun l h => h₂.dead l (h₁.dead l h),
    fun l c fs e h => ?_, fun l c fs b h => ?_⟩
  · rcases h₁.live l c fs k h with h' | ⟨fs', k', h'⟩
    · exact Or.inl (h₂.dead l h')
    · exact h₂.live l c fs' k' h'
  · rcases h₁.shk l c fs e h with h' | ⟨fs', e', h'⟩
    · exact Or.inl (h₂.dead l h')
    · exact h₂.shk l c fs' e' h'
  · rcases h₁.z0 l c fs b h with h' | ⟨fs', b', h'⟩
    · exact Or.inl (h₂.dead l h')
    · exact h₂.z0 l c fs' b' h'

/-- Ein Objekt umschreiben: Klasse bleibt, ein `shared`-Objekt bleibt `shared`. -/
theorem Keep.setLive {s : St} {o : Loc} {c : CName} {fs fs' : List (FName × Val)} {k k' : Option ShSt}
    (hc : s.cell o = some (.live c fs k)) (hk : ∀ e, k = some e → ∃ e', k' = some e' ∧ (e.rc = 0 → e'.rc = 0)) :
    Keep s (s.setCell o (.live c fs' k')) := by
  refine ⟨by simp, fun l c' fs'' k'' h => ?_, fun l h => ?_, fun l c' fs'' e h => ?_,
    fun l c' fs'' b h => ?_⟩
  · by_cases hl : l = o
    · subst hl; rw [hc] at h; cases h
      exact Or.inr ⟨fs', k', St.cell_setCell_self (St.cell_lt hc)⟩
    · exact Or.inr ⟨fs'', k'', by rw [St.cell_setCell_ne (Ne.symm hl)]; exact h⟩
  · by_cases hl : l = o
    · subst hl; rw [hc] at h; cases h
    · rw [St.cell_setCell_ne (Ne.symm hl)]; exact h
  · by_cases hl : l = o
    · subst hl; rw [hc] at h; cases h
      obtain ⟨e', rfl, _⟩ := hk e rfl
      exact Or.inr ⟨fs', e', St.cell_setCell_self (St.cell_lt hc)⟩
    · exact Or.inr ⟨fs'', e, by rw [St.cell_setCell_ne (Ne.symm hl)]; exact h⟩
  · by_cases hl : l = o
    · subst hl; rw [hc] at h; cases h
      obtain ⟨⟨rc', b'⟩, rfl, h0⟩ := hk _ rfl
      simp only [forall_const] at h0
      rw [h0]
      exact Or.inr ⟨fs', b', St.cell_setCell_self (St.cell_lt hc)⟩
    · exact Or.inr ⟨fs'', b, by rw [St.cell_setCell_ne (Ne.symm hl)]; exact h⟩

/-! ## Zellen ohne Zähler und Sperrzustand (M57)

Ein Rahmen, der ein `shared`-Objekt nicht ändert, kann doch dessen Zähler und Sperrzustand
ändern: `copy` und `drop` eines `shared`-Werts, Sperren. `Sim` vergleicht Zellen ohne `⟨rc, β⟩`;
ob eine Zelle `shared` ist, bleibt sichtbar. -/

/-- Die Zelle ohne Zähler und Sperrzustand. -/
def Cell.er : Cell → Cell
  | .live c fs (some _) => .live c fs (some ⟨0, .free⟩)
  | c => c

/-- Gleich bis auf Zähler und Sperrzustand. -/
def Sim (a b : Option Cell) : Prop := a.map Cell.er = b.map Cell.er

theorem Sim.refl (a : Option Cell) : Sim a a := rfl

theorem Sim.of_eq {a b : Option Cell} (h : a = b) : Sim a b := h ▸ rfl

theorem Sim.symm {a b : Option Cell} (h : Sim a b) : Sim b a := Eq.symm h

theorem Sim.trans {a b c : Option Cell} (h₁ : Sim a b) (h₂ : Sim b c) : Sim a c := Eq.trans h₁ h₂

/-- Eine Zelle ohne `shared` ist bis auf `Sim` eindeutig. -/
theorem Sim.none_iff {a : Option Cell} {c : CName} {fs : List (FName × Val)} :
    Sim a (some (.live c fs none)) ↔ a = some (.live c fs none) := by
  constructor
  · intro h
    rcases a with _ | ⟨c', fs', _ | e'⟩ | _ <;> simp_all [Sim, Cell.er]
  · intro h; subst h; rfl

theorem Sim.unsh {a : Option Cell} {c : CName} {fs : List (FName × Val)}
    (h : Sim a (some (.live c fs none))) : a = some (.live c fs none) := Sim.none_iff.mp h

theorem Sim.dd {a : Option Cell} (h : Sim a (some .dead)) : a = some .dead := by
  rcases a with _ | ⟨c, fs, _ | e⟩ | _ <;> simp_all [Sim, Cell.er]

theorem Sim.lv {a : Option Cell} {c : CName} {fs : List (FName × Val)} {k : Option ShSt}
    (h : Sim a (some (.live c fs k))) :
    ∃ k', a = some (.live c fs k') ∧ (k = none ↔ k' = none) := by
  rcases a with _ | ⟨c', fs', _ | e'⟩ | _ <;> rcases k with _ | e <;> simp_all [Sim, Cell.er]

/-- Zähler und Sperrzustand einer `shared`-Zelle ändern. -/
theorem Sim.setSh {c : CName} {fs : List (FName × Val)} {e e' : ShSt} :
    Sim (some (.live c fs (some e'))) (some (.live c fs (some e))) := rfl

/-! ## Rahmen -/

namespace Env

theorem find_map_ne {E : Env} {x y : Var} {v : Val} (h : y ≠ x) :
    (E.map (fun e => if (e.1 == x) = true then (x, v) else e)).find? (fun e => e.1 == y) =
      E.find? (fun e => e.1 == y) := by
  induction E with
  | nil => rfl
  | cons a as ih =>
    simp only [List.map_cons, List.find?_cons]
    by_cases ha : a.1 = x
    · have h1 : (a.1 == x) = true := by simp [ha]
      have h2 : ((x, v).1 == y) = false := by simp; exact fun e => h e.symm
      have h3 : (a.1 == y) = false := by simp [ha]; exact fun e => h e.symm
      rw [if_pos h1, h2, h3]; exact ih
    · have h1 : ¬ (a.1 == x) = true := by simp [ha]
      rw [if_neg h1]
      cases (a.1 == y)
      · exact ih
      · rfl

theorem find_map_self {E : Env} {x : Var} {v : Val} (h : (E.any fun e => e.1 == x) = true) :
    (E.map (fun e => if (e.1 == x) = true then (x, v) else e)).find? (fun e => e.1 == x) =
      some (x, v) := by
  induction E with
  | nil => simp at h
  | cons a as ih =>
    simp only [List.map_cons, List.find?_cons]
    by_cases ha : a.1 = x
    · have h1 : (a.1 == x) = true := by simp [ha]
      rw [if_pos h1]; simp
    · have h1 : ¬ (a.1 == x) = true := by simp [ha]
      have h1' : (a.1 == x) = false := by simp [ha]
      rw [if_neg h1, h1']
      simp only [List.any_cons, h1', Bool.false_or] at h
      exact ih h

theorem get_set_self (E : Env) (x : Var) (v : Val) : (E.set x v).get x = some v := by
  unfold set get
  split
  · rename_i h; rw [find_map_self h]; rfl
  · simp

theorem get_set_ne (E : Env) {x y : Var} (v : Val) (h : y ≠ x) : (E.set x v).get y = E.get y := by
  unfold set get
  split
  · rw [find_map_ne h]
  · simp only [List.find?_cons]
    have hy : ((x, v).1 == y) = false := by simp; exact fun e => h e.symm
    rw [hy]

theorem get_set (E : Env) (x y : Var) (v : Val) :
    (E.set x v).get y = if y = x then some v else E.get y := by
  by_cases h : y = x
  · subst h; simp [get_set_self]
  · simp [h, get_set_ne E v h]

end Env

/-! ## Pfade von Orten -/

/-- Die Feldnamen von der Wurzel bis zum Ort. -/
def Place.path : Place → List FName
  | .var _ => []
  | .fld p f => p.path ++ [f]

/-- Einen Ort um Felder verlängern. -/
def Place.app (a : Place) : List FName → Place
  | [] => a
  | f :: fs => (Place.fld a f).app fs

@[simp] theorem Place.app_nil (a : Place) : a.app [] = a := rfl

theorem Place.app_append (a : Place) (π ρ : List FName) : a.app (π ++ ρ) = (a.app π).app ρ := by
  induction π generalizing a with
  | nil => rfl
  | cons f π ih => exact ih (.fld a f)

theorem Place.app_snoc (a : Place) (π : List FName) (f : FName) :
    a.app (π ++ [f]) = .fld (a.app π) f := by
  rw [app_append]; rfl

@[simp] theorem Place.root_app (a : Place) (π : List FName) : (a.app π).root = a.root := by
  induction π generalizing a with
  | nil => rfl
  | cons f π ih => rw [app, ih]; rfl

@[simp] theorem Place.path_app (a : Place) (π : List FName) : (a.app π).path = a.path ++ π := by
  induction π generalizing a with
  | nil => simp [app]
  | cons f π ih => rw [app, ih]; simp [path]

theorem Place.eq_of_root_path : ∀ {p q : Place}, p.root = q.root → p.path = q.path → p = q
  | .var x, .var y, h, _ => by simp [root] at h; rw [h]
  | .var _, .fld q f, _, h => by simp [path] at h
  | .fld p f, .var _, _, h => by simp [path] at h
  | .fld p f, .fld q g, h, h' => by
    have h0 : p.root = q.root := h
    simp only [path] at h'
    have := List.append_inj' h' rfl
    simp only [List.cons.injEq, and_true] at this
    rw [eq_of_root_path h0 this.1, this.2]

theorem Place.var_app_path (p : Place) : (Place.var p.root).app p.path = p := by
  apply eq_of_root_path <;> simp [root, path]

/-- `p ⊑ q` als Aussage: gleiche Wurzel, Pfad von `p` ist Präfix des Pfads von `q`. -/
def Pre (p q : Place) : Prop := p.root = q.root ∧ p.path <+: q.path

theorem Pre.refl (p : Place) : Pre p p := ⟨rfl, List.prefix_refl _⟩

theorem Pre.trans {p q r : Place} (h₁ : Pre p q) (h₂ : Pre q r) : Pre p r :=
  ⟨h₁.1.trans h₂.1, h₁.2.trans h₂.2⟩

theorem Pre.app (a : Place) (π : List FName) : Pre a (a.app π) :=
  ⟨(Place.root_app a π).symm, by rw [Place.path_app]; exact List.prefix_append _ _⟩

theorem Pre.app_mono {a b : Place} (h : Pre a b) (π : List FName) : Pre a (b.app π) :=
  h.trans (Pre.app b π)

/-- Zwei Präfixe eines Ortes sind vergleichbar. -/
theorem Pre.total {p q r : Place} (h₁ : Pre p r) (h₂ : Pre q r) : Pre p q ∨ Pre q p := by
  rcases List.prefix_or_prefix_of_prefix h₁.2 h₂.2 with h | h
  · exact Or.inl ⟨h₁.1.trans h₂.1.symm, h⟩
  · exact Or.inr ⟨h₂.1.trans h₁.1.symm, h⟩

theorem Pre.antisymm {p q : Place} (h₁ : Pre p q) (h₂ : Pre q p) : p = q :=
  Place.eq_of_root_path h₁.1 (List.IsPrefix.eq_of_length h₁.2
    (Nat.le_antisymm h₁.2.length_le h₂.2.length_le))

/-- `Place.pre` aus der Syntax ist `Pre`. -/
theorem Place.pre_iff : ∀ (p q : Place), p.pre q = true ↔ Pre p q
  | p, .var y => by
    simp only [pre, beq_iff_eq, Pre, root, path]
    constructor
    · rintro rfl; exact ⟨rfl, List.prefix_refl _⟩
    · rintro ⟨h1, h2⟩
      apply eq_of_root_path h1
      exact List.eq_nil_of_prefix_nil h2
  | p, .fld q f => by
    simp only [pre, Bool.or_eq_true, beq_iff_eq, pre_iff p q]
    constructor
    · rintro (rfl | h)
      · exact Pre.refl _
      · exact h.trans ⟨rfl, by simp [path]⟩
    · rintro ⟨h1, h2⟩
      simp only [path] at h2
      rcases List.prefix_concat_iff.mp h2 with h | h
      · left; exact eq_of_root_path h1 (by simp [path, h])
      · right; exact ⟨h1, h⟩

theorem Pre.of_app_left {a b : Place} {π : List FName} (h : Pre (a.app π) b) : Pre a b :=
  (Pre.app a π).trans h

end FCres
