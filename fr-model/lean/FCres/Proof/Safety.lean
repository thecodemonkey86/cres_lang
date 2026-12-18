import FCres.Proof.Unpack
import FCres.Proof.CheckSound

/-!
# Stufe C, die Hauptsätze

`allSpec` setzt die Fälle zusammen: Für jeden Brennstoff gelten die Aussagen aller
Auswertungsfunktionen, für jedes wohlgetypte Programm, wenn `⚡` ein sicherer Ausgang ist
(`Bolt.allowed`), und für Programme ohne `share` auch sonst. Daraus folgen:

* **Satz 5.1** (`no_stuck`): Die Auswertung eines wohlgetypten Programms bleibt nicht stecken.
* **Satz 5.3** (`no_bErr`): Ohne `share` gibt es kein `⚡`; die Auswertung liefert ein Ergebnis
  oder braucht mehr Brennstoff (`run_ok_or_oof`).
* **Erhalt von I-1 bis I-4** (`frame_preserved`): Jede Anweisung erhält die Invariante ihres
  Rahmens (`FrameOk`), die Bedingungen an Bereiche (`FrameC`) und die globale Invariante mit
  Zählern und Sperren (`HeapC`, I-1 mit Zähler).
* **Lemma 5.4** (`path_stability`): Solange ein Loan besteht, bleibt sein Ziel, und unter einem
  `ro`-Loan ändert sich kein Objekt außer an Zähler und Sperrzustand, auch über `shared`-Wurzeln.
* **Satz 5.2** (`borrow_alive`): Solange ein Loan besteht, lebt sein Ziel weiter; unter einem
  `ro`-Loan wird nichts freigegeben.
* **I-5** (`lock_held`): Ist ein `shared`-Objekt gesperrt, dann hält es eine `shared`-Variable
  unter einem Loan (oder ein wartender Rahmen), und sein Zähler ist positiv.
-/

namespace FCres

set_option linter.unusedSectionVars false

open LSet

variable {P : Program}

/-- Der äußere Anteil des Hauptblocks: kein wartender Rahmen. -/
def Outer.init : Outer := ⟨fun _ => false, fun _ => 0, [], fun _ => False⟩

theorem FrameC.init (s : St) : FrameC ([] : Ctx) [] s [] G0 Outer.init :=
  ⟨List.nodup_nil, fun y C z l h => by simp [Ctx.get_nil] at h,
    fun y κ C z lb _ h => by simp [Ctx.get_nil] at h, fun h hh => by simp [Outer.init] at hh,
    fun y κ C z lb _ h => by simp [Ctx.get_nil] at h⟩

theorem HeapC.init [Bolt] : HeapC P [] St.init [] Outer.init (fun _ => 0) := by
  have hnone : ∀ l, St.init.cell l = none := by intro l; simp [St.init, St.cell]
  have hcnt : ∀ l, cnt St.init (fun _ => false) l = 0 := by intro l; simp [cnt, St.init, sumTo]
  show HeapOk P St.init (fun _ => false) _ ([] ++ [])
  refine ⟨fun l h => ?_, fun l ⟨_, c, fs, rc, b, hc⟩ => ?_, fun l l' _ ⟨_, c, fs, rc, b, hc⟩ => ?_,
    fun l c fs rc b hc => ?_, fun h hh => by simp at hh, fun l h => by simp at h,
    fun _ l c fs e hc => by rw [hnone] at hc; cases hc⟩
  · simp [hcnt, Outer.init, cntE, lcnt] at h
  all_goals rw [hnone] at hc; cases hc

section
variable [Bolt] (hWT : WellTyped P)
include hWT

theorem spec_s_succ {n : Nat} (ih : AllSpec P n) : SpecS P (n + 1) := by
  intro Γ L st Γ' s E G o hty hns hF hC hH
  cases st with
  | decl => exact spec_decl hWT ih hty hns hF hC hH
  | asgV => exact spec_asgV hWT ih hty hns hF hC hH
  | asgF => exact spec_asgF ih hty hns hF hC hH
  | expr => exact spec_expr ih hty hns hF hC hH
  | print => exact spec_print ih hty hns hF hC hH
  | ite => exact spec_ite hWT ih hty hns hF hC hH
  | «while» => exact spec_while hWT ih hty hns hF hC hH
  | borrow => exact spec_borrow hWT ih hty hns hF hC hH
  | upgrade => exact spec_upgrade hWT ih hty hns hF hC hH
  | bcall => exact spec_bcall hWT ih hty hns hF hC hH
  | unpack => exact spec_unpack hWT ih hty hF hC hH

variable (hNS : Bolt.allowed ∨ NoShare P)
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
  have hmain : ShOkE P.main.noSh := hNS.elim Or.inl (fun h => Or.inr h.main)
  have h := (allSpec hWT hNS n).b [] [] P.main Γ' St.init [] G0 Outer.init hb hmain
    (FrameOk.empty St.init) (FrameC.init St.init) HeapC.init
  unfold run
  rw [Out.bind_def]
  exact Out.Safe.seqB h (fun _ _ => trivial)

/-- **Erhalt von I-1 bis I-4**: Jede Anweisung erhält die Invariante ihres Rahmens, die
Bedingungen an die Bereiche und die globale Invariante mit Zählern und Sperren (I-1 mit Zähler). -/
theorem frame_preserved {n : Nat} {Γ Γ' : Ctx} {L : Loans} {st : Stmt} {s : St} {E : Env} {G : Ghost}
    {o : Outer} (hty : StmtTy P Γ L st Γ') (hns : ShOkE st.noSh) (hF : FrameOk P Γ L s E G)
    (hC : FrameC Γ L s E G o) (hH : HeapC P L s E o (fun _ => 0)) :
    (evalS P n s E st).Safe (fun r => FrameOk P Γ' L r.1 r.2 G ∧ FrameC Γ' L r.1 r.2 G o ∧
      HeapC P L r.1 r.2 o (fun _ => 0)) :=
  ((allSpec hWT hNS n).s Γ L st Γ' s E G o hty hns hF hC hH).mono
    (fun _ h => ⟨h.1.frame, h.1.frameC, h.2⟩)

/-- **Lemma 5.4** (Pfadstabilität): Solange ein Loan besteht, bleibt das Ziel seines Orts, und
unter einem `ro`-Loan ändert sich kein Objekt außer an Zähler und Sperrzustand. Das gilt auch für
Loans über `shared`-Wurzeln: Dort hält der Loan die Sperre. -/
theorem path_stability {n : Nat} {Γ Γ' : Ctx} {L : Loans} {st : Stmt} {s : St} {E : Env} {G : Ghost}
    {o : Outer} (hty : StmtTy P Γ L st Γ') (hns : ShOkE st.noSh) (hF : FrameOk P Γ L s E G)
    (hC : FrameC Γ L s E G o) (hH : HeapC P L s E o (fun _ => 0)) :
    (evalS P n s E st).Safe (fun r =>
      (∀ (j : Nat) (κ : Kind) (q : Place), L[j]? = some (κ, q) →
        target r.1 r.2 (canon G q) = target s E (canon G q)) ∧
      (∀ (j : Nat) (q : Place) (o' : Loc), L[j]? = some (.ro, q) → target s E (canon G q) = .ok o' →
        ∀ x, Foot s o' x → Sim (r.1.cell x) (s.cell x))) := by
  refine ((allSpec hWT hNS n).s Γ L st Γ' s E G o hty hns hF hC hH).mono ?_
  intro r h
  refine ⟨fun j κ q hj => h.1.prot _ (Or.inl ⟨j, κ, q, hj, rfl⟩), fun j q o' hj ho x hx => ?_⟩
  have hfz : Frz L G s E x := ⟨j, q, o', hj, ho, hx⟩
  obtain ⟨c, fs, k, hc⟩ := (hx.elim fun _ r => r.live_end)
  exact h.1.unch x (St.cell_lt hc) (fun hm => hm.2 hfz)

/-- **Satz 5.2**: Solange ein Loan besteht, lebt sein Ziel weiter, und unter einem `ro`-Loan
wird nichts freigegeben. -/
theorem borrow_alive {n : Nat} {Γ Γ' : Ctx} {L : Loans} {st : Stmt} {s : St} {E : Env} {G : Ghost}
    {o : Outer} (hty : StmtTy P Γ L st Γ') (hns : ShOkE st.noSh) (hF : FrameOk P Γ L s E G)
    (hC : FrameC Γ L s E G o) (hH : HeapC P L s E o (fun _ => 0)) :
    (evalS P n s E st).Safe (fun r =>
      (∀ (j : Nat) (κ : Kind) (q : Place) (o' : Loc), L[j]? = some (κ, q) →
        target s E (canon G q) = .ok o' → ∃ c fs k, r.1.cell o' = some (.live c fs k)) ∧
      (∀ (j : Nat) (q : Place) (o' : Loc), L[j]? = some (.ro, q) → target s E (canon G q) = .ok o' →
        ∀ x, Foot s o' x → r.1.cell x ≠ some .dead)) := by
  refine ((allSpec hWT hNS n).s Γ L st Γ' s E G o hty hns hF hC hH).mono ?_
  intro r h
  refine ⟨fun j κ q o' hj ho => ?_, fun j q o' hj ho x hx hd => ?_⟩
  · have ht : target r.1 r.2 (canon G q) = .ok o' := by
      rw [h.1.prot _ (Or.inl ⟨j, κ, q, hj, rfl⟩)]; exact ho
    obtain ⟨lb, _, hreach⟩ := reach_of_targetS ht
    exact hreach.live_end
  · have hfz : Frz L G s E x := ⟨j, q, o', hj, ho, hx⟩
    obtain ⟨c, fs, k, hc⟩ := (hx.elim fun _ r => r.live_end)
    have hs := h.1.unch x (St.cell_lt hc) (fun hm => hm.2 hfz)
    rw [hd, hc] at hs
    rcases k with _ | e <;> simp [Sim, Cell.er] at hs

end

/-- **I-5**: Ist ein `shared`-Objekt gesperrt, dann ist sein Zähler positiv, und die Sperre hält
eine `shared`-Variable unter einem Loan des Rahmens oder ein wartender Rahmen. -/
theorem lock_held [Bolt] {Γ : Ctx} {L : Loans} {s : St} {E : Env} {G : Ghost} {o : Outer}
    {W : Loc → Nat} (hH : HeapC P L s E o W) {l : Loc} {c : CName} {fs : List (FName × Val)}
    {rc : Nat} {b : Lock} (hc : s.cell l = some (.live c fs (some ⟨rc, b⟩))) (hb : b ≠ .free) :
    0 < rc ∧ ((∃ (j : Nat) (κ : Kind) (q : Place), L[j]? = some (κ, q) ∧
      E.get q.root = some (.sh l)) ∨ ∃ κ, (l, κ) ∈ o.H) := by
  have hHs : HeapOk P s o.Z _ (locksOf L E ++ o.H) := hH
  have hag := hHs.agree l c fs rc b hc
  have hpos : 0 < rcnt (locksOf L E ++ o.H) l + wcnt (locksOf L E ++ o.H) l := by
    cases b with
    | free => exact absurd rfl hb
    | reading n => simp only [Agree] at hag; omega
    | writing => simp only [Agree] at hag; omega
  obtain ⟨κ, hκ⟩ := mem_of_cnt_pos hpos
  obtain ⟨_, c', fs', r, b', hc'⟩ := hHs.held _ hκ
  rw [hc] at hc'; cases hc'
  refine ⟨Nat.succ_pos _, ?_⟩
  rcases List.mem_append.mp hκ with h | h
  · obtain ⟨j, q, hj, hq⟩ := mem_locksOf.mp h
    exact Or.inl ⟨j, _, q, hj, hq⟩
  · exact Or.inr ⟨κ, h⟩

section
variable (hWT : WellTyped P)
include hWT

/-- **Satz 5.1** (Speichersicherheit): Die Auswertung eines wohlgetypten Programms bleibt nicht
stecken. -/
theorem no_stuck (n : Nat) (w : String) : run P n ≠ .stuck w := by
  letI : Bolt := ⟨True⟩
  intro h
  have := run_safe hWT (Or.inl trivial) n
  rw [h] at this; exact this

/-- **Satz 5.3** (keine Laufzeitprüfung ohne `shared`): kein `⚡`. -/
theorem no_bErr (hNS : NoShare P) (n : Nat) : run P n ≠ .bErr := by
  letI : Bolt := ⟨False⟩
  intro h
  have := run_safe hWT (Or.inr hNS) n
  rw [h] at this; exact this

/-- Ohne `share` liefert die Auswertung ein Ergebnis oder braucht mehr Brennstoff. -/
theorem run_ok_or_oof (hNS : NoShare P) (n : Nat) : (∃ s, run P n = .ok s) ∨ run P n = .oof := by
  letI : Bolt := ⟨False⟩
  have := run_safe hWT (Or.inr hNS) n
  cases h : run P n with
  | ok s => exact Or.inl ⟨s, rfl⟩
  | oof => exact Or.inr rfl
  | bErr => rw [h] at this; exact this.elim
  | stuck w => rw [h] at this; exact this.elim

end

/-- **Satz 5.1** für Programme, die `check` annimmt; ohne `share` auch Satz 5.3. -/
theorem checked_safe {P : Program} (h : check P = .ok ()) (n : Nat) :
    (∀ w, run P n ≠ .stuck w) ∧ (NoShare P → run P n ≠ .bErr) :=
  ⟨no_stuck (check_sound h) n, fun hNS => no_bErr (check_sound h) hNS n⟩

end FCres
