# Umbenennung von R++ in Cres

[English](Cres%20Renaming.md)

Stand: 28.11.2026, Entwurf 0.3. Dieser Plan beschreibt, wie die Sprache R++ den Namen **Cres** bekommt. Die Umbenennung ist als Meilenstein M16 beschlossen (Implementierungsplan, Abschnitte 5 und 6); die Entscheidung steht in den Designentscheidungen, Abschnitt 28. Die offenen Fragen sind am 28.11.2026 entschieden (Abschnitt 7).

**Umgesetzt am 28.11.2026, in einem Durchgang statt in drei Stufen.** Die Rust-Referenz `cresc` hängt nicht vom Startpunkt ab: Sie führt den umbenannten Compiler `crescc` aus dem Quelltext aus und erzeugt so den neuen Startpunkt `crescc.c`, wie der Workflow `bootstrap.yml`. Die Stufen 1 und 3 waren deshalb unnötig. Die Umbenennung besteht aus zwei Commits: Der erste benennt nur Dateien um (Inhalte Byte für Byte unverändert), der zweite ändert die Inhalte, die Laufzeit und den Startpunkt zusammen. Der zweite Commit baut und bootstrappt ohne Rust. Alte Namen weiter unten beschreiben den Stand vor der Umbenennung.

## 1. Warum

- „R++“ ist mehrfach vergeben: die regelbasierte C++-Erweiterung von Bell Labs und eine kommerzielle Oberfläche für die Statistiksprache R.
- Der Name weckt die falsche Erwartung, es gehe um eine Erweiterung von R.
- „++“ macht Suche, Paketnamen und URLs schwierig. Schon heute heißt fast alles „rpp“.
- Die Endung `.rpp` gehört zu Projektdateien der Musiksoftware REAPER.

**Cres** steht für *Corrosion-Resistant Steel*. Das ist eine Anspielung auf Rust: Ownership und Borrowing gibt es auch hier, nur ohne Lifetime-Annotationen. Das C steht für die Syntax der C-Familie. Eine Websuche am 28.11.2026 hat keine Sprache namens Cres und keine Dateiendung `.cres` gefunden. Am ähnlichsten sind kleine Hobbysprachen namens „Ceres“.

## 2. Namensschema

Entschieden am 28.11.2026 (Abschnitt 7).

| Bisher | Neu | Umfang heute |
|---|---|---|
| Sprache „R++“ | „Cres“, ausgesprochen „Kress“ | 641 Zeilen in 97 Dateien |
| Dateiendung `.rpp` | `.cres` | 798 Dateien |
| Manifest `rpp.yaml`, Sperrdatei `rpp.lock` | `cres.yaml`, `cres.lock` | 90 Manifeste, 6 Sperrdateien |
| Standardbibliothek `rpp.*` (`rppc/std/rpp/`) | `cres.*` (`…/std/cres/`) | 1961 Zeilen in 309 Dateien |
| Referenzimplementierung `rppc` (Rust) | `cresc` | 547 Zeilen in 81 Dateien |
| Selbst übersetzender Compiler `rppcc` | `crescc` | 334 Zeilen in 37 Dateien |
| Ordner `rppc/`, `rpp-compiler/`, `rpp-grammar/` | `cresc/`, `cres-compiler/`, `cres-grammar/` | |
| Crates `rpp-syntax`, `rpp-sema`, `rpp-interp` | `cres-syntax`, `cres-sema`, `cres-interp` | |
| Grammatik `RPP.g4` | `Cres.g4`; `gen/` neu erzeugen | |
| Umgebungsvariablen `RPP_HOME`, `RPP_CC`, `RPP_REGISTRY`, `RPP_LIB`, `RPP_PROFILE`, `RPP_MAINTHREAD`, Makros `RPP_NATCHECK`, `RPP_NOFREE`, `RPP_SSE` usw. | `CRES_…` | 103 Zeilen in 20 Dateien |
| C-Laufzeit `rpp_rt.c/.h`, `rpp_unicode*.h`, Symbole `rpp_*` | `cres_rt.c/.h`, `cres_unicode*.h`, `cres_*` | |
| C-Testbibliothek `rpptest.c` | `crestest.c` | |
| FR++ (`fr-model/frpp`, `to_rpp.py`) | FCres (`fr-model/fcres`, `to_cres.py`) | 39 Zeilen in 11 Dateien |
| Dokumente `R++ *.md`, `R++ *.de.md` | `Cres *.md`, `Cres *.de.md`; Links mit `R%2B%2B` anpassen | 34 Dateien |
| GitHub-Repository `rpp_lang` | `cres_lang` | GitHub leitet alte Adressen weiter |

**Bleibt unverändert:**

- Die Kennungen der Regeln und Vorschläge (`R-5.10`, `V-13.60`). „R“ steht für Regel. Würden sie geändert, wären alle Verweise in Commits, Tests und Diagnosen ungültig.
- Die Git-Historie und frühere Commit-Nachrichten.
- Der Satz „früher R++“ in README und Designentscheidungen, damit alte Verweise auffindbar bleiben.

## 3. Das Problem beim Bootstrap

Der eingecheckte Startpunkt `rpp-compiler/bootstrap/rppcc.c` ist ein übersetzter Compiler mit dem alten Stand. Er hat die alten Namen fest eingebaut:

- Er liest nur `*.rpp` und `rpp.yaml` (`Project.rpp`, `main.rpp`, `Registry.rpp`).
- Er nennt die Standardbibliothek `rpp` und reserviert diesen Namen (R-11.17, `Project.rpp:394`).
- Der erzeugte C-Code ruft die Laufzeit über die Namen `rpp_*` auf, und `rppcc.c` wird gegen `runtime/` übersetzt.

Benennt man alles in einem Schritt um, kann der alte Startpunkt den neuen Quelltext nicht mehr lesen. Dann ist der Bootstrap ohne Rust unterbrochen. Deshalb läuft die Umbenennung in drei Stufen, und nach jeder Stufe gibt es einen gültigen Startpunkt.

## 4. Ablauf

### Stufe 1: Übergang, beide Namen erlaubt

1. `rppc` und `rppcc` akzeptieren zusätzlich `.cres`, `cres.yaml` und `cres.lock`. Sind in einem Ordner `rpp.yaml` und `cres.yaml` beide vorhanden, ist das ein Fehler.
2. Der Name der Standardbibliothek wird an einer Stelle festgelegt (Rust: `project.rs`, R++: `Project.rpp`). `cres` und `cres.*` werden zusätzlich reserviert. Die Bibliothek selbst heißt in dieser Stufe noch `rpp`.
3. Startpunkt neu erzeugen. Der Fixpunkt muss halten, alle Tests und Vergleiche müssen unverändert bestehen.
4. Commit: „Umbenennung Stufe 1: Cres-Namen zusätzlich erlaubt“.

### Stufe 2: Umbenennung

Jede Datei wird mit `git mv` umbenannt. Damit die Historie den Dateien folgt, kommen Umbenennungen und Inhaltsänderungen in getrennte Commits (Git erkennt eine Umbenennung nur bei genügend ähnlichem Inhalt).

1. **Commit 2a, nur Umbenennungen:** Ordner, `*.rpp` → `*.cres`, `rpp.yaml` → `cres.yaml`, `rpp.lock` → `cres.lock`, Dokumente, `RPP.g4`, Laufzeitdateien, FR++-Modul. Dieser Stand baut nicht. Das ist in Ordnung, solange 2b direkt folgt und beide zusammen gepusht werden.
2. **Commit 2b, Inhalte:**
   - `package rpp.…` und `using rpp.…` → `cres.…` in Standardbibliothek, Compiler und Tests. Den Namen der Standardbibliothek auf `cres` umstellen.
   - Erwartete Ausgaben und Diagnosen in den Konformitätstests, die einen Paketnamen oder „R++“ enthalten.
   - `Cargo.toml` und `Cargo.lock` (Crate-Namen, Name der Binärdatei), `cres.yaml` des Compilers, Skripte (`check.py`, `compare.py`, `compare_c.py`, `run_tests.py`, `bootstrap.cmd`, `bootstrap.sh`, `enter-msvc.ps1`), Workflows `ci.yml` und `bootstrap.yml`, `.gitattributes` (Pfad des Startpunkts).
   - Umgebungsvariablen und Makros `RPP_*` → `CRES_*`.
   - Grammatik: Name in `Cres.g4`, `gen/` neu erzeugen; `run_tests.py` liest künftig `Cres *.md`.
   - Dokumente: Text, Titel und Links. Im README einen Abschnitt zum Namen ergänzen, mit Aussprache und Herkunft.
   - Sperrdateien neu erzeugen. Die Prüfsummen ändern sich, weil Dateinamen und Inhalte der Testbibliotheken sich ändern.
3. **Laufzeit und Startpunkt in einem Commit (2c):** Erst den Compiler aus Stufe 1 als fertiges Programm bauen und beiseitelegen. Dann `CGen` auf `cres_*` umstellen und die Laufzeit umbenennen. Mit dem beiseitegelegten Compiler den neuen Quelltext nach C übersetzen und gegen die neue Laufzeit bauen. Aus diesem Compiler den neuen Startpunkt `cres-compiler/bootstrap/crescc.c` erzeugen. Der Fixpunkt muss halten.
4. Volle Prüfung wie bei jedem Meilenstein (Abschnitt 5).

### Stufe 3: Aufräumen

1. Die Übergangsregeln aus Stufe 1 entfernen. `.rpp` und `rpp.yaml` werden nicht mehr gelesen, `rpp` ist kein reservierter Name mehr. Es gibt keine fremden Nutzer, also braucht es keine Übergangsfrist mit Warnung.
2. Startpunkt neu erzeugen, Fixpunkt prüfen.
3. `git grep -niE 'r\+\+|rpp'` darf nur noch die gewollten Stellen finden: den Hinweis „früher R++“, die Historie im Implementierungsplan und Wörter, in denen „rpp“ nur zufällig vorkommt.
4. GitHub-Repository umbenennen (nur durch dich) und die Adresse im README anpassen.
5. Die Arbeitsnotizen außerhalb des Repos auf die neuen Pfade umstellen.

## 5. Fertig, wenn

- Alle Konformitätstests bestehen mit `cresc test` und `crescc test` in beiden Modi, unter Windows (MSVC) und Linux (gcc).
- `compare.py` und `compare_c.py` zeigen keine Abweichung. Die Zahl der Vergleiche ist dieselbe wie vor der Umbenennung (M15: 473 Konformitätstests, 504 Vergleiche im C-Abgleich).
- Fixpunkt und `--check-seed` halten unter Windows und Linux, auch im Workflow `bootstrap.yml`.
- Grammatik-, Syntax- und Abdeckungstests ohne Fehler, mit derselben Abdeckung (349 von 362 Regeln).
- `diagnose` von `crescc` bleibt schneller als `cresc` (Kriterium M7).
- Der CI-Lauf unter Ubuntu und Windows ist grün.
- Die Suche aus Stufe 3 findet keine vergessenen Stellen.

## 6. Risiken

- **Zufällige Treffer beim Ersetzen:** „rpp“ kommt auch in anderen Wörtern vor, und „R++“ steht in Zeichenkettenliteralen von Tests. Ersetzungen deshalb mit Wortgrenzen und gezielt je Muster vornehmen, nicht pauschal. Danach prüfen die Tests.
- **Zeilenenden:** Fast alle Dateien haben CRLF, der Startpunkt ist byteweise eingecheckt (`-text`). Die Ersetzungsskripte dürfen die Zeilenenden nicht umwandeln.
- **Prüfsummen in den Sperrdateien:** Wer sie vergisst, bekommt Fehler nach R-11.29. Deshalb gehört „lock neu erzeugen“ ausdrücklich zu Stufe 2b.
- **Größe des Diffs:** Durch die Trennung in 2a (nur Umbenennungen) und 2b/2c (Inhalte) bleiben die Inhaltsänderungen überschaubar.

## 7. Entscheidungen (28.11.2026)

1. **Schreibweise:** „Cres“ für die Sprache, klein für Werkzeuge, Dateien und Pakete (`cresc`, `.cres`, `cres.io`). Ausgesprochen „Kress“.
2. **Werkzeugnamen:** `cresc` für die Rust-Referenz und `crescc` für den selbst übersetzenden Compiler. Das überträgt das bisherige Schema direkt, sodass Dokumente, Skripte und Gewohnheiten gleich bleiben. Die Verwechslungsgefahr ist dieselbe wie bei `rppc` und `rppcc`.
3. **FR++** heißt künftig **FCres** (Featherweight Cres), das Python-Modul `fr-model/fcres`.
4. **Regelkennungen** `R-…` und `V-…` bleiben. „R“ steht für Regel.
5. **Repository:** `cres-lang`, nach dem üblichen Muster wie `rust-lang`. Umbenannt wurde es dann in `cres_lang`, mit Unterstrich wie zuvor `rpp_lang`; dabei bleibt es.
6. **Alte Namen** werden in Stufe 3 ganz entfernt, ohne Übergangsfrist.
7. **Zeitpunkt:** direkt als M16, vor weiteren Funktionen.
