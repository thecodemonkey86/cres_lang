# Cres Threads (Kapitel 16)

[English](Cres%20Threads.md)

Dieses Dokument ist Kapitel 16 der Sprachspezifikation; alle Kapitel zeigt das „Cres Spezifikationsgerüst“. Es legt fest, wie ein Cres-Programm Code in mehreren Threads ausführt: Threads starten und auf sie warten, Bereiche, deren Threads Daten des umgebenden Blocks leihen, welche Werte in einen anderen Thread gelangen dürfen, Kanäle zum Austausch von Daten, Sperren und atomare Werte für geteilten Zustand, Ausnahmen und Programmfehler in Threads, Thread-Pools und begrenzte Bereiche, Zeitgrenzen und die Auswahl über mehrere Kanäle sowie, was beobachtbar bleibt, wenn mehrere Threads laufen.

Alle Festlegungen sind entschieden (siehe „Cres Designentscheidungen“, Abschnitt 12, und die Meilensteine M11, M12, M14 und M25 im Implementierungsplan). V-16.1 bis V-16.11 wurden am 27.11.2026 angenommen, V-16.9 in geänderter Form (alle Threads werden abgewickelt), V-16.12 bis V-16.15 für Thread-Pools (Abschnitt 6) und V-16.16 bis V-16.22 für Zeitgrenzen und Auswahl (Abschnitt 7) am 28.11.2026, V-16.23 bis V-16.29 für geteilten Zustand (Abschnitt 8) am 2.12.2026; die Regeln, die auf ihnen beruhen, nennen sie. Jede normative Regel trägt eine Nummer `R-16.n`. Die Konformitätstests liegen in `conformance/ch16_threads/`.

## 0. Ergänzungen beim Ausformulieren (angenommen am 27.11.2026, 28.11.2026 und 2.12.2026)

| Nr. | Festlegung |
|---|---|
| V-16.1 | `void` ist kein Typargument (R-4.42), deshalb gibt es zwei Handle-Typen: `Thread::spawn` mit einem `own Func<void>` liefert ein `own Thread`, dessen `join()` nichts zurückgibt; mit einem `own Func<T>` liefert es ein `own Task<T>`, dessen `join()` `own T` zurückgibt. Das ersetzt das in der Entscheidung genannte `own Thread<T>`. |
| V-16.2 | Ein `own`-Lambda kann seine Erfassungen nicht ändern (R-10.11). Für veränderliche Arbeitsdaten übergibt `Thread::spawnWith(own D input, own Func<own D, …> body)` dem Rumpf `input` als Parameter, den er besitzt. |
| V-16.3 | `Channel<T>::open(capacity)` liefert ein Tupel `(own Sender<T>, own Receiver<T>)`. Es gibt einen Empfänger; ein Sender lässt sich mit `clone()` verdoppeln. `send`, `receive` und `clone` sind keine `mut`-Methoden: Die Enden sind innen synchronisiert, deshalb lässt sich auch ein geliehenes Ende benutzen. |
| V-16.4 | Der Elementtyp eines Kanals ist nicht nullbar. `receive()` liefert `T?`: `null` heißt, der Kanal ist leer und jeder Sender ist freigegeben. `send` liefert `false`, wenn der Empfänger freigegeben ist; der Wert wird dann freigegeben. |
| V-16.5 | Ob ein Typ in einen anderen Thread gelangen darf, drückt die eingebaute Einschränkung `Transferable` in `cres.sync` aus. Jeder Typ, der R-16.7 erfüllt, hat sie von selbst; eine Klasse kann sie nicht importieren. Generischer Code, der Threads mit Werten eines Typparameters startet, schreibt `T : Transferable`. |
| V-16.6 | Eine Ausnahme gelangt in den wartenden Thread (R-16.5). Deshalb muss jede von `Exception` abgeleitete Klasse übertragbar sein; ein Feld mit einem nicht übertragbaren Typ in ihrem Baum ist ein Fehler, in Programmen mit und ohne Threads. |
| V-16.7 | Neue Art von Programmfehler `ThreadError` (R-9.2): ein zweites `join`, ein Thread, der auf sich selbst wartet, ein Handle, das freigegeben wird, obwohl sein Thread mit einer Ausnahme endete, die niemand abgeholt hat, eine Verklemmung (R-16.19), eine Kanalkapazität unter 1, ein Thread, der sich nicht starten lässt. Weitere Fälle kamen mit den Abschnitten 6 bis 8 dazu; alle nennt die Tabelle in R-9.2 (ergänzt am 24.12.2026). |
| V-16.8 | Mit mehreren Threads hat ein Programm statt genau eines Verhaltens eine Menge erlaubter Verhalten (Ergänzung zu R-12.6): Jede Verzahnung, die die Reihenfolge aus R-16.18 einhält, ist erlaubt. Ein einzelner Ausgabeaufruf wird nie mit einem anderen verzahnt. |
| V-16.9 | Ein Programmfehler in einem beliebigen Thread beendet das ganze Programm mit Exit-Code 2, und vorher wird jeder Thread abgewickelt: der fehlerhafte wie in R-9.14, die anderen, nachdem sie an ihrer nächsten Abbruchstelle abgebrochen wurden (R-16.6). Nur ein Thread, der beim Lesen von Eingabe oder in einem C-Aufruf festhängt, hält ohne Abwicklung an. |
| V-16.10 | `Thread::sleep(i64 millis)` lässt den aktuellen Thread warten. Schlafen zählt nicht als Warten im Sinne von R-16.19. |
| V-16.11 | `Scope.spawn` liefert kein Handle, deshalb kann ein Bereich Threads ohne `discard` starten (R-8.13). Am Ende des Bereichs wird die Ausnahme des ersten Threads in Startreihenfolge, der mit einer endete, erneut geworfen; die anderen werden freigegeben. |
| V-16.12 | Ein Pool ist ein Handle `ThreadPool`, das sein Besitzer erzeugt; einen globalen Pool gibt es nicht. `start`, `submit` und `wait` sind keine `mut`-Methoden: Der Pool ist innen synchronisiert wie die Enden eines Kanals (V-16.3), deshalb kann auch ein geliehener Pool Aufgaben annehmen. `ThreadPool` ist übertragbar. |
| V-16.13 | `submit` liefert ein gewöhnliches `own Task<T>` (R-16.3 bis R-16.5); ein Task darf seinen Pool überdauern. Die Ausnahmen der mit `start` angenommenen Aufgaben behält der Pool: `wait()` wirft die erste erneut, wie das Ende eines Bereichs (V-16.11). Angenommene Aufgaben werden nie verworfen. |
| V-16.14 | Eine Aufgabe, die nicht angelaufen ist, weil ihr Pool oder begrenzter Bereich voll ist, zählt als Thread, der nicht weitermachen kann (R-16.19); ein Pool wächst nicht von selbst. |
| V-16.15 | `Thread::cores()` liefert die Zahl der Prozessorkerne. Der Wert hängt vom Rechner ab; Programme, deren Ausgabe von ihm abhängt, haben mehrere erlaubte Verhalten (V-16.8). |
| V-16.16 | Eine Zeitgrenze ist ein geliehenes `cres.time.Duration` (R-13.47), gemessen auf der monotonen Uhr (R-13.48). Eine Dauer von null oder eine negative Dauer prüft nur, ohne zu warten. Ein Aufruf kehrt nach Ablauf nicht vor der Zeitgrenze zurück, darf aber später zurückkehren; wie genau das System sie einhält, ist nicht festgelegt. Ob eine Zeitgrenze abläuft, gehört zu den erlaubten Verhalten (V-16.8). |
| V-16.17 | Ohne eigenen Ergebnistyp (`Result` wird nicht portiert, Standardbibliothek Abschnitt 9): `tryReceive()` und `receiveWithin(d)` liefern `T?` wie `receive()`. Ob `null` „geschlossen“ oder „noch nichts da“ heißt, sagt danach `isClosed()`. Das ist eindeutig, solange kein anderer Thread aus demselben Empfänger liest (R-16.12; präzisiert am 24.12.2026); ein geschlossener Kanal bekommt nie wieder einen Wert. |
| V-16.18 | `waitWithin(d)` an `Thread` und `Task` verbraucht das Handle nicht und wirft keine Ausnahme des Threads; die kommt mit `join()`, das danach sofort zurückkehrt. `ThreadPool.waitWithin(d)` wirkt bei `true` wie `wait()`, wirft also die Ausnahme einer mit `start` angenommenen Aufgabe erneut; bei `false` behält der Pool die Ausnahmen. |
| V-16.19 | Warten mit Zeitgrenze zählt bei R-16.19 nicht als Warten, wie `Thread::sleep` (V-16.10): Es endet von selbst. Ebenso das Warten auf einen Prozess und das Lesen und Schreiben an seinen Enden, weil ein anderer Prozess sie beendet. |
| V-16.20 | Borrows stehen nie in Feldern (Ownership-Kernkalkül, Grundsatz 2). `Select.add(r)` leiht den Empfänger deshalb nur für den Aufruf und merkt sich seinen Kanal, nicht den Empfänger; `Select` hält keine Leihe. Das ist die Lesart von `add` im Beschluss zu M14. |
| V-16.21 | Bereit ist ein Kanal, wenn `tryReceive()` jetzt einen Wert liefern würde oder `isClosed()` `true` wäre. Die Bereitschaft bleibt, bis jemand empfängt; `wait()` gefolgt von `tryReceive()` ist deshalb ohne Wettlauf, solange kein anderer Thread aus demselben Empfänger liest (R-16.12; präzisiert am 24.12.2026). Welcher von mehreren bereiten Kanälen gemeldet wird, ist nicht festgelegt; eine Implementierung soll keinen dauerhaft übergehen. |
| V-16.22 | Ein Kanal, dessen Empfänger freigegeben ist, ist für `Select` nie bereit. Wird der Empfänger nach `add` in einen anderen Thread verschoben, bleibt `Select` sicher, die gemeldete Bereitschaft ist dann aber nur ein Hinweis. |
| V-16.23 | Geteilter Zustand liegt in einer Sperre, die ihn besitzt (Meilenstein M25; das hebt den Ausschluss von Mutex und atomaren Werten aus Designentscheidungen 12 auf). Code auf dem Zustand läuft nur in dem Thread, der die Sperre hält. Die Sperre wird nie als Objekt herausgegeben; der Zugriff ist ein Aufruf mit einem Lambda, das den Zustand für die Dauer des Aufrufs leiht. Weil Borrows nie in Feldern stehen und ein Lambda keinen Borrow zurückgibt, braucht das keine neue Form von Leihe und keine neue Syntax. |
| V-16.24 | Sperren und atomare Werte sind Handles wie `Sender` (V-16.3): innen synchronisiert, ohne `mut`-Methoden, verdoppelt mit `clone()`. Den Zustand gibt das letzte Handle frei. |
| V-16.25 | `Mutex.lockWhen(ready, body)` ersetzt Bedingungsvariablen: Es wartet, bis `ready` auf dem Zustand `true` liefert, und prüft nach jedem Rumpf eines anderen Threads neu. Ein vergessenes Signal gibt es damit nicht. |
| V-16.26 | Eine Ausnahme in einem Rumpf gibt die Sperre frei und lässt den Zustand, wie er ist; die Sperre wird nicht „vergiftet“. Wer Invarianten über mehrere Schritte hält, stellt sie mit `try`/`finally` im Rumpf her. |
| V-16.27 | Sperren sind nicht wiedereintretend. Fordert ein Thread eine Sperre an, die er schon hält, würde er auf sich selbst warten; das ist ein `ThreadError` (V-16.7) statt einer stillen Verklemmung. |
| V-16.28 | Atomare Werte gibt es für `i64` und `bool`, mit sequenziell konsistenter Ordnung. Schwächere Ordnungen und andere Typen sind zurückgestellt. |
| V-16.29 | Weil `void` kein Typargument ist (V-16.1), haben `lock`, `lockWhen`, `read` und `write` je eine Form für Rümpfe ohne Ergebnis; `lockWhenWithin` liefert in dieser Form `bool`. |

## 1. Threads

**R-16.1 (cres.sync).** Das Paket `cres.sync` der Standardbibliothek stellt Threads und Kanäle bereit:

```
export class Thread {
public:
    static own Thread spawn(own Func<void> body);
    static own Task<T> spawn<T : Transferable>(own Func<T> body);
    static own Thread spawnWith<D : Transferable>(own D input, own Func<own D, void> body);
    static own Task<T> spawnWith<D : Transferable, T : Transferable>(own D input, own Func<own D, T> body);
    static void scope(Func<mut Scope, void> body);
    static void sleep(i64 millis);
    void join() mut;
}

export class Task<T : Transferable> {
public:
    own T join() mut;
}

export class Scope {
public:
    void spawn(Func<void> body) mut;
}

export class Channel<T : Transferable> {
public:
    static (own Sender<T>, own Receiver<T>) open(i64 capacity);
}

export class Sender<T : Transferable> {
public:
    bool send(own T value);
    own Sender<T> clone();
}

export class Receiver<T : Transferable> {
public:
    T? receive();
}
```

Keine dieser Klassen lässt sich mit `new` erzeugen oder ableiten. `Thread`, `Task`, `Sender` und `Receiver` gibt es nur als `own`-Werte; `copy` ist für alle ein Fehler.

**R-16.2 (Start).** `Thread::spawn` und `Thread::spawnWith` starten einen neuen Thread, der `body` nebenläufig zum aufrufenden Thread und zu allen anderen Threads ausführt; `spawnWith` übergibt `input` an `body` als dessen Parameter (V-16.2). Der Aufruf kehrt zurück, sobald der Thread gestartet ist. Das Lambda und `input` gehören von da an dem neuen Thread. Lässt sich der Thread nicht starten, ist das ein Programmfehler `ThreadError`.

**R-16.3 (Warten).** `join()` wartet, bis der Thread geendet hat. `Task<T>.join()` gibt das Ergebnis von `body` als `own T` zurück; `Thread.join()` gibt nichts zurück. Auf ein Handle lässt sich einmal warten; ein zweites `join()` ist ein Programmfehler `ThreadError`, ebenso ein `join()` des Threads auf sein eigenes Handle.

**R-16.4 (Freigabe eines Handles).** Die Freigabe eines `Thread` oder `Task`, auf das noch nicht gewartet wurde, wartet, bis sein Thread geendet hat; ein Ergebnis wird dann freigegeben. Endete der Thread mit einer Ausnahme (R-16.5), ist die Freigabe seines Handles ein Programmfehler `ThreadError`, dessen Meldung `describe()` der Ausnahme enthält. Ein Handle kann deshalb nie das Programmende überdauern, ohne dass sein Thread geendet hat (R-16.20). Ein Zyklus aus Handles, etwa ein `Mutex`, dessen Zustand einen Klon seiner selbst enthält, oder ein Kanal, in dem sein eigener Empfänger liegt, wird wie ein Zyklus aus `shared`-Verweisen nie freigegeben (R-12.11). Das Programm wartet an seinem Ende trotzdem auf die Threads, deren Handles darin liegen; eine Ausnahme, mit der einer von ihnen endete, geht verloren (ergänzt am 24.12.2026).

**R-16.5 (Ausnahmen).** Eine Ausnahme, die `body` verlässt, beendet den Thread nach der Abwicklung (R-9.11). `join()` wirft sie im wartenden Thread erneut; das Ausnahmeobjekt wandert in diesen Thread (V-16.6). Im Debugmodus zeigt der Stacktrace (R-9.16) den Verlauf des endenden Threads.

**R-16.6 (Programmfehler).** Ein Programmfehler in einem beliebigen Thread bricht alle anderen Threads ab und beendet das Programm, nachdem jeder Thread abgewickelt ist, außer denen, die in einem blockierenden Aufruf bleiben (V-16.9). Speichermangel und ein Rückruf auf einem fremden Thread beenden das Programm dagegen sofort, ohne dass ein Thread abgewickelt wird (R-9.14). Für jeden anderen Programmfehler gilt (präzisiert am 28.12.2026):
- der fehlerhafte Thread wird wie in R-9.14 abgewickelt;
- jeder andere Thread wird an seiner nächsten Abbruchstelle abgebrochen: einem Methodenaufruf, dem nächsten Durchlauf einer Schleife, der Rückkehr aus einem C-Aufruf oder einem Warten in `join()`, bei der Freigabe eines Handles, eines Pools oder eines `Child`, am Ende von `Thread::scope`, in `ThreadPool.wait()`, in `send`, `receive` oder `Thread::sleep`, in einer Methode mit Zeitgrenze (R-16.31), in `Select.wait()`, in `Child.wait()` und `Child.waitWithin` (R-13.67), in `Process::run` und `Process::call` (R-13.43), beim Warten auf das Netz (R-13.79) oder beim Warten auf eine Sperre (R-16.40 bis R-16.42; ergänzt am 24.12.2026). Wartet er bei der Freigabe eines `Child` auf dessen Prozess, beendet sie ihn (R-13.68), auch wenn das `Child` das Feld eines Objekts ist oder in einem Destruktor freigegeben wird. Ein abgewickelter Rumpf gibt seine Sperre frei. Von dort wird er wie bei einem Programmfehler abgewickelt: Destruktoren und `finally`-Blöcke laufen, kein `catch` wird gewählt;
- der Abbruch geht dem vor, worauf der Thread wartet: Gibt die Abwicklung eines anderen Threads den letzten Sender eines Kanals frei, liefert `receive()` nicht `null`, und hinter einem `Thread::scope`, dessen Threads geendet haben, geht es nicht weiter (ergänzt am 24.12.2026);
- in einem Destruktor und in einem `finally`-Block liegt keine Abbruchstelle, auch nicht in dem, was sie aufrufen, und nicht in der Freigabe der Felder des Objekts; abgebrochen wird an der ersten Abbruchstelle danach (ergänzt am 24.12.2026);
- ein Thread oder eine Aufgabe, die erst nach dem Programmfehler anliefe, führt ihren Rumpf nicht aus (ergänzt am 24.12.2026);
- ein Thread, der auf Eingabe wartet, an den Enden eines Prozesses liest oder schreibt (R-13.69), einen Rechnernamen auflöst (R-13.79) oder in einem C-Aufruf steckt, ist dort blockiert und lässt sich erst abbrechen, wenn dieser Aufruf zurückkehrt. Es zählt, ob das rechtzeitig geschieht (präzisiert am 28.12.2026):
  - Kehrt der Aufruf zurück, solange andere Threads noch abgewickelt werden, oder kurz danach, wird der Thread an dieser Stelle abgebrochen und abgewickelt wie jeder andere: Seine Destruktoren und `finally`-Blöcke laufen;
  - bleibt der Thread blockiert, hält er ohne Abwicklung an, kurz nachdem alle anderen Threads geendet haben oder nur noch auf solche Threads warten, auch der Thread, der `main` ausführt: Seine Destruktoren und `finally`-Blöcke laufen nicht, und niemand wartet länger auf ihn. Die Meldung und der Exit-Code bleiben dieselben;
- entsteht bei der Abwicklung eines Threads ein weiterer Programmfehler oder verlässt dabei eine Ausnahme einen Destruktor oder `finally`-Block (R-9.14), endet nur die Abwicklung dieses Threads; die anderen räumen weiter auf (ergänzt am 24.12.2026);
- dann endet das Programm mit der Meldung des ersten Programmfehlers auf der Fehlerausgabe und Exit-Code 2. Weitere Programmfehler während der Abwicklung werden nicht gemeldet.

## 2. Übergabe zwischen Threads

**R-16.7 (Übertragbare Typen).** Ein Typ ist übertragbar, wenn ein Wert von ihm keine Referenz enthält, die ein anderer Thread gleichzeitig benutzen könnte. Hängt die Frage von sich selbst ab, weil ein Typ sich selbst enthält (`class Node { Node? next; }`), gilt der größte Fixpunkt: Er ist übertragbar, solange nichts anderes dagegen spricht. Im Einzelnen (präzisiert am 31.12.2026, ohne Änderung an den Urteilen):
- primitive Typen, `string`, Enums ohne Daten und Handle-Typen (Kapitel 15) sind übertragbar; ein Enum mit Daten ist übertragbar, wenn die Typen seiner Daten es sind;
- `T?`, `T[]`, `T[N]` und Tupel sind übertragbar, wenn ihre Elementtypen es sind;
- `shared` vor einem kopierbaren Typ ändert auch hier nichts (R-4.52): `shared i32` ist übertragbar wie `i32`, ebenso ein Feld `shared T` mit `T = i32`. Vor jedem anderen Typ macht `shared` ihn nicht übertragbar, `weak` immer. Im Rumpf von generischem Code ist `shared T` nur übertragbar, wenn `T` die Schranken `Copyable` und `Transferable` hat (F-49, 30.12.2026);
- ein Klassentyp ist übertragbar, wenn kein Feld der Klasse, ihrer Basisklassen und keiner Unterklasse im Programm einen nicht übertragbaren Typ hat; bei generischen Klassen mit eingesetzten Typargumenten. Eine Unterklasse zählt mit jeder Belegung ihrer Typ-Parameter, unter der ihr Basistyp der geprüfte Typ ist, auch wenn ein Typ-Parameter darin tiefer steht: Mit `class Child<U> : Base<U[]>` ist das für `Base<i32[]>` die Klasse `Child<i32>`; mit `class Child<U> : Base<U?>` zählen für `Base<i32?>` sowohl `Child<i32>` als auch `Child<i32?>` (R-6.20). Sie zählt nicht, wenn keiner ihrer Werte ein Wert des geprüften Typs sein kann. Das ist so, wenn ihr Basistyp immer ein anderer ist (`Base<U[]>` für `Base<i32>`, ebenso `Base<shared i32>` für `Base<i32>`, R-4.43), und wenn die Belegung eine Schranke nicht erfüllt (R-7.25, R-7.26). Nur die Schranke `Transferable` schließt nichts aus, weder eine Klasse noch einen Typ, für den ein Typ-Parameter steht (F-55, F-56), ebenso wenig die Pflicht aus R-16.14. Zählt eine Unterklasse, gelten ihre Schranken auch für die Typen ihrer Felder: Mit `class Child<U : Need> : Base<U>` und einem Feld `W<U>? w` steht `U` dort nur für Typen, die `Need` erfüllen. In generischem Code muss ein Typ mit jedem dort erlaubten Typargument übertragbar sein; eine Unterklasse zählt also, wenn ihr Basistyp mit irgendeinem davon der geprüfte Typ ist. Was über einen Typ-Parameter bekannt ist, gilt dabei auch für die Teile des Typs, für den er steht: Steht `T` mit `T : Transferable` für `U?`, ist auch `U` übertragbar. Steht `T` für eine Klasse wie `List<U>`, folgt daraus nichts für `U` (präzisiert am 30.12.2026). Das gilt nur, solange `T` offen ist: Legt der Typ der Basisklasse fest, wofür `T` steht, zählt dieser Typ. Mit `class Child<U> : Pair<U, shared Box>` und einem Feld `U? value` ist `Pair<T, T>` also nicht übertragbar. Für einen Typ-Parameter einer Unterklasse, den der geprüfte Typ festlegt, zählt allein, was dort über ihn bekannt ist, nicht seine eigene Schranke `Transferable`: Mit `class Child<U : Transferable> : Base<U?>` und einem Feld `U? value` ist `Base<T>` nur mit `T : Transferable` übertragbar (F-56, 31.12.2026). Legt der Typ der Basisklasse einen Typ-Parameter einer Unterklasse nicht fest (`class Named<T> : Base`), auch wenn eine Schranke es täte (`class Child<U : Of<V>, V> : Base<U>`), gilt er dabei wie im Rumpf (R-16.8): ohne `Transferable` als nicht übertragbar, gleich mit welchen Typargumenten das Programm sie benutzt (präzisiert am 24.12.2026); dass eine Methode ihn mit `where` einschränkt, ändert daran nichts (R-7.30). Wachsen die Typargumente einer Klasse in ihren eigenen Feldern oder Unterklassen ohne Ende (`class Node<T> { Node<T[]>? next; }`), vergleicht die Prüfung von einem so gewachsenen Typ nur den oberen Teil. Der Rest muss mit allen seinen Teilen selbst übertragbar sein, auch wenn kein Feld ihn benutzt, und gilt hinter `shared` als nicht kopierbar; sonst ist der Typ nicht übertragbar, ebenso wenn die Antwort auch damit offen bleibt (30.12.2026). `Map<K, V>` und `Set<T>` halten ihre Einträge nicht in Feldern; bei ihnen müssen die Typargumente übertragbar sein. Die übrigen Klassen der Standardbibliothek, auch `SortedMap`, `SortedSet` und `StringBuilder`, sind Klassen wie andere;
- ein Mixin-Typ ist übertragbar, wenn jede Klasse im Programm, die das Mixin mit diesen Typargumenten importiert, selbst oder über ein anderes Mixin, es ist; mit welchen Typargumenten eine Klasse zählt und wann sie nicht zählt, ergibt sich wie bei einer Unterklasse (präzisiert am 30.12.2026). Hängt die Frage dabei von sich selbst ab, weil eine importierende Klasse ein Feld vom Mixin-Typ hat (ein Puffer um einen anderen Strom, `own ByteReader inner`), gilt der größte Fixpunkt: Der Mixin-Typ ist übertragbar, solange keine importierende Klasse aus einem anderen Grund nicht übertragbar ist (ein Feld mit einem nicht übertragbaren Typ); ein Feld vom Mixin-Typ selbst macht ihn nicht unübertragbar. Eine einzige importierende Klasse, die nicht übertragbar ist, macht den Mixin-Typ im ganzen Programm nicht übertragbar; die Meldung nach R-7.26 nennt sie. Ein Typparameter mit `R : M & Transferable` ist davon unabhängig übertragbar (R-16.8);
- `Sender<T>`, `Receiver<T>`, `Task<T>`, `Thread`, `ThreadPool`, `Select`, `Mutex<T>`, `RwLock<T>`, `AtomicI64` und `AtomicBool` (R-16.45) sind übertragbar, ebenso `Child`, `ProcessWriter` und `ProcessReader` aus `cres.process`, `TcpStream`, `TcpReader`, `TcpWriter`, `TcpListener` und `UdpSocket` aus `cres.net`, `TlsListener` aus `cres.tls`, `File`, `SaveFile`, `FileReader`, `FileWriter`, `ConsoleReader` und `ConsoleWriter` aus `cres.io` und `Parcel<T>` aus `cres.native` (R-13.94); `Scope` und `Func<…>` sind es nicht.

Strings werden intern geteilt; Implementierungen zählen ihre Referenzen atomar (R-12.12).

**R-16.8 (Einschränkung Transferable).** `Transferable` (V-16.5) ist eine Einschränkung wie ein Mixin-Typ (R-7.23), die jeder übertragbare Typ erfüllt. Sie lässt sich nicht importieren und ist kein Typ von Werten. Ein Typparameter mit dieser Einschränkung ist übertragbar, einer ohne sie nicht. In einer Methode kann die Einschränkung auch aus `where` kommen (R-7.30).

**R-16.9 (Was beim Start hinüber geht).** Bei `Thread::spawn`, `spawnWith`, `ThreadPool.start` und `submit` darf das `own`-Lambda nur Werte übertragbarer Typen erfassen (R-10.8), und `D` und `T` müssen übertragbar sein. Ein gewöhnliches Lambda oder ein vorhandener Funktionswert wird nicht angenommen: `body` muss beim Aufruf ein `own`-Lambda-Ausdruck sein, damit sich seine Erfassungen prüfen lassen. Ein Typargument `D` oder `T`, das nicht übertragbar ist, wird nach R-7.26 gemeldet. Liegt es an einer Unterklasse oder an einer Klasse, die ein Mixin importiert, nennt die Meldung sie, auch bei einer Erfassung (ergänzt am 24.12.2026); `T` wird aus dem Rückgabetyp des Lambdas abgeleitet (R-7.28).

**R-16.10 (Ausnahmen gehen hinüber).** Jede von `Exception` abgeleitete Klasse muss übertragbar sein (V-16.6). Ein Feld mit einem Typ, der nach R-16.7 nicht übertragbar ist (etwa `weak` oder `shared` vor einer Klasse), in einer solchen Klasse oder einer ihrer Unterklassen ist ein Fehler am Feld. Eine generische Ausnahmeklasse wird dabei wie generischer Code geprüft: Ein Feld vom Typ `T?` verlangt `T : Transferable`.

## 3. Bereiche

**R-16.11 (Bereich).** `Thread::scope(body)` ruft `body` mit einem neuen `Scope` auf und kehrt erst zurück, wenn `body` geendet hat und jeder mit `Scope.spawn` gestartete Thread geendet hat. `Scope.spawn(f)` startet einen Thread, der `f` ausführt; es liefert kein Handle (V-16.11).

**R-16.12 (Leihen in einem Bereich).** Das an `Scope.spawn` übergebene Lambda muss beim Aufruf ein Lambda-Ausdruck sein. Es darf ein `own`-Lambda sein; dann gilt R-16.9. Ein gewöhnliches Lambda ist nur innerhalb des Lambda-Ausdrucks erlaubt, der an `Thread::scope` übergeben ist, an dessen `Scope`-Parameter. Es darf nur lesend leihen, und nur Variablen, die das an `Thread::scope` übergebene Lambda erfasst; ihre Typen müssen übertragbar sein. Diese Variablen gelten für den ganzen Aufruf von `Thread::scope` als von `body` lesend geliehen (R-10.7), deshalb kann auch `body` sie nicht ändern. Eine veränderliche Leihe, eine Leihe einer lokalen Variablen von `body` und `this` mit nicht übertragbarem Typ sind Fehler.

**R-16.13 (Ausnahmen in einem Bereich).** Eine Ausnahme, die `body` oder einen Thread des Bereichs verlässt, beendet die anderen Threads des Bereichs nicht. Wenn alle geendet haben, wirft `Thread::scope` die Ausnahme von `body`, falls es eine gibt, sonst die des ersten Threads in Startreihenfolge, der mit einer Ausnahme endete; alle anderen Ausnahmen werden freigegeben (V-16.11).

## 4. Kanäle

**R-16.14 (Öffnen).** `Channel<T>::open(capacity)` erzeugt einen Kanal, der bis zu `capacity` Werte fasst, und liefert seine beiden Enden. Die Kapazität ist nur eine Obergrenze: Speicher belegt ein Kanal für die Werte, die er hält (präzisiert am 24.12.2026). Eine Kapazität unter 1 ist ein Programmfehler `ThreadError`. `T` darf kein nullbarer Typ sein (V-16.4). Die Pflicht geht auf jeden Typ-Parameter über, der als Elementtyp eines Kanals dient: Nennt eine generische Klasse oder Methode mit dem Typ-Parameter `T` den Typ `Channel<T>`, `Sender<T>` oder `Receiver<T>` (oder einen generischen Typ, der es seinerseits tut), ist ein nullbares Typargument für `T` ein Fehler an der Stelle, an der es eingesetzt wird (`Factory<i32?>`). Trägt eine Fassung einer generischen Methode die Pflicht, tragen sie auch die Methode, die sie überschreibt, und die Anforderung, die sie erfüllt (R-7.13, R-7.20): Ein Aufruf über die Basisklasse oder das Mixin kann diese Fassung erreichen.

**R-16.15 (Senden).** `send(value)` verschiebt `value` in den Kanal und liefert `true`. Ist der Kanal voll, wartet der Aufruf, bis Platz frei wird. Ist der Empfänger freigegeben, gibt `send` `value` frei und liefert `false`, auch während des Wartens.

**R-16.16 (Empfangen).** `receive()` nimmt den ältesten Wert aus dem Kanal und liefert ihn. Ist der Kanal leer, wartet der Aufruf, bis ein Wert ankommt. Ist der Kanal leer und jeder Sender freigegeben, liefert `receive()` `null`, auch während des Wartens.

**R-16.17 (Sender).** `clone()` liefert einen weiteren Sender desselben Kanals. Die Werte eines Senders kommen in der Reihenfolge an, in der er sie gesendet hat; Werte verschiedener Sender dürfen in jeder Reihenfolge ankommen, die R-16.18 einhält.

## 5. Reihenfolge und Programmende

**R-16.18 (Reihenfolge).** Innerhalb eines Threads geschieht alles in Programmreihenfolge (R-8.2). Zwischen Threads gelten genau diese Reihenfolgen:
- alles vor `spawn`, `spawnWith` oder `Scope.spawn` geschieht vor allem im gestarteten Thread;
- alles in einem Thread geschieht vor der Rückkehr seines `join()`, vor der Freigabe seines Handles (R-16.4) und vor dem Ende seines `Thread::scope`;
- alles vor einem `send` geschieht vor allem nach dem `receive`, das diesen Wert nimmt;
- alles vor der Freigabe des letzten Senders geschieht vor allem nach dem `receive`, das `null` liefert;
- `tryReceive` und `receiveWithin` ordnen wie `receive`; alles vor der Freigabe des letzten Senders geschieht auch vor allem nach einem `isClosed()`, das `true` liefert;
- alles in einem Thread geschieht vor der Rückkehr eines `waitWithin` seines Handles, das `true` liefert, und alles in einer Aufgabe vor der Rückkehr eines `ThreadPool.waitWithin`, das `true` liefert (R-16.34, R-16.35);
- alles vor dem Ende eines Rumpfs, der eine Sperre hält, geschieht vor allem in jedem späteren Rumpf, der dieselbe Sperre hält, und in jedem späteren Aufruf von `ready` an ihr; „später“ heißt: Der Rumpf bekommt die Sperre, nachdem der erste sie freigegeben hat (R-16.40 bis R-16.42);
- alle Methoden aller atomaren Werte geschehen in einer gemeinsamen Reihenfolge, die zur Programmreihenfolge jedes Threads passt; alles vor einem `store`, `add`, `swap` oder erfolgreichen `compareSet` geschieht vor allem nach einer Methode, die den so geschriebenen Wert sieht (R-16.44).

Wirkungen, die diese Regeln nicht ordnen, dürfen in jeder Reihenfolge geschehen (V-16.8). Ein einzelner Aufruf, der auf die Standard- oder Fehlerausgabe schreibt oder von der Standardeingabe liest, wird nicht mit einem anderen solchen Aufruf verzahnt.

**R-16.19 (Verklemmung).** Wartet jeder Thread des Programms in `join()`, bei der Freigabe eines Handles oder Pools, am Ende von `Thread::scope`, in `ThreadPool.wait()`, in `send`, in `receive`, in `Select.wait()` oder beim Warten auf eine Sperre in `lock`, `lockWhen`, `read` oder `write`, und kann keiner von ihnen weitermachen, ist das ein Programmfehler `ThreadError`. Aufgaben, die noch nicht angelaufen sind, zählen als wartend (R-16.29). `Thread::sleep`, das Lesen von Eingabe, Methoden mit Zeitgrenze (R-16.31) sowie das Warten auf einen Prozess und das Lesen und Schreiben an seinen Enden (R-13.69) und das Warten auf das Netz (R-13.79) zählen nicht als Warten (V-16.10, V-16.19). `Select.wait()` kann weitermachen, sobald einer seiner Kanäle bereit werden kann (R-16.37). Ein Thread, der auf eine Sperre wartet, kann weitermachen, sobald der Thread, der sie hält, weitermachen kann, und ein Leser, der einem wartenden Schreiber den Vortritt lässt (R-16.42), sobald dieser es kann (präzisiert am 24.12.2026); ein Thread in `lockWhen` erst, wenn ein anderer Thread einen Rumpf an derselben Sperre ausführen kann (R-16.41). `lockWhenWithin` zählt nicht als Warten (V-16.19).

**R-16.20 (Programmende).** R-12.9 gilt unverändert. Weil jeder Thread zu einem Handle, einem Bereich oder einem Pool gehört und die Freigabe der Handles und Pools von `main` auf ihre Threads wartet (R-16.4, R-16.27), endet das Programm erst, wenn alle Threads geendet haben, außer nach einem Programmfehler (R-16.6).

**R-16.21 (Ressourcen).** R-12.10 gilt für jeden Thread: Jeder Thread erlaubt mindestens 10.000 verschachtelte Methodenaufrufe (V-12.2).

**R-16.22 (Destruktoren).** Ein Destruktor läuft in dem Thread, der das Objekt freigibt; den Zustand einer Sperre oder eines atomaren Werts gibt der Thread frei, der das letzte Handle freigibt (R-16.39). Ein Objekt führt deshalb nie in zwei Threads gleichzeitig Code aus.

**R-16.23 (Beide Modi).** Threads verhalten sich im Debug- und Releasemodus gleich: Beide erlauben dieselben Verzahnungen (R-12.5, R-16.18). Welche davon ein Lauf zeigt, darf bei jedem Lauf anders sein, auch im selben Modus (präzisiert am 28.12.2026). C-Code darf aus jedem Thread gerufen werden; R-15.16 gilt für jeden Aufruf. Wie eine Implementierung Threads auf das System abbildet, ist ihr überlassen: Sie darf jeden Thread als Thread des Betriebssystems ausführen oder als leichten Thread (Koroutine) mit eigenem Stapel, den ein Scheduler der Laufzeit auf weniger Threads des Betriebssystems verteilt, solange R-16.18 und R-16.19 gelten. Bei leichten Threads lässt das Warten in `join()`, `send`, `receive`, am Ende von `Thread::scope`, in `Thread::sleep`, auf eine Sperre und bei Ein- und Ausgabe andere Threads laufen; ein Thread, der lange rechnet, darf die anderen nicht für immer am Laufen hindern. Damit bleibt der Weg zu vielen gleichzeitigen Wartevorgängen offen, ohne neue Syntax wie `async` und `await`. In der ersten Implementierung läuft jeder Thread als Thread des Betriebssystems (berichtigt am 24.12.2026): Von `crescc` übersetzte Programme führen ihre Threads parallel aus und verwenden einen Thread des Betriebssystems, dessen Thread geendet hat, für spätere Threads und Aufgaben weiter; die Interpreter `cresi` und `cresc` lassen immer nur einen Thread Cres-Code ausführen und wechseln beim Warten und regelmäßig an den Abbruchstellen aus R-16.6.

## 6. Thread-Pools und begrenzte Bereiche

**R-16.24 (Thread-Pools).** `cres.sync` stellt außerdem einen Pool, einen begrenzten Bereich und die Zahl der Prozessorkerne bereit:

```
export class ThreadPool {
public:
    static own ThreadPool open(i64 workers);
    void start(own Func<void> body);
    own Task<T> submit<T : Transferable>(own Func<T> body);
    void wait();
}

export class Thread {
public:
    static void scope(i64 limit, Func<mut Scope, void> body);
    static i64 cores();
    // und die Mitglieder aus R-16.1
}
```

Wie die Klassen aus R-16.1 lässt sich `ThreadPool` nicht mit `new` erzeugen oder ableiten, und `copy` ist ein Fehler; es gibt ihn nur als `own`-Wert (V-16.12).

**R-16.25 (Aufgaben annehmen).** `ThreadPool::open(workers)` erzeugt einen Pool, der höchstens `workers` Aufgaben gleichzeitig ausführt; ein Wert unter 1 ist ein Programmfehler `ThreadError`. `start(body)` und `submit(body)` nehmen eine Aufgabe an und kehren sofort zurück. Für `body` gilt R-16.9. Eine Aufgabe läuft wie ein mit `Thread::spawn` gestarteter Thread (R-16.2), sobald weniger als `workers` Aufgaben des Pools laufen; wartende Aufgaben laufen in der Reihenfolge an, in der sie angenommen wurden. `submit` liefert ein `Task<T>`, für das R-16.3 bis R-16.5 gelten; es darf seinen Pool überdauern (V-16.13). `start` liefert kein Handle.

**R-16.26 (Warten auf einen Pool).** `wait()` wartet, bis keine Aufgabe des Pools mehr läuft oder wartet, auch keine, die der Pool erst währenddessen angenommen hat (präzisiert am 24.12.2026). Endete seit dem letzten `wait()` eine mit `start` angenommene Aufgabe mit einer Ausnahme, wirft `wait()` die Ausnahme der ersten solchen Aufgabe in Annahmereihenfolge erneut; alle anderen werden freigegeben (V-16.13). Ausnahmen der mit `submit` angenommenen Aufgaben bleiben bei ihrem `Task`. Ein `wait()` aus einer Aufgabe desselben Pools ist ein Programmfehler `ThreadError`.

**R-16.27 (Freigabe eines Pools).** Die Freigabe eines Pools wartet wie `wait()`. Endete eine mit `start` angenommene Aufgabe mit einer Ausnahme, die kein `wait()` geworfen hat, ist die Freigabe ein Programmfehler `ThreadError`, dessen Meldung `describe()` der Ausnahme enthält, wie in R-16.4. Die Freigabe eines Pools in einer seiner eigenen Aufgaben ist ein Programmfehler `ThreadError`.

**R-16.28 (Begrenzte Bereiche).** `Thread::scope(limit, body)` verhält sich wie `Thread::scope(body)` (R-16.11 bis R-16.13), aber höchstens `limit` Threads des Bereichs laufen gleichzeitig; weitere mit `Scope.spawn` gestartete Threads warten und laufen in der Reihenfolge ihrer `Scope.spawn`-Aufrufe an. Ein Wert unter 1 ist ein Programmfehler `ThreadError`.

**R-16.29 (Wartende Aufgaben).** Eine Aufgabe eines Pools oder ein Thread eines begrenzten Bereichs, der noch nicht angelaufen ist, zählt bei R-16.19 als wartender Thread, solange sein Pool oder Bereich so viele Aufgaben ausführt, wie er erlaubt (V-16.14). Alles vor `start`, `submit` oder `Scope.spawn` geschieht vor allem in der Aufgabe (R-16.18); alles in einer Aufgabe geschieht vor der Rückkehr des `wait()`, das auf sie wartet, und vor dem Ende der Freigabe ihres Pools.

**R-16.30 (Zahl der Kerne).** `Thread::cores()` liefert die Zahl der Prozessorkerne, die das Programm nutzen kann, mindestens 1 (V-16.15).

## 7. Zeitgrenzen und Auswahl

**R-16.31 (Zeitgrenzen).** `cres.sync` erhält Methoden mit Zeitgrenze; `Duration` ist `cres.time.Duration` (R-13.47):

```
export class Thread {
public:
    static void sleep(Duration time);
    nodiscard bool waitWithin(Duration timeout);
    // und die Mitglieder aus R-16.1 und R-16.24
}

export class Task<T : Transferable> {
public:
    nodiscard bool waitWithin(Duration timeout);
}

export class ThreadPool {
public:
    nodiscard bool waitWithin(Duration timeout);
}

export class Receiver<T : Transferable> {
public:
    T? tryReceive();
    T? receiveWithin(Duration timeout);
    nodiscard bool isClosed();
}
```

**R-16.32 (Ablauf).** Eine Methode mit Zeitgrenze wartet, bis ihre Bedingung erfüllt ist oder `timeout` auf der monotonen Uhr (R-13.48) verstrichen ist, je nachdem, was zuerst eintritt. Ist die Bedingung beim Aufruf erfüllt, kehrt sie sofort zurück; ist `timeout` null oder negativ, prüft sie nur. Nach Ablauf kehrt sie nicht vor `timeout` zurück, aber möglichst bald danach (V-16.16). `Thread::sleep(time)` wartet `time`, so genau das System es erlaubt; eine Dauer von null oder eine negative wartet nicht.

**R-16.33 (Empfangen ohne Warten und mit Zeitgrenze).** `tryReceive()` nimmt den ältesten Wert, wenn einer da ist, und liefert sonst sofort `null`. `receiveWithin(timeout)` wartet wie `receive()` (R-16.16), höchstens `timeout` lang, und liefert nach Ablauf `null`. `isClosed()` liefert `true`, wenn der Kanal leer und jeder Sender freigegeben ist; es wartet nicht. Liefert es einmal `true`, liefert es danach immer `true` (V-16.17).

**R-16.34 (Warten auf einen Thread mit Zeitgrenze).** `Thread.waitWithin(timeout)` und `Task.waitWithin(timeout)` warten höchstens `timeout`, bis der Thread geendet hat, und liefern `true`, wenn er geendet hat. Sie verbrauchen das Handle nicht und werfen keine Ausnahme des Threads: Ein folgendes `join()` kehrt sofort zurück und liefert das Ergebnis oder wirft die Ausnahme (R-16.3, R-16.5, V-16.18). Nach `join()` ist `waitWithin` ein Programmfehler `ThreadError`, ebenso der Aufruf eines Threads auf sein eigenes Handle.

**R-16.35 (Warten auf einen Pool mit Zeitgrenze).** `ThreadPool.waitWithin(timeout)` wartet wie `wait()` (R-16.26), höchstens `timeout` lang. Liefert es `true`, hat es dieselbe Wirkung wie `wait()`, einschließlich des erneuten Werfens; liefert es `false`, wirft es nicht, und der Pool behält die Ausnahmen für ein späteres `wait()` oder `waitWithin` (V-16.18). Aus einer Aufgabe desselben Pools ist es ein Programmfehler `ThreadError`.

**R-16.36 (Auswahl).** `cres.sync` stellt außerdem `Select` bereit:

```
export class Select {
public:
    static own Select open();
    i64 add<T : Transferable>(Receiver<T> receiver) mut;
    nodiscard i64 wait();
    nodiscard i64? waitWithin(Duration timeout);
}
```

Wie die übrigen Klassen von `cres.sync` gibt es `Select` nur als `own`-Wert; `new`, Ableiten und `copy` sind Fehler. `add(receiver)` meldet den Kanal von `receiver` an und liefert seinen Index, beginnend bei 0 in der Reihenfolge der Aufrufe. Die Leihe von `receiver` endet mit dem Aufruf (V-16.20). Ein Kanal darf mehrmals angemeldet werden und hat dann mehrere Indizes.

**R-16.37 (Warten auf Bereitschaft).** Ein angemeldeter Kanal ist bereit, wenn er einen Wert enthält oder geschlossen ist (R-16.33); ein Kanal, dessen Empfänger freigegeben ist, ist nie bereit (V-16.21, V-16.22). `wait()` wartet, bis ein angemeldeter Kanal bereit ist, und liefert seinen Index; `waitWithin(timeout)` ebenso, liefert aber nach Ablauf `null` (R-16.32). Sind mehrere bereit, ist nicht festgelegt, welcher Index gemeldet wird. `wait()` und `waitWithin` nehmen keinen Wert; den holt `tryReceive()` am Empfänger. `wait()` auf einem `Select` ohne angemeldeten Kanal ist ein Programmfehler `ThreadError`.

## 8. Geteilter Zustand

**R-16.38 (Sperren und atomare Werte).** `cres.sync` stellt außerdem Sperren und atomare Werte bereit (V-16.23 bis V-16.29):

```
export class Mutex<T : Transferable> {
public:
    static own Mutex<T> open(own T value);
    void lock(Func<mut T, void> body);
    R lock<R>(Func<mut T, R> body);
    void lockWhen(Func<T, bool> ready, Func<mut T, void> body);
    R lockWhen<R>(Func<T, bool> ready, Func<mut T, R> body);
    nodiscard bool lockWhenWithin(Duration timeout, Func<T, bool> ready, Func<mut T, void> body);
    R? lockWhenWithin<R>(Duration timeout, Func<T, bool> ready, Func<mut T, R> body);
    own Mutex<T> clone();
}

export class RwLock<T : Transferable> {
public:
    static own RwLock<T> open(own T value);
    void read(Func<T, void> body);
    R read<R>(Func<T, R> body);
    void write(Func<mut T, void> body);
    R write<R>(Func<mut T, R> body);
    own RwLock<T> clone();
}

export class AtomicI64 {
public:
    static own AtomicI64 open(i64 value);
    nodiscard i64 load();
    void store(i64 value);
    i64 add(i64 delta);
    i64 swap(i64 value);
    bool compareSet(i64 expected, i64 value);
    own AtomicI64 clone();
}

export class AtomicBool {
public:
    static own AtomicBool open(bool value);
    nodiscard bool load();
    void store(bool value);
    bool swap(bool value);
    bool compareSet(bool expected, bool value);
    own AtomicBool clone();
}
```

`Mutex` und `RwLock` heißen zusammen Sperren, `AtomicI64` und `AtomicBool` atomare Werte; der Wert in einer Sperre oder einem atomaren Wert heißt ihr Zustand.

**R-16.39 (Handles).** Sperren und atomare Werte sind Handles auf ihren Zustand. Wie die übrigen Klassen von `cres.sync` gibt es sie nur als `own`-Werte; `new`, Ableiten und `copy` sind Fehler. Keine ihrer Methoden ist eine `mut`-Methode (V-16.24): Auch ein geliehenes Handle lässt sich benutzen, etwa in einem Bereich (R-16.12). `open(value)` übernimmt `value` als Zustand. `clone()` liefert ein weiteres Handle auf denselben Zustand. Der Zustand wird freigegeben, wenn das letzte Handle auf ihn freigegeben wird, in dem Thread, der es freigibt (R-16.22).

**R-16.40 (Sperren).** `lock(body)` wartet, bis kein anderer Thread die Sperre hält, und hält sie dann. Danach ruft es `body` im aufrufenden Thread mit einer veränderlichen Leihe des Zustands auf, gibt die Sperre frei und liefert, was `body` liefert. Einen Zustand mit kopierbarem Typ (R-5.26), etwa `i64?` oder ein Enum ohne Daten, darf `body` ersetzen (`m.lock((mut i64? x) => { x = null; })`, R-8.19; für andere als Grundtypen und `string` seit dem 24.12.2026). Die Sperre wird auch freigegeben, wenn `body` mit einer Ausnahme endet oder abgewickelt wird (R-16.6); die Ausnahme geht weiter, und der Zustand bleibt, wie `body` ihn hinterlassen hat (V-16.26). Eine Leihe des Zustands kann den Aufruf nicht überdauern, weil Borrows nie in Feldern stehen und ein Lambda keinen Borrow auf einen Parameter zurückgibt (Ownership-Kernkalkül, Grundsatz 2; R-5.23). Solange ein Thread die Sperre hält, benutzt kein anderer Thread den Zustand.

**R-16.41 (Warten auf eine Bedingung).** `lockWhen(ready, body)` hält die Sperre wie `lock` und ruft dann `ready` mit einer lesenden Leihe des Zustands auf. Liefert `ready` `true`, ruft es `body` auf wie `lock`. Sonst gibt es die Sperre frei und wartet, bis ein anderer Thread einen Rumpf von `lock`, `lockWhen` oder `lockWhenWithin` derselben Sperre beendet hat, und versucht es dann erneut (V-16.25). `ready` läuft im wartenden Thread, während er die Sperre hält, und darf beliebig oft aufgerufen werden. `lockWhenWithin(timeout, ready, body)` wartet ebenso, höchstens `timeout` lang (R-16.32): Ruft es `body` auf, liefert die Form ohne Ergebnis `true` und die Form mit Ergebnis den Wert von `body`; läuft die Zeitgrenze vorher ab, liefern sie `false` bzw. `null`, ohne `body` aufzurufen. Mit einer Dauer von null oder einer negativen Dauer prüft `lockWhenWithin` nur einmal (V-16.16); ist die Sperre gerade gehalten, zählt das als Ablauf.

**R-16.42 (Lesen und Schreiben).** `RwLock.write(body)` verhält sich wie `Mutex.lock` (R-16.40). `read(body)` wartet, bis kein Thread die Sperre zum Schreiben hält oder darauf wartet, und ruft `body` mit einer lesenden Leihe des Zustands auf; mehrere Threads dürfen gleichzeitig lesen. Wartende Schreiber haben damit Vorrang vor neuen Lesern: Wartet `body` auf einen Thread, der dieselbe Sperre erst noch zum Lesen anfordert, ist das eine Verklemmung, sobald ein Schreiber wartet (R-16.19; präzisiert am 24.12.2026). Welcher wartende Thread sonst als Nächster an die Reihe kommt, ist nicht festgelegt.

**R-16.43 (Erneutes Anfordern).** Fordert ein Thread eine Sperre an, die er schon hält, ist das ein Programmfehler `ThreadError` (V-16.27): ein Aufruf von `lock`, `lockWhen`, `lockWhenWithin`, `read` oder `write` derselben Sperre über irgendein Handle in `body` oder `ready`, auch `read` in `read`.

**R-16.44 (Atomare Werte).** Jede Methode eines atomaren Werts ist unteilbar. `load()` liefert den Zustand, `store(value)` ersetzt ihn. `add(delta)` addiert `delta` und liefert den neuen Wert; ein Überlauf verhält sich wie bei `+` (R-4.14), und im Debugmodus bleibt der Zustand dann unverändert. `swap(value)` ersetzt den Zustand und liefert den alten. `compareSet(expected, value)` ersetzt den Zustand nur, wenn er gleich `expected` ist, und liefert, ob es ihn ersetzt hat. Alle Methoden sind sequenziell konsistent (V-16.28).

**R-16.45 (Übertragbar).** Sperren und atomare Werte sind übertragbar (R-16.7); ihr Typ-Parameter ist es nach R-16.38 immer. An einen anderen Thread gelangt ein Handle wie jeder übertragbare Wert: als Erfassung eines `own`-Lambdas, über `spawnWith` oder einen Kanal, meist als Ergebnis von `clone()`.

Beispiel: Ein Verbraucher nimmt Werte aus einem gemeinsamen Lager, sobald welche da sind; ein atomarer Wert zählt mit.

```
using cres.sync.Thread;
using cres.sync.Mutex;
using cres.sync.AtomicI64;

class Stock {
public:
    i64[] items = [];
}

i32 main(string[] args) {
    Mutex<Stock> stock = Mutex<Stock>::open(new Stock());
    AtomicI64 taken = AtomicI64::open(0);
    Mutex<Stock> forConsumer = stock.clone();
    AtomicI64 countForConsumer = taken.clone();
    Thread consumer = Thread::spawn(own () => {
        for (i64 i = 0; i < 3; i++) {
            i64 item = forConsumer.lockWhen((Stock s) => s.items.length > 0,
                                            (mut Stock s) => s.items.remove(0));
            discard countForConsumer.add(item);
        }
    });
    for (i64 i = 1; i <= 3; i++) {
        stock.lock((mut Stock s) => s.items.push(i * 10));
    }
    consumer.join();
    print(taken.load().toString());     // 60
    return 0;
}
```

`lockWhen` ersetzt die Bedingungsvariable: Der Verbraucher wartet ohne eigene Schleife, bis ein `lock` des Hauptthreads das Lager gefüllt hat. Nach `join()` sieht der Hauptthread alle Erhöhungen (R-16.18).

## 9. Beispiel

```
using cres.sync.Thread;
using cres.sync.Task;
using cres.sync.Scope;
using cres.sync.Channel;
using cres.sync.Sender;
using cres.sync.Receiver;

class Squares {
public:
    static i64 sumTo(i64 n) {
        (Sender<i64> tx, Receiver<i64> rx) = Channel<i64>::open(4);
        Task<i64> total = Thread::spawnWith(rx, own (own Receiver<i64> r) => {
            i64 sum = 0;
            i64? v = r.receive();
            while (v != null) {
                sum += v;
                v = r.receive();
            }
            return sum;
        });
        Squares::produce(tx, n);          // übernimmt den Sender und gibt ihn am Ende frei
        return total.join();
    }

    static void produce(own Sender<i64> tx, i64 n) {
        for (i64 i = 1; i <= n; i++) {
            discard tx.send(i * i);
        }
    }
}

i32 main(string[] args) {
    print(Squares::sumTo(10).toString());     // 385
    i64[] data = [1, 2, 3, 4];
    Thread::scope((mut Scope s) => {
        s.spawn(() => print("first " + data[0].toString()));
        s.spawn(() => print("last " + data[3].toString()));
    });
    return 0;
}
```

`sumTo` verschiebt den Empfänger mit `spawnWith` in den Thread, weil der Rumpf seine Arbeitsdaten ändert (V-16.2). `produce` besitzt den Sender; wenn es zurückkehrt, wird der Sender freigegeben, das letzte `receive()` liefert `null` (R-16.16), und das Ergebnis kommt über `join()`. In `main` leihen beide Threads des Bereichs `data` lesend; die beiden Zeilen dürfen in beliebiger Reihenfolge erscheinen (R-16.18), jede als Ganzes.

## 10. Änderungen an anderen Kapiteln

Mit diesem Kapitel haben sich die folgenden Stellen geändert (eingetragen am 27.11.2026):

| Stelle | Änderung |
|---|---|
| R-4.42, R-7.23 | die eingebaute Einschränkung `Transferable` (V-16.5) |
| R-7.28, R-10.18 | ein Typ-Parameter, der nur im Rückgabetyp eines Funktionsparameters steht, wird aus dem übergebenen Lambda abgeleitet |
| R-9.2 | neue Art `ThreadError` (V-16.7) |
| R-9.4 | von `Exception` abgeleitete Klassen müssen übertragbar sein (V-16.6, R-16.10) |
| R-12.4, R-12.6 | mehrere erlaubte Verhalten mit Threads; Ausgabeaufrufe werden nicht verzahnt (V-16.8) |
| R-12.12 | verweist auf dieses Kapitel statt „Version 1 hat keine Threads“ |
| Standardbibliothek | neuer Abschnitt `cres.sync` mit der Schnittstelle aus R-16.1 und R-16.24 (diese am 28.11.2026); Fahrplan Phase C |
| Standardbibliothek, Abschnitt 24 | nebenläufige Prozesse (R-13.62 bis R-13.69); R-16.6, R-16.7 und R-16.19 nennen ihr Warten und ihre Enden (eingetragen am 28.11.2026) |
| Ownership-Kernkalkül, Abschnitt 7 | Verweis auf R-16.7 und R-16.12; Sperren besitzen ihren Zustand (R-16.40, eingetragen am 2.12.2026) |
| R-12.12 | ein Objekt gehört zu einem Thread oder zu einer Sperre (R-16.38 bis R-16.45, eingetragen am 2.12.2026) |
| Standardbibliothek, Abschnitt 19 | `Mutex`, `RwLock`, `AtomicI64` und `AtomicBool` (eingetragen am 2.12.2026) |

Keine Änderung an `Cres.g4`: Threads, Bereiche, Pools, Kanäle, die Auswahl, Sperren und atomare Werte sind Klassen der Standardbibliothek.

## 11. Konformitätstests

Die Laufzeittests sind so geschrieben, dass ihre Ausgabe nicht von der Verzahnung abhängt: Entweder schreibt nur ein Thread, oder die Reihenfolge folgt aus R-16.18. Zähler über Sperren und atomare Werte geben erst nach `join()` aus. Der Testlauf führt jeden Laufzeittest dieses Kapitels dreimal je Modus aus.

| Regeln | Angenommen oder Laufzeit | Abgelehnt |
|---|---|---|
| R-16.1 bis R-16.3 | `l01_spawn_join`, `l02_task_result` | `n01_new_thread`, `n02_copy_task`, `n15_derive_thread` |
| R-16.2, V-16.2 | `l03_spawn_with_input` | – |
| R-16.2, R-16.11 Zwischenwerte im Rumpf (24.12.2026) | `l72_temporaries_of_thread_body` | – |
| R-16.3 | `l04_join_twice` (Laufzeit: `ThreadError`) | – |
| R-16.4 | `l05_release_waits`, `l06_release_with_exception` (Laufzeit: `ThreadError`) | – |
| R-16.4 mit R-12.11 und R-16.20 (24.12.2026) | `l89_cycle_of_handles` | – |
| R-16.5 | `l07_join_rethrows` | – |
| R-16.6 | `l08_program_error_in_thread` (Laufzeit: Exit-Code 2; die Destruktoren des anderen Threads laufen), `l70_program_error_while_scopes_open` (Laufzeit: Exit-Code 2), `l61_cancel_at_loop_end` (Laufzeit: Exit-Code 2) | – |
| R-16.6 Abbruchstellen (24.12.2026) | `l76_error_comes_before_awaited_value`, `l77_error_ends_scope_of_caller`, `l78_error_while_main_accepts`, `l79_error_while_main_writes`, `l83_cleanup_is_not_cancelled`, `l84_waiting_task_does_not_start_after_error` (Laufzeit: Exit-Code 2); Kapitel 13: `l294_error_in_thread_ends_running_process` | – |
| R-16.6 Threads in C-Aufrufen (24.12.2026) | `l74_error_while_thread_is_in_c`, `l75_error_while_main_is_in_c`, `l93_error_before_c_call_returns` (Laufzeit: Exit-Code 2) | – |
| R-16.6, R-16.13, R-16.27 mit R-9.14 (24.12.2026) | `l80_second_error_while_unwinding`, `l81_error_in_lost_exception_of_scope`, `l82_error_in_lost_exception_of_pool` (Laufzeit: Exit-Code 2) | – |
| R-16.7 bis R-16.9 | `a01_transferable_generic`, `a05_stream_generic_transferable`, `a06_transferable_collections`, `a07_transferable_derived`, `l57_thread_body_in_parentheses`, `l58_generic_base_transfer`, `l63_streams_across_threads` (Mixin-Typ mit sich selbst als Feldtyp), `a41_transferable_type_containing_itself`, `a44_transferable_sorted_collections` | `n03_capture_shared`, `n04_field_weak`, `n05_subclass_shared`, `n06_ordinary_lambda`, `n07_generic_without_constraint`, `n13_import_transferable`, `n30_stream_with_shared_field`, `n31_map_with_shared_value`, `n32_set_with_shared_part`, `n36_derived_not_transferable`, `n102_importer_through_another_mixin`, `n106_sorted_map_with_shared_value`, `n119_shared_field_with_hidden_subclass`, `n120_growing_type_beside_shared_tuple` |
| R-16.7 Tupel, Enums und Felder der Basisklassen (30.12.2026) | `a40_transferable_enum_and_tuple` | `n93_tuple_with_shared_element` bis `n95_shared_field_in_base_class` |
| R-16.7 Typargumente von Unterklassen und Mixins (30.12.2026) | `a08_transferable_matching_base`, `a09_transferable_matching_mixin`, `a12_transferable_shared_number_argument`, `a21_transferable_other_type_forms`, `a35_transferable_other_argument_types` | `n37_derived_from_vector_base_with_shared` bis `n42_importer_with_shared_field`, `n63_where_bound_of_checked_method`, `n70_array_argument_of_same_size`, `n71_shared_argument_of_base`, `n86_shared_field_in_class_and_subclass`, `n91_function_type_argument` |
| R-16.7, R-6.20 mehr als eine Belegung: `U?` mit `U = X?` (30.12.2026) | `a13_transferable_nullable_argument`, `a15_transferable_nullable_argument_and_bound`, `l95_matching_subclasses_across_threads`, `a42_transferable_subclass_with_first_binding` | `n47_nullable_argument_base` bis `n52_nullable_argument_fixed_elsewhere`, `n101_subclass_with_second_binding` |
| R-16.7, R-7.26 Schranken schließen Klassen aus, `Transferable` nicht (30.12.2026) | `a14_transferable_excluded_by_bound`, `a25_transferable_class_is_not_copyable`, `a26_transferable_bounds_of_equal_parameters`, `a33_transferable_bounds_in_generic_code`, `a36_transferable_three_bounds_of_equal_parameters`, `a43_transferable_bounds_in_fields_of_subclass` | `n53_bound_met_by_import` bis `n62_bound_transferable_in_generic_code`, `n72_bound_met_in_generic_code`, `n82_copyable_beside_another_bound`, `n88_new_constraint_in_generic_code` bis `n90_copyable_and_hashable_in_generic_code`, `n100_open_parameters_with_two_constraints` |
| R-16.7 tief geschachtelte und wachsende Typargumente (30.12.2026) | `a11_transferable_growing_type`, `a16_transferable_deep_arguments` bis `a19_transferable_growing_type_shared_number`, `a28_transferable_open_parameter_grows`, `a29_transferable_many_growing_types`, `a31_transferable_deep_arguments_in_generic_code`, `a34_transferable_deep_base_of_growing_class`, `a38_transferable_growing_over_four_classes`, `a46_transferable_as_many_growing_types_as_possible`, `a47_transferable_as_many_parts_as_possible`, `a48_transferable_deep_argument_through_two_mixins`, `a49_transferable_growing_types_with_open_argument`, `a50_transferable_parts_below_the_eighth_level` | `n43_growing_type_with_shared_part`, `n64_deep_arguments_base` bis `n67_growing_wide_arguments`, `n69_growing_arguments_shared_field`, `n74_growing_arguments_hidden_part`, `n79_open_parameter_grows`, `n80_many_growing_types_hidden`, `n92_hidden_part_of_growing_type`, `n99_shared_tuple_with_hidden_object`, `n104_growing_arguments_without_use`, `n107_eight_levels_base`, `n108_seven_levels_mixin`, `n109_too_many_parts_of_growing_type` |
| R-16.7 Typ-Parameter in generischem Code (30.12.2026) | `a20_transferable_repeated_argument_in_generic_code`, `a23_transferable_nullable_type_parameter`, `a24_transferable_equal_type_parameters`, `a27_transferable_open_parameter_in_a_circle`, `a30_transferable_many_bounds`, `a32_transferable_shared_part_of_type_parameter`, `a37_transferable_element_of_type_parameter`, `a39_transferable_type_parameter_fixed_by_match` | `n73_nullable_repeated_argument_in_generic_code`, `n75_open_parameter_differs_by_place` bis `n78_type_argument_of_transferable_type`, `n81_open_tuple_satisfies_bound`, `n83_nullable_argument_beside_itself` bis `n85_type_parameter_only_in_nested_argument`, `n87_nullable_argument_beside_itself_left_open`, `n103_bound_does_not_fix_parameter` |
| R-16.7 Handle-Typen (30.12.2026), Klassen der Bibliothek (31.12.2026) | Kapitel 15: `a03_handle_transferable`; `a51_transferable_classes_of_the_library` | `n110_scope_is_not_transferable` |
| R-16.7, R-16.8 `Transferable` schließt nichts aus, auch nicht in generischem Code (F-56, 31.12.2026) | `a52_transferable_bound_of_a_class_below`, `a53_transferable_type_named_for_another_parameter` | `n111_bound_of_a_class_below_says_nothing` bis `n115_head_names_the_type_of_a_parameter` |
| R-16.7 offene Typ-Parameter einer Unterklasse, deren Schranken wenig zulassen oder die ein Kopf festlegt (M71, 2.1.2027) | – | `n121_open_parameter_equal_to_number` bis `n123_class_fixes_open_transferable_parameter` |
| R-7.26 mit `Transferable`, neben einer Methode mit `where` (30.12.2026) | – | `n68_transferable_beside_where_method` |
| R-16.7, R-16.10 `shared` vor kopierbaren Typen (30.12.2026) | `a10_transferable_shared_copyable`, `l94_shared_copyable_across_threads` | `n44_shared_tuple_with_object` bis `n46_shared_type_parameter_in_generic_code` |
| R-16.10 | `a45_generic_exception_class` | `n08_exception_with_shared`, `n33_exception_with_function_map`, `n105_generic_exception_without_constraint` |
| R-16.11 bis R-16.13 | `l09_scope_borrows`, `l10_scope_exception`, `l56_map_shared_readers`, `l59_map_views_readers`, `l60_string_methods_first_in_threads` | `n09_scope_mut_borrow`, `n10_scope_local_borrow`, `n11_scope_change_borrowed`, `n14_scope_spawn_outside`, `n34_scope_borrows_shared_map` |
| R-16.11 mit R-12.8 | `l69_constants_first_read_in_threads` | – |
| R-16.14 bis R-16.17 | `a22_nullable_argument_beside_channel`, `l11_channel_order`, `l12_channel_closed`, `l13_receiver_gone`, `l14_clone_sender` | `n12_nullable_element`, `n29_nullable_element_through_parameter`, `n35_nullable_element_through_override` |
| R-16.14 an den Typen von Sender und Kanal (30.12.2026) | – | `n96_nullable_element_of_sender` bis `n98_nullable_element_of_own_sender` |
| R-16.14 Auflösung nach den Köpfen (R-7.17, §24ae, 1.1.2027) | – | `n118_channel_duty_does_not_drop_a_variant` |
| R-16.14 Typ-Parameter als Typargument einer Methode (1.1.2027) | – | `n116_type_parameter_becomes_element_of_a_channel` |
| R-16.9 gewöhnliches Lambda an `spawnWith` (1.1.2027) | – | `n117_plain_lambda_for_spawn_with` |
| R-16.14 | `l15_capacity_zero` (Laufzeit: `ThreadError`), `l73_channel_with_large_capacity` | – |
| R-16.18 | `l16_order_through_channel` | – |
| R-16.15, V-16.10 (24.12.2026) | `l87_very_long_sleep` (Laufzeit: Exit-Code 2), `l88_many_threads_wait` | – |
| R-16.19 | `l17_deadlock` (Laufzeit: `ThreadError`) | – |
| R-16.20 bis R-16.22 | `l18_end_waits`, `l19_destructor_thread` | – |
| R-16.5, R-16.13 mit R-9.12 (24.12.2026) | `l90_destructor_catches_in_thread` | – |
| R-16.21, R-16.23 (24.12.2026) | `l67_nested_calls_with_try_in_thread`, `l68_threads_one_after_another` | – |
| R-16.24, R-16.25 | `a02_pool_borrowed`, `l20_pool_submit`, `l22_pool_one_worker`, `l29_task_outlives_pool`, `l42_pool_capture_string`, `l43_pool_worker_yields`, `l62_generic_new_in_threads` | `n16_new_pool`, `n17_pool_ordinary_lambda`, `n18_pool_capture_shared` |
| R-16.25 | `l26_pool_workers_zero` (Laufzeit: `ThreadError`) | – |
| R-16.26 | `l21_pool_start_wait`, `l23_pool_wait_rethrows`, `l30_pool_wait_in_own_task` (Laufzeit: `ThreadError`) | – |
| R-16.26, R-16.35 später angenommene Aufgaben (24.12.2026) | `l85_wait_includes_later_tasks` | – |
| R-16.27 | `l24_pool_release_exception` (Laufzeit: `ThreadError`) | – |
| R-16.28 | `l27_bounded_scope`, `l31_scope_limit_zero` (Laufzeit: `ThreadError`) | – |
| R-16.29 | `l25_pool_deadlock` (Laufzeit: `ThreadError`) | – |
| R-16.30 | `l28_cores` | – |
| R-16.31, R-16.33 | `l32_try_receive`, `a03_select_add_borrow` | `n20_wait_within_unused` (R-8.15) |
| R-16.32 | `l33_receive_within`, `l64_first_clock_use_in_threads` | – |
| R-16.34 | `l34_wait_within_thread`, `l35_wait_within_after_join` (Laufzeit: `ThreadError`) | – |
| R-16.35 | `l36_pool_wait_within` | – |
| R-16.36, R-16.37 | `l37_select`, `l38_select_within`, `l39_select_without_channel` (Laufzeit: `ThreadError`) | `n19_new_select` |
| R-16.19 mit R-16.32 und R-16.37 | `l40_select_deadlock` (Laufzeit: `ThreadError`), `l41_timeout_no_deadlock` | – |
| R-16.38 bis R-16.40, R-16.45 | `l44_mutex_counter`, `l48_lock_exception_releases`, `l55_lock_value_destructor`, `l65_lock_state_copyable_values`, `a04_lock_result` | `n21_mutex_not_transferable`, `n22_new_mutex`, `n23_copy_mutex`, `n24_derive_mutex`, `n25_lock_borrow_escapes`, `n27_shared_thread`, `n28_shared_atomic` |
| R-16.40, R-16.42 Freigabe des Werts (24.12.2026) | `l66_lock_value_tuple_released` | – |
| R-16.38, R-16.40, R-16.42 ein Tupel als Zustand (24.12.2026) | `l71_tuple_as_lock_state` | – |
| R-16.41 | `l46_lock_when_queue`, `l47_lock_when_within` | `n26_ready_changes_state` |
| R-16.42 | `l49_rwlock_readers` | – |
| R-16.42 mit R-16.19 (24.12.2026) | `l86_waiting_writer_goes_first` (Laufzeit: `ThreadError`) | – |
| R-16.39 mit R-16.12 | `l50_lock_in_scope` | – |
| R-16.43 | `l53_lock_twice` (Laufzeit: `ThreadError`) | – |
| R-16.44 | `l45_atomic_counter`, `l51_compare_set`, `l52_atomic_overflow` (Laufzeit: `OverflowError`, nur Debugmodus) | – |
| R-16.19 mit R-16.40 | `l54_lock_deadlock` (Laufzeit: `ThreadError`; die Reihenfolge der Sperren erzwingen Kanäle) | – |

R-16.21 lässt sich nicht mit einem einzelnen Programm prüfen: Sie wiederholt R-12.10 für jeden Thread. R-16.23 prüfen alle Laufzeittests dieses Kapitels zusammen, weil sie in beiden Modi laufen, und `l43_pool_worker_yields` für einen Thread, der lange rechnet.

Die Tests für Abschnitt 7 prüfen Zeitgrenzen nur über Beziehungen, etwa: `receiveWithin` auf einem leeren, offenen Kanal liefert `null`, und `isClosed()` ist danach `false`. Die Tests für nebenläufige Prozesse (R-13.62 bis R-13.69) liegen in `conformance/ch13_standard_library/` (`l68` bis `l76`, `a17`, `n18`, `n19`).
