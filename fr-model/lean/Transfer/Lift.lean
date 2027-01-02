import Transfer.Sound

/-!
# Geschlossene Typen in der Prüfung

Ein geschlossener Typ ist auch ein Typ mit Platzhaltern, nur ohne Platzhalter (`Ty.lift`). Dann
nähert die Prüfung nichts an: Vergleichen, Einschränkungen, Basistypen und Felder stimmen genau
mit denen der Relation überein. Darauf ruhen `match_sound` und `transfer_complete`.
-/

namespace Transfer

variable {P : Program} {V W : Type}

theorem lift_con (q : Bool) (c : Con) (ts : List CTy) : (Ty.con q c ts : CTy).lift = (.con q c (ts.map Ty.lift) : Ty V) := by
  simp only [Ty.lift, Ty.subst_con]; rfl

theorem con_of (t : CTy) : ∃ q c ts, t = .con q c ts := by
  cases t with
  | leaf _ v => exact v.elim
  | con q c ts => exact ⟨q, c, ts, rfl⟩

theorem lift_orq (t : CTy) (b : Bool) : (t.orq b).lift = (t.lift : Ty V).orq b := Ty.subst_orq _ _ _
theorem lift_strip (t : CTy) : t.strip.lift = (t.lift : Ty V).strip := by
  obtain ⟨q, c, ts, rfl⟩ := con_of t; simp [Ty.strip, lift_con]
theorem lift_isNull (t : CTy) : (t.lift : Ty V).isNull = t.isNull := by
  obtain ⟨q, c, ts, rfl⟩ := con_of t; simp [Ty.isNull, lift_con]
theorem lift_isCls (t : CTy) : (t.lift : Ty V).isCls = t.isCls := by
  obtain ⟨q, c, ts, rfl⟩ := con_of t; cases c <;> simp [Ty.isCls, lift_con]
theorem lift_alien : (alien : CTy).lift = (alien : Ty V) := by simp [alien, lift_con]

theorem subst_lift (σ : Name → CTy) (t : Ty Name) : (t.subst σ).lift = (t.subst (fun u => (σ u).lift) : Ty V) :=
  Ty.subst_subst _ _ _
theorem lift_subst (f : V → Ty W) (t : CTy) : (t.lift : Ty V).subst f = t.lift := by
  unfold Ty.lift; rw [Ty.subst_subst]; exact Ty.subst_congr t (fun v => v.elim)

theorem lift_inj : ∀ {a b : CTy}, (a.lift : Ty V) = b.lift → a = b := by
  intro a
  induction a using Ty.ind with
  | leaf _ v => exact v.elim
  | con q c ts ih =>
    intro b h
    obtain ⟨q', c', ts', rfl⟩ := con_of b
    simp only [lift_con, Ty.con.injEq] at h
    obtain ⟨rfl, rfl, h⟩ := h
    congr 1
    have list : ∀ (ts ts' : List CTy), (∀ t ∈ ts, ∀ {b : CTy}, (t.lift : Ty V) = b.lift → t = b) →
        ts.map (Ty.lift (V := V)) = ts'.map Ty.lift → ts = ts' := by
      intro ts
      induction ts with
      | nil => intro ts' _ h; cases ts' <;> simp_all
      | cons t ts ih =>
        intro ts' hi h
        cases ts' with
        | nil => simp at h
        | cons t' ts' =>
          simp only [List.map_cons, List.cons.injEq] at h
          rw [hi t List.mem_cons_self h.1, ih ts' (fun t ht => hi t (List.mem_cons_of_mem _ ht)) h.2]
    exact list ts ts' ih h

theorem lift_depth : ∀ t : CTy, (t.lift : Ty V).depth = t.depth := by
  intro t
  induction t using Ty.ind with
  | leaf _ v => exact v.elim
  | con q c ts ih =>
    rw [lift_con]; simp only [Ty.depth]
    induction ts with
    | nil => rfl
    | cons t ts ih' =>
      simp only [List.map_cons, Ty.depthL]
      rw [ih t List.mem_cons_self, ih' (fun t ht => ih t (List.mem_cons_of_mem _ ht))]

/-! ## Basistypen und Felder -/

theorem map_at (q : Bool) (c : Con) (ts : List CTy) :
    (P.at (.con q c (ts.map Ty.lift)) : Option (Decl × Asg V)) =
      (P.at (.con q c ts)).map (fun r => (r.1, r.2.map (fun p => (p.1, p.2.lift)))) := by
  cases c <;> simp only [Program.at, Option.map_none]
  rename_i n
  cases P.find n <;> simp [List.zip_map_right]

theorem lookup_lift (s : Asg Empty) (u : Name) :
    (s.map (fun p => (p.1, (p.2.lift : Ty V)))).lookup u = (s.lookup u).map Ty.lift := by
  induction s with
  | nil => rfl
  | cons p s ih =>
    obtain ⟨v, a⟩ := p
    by_cases e : u = v
    · subst e; simp [List.lookup]
    · rw [List.map_cons, lookup_cons_ne e, lookup_cons_ne e, ih]

theorem get_lift (s : Asg Empty) (u : Name) :
    Asg.get (s.map (fun p => (p.1, (p.2.lift : Ty V)))) u = (Asg.get s u).lift := by
  unfold Asg.get
  rw [lookup_lift]
  cases s.lookup u with
  | none => exact lift_alien.symm
  | some a => rfl

theorem direct_lift (t : CTy) : P.direct (t.lift : Ty V) = (P.direct t).map Ty.lift := by
  obtain ⟨q, c, ts, rfl⟩ := con_of t
  rw [lift_con]; unfold Program.direct; rw [map_at]
  cases P.at (.con q c ts) with
  | none => rfl
  | some r =>
    simp only [Option.map_some, List.map_map]
    exact List.map_congr_left (fun t _ => by
      simp only [Function.comp_def, subst_lift]; exact Ty.subst_congr t (get_lift r.2))

theorem own_lift (t : CTy) : P.own (t.lift : Ty V) = (P.own t).map Ty.lift := by
  obtain ⟨q, c, ts, rfl⟩ := con_of t
  rw [lift_con]; unfold Program.own; rw [map_at]
  cases P.at (.con q c ts) with
  | none => rfl
  | some r =>
    simp only [Option.map_some, List.map_map]
    exact List.map_congr_left (fun t _ => by
      simp only [Function.comp_def, subst_lift]; exact Ty.subst_congr t (get_lift r.2))

theorem supersN_lift : ∀ (n : Nat) (t : CTy), P.supersN n (t.lift : Ty V) = (P.supersN n t).map Ty.lift
  | 0, _ => rfl
  | n + 1, t => by
    simp only [Program.supersN, direct_lift, List.flatMap_map, List.map_flatMap, List.map_cons, supersN_lift n]

theorem supers_lift (t : CTy) : P.supers (t.lift : Ty V) = (P.supers t).map Ty.lift := supersN_lift _ _

theorem fields_lift (t : CTy) : P.fields (t.lift : Ty V) = (P.fields t).map Ty.lift := by
  simp only [Program.fields, supers_lift, ← List.map_cons, List.flatMap_map, List.map_flatMap, own_lift]

/-! ## Einschränkungen -/

mutual
theorem compat_lift : ∀ a b : CTy, compat (a.lift : Ty V) b.lift = compat a b
  | .leaf _ v, _ => v.elim
  | _, .leaf _ v => v.elim
  | .con q c ts, .con q' c' ts' => by simp only [lift_con, compat, compatL_lift ts ts']
theorem compatL_lift : ∀ as bs : List CTy, compatL (as.map (Ty.lift (V := V))) (bs.map Ty.lift) = compatL as bs
  | [], [] => rfl
  | a :: as, b :: bs => by simp only [List.map_cons, compatL, compat_lift a b, compatL_lift as bs]
  | [], _ :: _ => rfl
  | _ :: _, [] => rfl
end

mutual
theorem copyable_lift (b : V → Bool) (b' : Empty → Bool) : ∀ t : CTy, copyable P b t.lift = copyable P b' t
  | .leaf _ v => v.elim
  | .con q c ts => by rw [lift_con]; cases c <;> simp only [copyable, copyableL_lift b b' ts]
theorem copyableL_lift (b : V → Bool) (b' : Empty → Bool) : ∀ ts : List CTy,
    copyableL P b (ts.map Ty.lift) = copyableL P b' ts
  | [] => rfl
  | t :: ts => by simp only [List.map_cons, copyableL, copyable_lift b b' t, copyableL_lift b b' ts]
end

theorem any_lift (t : CTy) (b : CTy) : ((t.lift : Ty V) :: P.supers t.lift).any (compat b.lift) =
    (t :: P.supers t).any (compat b) := by
  rw [supers_lift, ← List.map_cons, List.any_map]
  congr 1; funext x; exact compat_lift b x

mutual
theorem builtin_lift (m : Name) (k : Nat) : ∀ t : CTy, builtin P m k (t.lift : Ty V) = builtin P m k t
  | .leaf _ v => v.elim
  | .con q c ts => by
    have h := any_lift (P := P) (V := V) (.con q c ts) (.con false (.cls m) (List.replicate k (.con q c ts)))
    simp only [lift_con, List.map_replicate] at h ⊢
    cases c <;> simp only [builtin, builtinL_lift m k ts]
    rw [h]
theorem builtinL_lift (m : Name) (k : Nat) : ∀ ts : List CTy, builtinL P m k (ts.map (Ty.lift (V := V))) = builtinL P m k ts
  | [] => rfl
  | t :: ts => by simp only [List.map_cons, builtinL, builtin_lift m k t, builtinL_lift m k ts]
end

theorem meetsTy_lift (a b : CTy) : meetsTy P (a.lift : Ty V) b.lift = meetsTy P a b := by
  obtain ⟨q, c, ts, rfl⟩ := con_of a
  obtain ⟨q', c', ts', rfl⟩ := con_of b
  have h := any_lift (P := P) (V := V) (.con q c ts) (.con q' c' ts')
  have h' := builtin_lift (P := P) (V := V)
  have ha : ∀ ts' : List CTy, (ts'.map (Ty.lift (V := V))).all (compat (.con q c (ts.map Ty.lift))) =
      ts'.all (compat (.con q c ts)) := by
    intro ts'
    rw [List.all_map]; congr 1; funext x
    rw [← lift_con]; exact compat_lift _ x
  cases c' <;> simp only [lift_con, meetsTy] at h ⊢
  rename_i m
  have h'' := h' m ts'.length (.con q c ts)
  rw [lift_con] at h''
  rw [h, ha, List.length_map, h'']

theorem meets_lift (σ : Name → CTy) (t : CTy) (b : Bound) :
    meets P (fun u => ((σ u).lift : Ty V)) t.lift b = meets P σ t b := by
  cases b with
  | ty b => simp only [meets, ← subst_lift, meetsTy_lift]
  | transferable => rfl
  | copyable => simp only [meets]; exact copyable_lift _ _ t
  | new => obtain ⟨q, c, ts, rfl⟩ := con_of t; simp only [meets, lift_con, meetsNew]

theorem allowedA_lift (d : Decl) (σ : Name → CTy) :
    allowedA P d (fun u => ((σ u).lift : Ty V)) = allowedA P d σ := by
  simp only [allowedA, meets_lift]

end Transfer
