import Transfer.Types

/-!
# R-16.7 als Relation

`Transferable P t`: Ein Wert vom geschlossenen Typ `t` kann in einen anderen Thread gehen. Das ist
der größte Fixpunkt aus R-16.7, als Nichterreichbarkeit geschrieben: Von `t` führt kein Weg über
die Typen, die ein Wert halten kann (`Step`), zu einem Typ, der nicht hinüber darf (`forbidden`).

Was hier steht, ist die Bestimmung, nicht das Verfahren: Eine Klasse zählt mit *jeder* Belegung
ihrer Typ-Parameter durch geschlossene Typen, die ihre Einschränkungen erfüllt (`Allowed`). Das sind
unendlich viele, wenn ihr Basistyp einen Typ-Parameter nicht festlegt.

An drei Stellen lehnt R-16.7 mehr ab als diese Relation; `transfer_sound` sagt über sie nichts. Die
ersten beiden sind Festlegungen für das Urteil: Zu einem Wert, den es geben kann, führt dort kein Weg.

* **R-16.7/k**: Wachsen die Typargumente ohne Ende, zählt nach dem Text nur der obere Teil eines Typs:
  Auch ein Kopf, der nur oben passt, zählt, und der Rest muss übertragbar sein, auch wenn kein Feld ihn
  benutzt. `Node<shared Box>` mit dem einzigen Feld `Node<T[]>? next` ist hier übertragbar, nach dem Text
  nicht.
* **R-16.7/o mit F-56**: Steht ein Typ-Parameter mit der Schranke `Transferable` offen, sei es in der
  prüfenden Methode (`Fills`) oder in einer Klasse (`assumed`), zählt nach dem Text auch eine Klasse, die
  ihn auf einen nicht übertragbaren Typ festlegt (`Base<T>` mit `Kid : Base<shared Box>`). Hier gilt ein
  Typ, für den er steht, als übertragbar, auch an einer Stelle, an die er nicht über den Typ-Parameter
  gelangt. So ein Typ ist nirgends das Typargument (R-7.26).
* **R-16.7/g**: Ein offener Typ-Parameter ohne `Transferable` gilt nach dem Text immer als nicht
  übertragbar. Hier gilt das, sobald seine Einschränkungen irgendeinen solchen Typ zulassen. Nur mit
  `Copyable` neben `Equatable` oder `Comparable` eines anderen Typs (`V : Copyable & Equatable<i32>`) ist
  das nicht so; es hängt an F-164.

Dass die Prüfung auch dort ablehnt, zeigen Beispiele (`Examples.lean`) und der Vergleich mit dem Modell.
-/

namespace Transfer

/-- Typen, die selbst aus Werten ihrer Argumente bestehen: Was über sie bekannt ist, gilt auch für
ihre Teile, anders als für die Typargumente einer Klasse (R-16.7/l). -/
def Con.structural : Con → Bool
  | .vec | .arr _ | .tup | .shared => true
  | _ => false

/-- Ein Wert dieses Typs darf nicht hinüber: `weak`, ein Funktionswert, `shared` vor einem Typ, der
nicht kopierbar ist (R-16.7/h), und ein fremder Typ, über den nichts bekannt ist. -/
def forbidden (P : Program) : CTy → Bool
  | .leaf _ v => v.elim
  | .con _ c ts => match c with
    | .weak | .func | .alien => true
    | .shared => !copyableL P Empty.elim ts
    | _ => false

/-- Die Typ-Parameter der Deklaration, die der Typ `h` über ihr nicht festlegt. -/
def Decl.free (d : Decl) (h : Ty Name) : List Param :=
  d.params.filter (fun p => !decide (p.name ∈ h.leaves))

/-- Die Belegung `σ` erfüllt die Einschränkungen von `d` (R-16.7/j). `h` ist der Typ über `d`, um
den es geht. Lässt er einen Typ-Parameter offen, zählt der wie im Rumpf, auch wenn die Einschränkung
eines anderen ihn nennt (R-16.7/g): Dort darf irgendein Typ für ihn stehen (`σ'`), für jede
Einschränkung ein anderer, denn es genügt, dass sie erfüllt sein kann (Entwurfsentscheidungen §24z). Mit
`Child<U : Of<V>, V> : Base<U>` steht `V` unter `Base<Yes>` also für jeden Typ, auch wenn `Yes` nur
`Of<i32>` importiert. -/
def Allowed (P : Program) (d : Decl) (h : Ty Name) (σ : Name → CTy) : Prop :=
  ∀ p ∈ d.params, ∀ b ∈ p.bounds, ∃ σ' : Name → CTy,
    σ' p.name = σ p.name ∧ (∀ u ∈ h.leaves, σ' u = σ u) ∧ meets P σ' (σ p.name) b = true

/-- Ein Typ-Parameter, den `h` nicht festlegt, zählt wie im Rumpf der Klasse. Mit der Schranke
`Transferable` gilt der Typ, für den er steht, als übertragbar (R-16.7/g mit R-16.8). -/
def assumed (d : Decl) (h : Ty Name) (σ : Name → CTy) : List CTy :=
  ((d.free h).filter (fun p => decide (Bound.transferable ∈ p.bounds))).map (fun p => σ p.name)

/-- `t` gilt als übertragbar, weil einer der Typen in `S` es nach Annahme ist und `t` dieser Typ
oder ein Teil von ihm ist (R-16.7/l). -/
inductive Safe (S : List CTy) : CTy → Prop where
  | mem {t : CTy} : t ∈ S → Safe S t
  | null {t s : CTy} : Safe S t → s.strip = t.strip → Safe S s
  | part {q : Bool} {c : Con} {ts : List CTy} {t : CTy} :
      Safe S (.con q c ts) → c.structural = true → t ∈ ts → Safe S t

/-- Ein Wert vom Typ `t` kann einen vom Typ `s` halten. `S` und `S'` sind die Typen, die an der
Stelle nach Annahme übertragbar sind. -/
inductive Step (P : Program) : List CTy → CTy → List CTy → CTy → Prop where
  /-- Element eines Vektors, Arrays oder Tupels, Ziel eines `shared`-Verweises -/
  | part {S : List CTy} {q : Bool} {c : Con} {ts : List CTy} {s : CTy} :
      c.structural = true → s ∈ ts → Step P S (.con q c ts) S s
  /-- Feld der Klasse oder einer Basisklasse, Datum eines Enums, Typargument von `Map` und `Set` -/
  | field {S : List CTy} {t s : CTy} : s ∈ P.fields t → Step P S t S s
  /-- Feld einer Unterklasse oder importierenden Klasse `d`. `h` ist der Typ über `d`, der mit der
  Belegung `σ` der Klassentyp `n<ts>` ist (R-16.7/a, /c, /f und /i) -/
  | below {S : List CTy} {q : Bool} {n : Name} {ts : List CTy} {s : CTy} {d : Decl} {h : Ty Name}
      {σ : Name → CTy} :
      d ∈ P → h ∈ P.supers d.me → h.subst σ = .con false (.cls n) ts → Allowed P d h σ →
      s ∈ P.fields (d.me.subst σ) → Step P S (.con q (.cls n) ts) (assumed d h σ ++ S) s

/-- Von `t` führt ein Weg zu einem Typ, der nicht hinüber darf. -/
inductive Blocked (P : Program) : List CTy → CTy → Prop where
  | here {S : List CTy} {t : CTy} : ¬ Safe S t → forbidden P t = true → Blocked P S t
  | step {S S' : List CTy} {t s : CTy} :
      ¬ Safe S t → Step P S t S' s → Blocked P S' s → Blocked P S t

/-- R-16.7: `t` ist übertragbar. -/
def Transferable (P : Program) (t : CTy) : Prop := ¬ Blocked P [] t

/-- `Transferable` ist der größte Fixpunkt: Jede Menge `R`, in der kein Typ verboten ist und die
mit jedem Typ auch alle enthält, die er halten kann, besteht aus übertragbaren Typen. -/
theorem greatest {P : Program} {R : List CTy → CTy → Prop}
    (ok : ∀ S t, R S t → ¬ Safe S t → forbidden P t = false)
    (closed : ∀ S t S' s, R S t → ¬ Safe S t → Step P S t S' s → R S' s) :
    ∀ S t, R S t → ¬ Blocked P S t := by
  intro S t hR hB
  induction hB with
  | here hs hf => rw [ok _ _ hR hs] at hf; exact Bool.noConfusion hf
  | step hs hstep _ ih => exact ih (closed _ _ _ _ hR hs hstep)

/-- Ein Fixpunkt ist es auch: `t` ist genau dann übertragbar, wenn es nicht verboten ist und jeder
Typ, den ein Wert halten kann, übertragbar ist. -/
theorem transferable_iff {P : Program} {t : CTy} :
    Transferable P t ↔ forbidden P t = false ∧ ∀ S' s, Step P [] t S' s → ¬ Blocked P S' s := by
  have hn : ¬ Safe [] t := by
    intro h
    induction h with
    | mem h => exact absurd h List.not_mem_nil
    | null _ _ ih => exact ih
    | part _ _ _ ih => exact ih
  constructor
  · intro h
    refine ⟨?_, fun S' s hs hb => h (.step hn hs hb)⟩
    cases hf : forbidden P t with
    | false => rfl
    | true => exact absurd (.here hn hf) h
  · rintro ⟨hf, hs⟩ hb
    cases hb with
    | here _ h => rw [hf] at h; exact Bool.noConfusion h
    | step _ h hb => exact hs _ _ h hb

/-- Die Belegung `σ` ist in generischem Code mit den Typ-Parametern `Γ` erlaubt (R-7.26, R-16.8): Sie
erfüllt die Einschränkungen, und wo `Transferable` steht, ist der Typ übertragbar. Übertragbar mit
jeder solchen Belegung zu sein, ist notwendig für ein Ja in generischem Code, aber nicht genug
(F-56, siehe oben). -/
def Fills (P : Program) (Γ : List Param) (σ : Name → CTy) : Prop :=
  ∀ p ∈ Γ, (∀ b ∈ p.bounds, meets P σ (σ p.name) b = true) ∧
    (Bound.transferable ∈ p.bounds → Transferable P (σ p.name))

/-! ## Wann die Prüfung genau ist

`transfer_sound` gilt ohne Voraussetzung. `transfer_complete` verlangt zweierlei vom geprüften
Typ: Er wächst nicht (`Bounded`), und keine Klasse unter einem erreichbaren Typ lässt einen
Typ-Parameter offen (`Determined`). -/

/-- Typen, die ein Wert von `t` auch mittelbar halten kann, `t` eingeschlossen; `?` zählt nicht. -/
inductive Reach (P : Program) (t : CTy) : CTy → Prop where
  | start : Reach P t t.strip
  | step {x s : CTy} {S' : List CTy} : Reach P t x → Step P [] x S' s → Reach P t s.strip

/-- Von `t` aus sind nur endlich viele Typen erreichbar: Die Typargumente wachsen nicht, und keine
erreichbare Klasse hat ein Feld, dessen Typ offen bleibt. -/
def Bounded (P : Program) (t : CTy) : Prop := ∃ U : List CTy, ∀ x, Reach P t x → x ∈ U

/-- Jede Klasse, deren Basistyp oder Mixin ein erreichbarer Typ sein kann, ist durch ihn festgelegt (das
Gegenteil ist R-16.7/g), auch eine, die wegen ihrer Einschränkungen nicht zählt. -/
def Determined (P : Program) (t : CTy) : Prop :=
  ∀ x, Reach P t x → ∀ d ∈ P, ∀ h ∈ P.supers d.me, ∀ σ : Name → CTy, h.subst σ = x → d.free h = []

end Transfer
