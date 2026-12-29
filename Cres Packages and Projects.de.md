# Cres Pakete und Projekte (Kapitel 11)

[English](Cres%20Packages%20and%20Projects.md)

Dieses Dokument ist Kapitel 11 der Sprachspezifikation; alle Kapitel zeigt das „Cres Spezifikationsgerüst“. Es legt fest, wie Quelldateien und Pakete aufgebaut sind, was über Paket- und Projektgrenzen sichtbar ist, was in der Projektdatei `cres.yaml` steht, wie Abhängigkeiten und das Verzeichnis der Bibliotheken arbeiten und wie bedingt kompiliert wird. Die lexikalische Form der Direktiven steht im Gerüst (Kapitel 2), die Sichtbarkeit innerhalb von Klassen in Kapitel 7.

Alle Festlegungen sind entschieden (siehe „Cres Designentscheidungen“, Abschnitte 13, 13a, 13b und 25). Jede normative Regel trägt eine Nummer `R-11.n`. Die Konformitätstests liegen in `conformance/ch11_projects/`.

## 1. Quelldateien und Pakete

**R-11.1 (Quelldateien).** Eine Quelldatei hat die Endung `.cres` und ist in UTF-8 kodiert; eine BOM (U+FEFF) am Anfang wird überlesen (ergänzt am 24.12.2026). Sie beginnt mit einer optionalen `package`-Zeile, gefolgt von `using`-Zeilen und Typdeklarationen (Klassen, Mixins, Enums, `extern`-Klassen und Handle-Typen, Kapitel 15) sowie höchstens einer `main`-Funktion. Headerdateien gibt es nicht.

**R-11.2 (Paket und Verzeichnis).** Eine Datei im Verzeichnis `a/b` relativ zu einem Quellordner beginnt mit `package a.b;`. Eine Datei direkt im Quellordner hat keine `package`-Zeile und gehört zum **Wurzelpaket** des Projekts. Bibliotheken haben kein Wurzelpaket (R-11.18). Ein Unterordner mit einer eigenen `cres.yaml` ist ein anderes Projekt; seine Dateien gehören nicht zu diesem (ergänzt am 24.12.2026).

**R-11.3 (Paketnamen).** Paketnamen bestehen aus Bezeichnern, getrennt durch `.`; kein Teil darf ein Schlüsselwort sein (`package my.package;` ist ein Fehler).

**R-11.4 (Typen in Dateien).** Eine Datei darf beliebig viele Typen enthalten, und ihr Name ist frei; nur das Verzeichnis muss zum Paket passen. Innerhalb eines Pakets sind Typnamen eindeutig, auch über Dateien hinweg.

**R-11.5 (Zyklen).** Pakete eines Projekts dürfen sich gegenseitig verwenden, auch im Kreis. Der Compiler liest alle Dateien eines Projekts, bevor er Namen auflöst; die Reihenfolge der Dateien spielt keine Rolle.

## 2. Namen und using

**R-11.6 (Vollständige Namen).** Jeder Typ hat einen vollständigen Namen aus Paket und Typname (`cres.collections.Map`). Ein vollständiger Name darf überall stehen, wo ein Typ erwartet wird.

**R-11.7 (using).** `using a.b.C;` macht den Typ `C` aus dem Paket `a.b` in der Datei unter dem Namen `C` verfügbar. `using X = a.b.C;` macht ihn unter dem Namen `X` verfügbar. `using` nennt immer einen Typ, nie ein ganzes Paket; Platzhalter wie `using a.b.*;` gibt es nicht. Ein `using` auf einen nicht vorhandenen oder nicht sichtbaren Typ ist ein Fehler. `using` gilt nur in der Datei, in der es steht.

**R-11.8 (Namensauflösung).** Ein einfacher Name wird in dieser Reihenfolge gesucht; der erste Treffer gilt (Stufe 7 ergänzt am 24.12.2026):
1. lokale Variablen und Parameter,
2. Member der Klasse und ihrer Basisklassen, einschließlich importierter Mixin-Methoden,
3. Typ-Parameter,
4. Typen des eigenen Pakets,
5. Namen aus `using`-Zeilen der Datei,
6. Typen aus `cres.core` (Kapitel 13, V-13.1),
7. in einem Aufruf die eingebauten Funktionen `print` (R-13.21), `assert` (R-6.10), `fail` (R-9.19), `same` (R-4.24), `replace` und `take` (Kapitel 5, V-3).

Passen auf derselben Stufe 5 zwei Namen (zwei `using`-Zeilen mit demselben Namen), ist das ein Fehler, sobald der Name verwendet wird; nennen beide denselben Typ, ist die zweite Zeile überflüssig, aber erlaubt (ergänzt am 24.12.2026). Ein `using`-Alias, der einen Typ des eigenen Pakets verdeckt, ist ein Fehler. Eine lokale Variable oder ein Member mit dem Namen einer eingebauten Funktion verdeckt sie ganz, auch mit anderer Signatur: In einer Klasse mit einer Methode `void print(i64 n)` ist `print("x")` ein Fehler (R-4.22).

## 3. Sichtbarkeit über Projektgrenzen

**R-11.9 (Innerhalb eines Projekts).** Jeder Typ ist im ganzen eigenen Projekt sichtbar, in allen Paketen. Ein „paketprivat“ gibt es nicht; innerhalb von Klassen gelten die Sichtbarkeits-Labels (Kapitel 7, R-7.2).

**R-11.10 (export).** `export` vor `class`, `mixin` oder `enum`, auch vor einer `extern`-Klasse oder einem Handle-Typ (Kapitel 15), macht einen Typ in anderen Projekten nutzbar. Dort sichtbar sind seine `public`-Member und, für Unterklassen, seine `protected`-Member. Member werden nicht einzeln exportiert.

**R-11.11 (Vollständige Schnittstelle).** Die Signaturen der in anderen Projekten sichtbaren Member eines exportierten Typs (Feldtypen, Parameter- und Rückgabetypen, Basisklasse, importierte Mixins, Constraints) verwenden nur exportierte Typen, Typen aus `cres.*` und eingebaute Typen; sonst ist das ein Fehler.

**R-11.12 (Nur direkte Abhängigkeiten).** Ein Projekt kann nur Typen aus Bibliotheken verwenden, die in seiner `cres.yaml` stehen. Typen aus den Abhängigkeiten einer Bibliothek sind nur nutzbar, wenn das Projekt diese selbst einträgt. Die Bibliotheken unter `cres` sind ohne Eintrag verfügbar (V-13.1).

## 4. Die Projektdatei cres.yaml

**R-11.13 (Ort und Einträge).** Jedes Projekt hat im Projektverzeichnis eine Datei `cres.yaml` mit diesen Einträgen:

| Eintrag | Pflicht | Bedeutung |
|---|---|---|
| `name` | ja | Name des Projekts; bei Bibliotheken im Verzeichnis `besitzer.name` (R-11.17) |
| `version` | ja | Version nach Semantic Versioning (`1.2.0`) |
| `type` | ja | `executable` oder `library` |
| `main` | bei `executable` | Datei mit `main`, relativ zum Projektverzeichnis |
| `sources` | ja | Liste der Quellordner |
| `dependencies` | nein | Liste von Abhängigkeiten (R-11.15) |
| `registry` | nein | das Verzeichnis der Bibliotheken: ein Ordner im Dateisystem relativ zum Projektverzeichnis (R-11.26) oder eine Adresse (R-11.32) |
| `symbols` | nein | eigene Symbole für die bedingte Kompilierung, je Modus: `debug: [ … ]`, `release: [ … ]` |
| `native` | nein | `true`, wenn das Projekt `extern`-Klassen und Handle-Typen deklarieren darf (R-15.13); Standard `false` |
| `nativePaths` | nein | Liste von Ordnern relativ zum Projektverzeichnis, in denen C-Bibliotheken zuerst gesucht werden (R-15.4) |
| `nativeLibraries` | nein | Liste von C-Bibliotheken des Projekts: Quellen in C oder C++, die der Compiler mitbaut, andere Dateinamen oder optionale Bibliotheken (R-15.19); nur mit `native: true` |

Unbekannte Einträge sind ein Fehler, ebenso ein Eintrag, dessen Wert eine andere Form hat als hier beschrieben. Fehlt die Datei oder ist sie kein Text in UTF-8, ist auch das ein Fehler, bei einer Abhängigkeit an ihrem Eintrag (R-11.15). Die Ordner aus `sources` sind verschieden, und keiner enthält einen anderen (ergänzt am 24.12.2026).

Pfade in der Datei gelten relativ zum Projektverzeichnis; auch ein absoluter Pfad ist erlaubt. Der Trenner ist `/`. Nennen zwei Pfade denselben Ordner, ist es dasselbe Projekt; unter Windows zählen Groß- und Kleinschreibung dabei nicht (ergänzt am 24.12.2026).

Die Datei verwendet nur die Formen von YAML, die für diese Einträge nötig sind. Jede andere ist ein Fehler in ihrer Zeile und wird nicht anders gelesen als von einem YAML-Leser (festgelegt am 24.12.2026):
- Die Datei ist UTF-8; eine Bytereihenfolge-Marke am Anfang wird überlesen. Eingerückt wird mit Leerzeichen; Tabulatoren stehen höchstens in Kommentaren und zwischen Anführungszeichen.
- Eine Zuordnung hat je Eintrag eine Zeile `schlüssel: wert`; ihre Schlüssel stehen ohne Anführungszeichen in derselben Spalte, und keiner kommt zweimal vor.
- Eine Liste hat je Element eine Zeile `- wert` oder steht als `[a, b]` in einer Zeile. Die Zeilen mit `-` dürfen in der Spalte ihres Schlüssels beginnen. Ein Element kann eine Zuordnung sein: `- name: x`, die weiteren Schlüssel darunter in der Spalte von `name`.
- Ein Wert steht in einer Zeile, ohne Anführungszeichen, in `'…'` oder in `"…"`. In `'…'` steht `''` für ein `'`; in `"…"` stehen `\"` und `\\` für `"` und `\`, andere Folgen mit `\` gibt es nicht. In Anführungszeichen gehört ein Wert, der `: ` oder ` #` enthält, mit `:` endet oder mit einem Zeichen beginnt, das in YAML eine eigene Bedeutung hat.
- Ein Kommentar beginnt mit `#` am Anfang der Zeile oder nach einem Leerzeichen.

Nicht dazu gehören also `{a: b}`, mehrzeilige Werte (`|`, `>`), Anker, Verweise, `!`-Marken und `---`. Dieselben Formen gelten für `cres.lock` (R-11.30).

**R-11.14 (main).** Ein Projekt vom Typ `executable` hat genau eine Funktion `i32 main(string[] args)`, und zwar in der Datei, die `main` nennt. Eine Bibliothek hat keine Funktion `main` und keinen Eintrag `main` (der Eintrag ergänzt am 24.12.2026).

**R-11.15 (Abhängigkeiten).** Eine Abhängigkeit ist entweder lokal oder aus dem Verzeichnis:

```yaml
dependencies:
  - name: mathlib            # lokal
    path: ../mathlib
  - name: acme.json          # aus dem Verzeichnis, Mindestversion
    version: "1.4"
```

Eine Abhängigkeit auf eine Bibliothek, die C-Code mitbringt, braucht zusätzlich `allowNative: true` (R-15.14). Jeder Name steht höchstens einmal in der Liste (ergänzt am 24.12.2026).

**R-11.16 (Zyklenfreiheit).** Der Graph der Abhängigkeiten zwischen Projekten ist zyklenfrei; ein Zyklus ist ein Fehler.

**R-11.17 (Bibliotheksnamen).** Eine Bibliothek im Verzeichnis heißt `besitzer.name`; der Besitzer `cres` ist reserviert, und in keinem Projekt darf ein Paket `cres` heißen oder mit `cres.` beginnen (Pakete ergänzt am 24.12.2026). Eine lokale Bibliothek darf einen beliebigen Namen tragen, der kein Schlüsselwort enthält; vor dem Veröffentlichen braucht sie einen Namen mit Besitzer.

**R-11.18 (Pakete einer Bibliothek).** Alle Pakete einer Bibliothek beginnen mit ihrem Namen (`acme.json.parser`). Ein Paket gehört zu genau einer Bibliothek: Enthalten zwei Bibliotheken eines Programms dasselbe Paket (möglich, wenn der Name der einen mit dem der anderen beginnt, etwa `alpha` und `alpha.tools` mit dem Paket `alpha.tools`), ist das ein Fehler. Das gilt auch für das Programm: Es enthält kein Paket, das zu einer seiner Bibliotheken gehört (ergänzt am 24.12.2026).

## 5. Versionen und Verzeichnis

**R-11.19 (Auflösung).** Für jede Bibliothek wird die höchste Mindestversion gewählt, die irgendwo im Abhängigkeitsgraph verlangt wird (Minimal Version Selection). Jede Bibliothek gibt es pro Programm nur in einer Version. Verlangen Abhängigkeiten verschiedene Hauptversionen derselben Bibliothek, ist das ein Fehler. Eine lokale Bibliothek kommt ebenso nur aus einem Ordner: Nennen zwei Einträge denselben Namen mit verschiedenen Ordnern, ist der zweite der Fehler (ergänzt am 24.12.2026).

**R-11.20 (Sperrdatei).** `cres.lock` im Projektverzeichnis hält für jede Bibliothek die gewählte Version und eine Prüfsumme ihres Inhalts fest. Stimmt die Prüfsumme beim Laden nicht, ist das ein Fehler.

**R-11.21 (Veröffentlichen).** Veröffentlicht wird Quelltext: `cres.yaml`, die Quelldateien und die C-Dateien nach R-15.20. Das Verzeichnis lehnt eine Version ab, wenn sich die exportierte Schnittstelle (R-11.10) gegenüber der Vorversion unverträglich ändert, ohne dass die Hauptversion steigt, oder wenn neue Teile ohne neue Nebenversion hinzukommen. Was dazugehört und was unverträglich ist, legt R-11.31 fest. Veröffentlichte Versionen sind unveränderlich und werden höchstens als zurückgezogen markiert.

**R-11.22 (Zwischenrepräsentation, Ausblick).** Der Compiler übersetzt jede Bibliothek aus ihrem Quelltext; das Verzeichnis liefert nur Quelldateien (R-11.33). Vorgesehen, aber in Version 1 nicht umgesetzt ist, dass das Verzeichnis eine Zwischenrepräsentation je Modus und Betriebssystem vorbaut (die sechs Standardkombinationen), aus der der Compiler auch generische Typen für neue Typargumente erzeugt; bei eigenen Symbolen oder fehlender Variante baut er weiter selbst (als Ausblick gekennzeichnet am 24.12.2026).

## 5a. Das Verzeichnis im Dateisystem

Ein Verzeichnis ist ein Ordner im Dateisystem (Implementierungsplan, Meilenstein M9); ein Server kann ihn im Netz anbieten (Abschnitt 5b). R-11.19 bis R-11.21 gelten dafür unverändert; R-11.26 bis R-11.31 legen fest, was sie offenlassen. Ein zentrales Verzeichnis mit fester Adresse gibt es in Version 1 nicht: Ohne `registry` und `CRES_REGISTRY` ist eine Abhängigkeit mit `version` ein Fehler (R-11.26).

**R-11.26 (Ort und Aufbau).** Welches Verzeichnis gilt, bestimmt das Programm, also das Projekt, das übersetzt wird: der Eintrag `registry` in seiner `cres.yaml` (ein Pfad nach R-11.13), sonst die Umgebungsvariable `CRES_REGISTRY`. Es gilt für alle Abhängigkeiten mit `version`, auch die von Bibliotheken; `registry` in einer Bibliothek bleibt ohne Wirkung. Die Version `v` der Bibliothek `besitzer.name` liegt im Ordner `besitzer.name/v` als Projekt mit `cres.yaml`; `name` und `version` darin müssen dazu passen. Eine Datei `besitzer.name/v.withdrawn` markiert die Version als zurückgezogen. Fehlen das Verzeichnis, die Bibliothek oder die Version, ist das ein Fehler an der Abhängigkeit. Namen, die mit `.` beginnen, gehören nicht zu den Bibliotheken; `publish` benutzt sie vorübergehend (R-11.31, ergänzt am 24.12.2026).

**R-11.27 (Versionen und Namen).** Eine Version hat die Form `MAJOR.MINOR.PATCH` aus Dezimalzahlen ohne führende Nullen mit höchstens neun Ziffern; das gilt für `version` in jeder `cres.yaml`. Eine Mindestversion in `dependencies` darf hintere Teile weglassen: `"1.4"` steht für `1.4.0`, `"1"` für `1.0.0`. Versionen werden Teil für Teil als Zahlen verglichen; die Hauptversion ist der erste Teil. Eine Abhängigkeit mit `version` nennt eine Bibliothek `besitzer.name` aus genau zwei ASCII-Bezeichnern, die keine Schlüsselwörter sind (R-11.17). Groß- und Kleinschreibung zählt; zwei Bibliotheken eines Verzeichnisses unterscheiden sich aber nicht nur darin, weil sie in manchen Dateisystemen denselben Ordner hätten (ergänzt am 24.12.2026). Eine Bibliothek im Verzeichnis hat keine Abhängigkeiten mit `path`.

**R-11.28 (Auswahl).** Zu einer Anforderung (Bibliothek, Mindestversion `m`) gehört die kleinste nicht zurückgezogene Version `≥ m` mit derselben Hauptversion wie `m`. Ausgehend von den Anforderungen des Programms und seiner lokalen Abhängigkeiten werden die Anforderungen jeder so erreichten Version verfolgt, in der Reihenfolge der Einträge (Breitensuche); auch eine Version, die eine höhere überholt, trägt ihre Anforderungen bei. Gewählt wird je Bibliothek die höchste erreichte Version (R-11.19). Nennt eine Anforderung eine andere Hauptversion als die erste Anforderung derselben Bibliothek, ist sie der Fehler. Eine Bibliothek kann nicht zugleich lokal und aus dem Verzeichnis eingebunden sein, und Zyklen sind auch im Verzeichnis ein Fehler (R-11.16). Sichtbar sind die Typen der gewählten Bibliotheken nur über direkte Einträge (R-11.12).

**R-11.29 (Prüfsumme).** Die Prüfsumme einer Bibliothek wird über ihren Ordner gebildet. Für `cres.yaml` und jede Datei mit der Endung `.cres` darunter entsteht eine Zeile: die SHA-256-Prüfsumme des Inhalts als 64 Hexziffern in Kleinbuchstaben, zwei Leerzeichen, der Pfad relativ zum Ordner mit `/` und ein LF. Dabei zählt jedes CR LF im Inhalt als LF; so hängt die Prüfsumme nicht von der Zeilenumwandlung beim Auschecken ab. Die Zeilen werden nach dem Pfad sortiert (Byte-Reihenfolge von UTF-8) und aneinandergehängt. Die Prüfsumme ist `sha256:` gefolgt von der SHA-256-Prüfsumme dieses Texts. Andere Dateien zählen nicht, weil der Compiler sie nicht liest. Hat die `cres.yaml` der Bibliothek den Eintrag `nativeLibraries`, entsteht auch für jede Datei nach R-15.20 eine Zeile: für jede Quelle aus `sources`, jede Datei in und unter einem Ordner, in dem eine Quelle liegt, und jede Datei in und unter den Ordnern aus `include`, `libPaths` und `binPaths`, auch denen der anderen Plattformen; im Projektverzeichnis selbst zählen davon nur C-Quellen und Kopfdateien, und nie zählt, was dort mit einem Punkt beginnt (berichtigt am 24.12.2026). Ordner, die mit einer Umgebungsvariable beginnen (R-15.32), zählen nicht. Diese Dateien werden mit der Bibliothek veröffentlicht (R-11.21). Ohne den Eintrag ändert sich an der Prüfsumme nichts. Die Namen der Dateien sind frei (R-11.4), nur `\`, `:` und Steuerzeichen enthalten sie nicht (ergänzt am 24.12.2026).

**R-11.30 (cres.lock).** Die Sperrdatei liegt neben der `cres.yaml` des Programms:

```yaml
libraries:
  - name: acme.json
    version: 1.4.0
    checksum: sha256:…
```

Der Befehl `lock` (`cresc lock PROJEKT`, `crescc lock PROJEKT`) wählt nach R-11.28, ohne eine vorhandene Sperrdatei zu lesen, und schreibt sie neu, die Einträge nach Namen sortiert; dieselbe Eingabe ergibt dieselbe Datei. Gibt es beim Übersetzen eine `cres.lock`, gehört zu jeder Anforderung die gesperrte Version, auch wenn sie inzwischen zurückgezogen ist (R-11.21); sie muss die Mindestversion erfüllen und dieselbe Hauptversion haben. Fehler sind dann: eine Anforderung ohne Eintrag oder mit einem Eintrag, der sie nicht erfüllt; ein Eintrag, den keine Anforderung nennt; eine Prüfsumme, die nicht zum Ordner passt (R-11.20); eine Sperrdatei, die nicht diese Form hat. Ohne `cres.lock` wird nach R-11.28 gewählt. Sperrdateien von Bibliotheken werden nicht gelesen. Der Eintrag einer Bibliothek mit `native: true` enthält zusätzlich die Zeile `native: true` nach `checksum` (R-15.15).

**R-11.31 (Veröffentlichen und Zurückziehen).** `crescc publish [--registry VERZEICHNIS] PROJEKT` veröffentlicht eine Bibliothek in das angegebene Verzeichnis, sonst in das aus `registry` des Projekts, sonst in das aus `CRES_REGISTRY`. Verlangt sind der Typ `library`, ein Name `besitzer.name`, eine gültige Version, keine Abhängigkeit mit `path` und eine Prüfung ohne Fehler im Debug- und im Releasemodus, jeweils mit den Symbolen des Betriebssystems, auf dem `publish` läuft; für die anderen prüft es nichts (R-11.24). Eine schon vorhandene Version ist ein Fehler. Kopiert werden `cres.yaml`, die Quelldateien, die der Compiler lädt, und die C-Dateien aus R-11.29. `crescc withdraw [--registry VERZEICHNIS] NAME VERSION` legt die Markierung aus R-11.26 an; Name und Version müssen im Verzeichnis stehen. Beide hängen ihr Ereignis an das Protokoll des Ordners an (R-11.34).

Die exportierte Schnittstelle vergleicht `publish` in beiden Modi mit der nächstniedrigeren veröffentlichten Version. Zu ihr gehören je exportiertem Typ (festgelegt am 24.12.2026):
- seine Art, `abstract`, seine Typ-Parameter mit ihren Schranken, seine Basisklasse und seine Mixins;
- seine `public`- und `protected`-Felder, -Methoden und -Konstruktoren mit Typen und Markierungen, aber ohne die Namen der Parameter, auch der parameterlose Konstruktor, den eine Klasse ohne eigenen Konstruktor hat (R-7.5);
- die Varianten eines Enums;
- was eine Unterklasse oder eine Klasse mit dem Mixin selbst mitbringen muss: abstrakte Methoden und Anforderungen (R-7.14, R-7.20) und ein `copy` (R-7.11);
- die Folge der Felder, wenn sich ein Wert außerhalb der Bibliothek zerlegen lässt (R-5.25), und ob er in einen anderen Thread darf (R-16.7). Beides kann auch ein privates Feld oder ein Destruktor ändern.

Unverträglich ist die neue Fassung, wenn davon etwas entfällt oder sich ändert, und wenn zu einem schon vorhandenen Typ etwas hinzukommt, das seine Nutzer erfüllen müssen: eine Variante (jeder `switch` ohne `default`, R-8.24), eine abstrakte Methode, eine Anforderung, ein `copy` oder ein Typ-Parameter. Dann muss die Hauptversion steigen. Kommt nur anderes hinzu, genügt eine neue Nebenversion (R-11.21).

`publish` und `withdraw` ändern ein Verzeichnis nacheinander und im Ganzen: Wer es ändert, legt zuerst den Ordner `.lock` darin an, den es nur einmal geben kann; die anderen warten bis zu 30 Sekunden. Eine Version entsteht vollständig in einem vorläufigen Ordner und wird dann an ihren Platz verschoben; lässt sich danach das Protokoll nicht fortschreiben, wird sie wieder entfernt. So sieht kein Leser eine halbe Version, und jede Version des Verzeichnisses steht im Protokoll. Bleibt `.lock` nach einem Abbruch liegen, nennt die Meldung den Ordner (ergänzt am 24.12.2026).

## 5b. Das Verzeichnis im Netz

Meilenstein M18 macht ein Verzeichnis über HTTP erreichbar (Umsetzungsplan, M18). R-11.26 bis R-11.31 gelten unverändert für den Ordner, den ein Server anbietet; R-11.32 bis R-11.38 regeln, wie ein Compiler ihn liest.

**R-11.32 (Adresse).** `registry` in `cres.yaml` und `CRES_REGISTRY` nehmen außer einem Ordner eine Adresse `https://rechner[:port][/pfad]`. `http://` ist nur für ein Verzeichnis auf diesem Rechner erlaubt (`localhost`, `127.0.0.0/8`, `[::1]`). Benutzerangaben, eine Abfrage, ein Fragment und jedes andere Schema sind Fehler an der Zeile `registry`, auch wenn keine Abhängigkeit das Verzeichnis braucht (bei `CRES_REGISTRY` an der Anforderung). Schema und Rechner gelten ohne Rücksicht auf Groß- und Kleinschreibung; ein `/` am Ende und der Port, der zum Schema gehört, entfallen (ergänzt am 24.12.2026). Eine Adresse ist jeder Wert mit `://` hinter einem Schema aus mindestens zwei Zeichen; alles andere ist ein Ordner. `publish` und `withdraw` arbeiten nur auf einem Ordner; ein Verzeichnis im Netz wird gefüllt, indem man in den Ordner veröffentlicht, den sein Server anbietet.

**R-11.33 (Protokoll).** Ein Verzeichnis im Netz beantwortet `GET` unterhalb von `/v1/` seiner Adresse:

| Pfad | Inhalt |
|---|---|
| `/v1/log` | das Protokoll (R-11.34) |
| `/v1/NAME/versions` | die veröffentlichten Versionen, eine je Zeile, eine zurückgezogene gefolgt von ` withdrawn` |
| `/v1/NAME/VERSION/manifest` | der Text aus R-11.29, dessen SHA-256-Prüfsumme die Prüfsumme der Version ist |
| `/v1/NAME/VERSION/files/PFAD` | eine Datei, die im Manifest steht |

Jeder andere Pfad wird mit 404 beantwortet, eine Anfrage mit einer anderen Methode als `GET` oder `HEAD` mit 405. Ein Compiler liest nur das Protokoll, das Manifest und die Dateien; Weiterleitungen (301, 302, 303, 307, 308 mit `Location`) folgt er höchstens fünfmal und nie von `https` zu `http` (früher durch Verweis auf R-13.90, jetzt Regel H-5 von `creslib.http`, V-13.84). Das Ziel genügt R-11.32: Zu `http` führt eine Weiterleitung nur auf diesen Rechner. Eine andere ist ein Fehler wie eine sechste (R-11.36). In `PFAD` steht jedes Zeichen außer `A`–`Z`, `a`–`z`, `0`–`9`, `-`, `.`, `_`, `~` und `/` als `%XX` je Byte seiner UTF-8-Form (ergänzt am 24.12.2026).

**R-11.34 (Protokoll der Ereignisse).** Das Protokoll ist UTF-8-Text mit einer Zeile je Ereignis, jede mit LF am Ende, aus sechs Feldern mit je einem Leerzeichen dazwischen: eine laufende Nummer ab 1, `publish` oder `withdraw`, die Bibliothek, die Version, die Prüfsumme (R-11.29) und die SHA-256-Prüfsumme der vorigen Zeile samt LF als 64 kleine Hex-Ziffern (64-mal `0` für die erste Zeile). Eine Version wird höchstens einmal veröffentlicht; ein `withdraw` nennt eine veröffentlichte Version mit ihrer Prüfsumme. Das Protokoll wächst nur: jedes neue beginnt mit dem vorigen. `publish` und `withdraw` auf einem Ordner hängen ihre Zeile an dessen Datei `log` an (R-11.31); `registry serve` ergänzt vorher fehlende Zeilen für Versionen, die im Ordner, aber nicht im Protokoll stehen, geordnet nach Bibliothek und Version.

**R-11.35 (Zwischenspeicher).** Ein Compiler hält, was er liest, in einem Zwischenspeicher: dem Ordner in `CRES_CACHE`, sonst unter Windows `%LOCALAPPDATA%\cres\cache`, sonst `$XDG_CACHE_HOME/cres`, sonst `~/.cache/cres`. Jedes Verzeichnis hat einen Unterordner, dessen Name aus zwei Teilen mit `-` dazwischen besteht: den ersten 100 Zeichen seiner Adresse (R-11.32), in der jedes Zeichen außer `A`–`Z`, `a`–`z`, `0`–`9`, `.` und `-` durch `_` ersetzt ist, und den ersten 16 Hexziffern der SHA-256-Prüfsumme der Adresse, sodass sich zwei Adressen nie einen Ordner teilen (die Prüfsumme ergänzt am 24.12.2026); darin liegen das letzte Protokoll als `log` und jede geladene Version als `NAME/VERSION` im Aufbau aus R-11.26. Eine Version wird vollständig in einen vorläufigen Ordner geladen und erst dann an ihren Platz verschoben; eine Version, deren `cres.yaml` im Zwischenspeicher liegt, ist vollständig und wird nicht noch einmal geladen.

**R-11.36 (Prüfungen).** Der Compiler lädt das Protokoll bei der ersten Anforderung an das Verzeichnis, höchstens einmal je Übersetzung. Ein Fehler an der Anforderung ist es, wenn das Protokoll nicht die Form aus R-11.34 hat, wenn es nicht mit dem gespeicherten Protokoll beginnt (das Protokoll wurde umgeschrieben), wenn das Manifest nicht zur Prüfsumme im Protokoll passt, wenn eine Datei nicht zu ihrer Zeile im Manifest passt oder wenn der Ordner einer Version nicht zur Prüfsumme passt (R-11.20), der gerade geladene wie einer, der schon im Zwischenspeicher lag; die Meldung nennt dann den Ordner, der zu löschen ist. Ein Fehler an der Anforderung ist es auch, wenn sich der Zwischenspeicher nicht schreiben lässt; ein gespeichertes Protokoll, das sich nicht lesen lässt, lädt der Compiler neu (ergänzt am 24.12.2026). Versionen und Rückzüge (R-11.28) kommen aus dem Protokoll; mit `cres.lock` gilt R-11.30 mit der Prüfsumme aus der Sperrdatei. Weitere Zertifizierungsstellen für `https` lassen sich als PEM-Datei in `CRES_REGISTRY_TRUST` angeben; die Prüfung folgt R-13.82 und lässt sich nicht abschalten.

**R-11.37 (Ohne Netz).** Ist das Verzeichnis nicht erreichbar (keine Verbindung, ein TLS-Fehler, ein Status ab 500), nimmt der Compiler das gespeicherte Protokoll; mit `cres.lock` und allen gesperrten Versionen im Zwischenspeicher braucht er das Netz gar nicht. Fehlt beides, ist das ein Fehler an der Anforderung, der das Verzeichnis nennt. Eine Weiterleitung, die R-11.33 verbietet, heißt nicht, dass das Verzeichnis nicht erreichbar ist: Sie ist immer ein Fehler (ergänzt am 24.12.2026). Ein Status 404 für `/v1/log` heißt, dass die Adresse kein Cres-Verzeichnis ist.

**R-11.38 (Anbieten).** `crescc registry serve [--host RECHNER] [--port PORT] [--cert DATEI --key DATEI] ORDNER` bietet den Ordner `ORDNER` nur lesend nach R-11.33 an, ohne Angabe auf `127.0.0.1:8080`, mit `--cert` und `--key` (PEM, R-13.81) über HTTPS. Ohne sie nimmt `--host` nur diesen Rechner an (`localhost`, `127.0.0.0/8`, `::1`): Über `http` dürfte ihn kein Compiler sonst benutzen (R-11.32, ergänzt am 24.12.2026). Es gibt `Serving ORDNER at ADRESSE` aus und antwortet, bis es beendet wird. Acht Threads beantworten Anfragen; eine Verbindung, die binnen 10 Sekunden nichts sendet, wird geschlossen. Bei HTTPS läuft der Handshake beim Annehmen (R-13.83), sodass ein langsamer Client die nächsten Verbindungen höchstens um diese Zeit aufhalten kann. Dateien außerhalb des Manifests einer Version werden nicht ausgeliefert.

## 6. Bedingte Kompilierung

**R-11.23 (Direktiven).** Eine Zeile, deren erstes Zeichen nach Leerraum (Kapitel 2) `#` ist, ist eine Direktive: `#if B`, `#elif B`, `#else`, `#endif`. Zwischen `#` und dem Wort steht kein Leerraum, und hinter `#else` und `#endif` steht nichts mehr (präzisiert am 24.12.2026). Das Wort reicht so weit wie ein Bezeichner: `#if_debug` ist eine unbekannte Direktive, `#if(debug)` nicht (präzisiert am 28.12.2026). Bedingungen `B` bestehen aus Symbolen, `true`, `false`, `!`, `&&`, `||` und Klammern; `&&` bindet stärker als `||`. Jede andere Direktive, auch `#define`, ist ein Fehler. Nach einer Direktive darf ein Zeilenkommentar stehen (`#if debug // nur beim Testen`).

**R-11.24 (Symbole).** Gesetzt ist genau eines von `debug` und `release`, genau eines von `windows`, `linux` und `macos` sowie die eigenen Symbole aus `symbols` für den gewählten Modus. Ein eigenes Symbol ist ein Bezeichner aus ASCII-Zeichen, kein Schlüsselwort und keines der genannten; sonst ist seine Zeile ein Fehler, auch im anderen Modus (ergänzt am 24.12.2026). Symbole im Code zu definieren ist nicht möglich. Ein nicht gesetztes Symbol ist falsch. In einer Bedingung ist `true` wahr und `false` falsch; jedes andere Schlüsselwort (Kapitel 2) ist dort ein Fehler, auch wenn das Ergebnis schon feststeht (`#if true || null`). Ein Name, der einem Schlüsselwort nur ähnelt (`_true`, `True`, `if_`), ist ein Symbol (entschieden am 28.12.2026, F-40).

**R-11.25 (Auswertung).** Direktiven werden vor dem Parsen und Zeile für Zeile ausgewertet, ohne auf Kommentare zu achten: Auch eine Zeile in einem Blockkommentar, die mit `#` beginnt, ist eine Direktive (präzisiert am 24.12.2026). Die Zeilen inaktiver Zweige werden übersprungen und weder syntaktisch noch semantisch geprüft; nur die Direktiven darin müssen stimmen, auch ihre Bedingungen (präzisiert am 24.12.2026). `#if` und `#endif` müssen sich innerhalb einer Datei paaren.

## 7. Beispiel

```
hello/
├── cres.yaml
├── cres.lock
└── src/
    ├── main.cres              // Wurzelpaket, enthält main
    └── hello/
        └── app/
            └── Greeter.cres   // package hello.app;
```

```yaml
name: hello
version: 0.1.0
type: executable
main: src/main.cres
sources:
  - src
dependencies:
  - name: mathlib
    path: ../mathlib
  - name: acme.json
    version: "1.4"
symbols:
  debug: [TRACE]
  release: []
```

## 8. Konformitätstests

Die Testprogramme liegen in `conformance/ch11_projects/`. Die Syntax prüft `cres-grammar/tools/run_tests.py`, die Semantik `crescc test` und als Gegenprobe `cresc test`. Weil Kapitel 11 vor allem Projekte und Dateien betrifft, sind viele Tests ein Ordner mit mehreren Dateien; in der Tabelle steht dann sein Name. Die Tests zum Verzeichnis (Abschnitt 5a) bringen ihr Verzeichnis als Ordner `registry/` mit.

| Regeln | Akzeptiert | Abgelehnt |
|---|---|---|
| R-11.2, R-11.3, R-11.5 | `a03_packages_and_cycles`, `a06_nested_project_is_left_out` | `n05_package_mismatch`, `n06_keyword_as_package_name` |
| R-11.1; Kapitel 1, R-1.5 (24.12.2026) | `l07_byte_order_mark` (Laufzeit) | `n37_syntax_error_in_other_file`, `n38_syntax_error_in_main_file` |
| R-11.4, R-11.7, R-11.8 | `a01_using`, `a07_same_using_twice`, `l05_using_alias_func_slice` und `l06_names_of_built_in_functions` (Laufzeit) | `n01_using_conflict`, `n02_alias_shadowed`, `n32_using_unknown_type`, `n33_type_declared_twice`, `n35_unknown_type_beside_warning`, `n36_method_hides_built_in_function` |
| R-11.10, R-11.11 | `a02_export` | `n03_export_with_internal_type`, `n26_export_internal_mixin`, `n27_export_internal_constraint`, `n34_type_not_exported` |
| R-11.12, R-11.16 bis R-11.18 | `a04_library` | `n07_unlisted_dependency`, `n08_dependency_cycle`, `n09_reserved_cres_owner`, `n10_library_wrong_package`, `n31_package_in_two_libraries`, `n64_program_in_reserved_package`, `n65_program_in_package_of_library` |
| R-11.13 | `l08_forms_of_values`, `l09_byte_order_mark_in_project_file` (Laufzeit) | `n11_unknown_entry`, `n30_dependency_unknown_entry`, `n45_entry_twice` bis `n60_source_directory_in_another` |
| R-11.15 | – | `n28_local_dependency_wrong_name`, `n29_dependency_path_and_version`, `n62_dependency_twice`, `n63_dependency_without_project_file` |
| R-11.14 | – | `n04_two_main_functions`, `n61_library_with_main_entry` |
| R-11.19, R-11.20, R-11.26, R-11.28 | `l02_registry` (Laufzeit: die höchste Mindestversion gewinnt, mit `cres.lock`) | `n14_major_versions`, `n16_no_matching_version`, `n66_library_from_two_directories` |
| R-11.21, R-11.28, R-11.30 | `l03_withdrawn`, `l04_locked_withdrawn` (Laufzeit) | `n18_stale_lock_file`, `n19_unneeded_entry` |
| R-11.20, R-11.29 | `l10_checksum_with_c_files` | `n17_checksum`, `n71_changed_header_below_source` |
| R-11.26 | – | `n15_unknown_library` |
| R-11.27 | – | `n20_incomplete_version`, `n21_path_in_registry` |
| R-11.16 und R-11.12 im Verzeichnis | – | `n22_cycle_in_registry`, `n23_direct_dependencies_only` |
| R-11.32 | – | `n24_http_registry_elsewhere`, `n25_registry_url_with_query`, `n70_registry_with_another_scheme` |
| R-11.23 bis R-11.25 | `l01_conditional_compilation` (Laufzeit) | `n12_unknown_directive`, `n13_if_without_endif`, `n67_symbol_set_by_compiler`, `n68_symbol_is_keyword`, `n69_symbol_with_hyphen` |
| R-11.23, R-11.24 Wort der Direktive, `true`, `false` und Schlüsselwörter (28.12.2026) | `l11_truth_values_in_conditions.cres` (Laufzeit) | `n72_underscore_after_directive.cres`, `n73_digit_after_directive.cres`, `n74_keyword_in_condition.cres`, `n75_type_name_in_condition.cres`, `n76_letter_outside_ascii_in_condition.cres` |
| R-11.23, R-11.25 Leerraum, Kommentare und inaktive Zweige (24.12.2026) | `a05_blanks_around_directives.cres` | `n39_directive_in_block_comment.cres`, `n40_text_after_endif.cres`, `n41_text_after_else.cres`, `n42_blank_after_number_sign.cres`, `n43_directive_in_inactive_branch.cres`, `n44_condition_in_inactive_branch.cres` |

`publish` und `withdraw` (R-11.31) sind Befehle, keine Programme; sie prüft `.github/scripts/check.py registry`: Veröffentlichen mit den Regeln für Haupt- und Nebenversion, unveränderliche Versionen, Zurückziehen, eine reproduzierbare `cres.lock`, mit der eine zurückgezogene Version weiter baut, das Erkennen einer veränderten Bibliothek, für dreizehn Änderungen der Schnittstelle die nötige Version, beide Modi, Namen, zehn Aufrufe zugleich und ein abgebrochenes `publish`. `.github/scripts/check.py registry-net` prüft R-11.33 bis R-11.38 mit beiden Compilern als Client: `registry serve` über HTTP und HTTPS, das Protokoll mit seiner Hash-Kette und seiner Wiederherstellung, den Zwischenspeicher, gleichzeitige Clients, Übersetzen ohne Netz die Fehler für ein umgeschriebenes Protokoll, eine veränderte Datei, auch im Zwischenspeicher, ein nicht vertrautes Zertifikat und `http` zu einem anderen Rechner, dazu Dateinamen mit Umlauten und Leerzeichen, C-Dateien, Weiterleitungen und die Formen einer Adresse. `.github/scripts/check.py cli` prüft Projektdateien, die kein Text sind, und Pfade, die vom Ort des Projekts abhängen.
