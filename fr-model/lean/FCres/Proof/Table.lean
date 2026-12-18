import FCres.Proof.Basic

/-!
# Stufe B, Klassentabelle

Aus der wohlgeformten Klassentabelle (`TableOk`, F-15): Die Kette der Basisklassen ist stabil,
`<:` ist reflexiv und transitiv, die Felder einer Unterklasse verlängern die der Oberklasse,
und die Methodensuche entlang der Kette liefert dieselbe Signatur (R-5.22).
-/

namespace FCres

namespace Program

variable {P : Program}

theorem cls_spec {c : CName} {k : ClassDecl} (h : P.cls c = some k) :
    k.name = c ∧ k ∈ P.classes := by
  simp only [cls] at h
  have h1 := List.find?_some h
  exact ⟨by simpa using h1, List.mem_of_find?_eq_some h⟩

theorem chainN_zero (c : CName) : P.chainN 0 c = [] := rfl

theorem chainN_succ (n : Nat) (c : CName) : P.chainN (n + 1) c =
    match P.cls c with
    | none => []
    | some k => match k.base with
      | none => [k]
      | some d => k :: P.chainN n d := rfl

theorem rootN_succ (n : Nat) (c : CName) : P.rootN (n + 1) c =
    match P.cls c with
    | none => false
    | some k => match k.base with
      | none => true
      | some d => P.rootN n d := rfl

/-- Ist die Wurzel nach `n + 1` Schritten erreicht, ändert mehr Treibstoff die Kette nicht. -/
theorem chainN_stable : ∀ {n m : Nat} {c : CName}, P.rootN (n + 1) c = true → n ≤ m →
    P.chainN (m + 1) c = P.chainN (n + 1) c
  | n, m, c, h, hm => by
    rw [rootN_succ] at h
    rw [chainN_succ, chainN_succ]
    split
    · rfl
    · rename_i k hk
      rw [hk] at h
      simp only at h
      split
      · rfl
      · rename_i d hd
        rw [hd] at h
        simp only at h
        cases n with
        | zero => simp [rootN] at h
        | succ n =>
          cases m with
          | zero => omega
          | succ m =>
            rw [chainN_stable h (by omega)]

theorem rootN_pos {n : Nat} {c : CName} (h : P.rootN n c = true) : ∃ n', n = n' + 1 := by
  cases n with
  | zero => simp [rootN] at h
  | succ n => exact ⟨n, rfl⟩

variable (hT : TableOk P)
include hT

theorem rootN_of_cls {c : CName} {k : ClassDecl} (h : P.cls c = some k) :
    P.rootN P.classes.length c = true := by
  obtain ⟨hn, hk⟩ := cls_spec h
  have := hT.acyclic k hk
  rwa [hn] at this

/-- `chain c = k :: chain d` für die Basisklasse `d`. -/
theorem chain_cls {c : CName} {k : ClassDecl} (h : P.cls c = some k) :
    P.chain c = k :: (match k.base with | none => [] | some d => P.chain d) := by
  have hr := rootN_of_cls hT h
  obtain ⟨n, hn⟩ := rootN_pos hr
  rw [hn, rootN_succ, h] at hr
  simp only at hr
  simp only [chain, hn]
  rw [chainN_succ, h]
  simp only
  cases hb : k.base with
  | none => rfl
  | some d =>
    simp only [hb] at hr
    obtain ⟨n', rfl⟩ := rootN_pos hr
    simp only
    rw [chainN_stable hr (by omega), chainN_stable (m := n' + 2) hr (by omega)]

omit hT in
theorem chain_none {c : CName} (h : P.cls c = none) : P.chain c = [] := by
  simp only [chain, chainN_succ, h]

/-- Induktion über die Kette: Was für die Klasse gilt, wenn es für ihre Basisklasse gilt. -/
theorem chain_ind (Q : CName → Prop) (hnone : ∀ c, P.cls c = none → Q c)
    (hroot : ∀ c k, P.cls c = some k → k.base = none → Q c)
    (hstep : ∀ c k d, P.cls c = some k → k.base = some d → Q d → Q c) : ∀ c, Q c := by
  intro c
  suffices ∀ n c, (P.chain c).length ≤ n → Q c from this _ c (Nat.le_refl _)
  intro n
  induction n with
  | zero =>
    intro c hl
    cases hc : P.cls c with
    | none => exact hnone c hc
    | some k => rw [chain_cls hT hc] at hl; simp at hl
  | succ n ih =>
    intro c hl
    cases hc : P.cls c with
    | none => exact hnone c hc
    | some k =>
      cases hb : k.base with
      | none => exact hroot c k hc hb
      | some d =>
        apply hstep c k d hc hb
        apply ih
        rw [chain_cls hT hc, hb] at hl
        simpa using hl

theorem chain_mem_classes {c : CName} {k : ClassDecl} (hk : k ∈ P.chain c) : k ∈ P.classes := by
  revert hk
  refine chain_ind hT (fun c => k ∈ P.chain c → k ∈ P.classes) ?_ ?_ ?_ c
  · intro c hc hk; rw [chain_none hc] at hk; cases hk
  · intro c k0 hc hb hk
    rw [chain_cls hT hc, hb] at hk
    rcases List.mem_cons.mp hk with rfl | hk
    · exact (cls_spec hc).2
    · cases hk
  · intro c k0 d hc hb ih hk
    rw [chain_cls hT hc, hb] at hk
    rcases List.mem_cons.mp hk with rfl | hk
    · exact (cls_spec hc).2
    · exact ih hk

theorem chain_names {c : CName} {k : ClassDecl} (hk : k ∈ P.chain c) : P.cls k.name = some k := by
  have hmem := chain_mem_classes hT hk
  simp only [cls]
  have hnd := hT.names
  -- der Name ist eindeutig, also findet `find?` genau `k`
  have : ∀ (l : List ClassDecl), (l.map ClassDecl.name).Nodup → k ∈ l →
      l.find? (fun k' => k'.name == k.name) = some k := by
    intro l
    induction l with
    | nil => intro _ h; cases h
    | cons a as ih =>
      intro hn h
      simp only [List.map_cons, List.nodup_cons] at hn
      simp only [List.find?_cons]
      rcases List.mem_cons.mp h with rfl | h
      · simp
      · have hne : a.name ≠ k.name := by
          intro e; apply hn.1; rw [e]; exact List.mem_map_of_mem h
        have : (a.name == k.name) = false := by simp [hne]
        rw [this]; exact ih hn.2 h
  exact this _ hnd hmem

/-- Die Kette einer Klasse aus der Kette endet mit deren Kette. -/
theorem chain_suffix {c : CName} {k : ClassDecl} (hk : k ∈ P.chain c) :
    ∃ pre, P.chain c = pre ++ P.chain k.name := by
  revert hk
  refine chain_ind hT (fun c => k ∈ P.chain c → ∃ pre, P.chain c = pre ++ P.chain k.name)
    ?_ ?_ ?_ c
  · intro c hc hk; rw [chain_none hc] at hk; cases hk
  · intro c k0 hc hb hk
    have hch := chain_cls hT hc
    rw [hch, hb] at hk
    rcases List.mem_cons.mp hk with rfl | hk
    · exact ⟨[], by rw [(cls_spec hc).1]; rfl⟩
    · cases hk
  · intro c k0 d hc hb ih hk
    have hch := chain_cls hT hc
    rw [hch, hb] at hk
    rcases List.mem_cons.mp hk with rfl | hk
    · exact ⟨[], by rw [(cls_spec hc).1]; rfl⟩
    · obtain ⟨pre, hpre⟩ := ih hk
      exact ⟨k0 :: pre, by rw [hch, hb]; simp only; rw [hpre]; rfl⟩

omit hT in
theorem sub_iff {c d : CName} : P.sub c d = true ↔ ∃ k ∈ P.chain c, k.name = d := by
  simp [sub, List.any_eq_true]

theorem sub_refl {c : CName} (h : (P.cls c).isSome) : P.sub c c = true := by
  obtain ⟨k, hk⟩ := Option.isSome_iff_exists.mp h
  rw [sub_iff]
  exact ⟨k, by rw [chain_cls hT hk]; exact List.mem_cons_self .., (cls_spec hk).1⟩

theorem sub_known {c d : CName} (h : P.sub c d = true) : (P.cls c).isSome ∧ (P.cls d).isSome := by
  obtain ⟨k, hk, rfl⟩ := sub_iff.mp h
  refine ⟨?_, by rw [chain_names hT hk]; rfl⟩
  cases hc : P.cls c with
  | none => rw [chain_none hc] at hk; cases hk
  | some _ => rfl

theorem sub_trans {a b c : CName} (h₁ : P.sub a b = true) (h₂ : P.sub b c = true) :
    P.sub a c = true := by
  obtain ⟨kb, hkb, rfl⟩ := sub_iff.mp h₁
  obtain ⟨kc, hkc, rfl⟩ := sub_iff.mp h₂
  obtain ⟨pre, hpre⟩ := chain_suffix hT hkb
  rw [sub_iff]
  exact ⟨kc, by rw [hpre]; exact List.mem_append_right _ hkc, rfl⟩

theorem subTy_trans {s t u : Ty} (h₁ : P.subTy s t = true) (h₂ : P.subTy t u = true) :
    P.subTy s u = true := by
  cases s <;> cases t <;> cases u <;> simp_all [subTy] <;> exact sub_trans hT h₁ h₂

/-- Die Felder einer Unterklasse verlängern die der Oberklasse. -/
theorem fields_sub {c d : CName} (h : P.sub c d = true) :
    ∃ ext, P.fields c = P.fields d ++ ext := by
  obtain ⟨kd, hkd, rfl⟩ := sub_iff.mp h
  obtain ⟨pre, hpre⟩ := chain_suffix hT hkd
  refine ⟨pre.reverse.flatMap ClassDecl.fields, ?_⟩
  simp only [fields, hpre, List.reverse_append, List.flatMap_append]

theorem fieldTy_sub {c d : CName} {f : FName} {t : Ty} (h : P.sub c d = true)
    (hf : P.fieldTy d f = some t) : P.fieldTy c f = some t := by
  obtain ⟨ext, he⟩ := fields_sub hT h
  simp only [fieldTy] at hf ⊢
  rw [he, List.find?_append]
  cases hd : (P.fields d).find? (fun p => p.2 == f) with
  | none => rw [hd] at hf; cases hf
  | some e => rw [hd] at hf; simpa using hf

omit hT in
/-- Eine Klasse aus der Kette von `c` ist Oberklasse von `c`. -/
theorem sub_of_chain {c : CName} {k : ClassDecl} (hk : k ∈ P.chain c) : P.sub c k.name = true :=
  sub_iff.mpr ⟨k, hk, rfl⟩

omit hT in
theorem method_found {c : CName} {m : MName} {mt : Method} (h : P.method c m = some mt) :
    ∃ k ∈ P.chain c, mt ∈ k.methods ∧ mt.name = m := by
  simp only [method] at h
  obtain ⟨k, hk, hf⟩ := List.exists_of_findSome?_eq_some h
  exact ⟨k, hk, List.mem_of_find?_eq_some hf, by simpa using List.find?_some hf⟩

omit hT in
theorem dtor_found {c : CName} {b : Block} (h : b ∈ P.dtors c) :
    ∃ k ∈ P.chain c, k.dtor = some b := by
  simp only [dtors, List.mem_filterMap] at h
  exact h

omit hT in
theorem find_method_of_mem {ms : List Method} {mt : Method} (hn : (ms.map Method.name).Nodup)
    (hm : mt ∈ ms) : ms.find? (fun mt' => mt'.name == mt.name) = some mt := by
  induction ms with
  | nil => cases hm
  | cons a as ih =>
    simp only [List.map_cons, List.nodup_cons] at hn
    simp only [List.find?_cons]
    rcases List.mem_cons.mp hm with rfl | hm
    · simp
    · have hne : a.name ≠ mt.name := by
        intro e; apply hn.1; rw [e]; exact List.mem_map_of_mem hm
      have : (a.name == mt.name) = false := by simp [hne]
      rw [this]; exact ih hn.2 hm

/-- Ein Feld von `felder(C)` steht in einer Klasse der Tabelle und hat einen bekannten
Speichertyp. -/
theorem fields_mem {c : CName} {e : Ty × FName} (he : e ∈ P.fields c) :
    e.1.storage = true ∧ P.known e.1 = true := by
  simp only [fields, List.mem_flatMap, List.mem_reverse] at he
  obtain ⟨k, hk, he⟩ := he
  exact hT.fieldTys k (chain_mem_classes hT hk) e he

theorem fieldTy_storage {c : CName} {f : FName} {t : Ty} (h : P.fieldTy c f = some t) :
    t.storage = true := by
  simp only [fieldTy] at h
  cases he : (P.fields c).find? (fun p => p.2 == f) with
  | none => rw [he] at h; cases h
  | some e =>
    rw [he] at h
    simp only [Option.map_some, Option.some.injEq] at h
    subst h
    exact (fields_mem hT (List.mem_of_find?_eq_some he)).1

end Program

end FCres
