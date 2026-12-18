import FCres.Json
import FCres.Check
import FCres.Semantics

/-!
# `fcres-lean`: Typprüfung und Auswertung von FCres-Programmen

```
fcres-lean check DATEI.json        angenommen, oder Regel und Zeile
fcres-lean run DATEI.json [FUEL]   Auswertung ohne Typprüfung
fcres-lean batch DATEI.jsonl [FUEL] je Zeile ein Programm: Urteil und Auswertung
```

Die Ausgabe einer Auswertung ist `output n₁ n₂ …`, `BorrowError`, `stuck: Grund` oder `oof`.
-/

open FCres

def verdict (P : Program) : String :=
  match check P with
  | .ok () => "accepted"
  | .error e => s!"rejected {e.rule} {e.ln}: {e.msg}"

def outcome (P : Program) (fuel : Nat) : String :=
  match run P fuel with
  | .ok s => "output" ++ String.join (s.out.toList.map (fun k => " " ++ toString k))
  | .bErr => "BorrowError"
  | .stuck w => s!"stuck: {w}"
  | .oof => "oof"

def defaultFuel : Nat := 100000

def load (path : String) : IO Program := do
  match Json.parse (← IO.FS.readFile path) with
  | .ok P => pure P
  | .error e => throw (IO.userError s!"{path}: {e}")

def main (args : List String) : IO UInt32 := do
  let fuelOf : List String → Nat := fun r => (r.head? >>= String.toNat?).getD defaultFuel
  match args with
  | ["check", f] => IO.println (verdict (← load f)); pure 0
  | "run" :: f :: r => IO.println (outcome (← load f) (fuelOf r)); pure 0
  | "batch" :: f :: r =>
    let fuel := fuelOf r
    let out ← IO.getStdout
    for line in (← IO.FS.readFile f).splitOn "\n" do
      if line.all Char.isWhitespace then continue
      match Json.parse line with
      | .ok P => out.putStrLn s!"{verdict P}\t{outcome P fuel}"
      | .error e => out.putStrLn s!"error {e}\t-"
      out.flush
    pure 0
  | _ =>
    IO.eprintln "Aufruf: fcres-lean check|run|batch DATEI [FUEL]"
    pure 2
