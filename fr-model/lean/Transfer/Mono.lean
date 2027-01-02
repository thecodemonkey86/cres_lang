import Transfer.Check

/-!
# Was ein Platzhalter bedeutet

`Le P G x a`: Der geschlossene Typ `x` ist einer von denen, für die `a` steht. `G` sagt, welche
Typen als übertragbar gelten; der Beweis der Korrektheit setzt dafür „bis zur Schrittzahl `n`
unauffällig“ ein. Alle Fragen der Prüfung an `a` sind so beantwortet, dass die Antwort für `x`
darin enthalten ist (Sätze mit `_le`).
-/

namespace Transfer

/-- `y` erfüllt die Einschränkungen von `p`, jede mit irgendeiner Belegung der übrigen Typ-Parameter. -/
def Fits (P : Program) (p : Param) (y : CTy) : Prop :=
  ∀ b ∈ p.bounds, ∃ σ : Name → CTy, σ p.name = y ∧ meets P σ y b = true

structure Holds (P : Program) (G : CTy → Prop) (k : Know) (y : CTy) : Prop where
  ps : ∀ p ∈ k.ps, Fits P p y
  safe : k.safe = true → G y
  copy : k.copy = true → copyable P Empty.elim y = true

mutual
def Le (P : Program) (G : CTy → Prop) : CTy → ATy → Prop
  | x, .leaf q k => ∃ y : CTy, x = y.orq q ∧ Holds P G k y
  | .leaf _ v, .con .. => v.elim
  | .con q c xs, .con q' c' as => q = q' ∧ c = c' ∧ LeL P G xs as
def LeL (P : Program) (G : CTy → Prop) : List CTy → List ATy → Prop
  | [], [] => True
  | x :: xs, a :: as => Le P G x a ∧ LeL P G xs as
  | _, _ => False
end

variable {P : Program} {G G' : CTy → Prop}

theorem le_leaf {x : CTy} {q : Bool} {k : Know} :
    Le P G x (.leaf q k) ↔ ∃ y : CTy, x = y.orq q ∧ Holds P G k y := by
  cases x <;> simp [Le]

theorem le_con {x : CTy} {q : Bool} {c : Con} {as : List ATy} :
    Le P G x (.con q c as) ↔ ∃ xs, x = .con q c xs ∧ LeL P G xs as := by
  cases x with
  | leaf _ v => exact v.elim
  | con q' c' xs =>
    simp only [Le, Ty.con.injEq]
    constructor
    · rintro ⟨rfl, rfl, h⟩; exact ⟨xs, ⟨rfl, rfl, rfl⟩, h⟩
    · rintro ⟨_, ⟨rfl, rfl, rfl⟩, h⟩; exact ⟨rfl, rfl, h⟩

@[simp] theorem le_con_con {q q' : Bool} {c c' : Con} {xs : List CTy} {as : List ATy} :
    Le P G (.con q c xs) (.con q' c' as) ↔ q = q' ∧ c = c' ∧ LeL P G xs as := by simp [Le]

@[simp] theorem leL_nil : LeL P G [] [] := by simp [LeL]
@[simp] theorem leL_cons {x : CTy} {xs : List CTy} {a : ATy} {as : List ATy} :
    LeL P G (x :: xs) (a :: as) ↔ Le P G x a ∧ LeL P G xs as := by simp [LeL]

theorem leL_length : ∀ {xs : List CTy} {as : List ATy}, LeL P G xs as → xs.length = as.length
  | [], [], _ => rfl
  | _ :: _, _ :: _, h => by simp [leL_length (leL_cons.1 h).2]
  | [], _ :: _, h => by simp [LeL] at h
  | _ :: _, [], h => by simp [LeL] at h

theorem leL_mem : ∀ {xs : List CTy} {as : List ATy}, LeL P G xs as →
    ∀ x ∈ xs, ∃ a ∈ as, Le P G x a
  | [], [], _, _, h => absurd h List.not_mem_nil
  | x :: xs, a :: as, h, y, hy => by
    rcases List.mem_cons.1 hy with e | hy
    · exact ⟨a, List.mem_cons_self, e ▸ (leL_cons.1 h).1⟩
    · obtain ⟨b, hb, hl⟩ := leL_mem (leL_cons.1 h).2 y hy
      exact ⟨b, List.mem_cons_of_mem _ hb, hl⟩
  | [], _ :: _, h, _, _ => by simp [LeL] at h
  | _ :: _, [], h, _, _ => by simp [LeL] at h

theorem leL_map {α : Type} {f : α → CTy} {g : α → ATy} : ∀ {l : List α},
    (∀ x ∈ l, Le P G (f x) (g x)) → LeL P G (l.map f) (l.map g)
  | [], _ => by simp
  | x :: xs, h => by
    simp only [List.map_cons, leL_cons]
    exact ⟨h x List.mem_cons_self, leL_map (fun y hy => h y (List.mem_cons_of_mem _ hy))⟩

theorem Holds.mono (h : ∀ x, G x → G' x) {k : Know} {y : CTy} (hk : Holds P G k y) : Holds P G' k y :=
  ⟨hk.ps, fun e => h _ (hk.safe e), hk.copy⟩

mutual
theorem Le.mono (h : ∀ x, G x → G' x) : ∀ (x : CTy) (a : ATy), Le P G x a → Le P G' x a
  | x, .leaf q k, hl => by
    obtain ⟨y, e, hk⟩ := le_leaf.1 hl
    exact le_leaf.2 ⟨y, e, hk.mono h⟩
  | .leaf _ v, .con .., _ => v.elim
  | .con q c xs, .con q' c' as, hl => by
    obtain ⟨e1, e2, hl⟩ := le_con_con.1 hl
    exact le_con_con.2 ⟨e1, e2, LeL.mono h xs as hl⟩
theorem LeL.mono (h : ∀ x, G x → G' x) : ∀ (xs : List CTy) (as : List ATy), LeL P G xs as → LeL P G' xs as
  | [], [], _ => by simp
  | x :: xs, a :: as, hl => leL_cons.2 ⟨Le.mono h x a (leL_cons.1 hl).1, LeL.mono h xs as (leL_cons.1 hl).2⟩
  | [], _ :: _, hl => by simp [LeL] at hl
  | _ :: _, [], hl => by simp [LeL] at hl
end

theorem le_top (x : CTy) : Le P G x top :=
  le_leaf.2 ⟨x, by simp, ⟨fun _ h => absurd h List.not_mem_nil, fun h => absurd h (by decide), fun h => absurd h (by decide)⟩⟩

theorem le_alien : Le P G alien alien := by simp [alien]

theorem le_orq {x : CTy} {a : ATy} (b : Bool) (h : Le P G x a) : Le P G (x.orq b) (a.orq b) := by
  cases a with
  | leaf q k =>
    obtain ⟨y, e, hk⟩ := le_leaf.1 h
    exact le_leaf.2 ⟨y, by rw [e, Ty.orq_orq], hk⟩
  | con q c as =>
    obtain ⟨xs, e, hl⟩ := le_con.1 h
    subst e
    simpa [Ty.orq] using hl

theorem le_isNull_con {x : CTy} {q : Bool} {c : Con} {as : List ATy} (h : Le P G x (.con q c as)) :
    x.isNull = q := by
  obtain ⟨xs, e, _⟩ := le_con.1 h; subst e; rfl

theorem le_strip_con {x : CTy} {q : Bool} {c : Con} {as : List ATy} (h : Le P G x (.con q c as)) :
    Le P G x.strip (.con false c as) := by
  obtain ⟨xs, e, hl⟩ := le_con.1 h; subst e; simpa [Ty.strip] using hl

/-- Ohne `?` bleibt ein Typ unter `a` bis auf seine eigene Nullbarkeit. -/
theorem le_strip {x : CTy} {a : ATy} (h : Le P G x a) : ∃ x', x'.strip = x.strip ∧ Le P G x' a.strip := by
  cases a with
  | leaf q k =>
    obtain ⟨y, e, hk⟩ := le_leaf.1 h
    exact ⟨y, by rw [e, Ty.strip_orq], le_leaf.2 ⟨y, by simp, hk⟩⟩
  | con q c as => exact ⟨x.strip, by simp, le_strip_con h⟩

theorem subst_le {V : Type} {f : V → CTy} {g : V → ATy} (h : ∀ v, Le P G (f v) (g v)) (t : Ty V) :
    Le P G (t.subst f) (t.subst g) := by
  induction t using Ty.ind with
  | leaf q v => simpa using le_orq q (h v)
  | con q c ts ih => simpa using leL_map ih

/-! ## Klassentabelle -/

def AsgLe (P : Program) (G : CTy → Prop) (s : Asg Empty) (r : Asg Know) : Prop :=
  ∀ u, Le P G (s.get u) (r.get u)

theorem zip_le : ∀ (us : List Name) {xs : List CTy} {as : List ATy}, LeL P G xs as →
    AsgLe P G (us.zip xs) (us.zip as)
  | [], _, _, _ => fun u => by simpa [Asg.get] using le_alien
  | _ :: _, [], [], _ => fun u => by simpa [Asg.get] using le_alien
  | v :: us, x :: xs, a :: as, h => fun u => by
    obtain ⟨h1, h2⟩ := leL_cons.1 h
    by_cases e : u = v
    · subst e; simpa [Asg.get, List.lookup] using h1
    · have := zip_le us h2 u
      simpa [Asg.get, List.lookup, beq_eq_false_iff_ne.2 e] using this
  | _ :: _, [], _ :: _, h => by simp [LeL] at h
  | _ :: _, _ :: _, [], h => by simp [LeL] at h

/-- Ein Klassentyp unter `a` hat dieselbe Deklaration, mit Typargumenten unter denen von `a`. -/
theorem at_le {q : Bool} {c : Con} {xs : List CTy} {as : List ATy} (h : LeL P G xs as) :
    (P.at (.con q c xs) = none ∧ P.at (.con q c as) = none) ∨
    ∃ d s r, P.at (.con q c xs) = some (d, s) ∧ P.at (.con q c as) = some (d, r) ∧ AsgLe P G s r := by
  cases c with
  | cls n =>
    cases hf : P.find n with
    | none => left; simp [Program.at, hf]
    | some d => right; exact ⟨d, (d.params.map (·.name)).zip xs, (d.params.map (·.name)).zip as,
        by simp [Program.at, hf], by simp [Program.at, hf], zip_le _ h⟩
  | _ => left; simp [Program.at]

theorem direct_le {x : CTy} {q : Bool} {c : Con} {as : List ATy} (h : Le P G x (.con q c as)) :
    LeL P G (P.direct x) (P.direct (.con q c as)) := by
  obtain ⟨xs, e, hl⟩ := le_con.1 h
  subst e
  rcases at_le (P := P) (q := q) (c := c) hl with ⟨h1, h2⟩ | ⟨d, s, r, h1, h2, hs⟩
  · simp [Program.direct, h1, h2]
  · simp only [Program.direct, h1, h2]; exact leL_map (fun t _ => subst_le hs t)

theorem own_le {x : CTy} {q : Bool} {c : Con} {as : List ATy} (h : Le P G x (.con q c as)) :
    LeL P G (P.own x) (P.own (.con q c as)) := by
  obtain ⟨xs, e, hl⟩ := le_con.1 h
  subst e
  rcases at_le (P := P) (q := q) (c := c) hl with ⟨h1, h2⟩ | ⟨d, s, r, h1, h2, hs⟩
  · simp [Program.own, h1, h2]
  · simp only [Program.own, h1, h2]; exact leL_map (fun t _ => subst_le hs t)

theorem isCls_subst {V W : Type} (f : V → Ty W) {t : Ty V} (h : t.isCls = true) : (t.subst f).isCls = true := by
  cases t with
  | leaf q v => simp [Ty.isCls] at h
  | con q c ts => cases c <;> simp_all [Ty.isCls]

theorem isCls_direct {V : Type} {t s : Ty V} (h : s ∈ P.direct t) : s.isCls = true := by
  unfold Program.direct at h
  split at h
  · simp only [List.mem_map, List.mem_filter] at h
    obtain ⟨t', ⟨_, h1⟩, rfl⟩ := h
    exact isCls_subst _ h1
  · simp at h

theorem isCls_con {V : Type} {t : Ty V} (h : t.isCls = true) : ∃ q n ts, t = .con q (.cls n) ts := by
  cases t with
  | leaf q v => simp [Ty.isCls] at h
  | con q c ts => cases c <;> simp [Ty.isCls] at h ⊢

theorem supersN_le : ∀ (n : Nat) {x : CTy} {q : Bool} {c : Con} {as : List ATy}, Le P G x (.con q c as) →
    ∀ s ∈ P.supersN n x, ∃ s' ∈ P.supersN n (.con q c as), Le P G s s' ∧ s'.isCls = true
  | 0, _, _, _, _, _, s, hs => by simp [Program.supersN] at hs
  | n + 1, x, q, c, as, h, s, hs => by
    simp only [Program.supersN, List.mem_flatMap] at hs ⊢
    obtain ⟨t, ht, hs⟩ := hs
    obtain ⟨t', ht', hl⟩ := leL_mem (direct_le h) t ht
    have hc := isCls_direct ht'
    obtain ⟨q', m, ts, rfl⟩ := isCls_con hc
    rcases List.mem_cons.1 hs with e | hs
    · exact ⟨_, ⟨_, ht', List.mem_cons_self⟩, e ▸ hl, hc⟩
    · obtain ⟨s', h1, h2⟩ := supersN_le n hl s hs
      exact ⟨s', ⟨_, ht', List.mem_cons_of_mem _ h1⟩, h2⟩

/-- `x` und die Typen darüber liegen unter `a` und den Typen darüber. -/
theorem above_le {x : CTy} {q : Bool} {c : Con} {as : List ATy} (h : Le P G x (.con q c as)) :
    ∀ s ∈ x :: P.supers x, ∃ q' c' ts, .con q' c' ts ∈ .con q c as :: P.supers (.con q c as) ∧
      Le P G s (.con q' c' ts) := by
  intro s hs
  rcases List.mem_cons.1 hs with e | hs
  · exact ⟨_, _, _, List.mem_cons_self, e ▸ h⟩
  · obtain ⟨s', h1, h2, h3⟩ := supersN_le _ h s hs
    obtain ⟨q', m, ts, rfl⟩ := isCls_con h3
    exact ⟨_, _, _, List.mem_cons_of_mem _ h1, h2⟩

theorem fields_le {x : CTy} {q : Bool} {c : Con} {as : List ATy} (h : Le P G x (.con q c as)) :
    ∀ s ∈ P.fields x, ∃ s' ∈ P.fields (.con q c as), Le P G s s' := by
  intro s hs
  simp only [Program.fields, List.mem_flatMap] at hs ⊢
  obtain ⟨t, ht, hs⟩ := hs
  obtain ⟨q', c', ts, h1, h2⟩ := above_le h t ht
  obtain ⟨s', h3, h4⟩ := leL_mem (own_le h2) s hs
  exact ⟨s', ⟨_, h1, h3⟩, h4⟩

/-! ## Einschränkungen -/

mutual
theorem compat_le : ∀ {x y : CTy} {a b : ATy}, Le P G x a → Le P G y b → compat x y = true → compat a b = true
  | _, _, .leaf .., _, _, _, _ => by simp [compat]
  | _, _, .con .., .leaf .., _, _, _ => by simp [compat]
  | .leaf _ v, _, .con .., .con .., _, _, _ => v.elim
  | _, .leaf _ v, .con .., .con .., _, _, _ => v.elim
  | .con .., .con .., .con .., .con .., h1, h2, h => by
    obtain ⟨rfl, rfl, l1⟩ := le_con_con.1 h1
    obtain ⟨rfl, rfl, l2⟩ := le_con_con.1 h2
    simp only [compat, Bool.and_eq_true] at h ⊢
    exact ⟨h.1, compatL_le l1 l2 h.2⟩
theorem compatL_le : ∀ {xs ys : List CTy} {as bs : List ATy}, LeL P G xs as → LeL P G ys bs →
    compatL xs ys = true → compatL as bs = true
  | [], [], [], [], _, _, _ => rfl
  | x :: xs, y :: ys, a :: as, b :: bs, h1, h2, h => by
    simp only [compatL, Bool.and_eq_true] at h ⊢
    exact ⟨compat_le (leL_cons.1 h1).1 (leL_cons.1 h2).1 h.1, compatL_le (leL_cons.1 h1).2 (leL_cons.1 h2).2 h.2⟩
  | [], _ :: _, _, _, _, _, h => by simp [compatL] at h
  | _ :: _, [], _, _, _, _, h => by simp [compatL] at h
  | [], _, _ :: _, _, h, _, _ => by simp [LeL] at h
  | _ :: _, _, [], _, h, _, _ => by simp [LeL] at h
  | _, [], _, _ :: _, _, h, _ => by simp [LeL] at h
  | _, _ :: _, _, [], _, h, _ => by simp [LeL] at h
end

mutual
/-- Ist der Platzhalter sicher kopierbar, dann auch jeder Typ, für den er steht. -/
theorem copyable_le : ∀ {x : CTy} {a : ATy}, Le P G x a → copyable P (·.copy) a = true →
    copyable P Empty.elim x = true
  | x, .leaf q k, h, hc => by
    obtain ⟨y, rfl, hk⟩ := le_leaf.1 h
    have := hk.copy (by simpa [copyable] using hc)
    cases y with
    | leaf _ v => exact v.elim
    | con q' c ts => simpa [Ty.orq, copyable] using this
  | .leaf _ v, .con .., _, _ => v.elim
  | .con .., .con .., h, hc => by
    obtain ⟨rfl, rfl, h⟩ := le_con_con.1 h
    simp only [copyable] at hc ⊢
    split at hc <;> simp_all
    exact copyableL_le h hc
theorem copyableL_le : ∀ {xs : List CTy} {as : List ATy}, LeL P G xs as → copyableL P (·.copy) as = true →
    copyableL P Empty.elim xs = true
  | [], [], _, _ => rfl
  | x :: xs, a :: as, h, hc => by
    simp only [copyableL, Bool.and_eq_true] at hc ⊢
    exact ⟨copyable_le (leL_cons.1 h).1 hc.1, copyableL_le (leL_cons.1 h).2 hc.2⟩
  | [], _ :: _, h, _ => by simp [LeL] at h
  | _ :: _, [], h, _ => by simp [LeL] at h
end

mutual
/-- Ist ein Typ kopierbar, kann es auch der Platzhalter sein. -/
theorem copyable_may : ∀ {x : CTy} {a : ATy}, Le P G x a → copyable P (fun _ => true) x = true →
    copyable P (fun _ => true) a = true
  | _, .leaf .., _, _ => by simp [copyable]
  | .leaf _ v, .con .., _, _ => v.elim
  | .con .., .con .., h, hc => by
    obtain ⟨rfl, rfl, h⟩ := le_con_con.1 h
    simp only [copyable] at hc ⊢
    split at hc <;> simp_all
    exact copyableL_may h hc
theorem copyableL_may : ∀ {xs : List CTy} {as : List ATy}, LeL P G xs as →
    copyableL P (fun _ => true) xs = true → copyableL P (fun _ => true) as = true
  | [], [], _, _ => rfl
  | x :: xs, a :: as, h, hc => by
    simp only [copyableL, Bool.and_eq_true] at hc ⊢
    exact ⟨copyable_may (leL_cons.1 h).1 hc.1, copyableL_may (leL_cons.1 h).2 hc.2⟩
  | [], _ :: _, h, _ => by simp [LeL] at h
  | _ :: _, [], h, _ => by simp [LeL] at h
end

theorem empty_fun {α : Type} (f g : Empty → α) : f = g := funext (fun v => v.elim)

theorem leL_replicate {x : CTy} {a : ATy} (h : Le P G x a) : ∀ k, LeL P G (List.replicate k x) (List.replicate k a)
  | 0 => by simp
  | k + 1 => by simp only [List.replicate_succ, leL_cons]; exact ⟨h, leL_replicate h k⟩

theorem any_compat_le {x y : CTy} {q : Bool} {c : Con} {as : List ATy} {b : ATy} (h : Le P G x (.con q c as))
    (hb : Le P G y b) (hx : (x :: P.supers x).any (compat y) = true) :
    (.con q c as :: P.supers (.con q c as)).any (compat b) = true := by
  rw [List.any_eq_true] at hx ⊢
  obtain ⟨s, hs, hc⟩ := hx
  obtain ⟨q', c', ts, h1, h2⟩ := above_le h s hs
  exact ⟨_, h1, compat_le hb h2 hc⟩

theorem not_null_orq {y : CTy} {q : Bool} (h : (!(y.orq q).isNull) = true) : q = false := by
  cases q with
  | false => rfl
  | true => simp at h

mutual
theorem builtin_le {m : Name} {k : Nat} : ∀ {x : CTy} {a : ATy}, Le P G x a → builtin P m k x = true →
    builtin P m k a = true
  | x, .leaf q k, h, hb => by
    obtain ⟨y, rfl, _⟩ := le_leaf.1 h
    simp only [builtin]
    have : (!(y.orq q).isNull) = true := by
      cases y with
      | leaf _ v => exact v.elim
      | con q' c ts => simp only [Ty.orq, builtin, Bool.and_eq_true] at hb; exact hb.1
    rw [not_null_orq this]; rfl
  | .leaf _ v, .con .., _, _ => v.elim
  | .con q c xs, .con q' c' as, h, hb => by
    have h' := h
    obtain ⟨rfl, rfl, hl⟩ := le_con_con.1 h'
    cases c with
    | prim n => simpa [builtin] using hb
    | cls n =>
      simp only [builtin, Bool.and_eq_true] at hb ⊢
      refine ⟨hb.1, ?_⟩
      split
      · rename_i e; rw [ite_eq_left e] at hb; exact hb.2
      · rename_i e; rw [ite_eq_right e] at hb
        exact any_compat_le h (by simpa using leL_replicate h k) hb.2
    | tup => simp only [builtin, Bool.and_eq_true] at hb ⊢; exact ⟨hb.1, builtinL_le hl hb.2⟩
    | shared => simp only [builtin, Bool.and_eq_true] at hb ⊢; exact ⟨hb.1, builtinL_le hl hb.2⟩
    | alien => simpa [builtin] using hb
    | _ => simp [builtin] at hb
theorem builtinL_le {m : Name} {k : Nat} : ∀ {xs : List CTy} {as : List ATy}, LeL P G xs as →
    builtinL P m k xs = true → builtinL P m k as = true
  | [], [], _, _ => rfl
  | x :: xs, a :: as, h, hc => by
    simp only [builtinL, Bool.and_eq_true] at hc ⊢
    exact ⟨builtin_le (leL_cons.1 h).1 hc.1, builtinL_le (leL_cons.1 h).2 hc.2⟩
  | [], _ :: _, h, _ => by simp [LeL] at h
  | _ :: _, [], h, _ => by simp [LeL] at h
end

theorem allCompat_le {x : CTy} {a : ATy} (h : Le P G x a) : ∀ {ys : List CTy} {bs : List ATy}, LeL P G ys bs →
    ys.all (compat x) = true → bs.all (compat a) = true
  | [], [], _, _ => rfl
  | y :: ys, b :: bs, hl, hc => by
    simp only [List.all_cons, Bool.and_eq_true] at hc ⊢
    exact ⟨compat_le h (leL_cons.1 hl).1 hc.1, allCompat_le h (leL_cons.1 hl).2 hc.2⟩
  | [], _ :: _, h, _ => by simp [LeL] at h
  | _ :: _, [], h, _ => by simp [LeL] at h

theorem meetsTy_le {x y : CTy} {a b : ATy} (h : Le P G x a) (hb : Le P G y b) (hm : meetsTy P x y = true) :
    meetsTy P a b = true := by
  cases x with
  | leaf _ v => exact v.elim
  | con q c xs =>
    cases y with
    | leaf _ v => exact v.elim
    | con qy cy ys =>
      cases a with
      | leaf qa k =>
        obtain ⟨z, e, _⟩ := le_leaf.1 h
        have hn : (!q) = true := by
          cases cy <;> simp only [meetsTy, Bool.and_eq_true] at hm
          · cases hm
          · exact hm.1
          all_goals cases hm
        have : (!(z.orq qa).isNull) = true := by rw [← e]; exact hn
        simp only [meetsTy]; rw [not_null_orq this]; rfl
      | con qa ca as =>
        cases b with
        | leaf _ _ => simp [meetsTy]
        | con qb cb bs =>
          have h' := h
          have hb' := hb
          obtain ⟨rfl, rfl, hl⟩ := le_con_con.1 h'
          obtain ⟨rfl, rfl, hbl⟩ := le_con_con.1 hb'
          cases cy with
          | cls m =>
            simp only [meetsTy, Bool.and_eq_true] at hm ⊢
            refine ⟨hm.1, ?_⟩
            have hm := hm.2
            simp only [Bool.or_eq_true, Bool.and_eq_true] at hm ⊢
            rcases hm with (hm | ⟨⟨h1, h2⟩, h3⟩) | hm
            · exact .inl (.inl hm)
            · refine .inl (.inr ⟨⟨h1, allCompat_le h hbl h2⟩, ?_⟩)
              rw [leL_length hbl] at h3
              exact builtin_le h h3
            · right; exact any_compat_le h hb hm
          | _ => simp [meetsTy] at hm

/-- Erfüllt ein Typ unter `a` die Einschränkung, sagt die Prüfung für `a`, dass es sein kann. -/
theorem meets_le {f : Name → CTy} {g : Name → ATy} {x : CTy} {a : ATy} (h : Le P G x a)
    (hf : ∀ u, Le P G (f u) (g u)) {b : Bound} (hm : meets P f x b = true) : meets P g a b = true := by
  cases b with
  | ty t => exact meetsTy_le h (subst_le hf t) hm
  | transferable => rfl
  | copyable => exact copyable_may h hm
  | new =>
    simp only [meets] at hm ⊢
    cases x with
    | leaf _ v => exact v.elim
    | con q c xs =>
      cases a with
      | leaf qa k =>
        obtain ⟨z, e, _⟩ := le_leaf.1 h
        have : (!(z.orq qa).isNull) = true := by
          rw [← e]; simp only [meetsNew, Bool.and_eq_true] at hm; exact hm.1
        simp only [meetsNew]; rw [not_null_orq this]; rfl
      | con qa ca as =>
        obtain ⟨rfl, rfl, hl⟩ := le_con_con.1 h
        exact hm

end Transfer
