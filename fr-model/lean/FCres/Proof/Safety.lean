import FCres.Proof.Unpack
import FCres.Proof.CheckSound

/-!
# Stufe B, die Hauptsätze ohne `share`

`allSpec` setzt die Fälle zusammen: Für jeden Brennstoff gelten die Aussagen aller
Auswertungsfunktionen. Daraus folgen für wohlgetypte Programme ohne `share`:

* **Satz 5.1 und 5.3** (`safety`): Die Auswertung bleibt nicht stecken und wirft kein `⚡`; sie
  liefert ein Ergebnis oder braucht mehr Brennstoff (läuft unendlich).
* **Erhalt von I-1 bis I-4** (`frame_preserved`): Jede Anweisung erhält die Invariante ihres
  Rahmens (`FrameOk`).
* **Lemma 5.4** (`path_stability`): Solange ein Loan besteht, bleibt sein Ziel, und unter einem
  `ro`-Loan ändert sich kein Objekt.
* **Satz 5.2** (`borrow_alive`): Solange ein Loan besteht, lebt sein Ziel weiter; unter einem
  `ro`-Loan wird nichts freigegeben.
-/

namespace FCres

set_option linter.unusedSectionVars false

open LSet

variable {P : Program}

section
variable [Bolt] (hWT : WellTyped P) (hNS : NoShare P)
include hWT

theorem spec_s_succ {n : Nat} (ih : AllSpec P n) : SpecS P (n + 1) := by
  intro Γ L st Γ' s E G hty hns hF
  cases st with
  | decl => exact spec_decl hWT ih hty hns hF
  | asgV => exact spec_asgV hWT ih hty hns hF
  | asgF => exact spec_asgF ih hty hns hF
  | expr => exact spec_expr ih hty hns hF
  | print => exact spec_print ih hty hns hF
  | ite => exact spec_ite hWT ih hty hns hF
  | «while» => exact spec_while hWT ih hty hns hF
  | borrow => exact spec_borrow hWT ih hty hns hF
  | upgrade => exact spec_upgrade hWT hty hF
  | bcall => exact spec_bcall hWT ih hty hns hF
  | unpack => exact spec_unpack hWT ih hty hF

include hNS

/-- Die Aussagen aller Auswertungsfunktionen, für jeden Brennstoff. -/
theorem allSpec : ∀ n, AllSpec P n
  | 0 => allSpec_zero P
  | n + 1 =>
    have ih := allSpec n
    ⟨spec_drop_succ ih, spec_destroy_succ hWT ih, spec_dtors_succ hWT hNS ih, spec_dropAll_succ ih,
      spec_dropVars_succ ih, spec_e_succ hWT ih, spec_a_succ hWT ih, spec_call_succ hWT hNS ih,
      spec_ret_succ ih, spec_s_succ hWT ih, spec_seq_succ ih, spec_b_succ ih⟩

theorem run_safe (n : Nat) : (run P n).Safe (fun _ => True) := by
  obtain ⟨Γ', hb⟩ := hWT.main
  have h := (allSpec hWT hNS n).b [] [] P.main Γ' St.init [] G0 hb hNS.main (FrameOk.empty St.init)
  unfold run
  rw [Out.bind_def]
  exact Out.Safe.seqB h (fun _ _ => trivial)

/-- **Erhalt von I-1 bis I-4**: Jede Anweisung erhält die Invariante ihres Rahmens. -/
theorem frame_preserved {n : Nat} {Γ Γ' : Ctx} {L : Loans} {st : Stmt} {s : St} {E : Env} {G : Ghost}
    (hty : StmtTy P Γ L st Γ') (hns : st.noSh = true) (hF : FrameOk P Γ L s E G) :
    (evalS P n s E st).Safe (fun r => FrameOk P Γ' L r.1 r.2 G) :=
  ((allSpec hWT hNS n).s Γ L st Γ' s E G hty hns hF).mono (fun _ h => h.frame)

/-- **Lemma 5.4** (Pfadstabilität): Solange ein Loan besteht, bleibt das Ziel seines Orts, und
unter einem `ro`-Loan ändert sich kein Objekt. -/
theorem path_stability {n : Nat} {Γ Γ' : Ctx} {L : Loans} {st : Stmt} {s : St} {E : Env} {G : Ghost}
    (hty : StmtTy P Γ L st Γ') (hns : st.noSh = true) (hF : FrameOk P Γ L s E G) :
    (evalS P n s E st).Safe (fun r =>
      (∀ (j : Nat) (κ : Kind) (q : Place), L[j]? = some (κ, q) →
        target r.1 r.2 (canon G q) = target s E (canon G q)) ∧
      (∀ (j : Nat) (q : Place) (o : Loc), L[j]? = some (.ro, q) → target s E (canon G q) = .ok o →
        ∀ x, Foot s o x → r.1.cell x = s.cell x)) := by
  refine ((allSpec hWT hNS n).s Γ L st Γ' s E G hty hns hF).mono ?_
  intro r h
  refine ⟨fun j κ q hj => h.prot _ (Or.inl ⟨j, κ, q, hj, rfl⟩), fun j q o hj ho x hx => ?_⟩
  have hfz : Frz L G s E x := ⟨j, q, o, hj, ho, hx⟩
  obtain ⟨c, fs, k, hc⟩ := (hx.elim fun _ r => r.live_end)
  exact h.unch x (St.cell_lt hc) (fun hm => hm.2 hfz)

/-- **Satz 5.2**: Solange ein Loan besteht, lebt sein Ziel weiter, und unter einem `ro`-Loan
wird nichts freigegeben. -/
theorem borrow_alive {n : Nat} {Γ Γ' : Ctx} {L : Loans} {st : Stmt} {s : St} {E : Env} {G : Ghost}
    (hty : StmtTy P Γ L st Γ') (hns : st.noSh = true) (hF : FrameOk P Γ L s E G) :
    (evalS P n s E st).Safe (fun r =>
      (∀ (j : Nat) (κ : Kind) (q : Place) (o : Loc), L[j]? = some (κ, q) →
        target s E (canon G q) = .ok o → ∃ c fs, r.1.cell o = some (.live c fs none)) ∧
      (∀ (j : Nat) (q : Place) (o : Loc), L[j]? = some (.ro, q) → target s E (canon G q) = .ok o →
        ∀ x, Foot s o x → r.1.cell x ≠ some .dead)) := by
  refine ((allSpec hWT hNS n).s Γ L st Γ' s E G hty hns hF).mono ?_
  intro r h
  have hF' := h.frame
  refine ⟨fun j κ q o hj ho => ?_, fun j q o hj ho x hx hd => ?_⟩
  · have ht : target r.1 r.2 (canon G q) = .ok o := by rw [h.prot _ (Or.inl ⟨j, κ, q, hj, rfl⟩)]; exact ho
    obtain ⟨hin, hg⟩ := hF'.canon_base (hF'.loans.roots j κ q hj)
    exact hF'.target_live hin hg ht
  · have hfz : Frz L G s E x := ⟨j, q, o, hj, ho, hx⟩
    obtain ⟨c, fs, k, hc⟩ := (hx.elim fun _ r => r.live_end)
    rw [h.unch x (St.cell_lt hc) (fun hm => hm.2 hfz), hc] at hd
    cases hd

end

section
variable (hWT : WellTyped P) (hNS : NoShare P)
include hWT hNS

/-- **Satz 5.1** (Speichersicherheit) ohne `share`: kein Fehlerzustand. -/
theorem no_stuck (n : Nat) (w : String) : run P n ≠ .stuck w := by
  letI : Bolt := ⟨True⟩
  intro h
  have := run_safe hWT hNS n
  rw [h] at this; exact this

/-- **Satz 5.3** (keine Laufzeitprüfung ohne `shared`): kein `⚡`. -/
theorem no_bErr (n : Nat) : run P n ≠ .bErr := by
  letI : Bolt := ⟨False⟩
  intro h
  have := run_safe hWT hNS n
  rw [h] at this; exact this

/-- Die Auswertung liefert ein Ergebnis oder braucht mehr Brennstoff. -/
theorem run_ok_or_oof (n : Nat) : (∃ s, run P n = .ok s) ∨ run P n = .oof := by
  letI : Bolt := ⟨False⟩
  have := run_safe hWT hNS n
  cases h : run P n with
  | ok s => exact Or.inl ⟨s, rfl⟩
  | oof => exact Or.inr rfl
  | bErr => rw [h] at this; exact this.elim
  | stuck w => rw [h] at this; exact this.elim

end

end FCres

namespace FCres

/-- **Satz 5.1 und 5.3** für Programme, die `check` annimmt und die kein `share` enthalten. -/
theorem checked_safe {P : Program} (h : check P = .ok ()) (hNS : NoShare P) (n : Nat) :
    (∀ w, run P n ≠ .stuck w) ∧ run P n ≠ .bErr :=
  ⟨no_stuck (check_sound h) hNS n, no_bErr (check_sound h) hNS n⟩

end FCres
