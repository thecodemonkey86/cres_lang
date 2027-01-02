"""Gegenproben in Lean (M56, M57 und M71, Kalkül Abschnitte 10.3 und 11.5).

Für jede der sieben Regeln, die Abschnitt 10.3 als nötig belegt, entsteht eine geschwächte Kopie
von `Typing.lean`, `Check.lean` und `Proof/CheckSound.lean` unter `FCres/Mut/<Name>/`. Die
Schwächung trifft die Definition, auf der die Prämisse ruht (`allowed`, `writable`, `covers`),
oder die Folgerung der Regel, in Typregeln und Prüfer gleich; `check_sound` gilt dann auch für
die Kopie. Dazu kommt je eine Datei `Gegenprobe.lean` mit dem unsicheren Programm aus
`fr-model/tests/rejected` als Lean-Term und den Sätzen:

* `accepted`: der geschwächte Prüfer nimmt das Programm an (`rfl`, der Kern rechnet);
* `wellTyped`: es ist nach der geschwächten Relation wohlgetypt (`check_sound`);
* `stuckRun`: seine Auswertung bleibt stecken (`rfl`);
* `notSafe`: Satz 5.1 gilt für die geschwächte Relation nicht.

Seit M57 kommen drei Kopien dazu:

* `Overlap`: die Relation ohne die Überlappung ganzer `shared`-Wurzeln (`overlap` ohne
  `rootShared`). Hier muss der Beweis durchgehen: Kopiert werden auch alle Dateien unter
  `Proof/`, und Satz 5.1 (`safety_shared`) gilt für die Kopie. `n11_duplicate_shared_root.fr` ist
  danach wohlgetypt und endet mit `⚡` statt stecken zu bleiben.
* `NoLock` und `NoRc`: Kopien von `Semantics.lean` ohne die Laufzeitprüfungen (ohne Prüfung der
  Sperre; `upgrade` ohne `rc > 0`). Je ein Programm aus `fr-model/tests/accepted`, wohlgetypt
  nach der ungeschwächten Relation, bleibt dann stecken: Die Prüfungen werden gebraucht.

M71 (`Transfer/`, Übertragbarkeit): vier Kopien von `Transfer/Check.lean` unter `Transfer/Mut/`, je
eine mit einer Änderung, die einen Fehler der Prüfer nachstellt. Die Datei `Gegenprobe.lean` daneben
widerlegt damit den Satz, der die Änderung verbietet: `notSound` (`transfer_sound`) oder
`notComplete` (`transfer_complete`). Was für ihr Programm wirklich gilt, steht in
`Transfer/Facts.lean` und ist ohne die Prüfung bewiesen.

Aufruf: `py -X utf8 lean/mutants.py [--build]` aus `fr-model/`. Ohne `--build` werden nur die
Dateien geschrieben; mit `--build` baut `lake` jede Gegenprobe einzeln (die Kopien definieren
dieselben Namen im Namensraum `FCres` und lassen sich nicht zusammen laden; dass der
ungeschwächte Prüfer die Programme ablehnt, prüft `run_tests.py`). Die erzeugten Dateien sind nicht
eingecheckt (`.gitignore`).
"""

import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from fcres import parse  # noqa: E402
from fcres.to_json import program as to_obj  # noqa: E402

# Name, Programm, Ersetzungen je Datei (alt, neu), Beschreibung
MUTANTS = [
    ("Loans", "n07_borrow_then_move", {
        "Typing": [(
            "def allowed (Γ : Ctx) (L : Loans) (k : Kind) (p : Place) : Bool :=\n"
            "  L.all (fun l => !overlap Γ p l.2 || (k == .ro && l.1 == .ro))",
            "def allowed (_Γ : Ctx) (_L : Loans) (_k : Kind) (_p : Place) : Bool := true")],
    }, "Loan-Prüfung erlaubt_L"),
    ("Moved", "n01_use_after_move", {
        "Typing": [("ExprTy P Γ L (.move ln x) S (Γ.set x (S, false))",
                    "ExprTy P Γ L (.move ln x) S Γ")],
        "Check": [("pure (S, Γ.set x (S, false))", "pure (S, Γ)")],
    }, "Zustand ○ nach einem Move"),
    ("Writable", "n19_write_through_alias", {
        "Typing": [(
            "def writable (Γ : Ctx) (p : Place) : Bool :=\n"
            "  match Γ.rootTy p.root with\n"
            "  | some (.ref _) => false\n"
            "  | _ => true",
            "def writable (_Γ : Ctx) (_p : Place) : Bool := true")],
    }, "Schreibrecht"),
    ("Receiver", "n21_receiver_modified", {
        "Typing": [("BlockTy P ((x, brw k c', true) :: Γ') (L ++ [(mt.mode, p)]) s Γ'' →",
                    "BlockTy P ((x, brw k c', true) :: Γ') L s Γ'' →")],
        "Check": [("let Γ'' ← chkB P ((x, brw k c', true) :: Γ') (L ++ [(mt.mode, p)]) s",
                   "let Γ'' ← chkB P ((x, brw k c', true) :: Γ') L s")],
    }, "Loan auf den Empfänger in R-5.24"),
    ("Union", "n02_conditional_move", {
        "Typing": [("StmtTy P Γ L (.ite ln p s₁ s₂) (Γ.join Γ₁ Γ₂)",
                    "StmtTy P Γ L (.ite ln p s₁ s₂) (Γ.join Γ₂ Γ₂)")],
        "Check": [("    let Γ₂ ← chkB P Γ L s₂\n    pure (Γ.join Γ₁ Γ₂)",
                   "    let Γ₂ ← chkB P Γ L s₂\n    pure (Γ.join Γ₂ Γ₂)")],
    }, "Vereinigung in R-5.15 (der Zustand nach if ist der des else-Zweigs)"),
    ("Loop", "n03_move_in_loop", {
        "Typing": [(
            "def covers (Γ Γ₁ : Ctx) : Bool :=\n  Γ.all (fun e => !e.2.2 || Γ₁.avail e.1)",
            "def covers (_Γ _Γ₁ : Ctx) : Bool := true")],
    }, "Schleifenbedingung in R-5.16"),
    ("This", "n20_borrow_from_parameter", {
        "Typing": [("q.root = thisVar →", "(q.root = thisVar ∨ True) →")],
        "Check": [('need (q.root == thisVar) "R-5.23"', 'need true "R-5.23"')],
        "CheckSound": [("(by simpa using hr)", "(Or.inr trivial)")],
    }, "Borrow nur von this in R-5.23"),
]

# Die Relation ohne eine Prämisse, die Satz 5.1 nicht braucht: der Beweis geht für die Kopie durch.
PROVED = [
    ("Overlap", "n11_duplicate_shared_root", {
        "Typing": [("p.root == q.root && (p.pre q || q.pre p || rootShared Γ p.root)",
                    "p.root == q.root && (p.pre q || q.pre p)")],
    }, "Überlappung ganzer shared-Wurzeln"),
]

# Kopien der Semantik ohne eine Laufzeitprüfung: ein wohlgetyptes Programm bleibt stecken.
SEMANTIC = [
    ("NoLock", "a06_shared_conflict", [(
        "def lockOk : Kind → Lock → Bool\n"
        "  | .ro, .writing => false\n"
        "  | .ro, _ => true\n"
        "  | .mut, .free => true\n"
        "  | .mut, _ => false",
        "def lockOk : Kind → Lock → Bool\n  | _, _ => true")],
     "Prüfung der Sperre (V-1)"),
    ("NoRc", "a14_upgrade_in_destructor_keeps", [(
        "        if rc > 0 then do", "        if True then do")],
     "Prüfung rc > 0 bei upgrade"),
]

FUEL = 200

# Übertragbarkeit (M71): Name, Satz, Programm und Typ aus `Transfer/Programs.lean`, Grenzen L und n
# (n: ab so vielen Schritten lehnt die geschwächte Prüfung ab), Ersetzungen, Beschreibung
SOUND, COMPLETE = "transfer_sound", "transfer_complete"
TRANSFER = [
    ("Single", SOUND, "nullable", 'cls "Base" [i32 true]', (3, 9), [
        ("(if q' then [.leaf false k, .leaf true k] else", "(if q' then [.leaf false k] else"),
        ("| .con q' c ts => if q' then [.con false c ts, .con true c ts] else []",
         "| .con q' c ts => if q' then [.con false c ts] else []")],
     "mit nur einer Belegung für `U?` (CRES-065)"),
    ("NoBounds", COMPLETE, "bounded", 'cls "Base" [i32]', (None, 3), [
        ("((matchA P h a {}).map d.assign).filter (fun s => d.allows P h s.getA)",
         "(matchA P h a {}).map d.assign")],
     "ohne die Einschränkungen der Typ-Parameter (CRES-052)"),
    ("CutNothing", SOUND, "growing", 'cls "Node" [i32]', (0, 20), [
        ("  if q then a.isNull && (fits P k a || fits P k a.strip) else fits P k a",
         "  if k = { safe := true } then false else\n"
         "    if q then a.isNull && (fits P k a || fits P k a.strip) else fits P k a")],
     "mit einem gekürzten Rest, der zu keinem Typ passt statt zu jedem"),
    ("SharedNumber", COMPLETE, "number", 'cls "Base" [i32]', (None, 3), [
        ("/-- Alle Belegungen, mit denen der Typ `h` über `d`",
         "mutual\n"
         "/-- `T` statt `shared T`. -/\n"
         "def unshare {V : Type} : Ty V → Ty V\n"
         "  | .leaf q v => .leaf q v\n"
         "  | .con q .shared [t] => (unshare t).orq q\n"
         "  | .con q c ts => .con q c (unshareL ts)\n"
         "def unshareL {V : Type} : List (Ty V) → List (Ty V)\n"
         "  | [] => []\n"
         "  | t :: ts => unshare t :: unshareL ts\n"
         "end\n\n"
         "/-- Alle Belegungen, mit denen der Typ `h` über `d`"),
        ("((matchA P h a {}).map d.assign)", "((matchA P (unshare h) (unshare a) {}).map d.assign)")],
     "mit `Base<shared i32>` als `Base<i32>` (`n39` vor §24z)"),
]


def lean_str(s):
    return json.dumps(s, ensure_ascii=False)


def lty(t):
    k = t["k"]
    if k == "int":
        return ".int"
    return f'(.{"mutb" if k == "mut" else k} {lean_str(t["c"])})'


def lplace(p):
    r = f"(.var {lean_str(p[0])})"
    for f in p[1:]:
        r = f"(.fld {r} {lean_str(f)})"
    return r


def lkind(k):
    return ".ro" if k == "ro" else ".mut"


def lexpr(e):
    t, ln = e["t"], e["ln"]
    if t == "num":
        v = e["v"]
        return f"(.num {ln} {v})" if v >= 0 else f"(.num {ln} ({v}))"
    if t == "copy":
        return f"(.copy {ln} {lplace(e['p'])})"
    if t == "move":
        return f"(.move {ln} {lean_str(e['x'])})"
    if t == "new":
        return f"(.new {ln} {lean_str(e['c'])} {largs(e['args'])})"
    if t in ("share", "demote"):
        return f"(.{t} {ln} {lexpr(e['e'])})"
    if t == "replace":
        p = e["p"]
        return f"(.replace {ln} {lplace(p[:-1])} {lean_str(p[-1])} {lexpr(e['e'])})"
    if t == "call":
        return f"(.call {ln} {lplace(e['p'])} {lean_str(e['m'])} {largs(e['args'])})"
    if t == "bin":
        op = {"+": ".add", "-": ".sub", "<": ".lt"}[e["op"]]
        return f"(.bin {ln} {op} {lexpr(e['a'])} {lexpr(e['b'])})"
    raise ValueError(t)


def larg(a):
    if a["t"] == "brw":
        return f"(.brw {a['ln']} {lkind(a['k'])} {lplace(a['p'])})"
    return f"(.val {lexpr(a)})"


def largs(xs):
    r = ".nil"
    for a in reversed(xs):
        r = f"(.cons {larg(a)} {r})"
    return r


def lstmt(s):
    k, ln = s["s"], s["ln"]
    if k == "decl":
        return f"(.decl {ln} {lty(s['ty'])} {lean_str(s['x'])} {lexpr(s['e'])})"
    if k == "asgV":
        return f"(.asgV {ln} {lean_str(s['x'])} {lexpr(s['e'])})"
    if k == "asgF":
        p = s["p"]
        return f"(.asgF {ln} {lplace(p[:-1])} {lean_str(p[-1])} {lexpr(s['e'])})"
    if k in ("expr", "print"):
        return f"(.{k} {ln} {lexpr(s['e'])})"
    if k == "if":
        return f"(.ite {ln} {lplace(s['p'])} {lblock(s['a'])} {lblock(s['b'])})"
    if k == "while":
        return f"(.while {ln} {lplace(s['p'])} {lblock(s['body'])})"
    if k == "borrow":
        return (f"(.borrow {ln} {lean_str(s['x'])} {lkind(s['k'])} {lplace(s['p'])} "
                f"{lblock(s['body'])})")
    if k == "upgrade":
        return (f"(.upgrade {ln} {lean_str(s['x'])} {lplace(s['p'])} {lblock(s['a'])} "
                f"{lblock(s['b'])})")
    if k == "bcall":
        c = s["call"]
        return (f"(.bcall {ln} {lean_str(s['x'])} {lplace(c['p'])} {lean_str(c['m'])} "
                f"{largs(c['args'])} {lblock(s['body'])})")
    if k == "unpack":
        xs = ", ".join(f"({lty(t)}, {lean_str(x)})" for t, x in s["xs"])
        return f"(.unpack {ln} [{xs}] {lean_str(s['y'])})"
    raise ValueError(k)


def lblock(ss):
    r = ".nil"
    for s in reversed(ss):
        r = f"(.cons {lstmt(s)} {r})"
    return r


def lret(r):
    if r["t"] == "brw":
        return f"(.brw {r['ln']} {lkind(r['k'])} {lplace(r['p'])})"
    return f"(.val {lexpr(r)})"


def lpairs(xs):
    return "[" + ", ".join(f"({lty(t)}, {lean_str(x)})" for t, x in xs) + "]"


def lmethod(m):
    return (f"{{ name := {lean_str(m['name'])}, ret := {lty(m['ret'])}, "
            f"params := {lpairs(m['params'])}, mode := {lkind(m['mode'])}, "
            f"body := {lblock(m['body'])}, "
            f"retE := {lret(m['ret_expr'])}, ln := {m['ln']} }}")


def lclass(c):
    base = "none" if c["base"] is None else f"some {lean_str(c['base'])}"
    dtor = "none" if c["dtor"] is None else f"some {lblock(c['dtor'])}"
    ms = ", ".join(lmethod(m) for m in c["methods"])
    return (f"{{ name := {lean_str(c['name'])}, base := {base}, fields := {lpairs(c['fields'])}, "
            f"methods := [{ms}], dtor := {dtor}, ln := {c['ln']} }}")


def lprogram(p):
    cs = ",\n    ".join(lclass(c) for c in p["classes"])
    return f"  {{ classes := [\n    {cs}],\n    main := {lblock(p['main'])} }}"


def mutate(text, edits, name, src):
    for old, new in edits:
        if text.count(old) != 1:
            sys.exit(f"{name}/{src}: Text {old[:60]!r} nicht genau einmal gefunden")
        text = text.replace(old, new)
    return text


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def prog_term(kind, prog):
    with open(os.path.join(ROOT, "tests", kind, prog + ".fr"), encoding="utf-8") as f:
        ast = parse(f.read())
    return lprogram(to_obj(ast))


def gen_proved(base, out_dir, texts):
    """Kopie der Relation samt aller Beweise; Satz 5.1 muss für sie gelten."""
    proof_dir = os.path.join(base, "Proof")
    proofs = sorted(f[:-5] for f in os.listdir(proof_dir)
                    if f.endswith(".lean") and f != "CheckSound.lean")
    names = []
    for name, prog, edits, what in PROVED:
        ns = f"FCres.Mut.{name}"

        def rewire(t):
            t = t.replace("import FCres.Typing\n", f"import {ns}.Typing\n")
            t = t.replace("import FCres.Check\n", f"import {ns}.Check\n")
            for m in proofs + ["CheckSound"]:
                t = t.replace(f"import FCres.Proof.{m}\n", f"import {ns}.{m}\n")
            return (f"-- Erzeugt von fr-model/lean/mutants.py: Kopie ohne {what}.\n"
                    "-- Nicht von Hand ändern.\n" + t)

        for src, text in texts.items():
            write(os.path.join(out_dir, name, src + ".lean"), rewire(mutate(text, edits.get(src, []),
                                                                             name, src)))
        for m in proofs:
            with open(os.path.join(proof_dir, m + ".lean"), encoding="utf-8") as f:
                write(os.path.join(out_dir, name, m + ".lean"), rewire(f.read()))
        term = prog_term("rejected", prog)
        g = f"""-- Erzeugt von fr-model/lean/mutants.py. Nicht von Hand ändern.
import {ns}.Shared

/-!
# Gegenprobe: ohne {what}

Kalkül, Abschnitt 10.3: Diese Regel ist für die Sicherheit nicht nötig, weil die Sperre zur
Laufzeit jeden Fall abfängt. Belegt wird das hier: Satz 5.1 gilt auch für die Relation ohne sie,
mit demselben Beweis. `fr-model/tests/rejected/{prog}.fr` ist danach wohlgetypt und endet mit `⚡`.
-/

namespace FCres.Mut.{name}

/-- `{prog}.fr` -/
def prog : Program :=
{term}

/-- Der geschwächte Prüfer nimmt das Programm an. -/
theorem accepted : check prog = .ok () := by rfl

/-- Nach der geschwächten Relation ist es wohlgetypt. -/
theorem wellTyped : WellTyped prog := check_sound accepted

/-- Die Auswertung endet mit `⚡`. -/
theorem bErrRun : run prog {FUEL} = .bErr := by rfl

/-- Satz 5.1 gilt für die geschwächte Relation. -/
theorem safe : ∀ P, WellTyped P → ∀ n w, run P n ≠ .stuck w :=
  fun _ h n w => safety_shared h n w

end FCres.Mut.{name}
"""
        write(os.path.join(out_dir, name, "Gegenprobe.lean"), g)
        names.append(name)
    return names


def gen_semantic(base, out_dir):
    """Kopie der Semantik ohne eine Laufzeitprüfung; ein wohlgetyptes Programm bleibt stecken."""
    with open(os.path.join(base, "Semantics.lean"), encoding="utf-8") as f:
        sem = f.read()
    names = []
    for name, prog, edits, what in SEMANTIC:
        ns = f"FCres.Mut.{name}"
        t = mutate(sem, edits, name, "Semantics")
        t = (f"-- Erzeugt von fr-model/lean/mutants.py: Semantik ohne {what}.\n"
             "-- Nicht von Hand ändern.\n" + t)
        write(os.path.join(out_dir, name, "Semantics.lean"), t)
        term = prog_term("accepted", prog)
        g = f"""-- Erzeugt von fr-model/lean/mutants.py. Nicht von Hand ändern.
import FCres.Proof.CheckSound
import {ns}.Semantics

/-!
# Gegenprobe: Semantik ohne {what}

Kalkül, Abschnitt 10.3: Das Programm `fr-model/tests/accepted/{prog}.fr` ist wohlgetypt; ohne
diese Laufzeitprüfung bleibt seine Auswertung stecken. Satz 5.1 braucht die Prüfung also.
-/

namespace FCres.Mut.{name}

/-- `{prog}.fr` -/
def prog : Program :=
{term}

/-- Der Prüfer nimmt das Programm an. -/
theorem accepted : check prog = .ok () := by rfl

/-- Es ist wohlgetypt. -/
theorem wellTyped : WellTyped prog := check_sound accepted

/-- Ohne die Prüfung bleibt die Auswertung stecken. -/
theorem stuckRun : ∃ w, run prog {FUEL} = .stuck w := ⟨_, rfl⟩

/-- Satz 5.1 gilt für die geschwächte Semantik nicht. -/
theorem notSafe : ¬ ∀ P, WellTyped P → ∀ n w, run P n ≠ .stuck w := by
  intro h
  obtain ⟨w, hw⟩ := stuckRun
  exact h prog wellTyped _ w hw

end FCres.Mut.{name}
"""
        write(os.path.join(out_dir, name, "Gegenprobe.lean"), g)
        names.append(name)
    return names


def gen_transfer():
    """Geschwächte Kopien der Prüfung der Übertragbarkeit; je ein Satz gilt für sie nicht."""
    base = os.path.join(HERE, "Transfer")
    out_dir = os.path.join(base, "Mut")
    if os.path.isdir(out_dir):
        shutil.rmtree(out_dir)
    with open(os.path.join(base, "Check.lean"), encoding="utf-8") as f:
        check = f.read()
    mods = []
    for name, theorem, prog, ty, (depth, steps), edits, what in TRANSFER:
        mod = f"Transfer.Mut.{name}"
        write(os.path.join(out_dir, name, "Check.lean"),
              f"-- Erzeugt von fr-model/lean/mutants.py: Prüfung {what}.\n"
              "-- Nicht von Hand ändern.\n" + mutate(check, edits, name, "Check"))
        if theorem == SOUND:
            body = f"""/-- Die geschwächte Prüfung nimmt den Typ an. -/
theorem accepted : check {prog} [] {depth} {steps} ({ty}) = .yes := by decide

/-- `transfer_sound` gilt für sie nicht: Der Typ ist nicht übertragbar (`{prog}_fact`). -/
theorem notSound : ¬ ∀ (P : Program) (Γ : List Param) (L n : Nat) (t : Ty Name), check P Γ L n t = .yes →
    ∀ σ : Name → CTy, Fills P Γ σ → Transferable P (t.subst σ) :=
  fun h => {prog}_fact (h _ _ _ _ _ accepted (fun _ => alien) (fun _ hp => absurd hp List.not_mem_nil))
"""
        else:
            few = "".join(f"  | {k} => fun h => Out.noConfusion (show Out.open = .yes from h)\n" for k in range(steps))
            body = f"""/-- Die geschwächte Prüfung nimmt den Typ mit keinen Grenzen an. -/
theorem rejected (L : Nat) : ∀ n, check {prog} [] L n ({ty}) ≠ .yes
{few}  | _ + {steps} => fun h => Out.noConfusion (show Out.no = .yes from h)

/-- `transfer_complete` gilt für sie nicht: Der Typ ist übertragbar (`{prog}_fact`), wächst nicht, und
jede Klasse unter ihm ist festgelegt (`{prog}_tame`). -/
theorem notComplete : ¬ ∀ (P : Program) (t : CTy), (∀ d ∈ P, d.scoped = true) → Bounded P t → Determined P t →
    Transferable P t → ∃ L n, check P [] L n t.lift = .yes := by
  intro h
  obtain ⟨L, n, h⟩ := h _ _ {prog}_tame.1 {prog}_tame.2.1 {prog}_tame.2.2 {prog}_fact
  exact rejected L n h
"""
        write(os.path.join(out_dir, name, "Gegenprobe.lean"), f"""-- Erzeugt von fr-model/lean/mutants.py. Nicht von Hand ändern.
import {mod}.Check
import Transfer.Facts

/-!
# Gegenprobe: Prüfung {what}

Kalkül, Abschnitt 11.5: `{theorem}` gilt dann nicht. Das Programm ist `{prog}` aus
`Transfer/Programs.lean`.
-/

namespace Transfer.Programs

{body}
end Transfer.Programs
""")
        mods.append(f"{mod}.Gegenprobe")
    return mods


def generate():
    base = os.path.join(HERE, "FCres")
    out_dir = os.path.join(base, "Mut")
    if os.path.isdir(out_dir):
        shutil.rmtree(out_dir)
    srcs = {
        "Typing": os.path.join(base, "Typing.lean"),
        "Check": os.path.join(base, "Check.lean"),
        "CheckSound": os.path.join(base, "Proof", "CheckSound.lean"),
    }
    texts = {k: open(v, encoding="utf-8").read() for k, v in srcs.items()}
    names = gen_proved(base, out_dir, texts) + gen_semantic(base, out_dir)
    for name, prog, edits, what in MUTANTS:
        ns = f"FCres.Mut.{name}"
        for src, text in texts.items():
            t = mutate(text, edits.get(src, []), name, src)
            t = t.replace("import FCres.Typing\n", f"import {ns}.Typing\n")
            t = t.replace("import FCres.Check\n", f"import {ns}.Check\n")
            t = (f"-- Erzeugt von fr-model/lean/mutants.py: Gegenprobe ohne {what}.\n"
                 "-- Nicht von Hand ändern.\n" + t)
            write(os.path.join(out_dir, name, src + ".lean"), t)
        term = prog_term("rejected", prog)
        g = f"""-- Erzeugt von fr-model/lean/mutants.py. Nicht von Hand ändern.
import {ns}.CheckSound
import FCres.Semantics

/-!
# Gegenprobe: ohne {what}

Kalkül, Abschnitt 10.3: Ohne diese Regel ist das unsichere Programm
`fr-model/tests/rejected/{prog}.fr` wohlgetypt, und seine Auswertung bleibt stecken. Satz 5.1
gilt dann nicht mehr; die Regel wird also gebraucht.
-/

namespace FCres.Mut.{name}

/-- `{prog}.fr` -/
def prog : Program :=
{term}

/-- Der geschwächte Prüfer nimmt das Programm an. -/
theorem accepted : check prog = .ok () := by rfl

/-- Nach der geschwächten Relation ist es wohlgetypt. -/
theorem wellTyped : WellTyped prog := check_sound accepted

/-- Die Auswertung bleibt stecken. -/
theorem stuckRun : ∃ w, run prog {FUEL} = .stuck w := ⟨_, rfl⟩

/-- Satz 5.1 gilt für die geschwächte Relation nicht. -/
theorem notSafe : ¬ ∀ P, WellTyped P → ∀ n w, run P n ≠ .stuck w := by
  intro h
  obtain ⟨w, hw⟩ := stuckRun
  exact h prog wellTyped _ w hw

end FCres.Mut.{name}
"""
        write(os.path.join(out_dir, name, "Gegenprobe.lean"), g)
        names.append(name)
    return [f"FCres.Mut.{name}.Gegenprobe" for name in names] + gen_transfer()


def build(mods):
    env = dict(os.environ)
    elan = os.path.join(os.path.expanduser("~"), ".elan", "bin")
    env["PATH"] = elan + os.pathsep + env.get("PATH", "")
    bad = 0
    for mod in mods:
        lake = shutil.which("lake", path=env["PATH"]) or "lake"
        r = subprocess.run([lake, "build", mod], cwd=HERE, env=env, capture_output=True,
                           text=True, encoding="utf-8", errors="replace")
        ok = r.returncode == 0
        print(f"  {'ok   ' if ok else 'FAIL '} {mod.removesuffix('.Gegenprobe')}")
        if not ok:
            bad += 1
            print("\n".join(l for l in r.stdout.splitlines() if "error" in l)[:4000])
    print(f"Result: {len(mods) - bad}/{len(mods)} Gegenproben bewiesen")
    return bad


if __name__ == "__main__":
    ns = generate()
    print(f"{len(ns)} Kopien in fr-model/lean/FCres/Mut/ und fr-model/lean/Transfer/Mut/")
    if "--build" in sys.argv:
        sys.exit(1 if build(ns) else 0)
