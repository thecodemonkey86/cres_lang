import Transfer.Types

/-!
# Programme für Beispiele und Gegenproben

Klassentabellen zu Tests aus `conformance/ch16_threads`, auf das gekürzt, was zählt. Die Beispiele
(`Examples.lean`) und die Gegenproben (`Mut/`, erzeugt von `mutants.py`) benutzen dieselben Terme.
-/

namespace Transfer.Programs

variable {V : Type}

def i32 (q : Bool := false) : Ty V := .con q (.prim "i32") []
def cls (n : Name) (ts : List (Ty V) := []) (q : Bool := false) : Ty V := .con q (.cls n) ts
def vec (t : Ty V) (q : Bool := false) : Ty V := .con q .vec [t]
def shared (t : Ty V) (q : Bool := false) : Ty V := .con q .shared [t]
def var (u : Name) (q : Bool := false) : Ty Name := .leaf q u

def box : Decl := { name := "Box", fields := [i32] }
/-- Ein Feld `shared Box? box;`: Wer es hat, darf nicht hinüber. -/
def held : Ty Name := shared (cls "Box") true

/-- `n47_nullable_argument_base` (CRES-065): `Child<i32?>` ist ein `Base<i32?>` wie `Child<i32>`, und
nur ihr Feld kann ein `Hidden` halten. -/
def nullable : Program := [box,
  { name := "Plain", params := [{ name := "T" }], fields := [var "T" true] },
  { name := "Hidden", supers := [cls "Plain" [i32 true]], fields := [held] },
  { name := "Base", params := [{ name := "T" }], fields := [var "T" true] },
  { name := "Child", params := [{ name := "U" }], supers := [cls "Base" [var "U" true]],
    fields := [cls "Plain" [var "U"] true] }]

/-- `a14_transferable_excluded_by_bound` (CRES-052): `WithNeed` verlangt für `U` den Mixin `Need`
und ist deshalb nie ein `Base<i32>`. -/
def bounded : Program := [box,
  { name := "Need", kind := .mixin },
  { name := "Yes", supers := [cls "Need"] },
  { name := "Base", params := [{ name := "T" }], fields := [var "T" true] },
  { name := "WithNeed", params := [{ name := "U", bounds := [.ty (cls "Need")] }], supers := [cls "Base" [var "U"]],
    fields := [held] }]

/-- Nach `n43_growing_type_with_shared_part`: Die Typargumente von `Node` wachsen, und erst das
dritte `Node` hat eine Unterklasse mit `shared`. -/
def growing : Program := [box,
  { name := "Node", params := [{ name := "T" }], fields := [var "T" true, cls "Node" [vec (var "T")] true] },
  { name := "Sub", supers := [cls "Node" [vec (vec (vec i32))]], fields := [held] }]

/-- `n39_derived_from_base_with_shared_number`: `Child` ist ein `Base<shared i32>`, aber kein
`Base<i32>`. -/
def number : Program := [box,
  { name := "Base", params := [{ name := "T" }], fields := [var "T" true] },
  { name := "Child", supers := [cls "Base" [shared i32]], fields := [held] }]

/-- `n103_bound_does_not_fix_parameter`: `V` steht nur in der Schranke von `U` und zählt wie im Rumpf,
obwohl `Yes` nur `Of<i32>` importiert (R-16.7/g). -/
def pinned : Program := [box,
  { name := "Of", kind := .mixin, params := [{ name := "A" }] },
  { name := "Yes", supers := [cls "Of" [i32]] },
  { name := "Base", params := [{ name := "T" }], fields := [var "T" true] },
  { name := "Child", params := [{ name := "U", bounds := [.ty (cls "Of" [var "V"])] }, { name := "V" }],
    supers := [cls "Base" [var "U"]], fields := [var "V" true] }]

/-- Ein Typ-Parameter mit einer Schranke, die auch eine Klasse erfüllt, die nicht zum Programm gehört. -/
def foreign : Program := [box,
  { name := "Base" },
  { name := "Child", params := [{ name := "V", bounds := [.ty (cls "Equatable" [i32])] }], supers := [cls "Base"],
    fields := [var "V" true] }]

/-- Die Einschränkungen von `V` erfüllt heute nur `i32` (F-164). -/
def narrow : Program := [box,
  { name := "Base" },
  { name := "Child", params := [{ name := "V", bounds := [.copyable, .ty (cls "Equatable" [i32])] }],
    supers := [cls "Base"], fields := [var "V" true] }]

/-- `n104_growing_arguments_without_use`: Kein Feld benutzt den Rest des wachsenden Typs (R-16.7/k). -/
def tail : Program := [box, { name := "Node", params := [{ name := "T" }], fields := [cls "Node" [vec (var "T")] true] }]

/-- `n115_head_names_the_type_of_a_parameter`: In `Kid` ist `T` der Typ `shared Box` (R-16.7/o, F-56). -/
def settled : Program := [box,
  { name := "Two", params := [{ name := "A" }, { name := "B" }] },
  { name := "Kid", params := [{ name := "U" }], supers := [cls "Two" [var "U", shared (cls "Box")]],
    fields := [var "U" true] }]

/-- Dasselbe für den offenen Typ-Parameter einer Klasse: `WKid` zählt für `Wrap<V>`, und dort ist `V`
der Typ `shared Box`. -/
def opened : Program := [box,
  { name := "Wrap", params := [{ name := "A" }] },
  { name := "WKid", supers := [cls "Wrap" [shared (cls "Box")]], fields := [held] },
  { name := "Base" },
  { name := "Low", params := [{ name := "V", bounds := [.transferable] }], supers := [cls "Base"],
    fields := [cls "Wrap" [var "V"] true] }]

/-- Das Programm aus F-55. -/
def paradox : Program := [box,
  { name := "Base", params := [{ name := "T" }] },
  { name := "Child", params := [{ name := "U", bounds := [.transferable] }], supers := [cls "Base" [var "U"]],
    fields := [held] },
  { name := "Item", fields := [cls "Base" [cls "Item"] true] }]

end Transfer.Programs
