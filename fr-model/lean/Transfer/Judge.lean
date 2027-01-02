import Transfer.Complete

/-!
# Das Urteil von `transfer-lean`

`judge` ruft `check` auf. Lehnt die Prüfung einen geschlossenen Typ ab, sagt es dazu, ob das
bewiesen ist: weil `refute` einen Weg zu einem verbotenen Typ findet oder weil der Typ die
Voraussetzungen von `transfer_complete` erfüllt (`tame`). Welche Grenzen und Beispiele es wählt, ist
für die Sätze gleich: Sie gelten für alle.
-/

namespace Transfer

mutual
/-- `t` als geschlossener Typ, wenn er keine Typ-Parameter enthält. -/
def close : Ty Name → Option CTy
  | .leaf .. => none
  | .con q c ts => (closeL ts).map (.con q c)
def closeL : List (Ty Name) → Option (List CTy)
  | [] => some []
  | t :: ts => match close t, closeL ts with
    | some t, some ts => some (t :: ts)
    | _, _ => none
end

mutual
def closedParts : Ty Name → List CTy
  | .leaf .. => []
  | .con q c ts => (close (.con q c ts)).toList ++ closedPartsL ts
def closedPartsL : List (Ty Name) → List CTy
  | [] => []
  | t :: ts => closedParts t ++ closedPartsL ts
end

/-- Typen über den Klassen des Programms. -/
def Program.heads (P : Program) : List (Ty Name) := P.flatMap (fun d => P.supers d.me)

/-- Die Prüfung vergleicht bis zu drei Stufen mehr, als jeder Kopf und der geprüfte Typ haben. -/
def limit (P : Program) (t : Ty Name) : Nat := P.heads.foldl (fun n h => max n h.depth) t.depth + 2

/-- Beispiele für offene Typ-Parameter: fremde Typen und was das Programm an geschlossenen nennt. -/
def examples (P : Program) : List CTy :=
  let named := (P.heads ++ P.flatMap (·.fields)).flatMap closedParts
  fresh ([alien, .con false .weak [alien], .con false (.prim "i32") []]
    ++ named.flatMap (fun t => [t.strip, t.null])) []

inductive Answer where
  /-- übertragbar -/
  | accepted
  /-- nicht übertragbar -/
  | refuted
  /-- abgelehnt, ohne dass das bewiesen ist: Die Prüfung nähert an -/
  | rejected
  /-- mehr Typen, als die Suche besucht -/
  | open
  deriving DecidableEq, Repr

def judge (P : Program) (Γ : List Param) (n : Nat) (t : Ty Name) : Answer :=
  let L := limit P t
  match check P Γ L n t with
  | .yes => .accepted
  | .open => .open
  | .no =>
    match close t with
    | none => .rejected
    | some c => if refute P (examples P) L n c = .no ∨ tame P L n c = true then .refuted else .rejected

/-- Erfüllt `t` die Voraussetzungen von `transfer_complete`, und reicht die Grenze? -/
def exact (P : Program) (n : Nat) (t : Ty Name) : Bool :=
  match close t with
  | some c => tame P (limit P t) n c
  | none => false

/-! ## Was das Urteil bedeutet -/

mutual
theorem close_lift : ∀ (t : Ty Name) {c : CTy}, close t = some c → t = c.lift
  | .leaf .., _, h => by simp [close] at h
  | .con q k ts, c, h => by
    simp only [close, Option.map_eq_some_iff] at h
    obtain ⟨cs, h, rfl⟩ := h
    rw [lift_con, closeL_lift ts h]
theorem closeL_lift : ∀ (ts : List (Ty Name)) {cs : List CTy}, closeL ts = some cs → ts = cs.map Ty.lift
  | [], cs, h => by simp only [closeL, Option.some.injEq] at h; subst h; rfl
  | t :: ts, cs, h => by
    simp only [closeL] at h
    split at h
    · rename_i a as h1 h2
      cases h
      rw [List.map_cons, ← close_lift t h1, ← closeL_lift ts h2]
    · cases h
end

/-- `accepted`: Der Typ ist mit jeder erlaubten Belegung übertragbar. -/
theorem judge_accepted {P : Program} {Γ : List Param} {n : Nat} {t : Ty Name} (h : judge P Γ n t = .accepted)
    (σ : Name → CTy) (hσ : Fills P Γ σ) : Transferable P (t.subst σ) := by
  simp only [judge] at h
  cases e : check P Γ (limit P t) n t with
  | yes => exact transfer_sound e σ hσ
  | «open» => simp [e] at h
  | no =>
    simp only [e] at h
    split at h
    · cases h
    · split at h <;> cases h

/-- `refuted`: Der Typ ist geschlossen und nicht übertragbar. -/
theorem judge_refuted {P : Program} {Γ : List Param} {n : Nat} {t : Ty Name} (h : judge P Γ n t = .refuted) :
    ∃ c : CTy, t = c.lift ∧ ¬ Transferable P c := by
  simp only [judge] at h
  cases e : check P Γ (limit P t) n t with
  | yes => simp [e] at h
  | «open» => simp [e] at h
  | no =>
    simp only [e] at h
    split at h
    · cases h
    · rename_i c hc
      have ht := close_lift t hc
      refine ⟨c, ht, ?_⟩
      split at h
      · rename_i hr
        rcases hr with hr | hr
        · exact refute_sound hr
        · have : check P [] (limit P t) n c.lift = .no := by
            rw [← e, ht]; unfold check start; rw [lift_subst, lift_subst]
          exact tame_no hr this
      · cases h

/-- Mit `exact` ist das Urteil genau: Nicht angenommen heißt dann bewiesen nicht übertragbar, oder
`n` ist zu klein. -/
theorem judge_exact {P : Program} {Γ : List Param} {n : Nat} {t : Ty Name} (h : exact P n t = true) :
    judge P Γ n t ≠ .rejected := by
  unfold exact at h
  split at h
  · rename_i c hc
    simp only [judge]
    cases check P Γ (limit P t) n t with
    | yes => simp
    | «open» => simp
    | no => simp [hc, h]
  · exact Bool.noConfusion h

end Transfer
