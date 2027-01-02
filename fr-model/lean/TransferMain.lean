import Transfer.Json

/-!
# `transfer-lean`: Urteile über Übertragbarkeit (R-16.7)

```
transfer-lean DATEI.jsonl [N]    je Zeile ein Programm mit Fragen; je Frage ein Urteil
```

Die Urteile stehen in einer Zeile, durch Leerzeichen getrennt: `accepted`, `refuted`, `rejected`
oder `open` (`Transfer/Judge.lean`). Ein `+` dahinter heißt, dass der Typ die Voraussetzungen von
`transfer_complete` erfüllt (`exact`). `N` ist die Zahl der Typen, die eine Suche höchstens besucht.
-/

open Transfer

def word : Answer → String
  | .accepted => "accepted"
  | .refuted => "refuted"
  | .rejected => "rejected"
  | .open => "open"

def main (args : List String) : IO UInt32 := do
  match args with
  | f :: r =>
    let n := (r.head? >>= String.toNat?).getD 2000
    let out ← IO.getStdout
    for line in (← IO.FS.readFile f).splitOn "\n" do
      if line.all Char.isWhitespace then continue
      match Json.parse line with
      | .ok (P, qs) => out.putStrLn (" ".intercalate (qs.map (fun (Γ, t) => word (judge P Γ n t) ++ if exact P n t then "+" else "")))
      | .error e => out.putStrLn s!"error {e}"
    pure 0
  | _ =>
    IO.eprintln "Aufruf: transfer-lean DATEI.jsonl [N]"
    pure 2
