//! Eingebaute Teile der Standardbibliothek (Meilenstein M5, Kapitel 13).
//!
//! Die Klassen stehen als Cres-Quelltext in `std/cres/…`; Methoden, deren Rumpf dort
//! `fail("eingebaut")` ist, führt der Interpreter hier aus. Ihr Zustand liegt in den
//! Feldern des Objekts (`Obj::slots`) hinter den deklarierten Feldern:
//! - `Map`: je Eintrag ein `Entry`-Objekt (besitzt Schlüssel und Wert), in Einfügereihenfolge;
//! - `Set`: die Elemente in Einfügereihenfolge;
//! - `StringBuilder`: ein String;
//! - `File`: der Pfad.

use super::*;
use files::slash;
use std::cmp::Ordering;

/// Klassen und Methoden, die eingebaut sind.
const NATIVE_CLASSES: &[(&str, &str)] = &[
    ("cres.io", "Console"),
    ("cres.sync", "Thread"),
    ("cres.sync", "Task"),
    ("cres.sync", "Scope"),
    ("cres.sync", "ThreadPool"),
    ("cres.sync", "Channel"),
    ("cres.sync", "Sender"),
    ("cres.sync", "Receiver"),
    ("cres.sync", "Select"),
    ("cres.sync", "Mutex"),
    ("cres.sync", "RwLock"),
    ("cres.sync", "AtomicI64"),
    ("cres.sync", "AtomicBool"),
    ("cres.io", "File"),
    ("cres.io", "TextReader"),
    ("cres.io", "FileLines"),
    ("cres.io", "SaveFile"),
    ("cres.io", "Streams"),
    ("cres.io", "FileReader"),
    ("cres.io", "FileWriter"),
    ("cres.io", "Dir"),
    ("cres.io", "Path"),
    ("cres.text", "StringBuilder"),
    ("cres.text", "StringView"),
    ("cres.collections", "Map"),
    ("cres.collections", "Set"),
    ("cres.collections", "Vectors"),
    ("cres.fmt", "Fmt"),
    ("cres.math", "Math"),
    ("cres.env", "Env"),
    ("cres.env", "ElapsedTimer"),
    ("cres.time", "Clock"),
    ("cres.process", "Process"),
    ("cres.process", "Child"),
    ("cres.process", "ProcessWriter"),
    ("cres.process", "ProcessReader"),
    ("cres.net", "Sockets"),
    ("cres.tls", "TlsSockets"),
    // R-13.94, R-13.95: von cres.native kann ein interpretiertes Programm Parcel und
    // Native::callDepth nutzen (T-4.6); die übrigen Methoden gibt es nur in crescc.
    ("cres.native", "Native"),
    ("cres.native", "NativeLibrary"),
    ("cres.native", "Parcel"),
];

fn str_value(s: impl AsRef<str>) -> Value {
    Value::Str(Rc::from(s.as_ref()))
}

pub(crate) fn file_data(value: &Value) -> Vec<u8> {
    let bytes = |xs: &[Value]| xs.iter().map(|x| if let Value::Byte(b) = x { *b } else { 0 }).collect();
    match value {
        Value::Str(s) => s.as_bytes().to_vec(),
        Value::Slice(v, a, b) => bytes(&v.slots.borrow()[*a..*b]),
        Value::Obj(v, _) => bytes(&v.slots.borrow()),
        _ => Vec::new(),
    }
}

impl Interp {
    fn string_view(&mut self, method: &str, class: DefId, object: &ORef, args: &[Value]) -> R<Value> {
        let fields = object.slots.borrow();
        let [Value::Str(source), Value::I64(start), Value::I64(end), ..] = fields.as_slice() else {
            return Err(self.internal("invalid StringView"));
        };
        let text = &source[*start as usize..*end as usize];
        let view = |it: &mut Self, offset: usize, len: usize| {
            let begin = *start + offset as i64;
            let fields = vec![Value::Str(source.clone()), Value::I64(begin), Value::I64(begin + len as i64)];
            Value::Obj(it.raw_object(class, fields), Form::Own)
        };
        let part = || args[0].as_str().unwrap();
        let index = |n: usize| usize::try_from(args[n].as_i128().unwrap()).ok();
        match method {
            "length" => Ok(Value::I64(text.chars().count() as i64)),
            "charAt" => index(0).and_then(|i| text.chars().nth(i)).map(Value::Char)
                .ok_or_else(|| self.fatal("IndexError", "Index is outside the StringView")),
            "slice" => {
                let boundary = |i| text.char_indices().map(|(b, _)| b).chain(std::iter::once(text.len())).nth(i);
                match (index(0).and_then(boundary), index(1).and_then(boundary)) {
                    (Some(a), Some(b)) if a <= b => Ok(view(self, a, b - a)),
                    _ => Err(self.fatal("IndexError", "Range is outside the StringView")),
                }
            }
            "trim" | "trimEnd" => {
                let left = if method == "trim" { unicode::trim_start(text) } else { text };
                Ok(view(self, text.len() - left.len(), unicode::trim_end(left).len()))
            }
            "startsWith" => Ok(Value::Bool(text.starts_with(part()))),
            "endsWith" => Ok(Value::Bool(text.ends_with(part()))),
            "indexOf" => Ok(text.find(part()).map_or(Value::Null, |b| Value::I64(text[..b].chars().count() as i64))),
            "splitOnce" => match text.split_once(part()) {
                Some((left, right)) => Ok(Value::Tuple(vec![
                    view(self, 0, left.len()),
                    view(self, text.len() - right.len(), right.len()),
                ])),
                None => Ok(Value::Null),
            },
            "split" => {
                let mut parts = Vec::new();
                let mut begin = 0;
                for (end, separator) in text.match_indices(part()) {
                    parts.push(view(self, begin, end - begin));
                    begin = end + separator.len();
                }
                parts.push(view(self, begin, text.len() - begin));
                Ok(Value::Obj(self.new_vec(parts), Form::Own))
            }
            "toString" => Ok(if text.len() == source.len() { Value::Str(source.clone()) } else { str_value(text) }),
            _ => Err(self.internal(format!("StringView.{method}"))),
        }
    }

    /// Voller Name einer eingebauten Methode, sonst `None`.
    pub(crate) fn native_name(&self, m: &MethodInfo, method: &ast::MethodDecl) -> Option<String> {
        if m.owner == usize::MAX {
            return None;
        }
        let def = &self.p.defs[m.owner];
        if !NATIVE_CLASSES.contains(&(def.package.as_str(), def.name.as_str())) {
            return None;
        }
        // Konstruktoren und Methoden mit echtem Rumpf (etwa Entry) laufen normal.
        let body_is_native = method.body.as_ref().is_some_and(|b| {
            matches!(b.stmts.first().map(|s| &s.kind), Some(S::Expr(ast::ExprStmt::Expr(e))) if matches!(&e.kind, E::Call { callee, .. } if matches!(&callee.kind, E::Name(n) if n.name == "fail")))
        });
        body_is_native.then(|| format!("{}.{}.{}", def.package, def.name, m.name))
    }

    pub(crate) fn std_throw(&mut self, class: &str, args: &mut [Value]) -> R<Value> {
        let Some(d) = self.p.std_def(class) else { return Err(self.internal(format!("{class} is missing"))) };
        let ctor = self.p.defs[d].ctors.iter().find(|c| c.params.len() == args.len()).map(|c| Ctor { ast: c.ast, params: c.params.clone() });
        let o = self.new_object(d, ctor, args)?;
        Err(Flow::Throw(Value::Obj(o, Form::Own), self.trace()))
    }

    pub(crate) fn io_error(&mut self, msg: String, path: &str) -> R<Value> {
        self.std_throw("cres.core.IOException", &mut [str_value(msg), str_value(path)])
    }

    /// Führt `step` für `Dir::create` oder `Dir::createNew` aus, begrenzt oft, solange sich ein neuer
    /// Versuch lohnt (R-13.20, R-13.96). Während des Wartens laufen die anderen Threads.
    fn create_directory<T>(&mut self, step: impl Fn() -> Result<T, (files::Again, std::io::Error)>) -> R<std::io::Result<T>> {
        let mut tries = 1;
        loop {
            match step() {
                Ok(done) => return Ok(Ok(done)),
                Err((again, e)) if again == files::Again::Never || tries >= files::CLAIM_TRIES => return Ok(Err(e)),
                Err((files::Again::Later, _)) => drop(self.sleep_nanos(files::CLAIM_PAUSE_NANOS)?),
                Err(_) => {}
            }
            tries += 1;
        }
    }

    /// Objekt ohne Konstruktor anlegen (für eingebaute Rückgabewerte).
    pub(crate) fn raw_object(&mut self, d: DefId, slots: Vec<Value>) -> ORef {
        let o = Rc::new(Obj { class: Some(d), slots: RefCell::new(slots), rc: Cell::new(0), alive: Cell::new(true), dying: Cell::new(false), lock: Cell::new(0), targs: RefCell::new(Vec::new()), index: Default::default(), cell: false });
        self.register(&o);
        o
    }

    /// Programm und Argumente eines Prozesses, vor dem Start geprüft (R-13.43); mit `bind` endet er mit
    /// dem Aufrufer
    pub(crate) fn process_command(&mut self, args: &[Value], work_index: usize, bind: bool) -> R<Result<std::process::Command, Value>> {
        let program = args.first().map(to_text).unwrap_or_default();
        let list: Vec<String> = match args.get(1) {
            Some(Value::Obj(v, _)) => v.slots.borrow().iter().map(to_text).collect(),
            Some(Value::Slice(v, a, b)) => v.slots.borrow()[*a..*b].iter().map(to_text).collect(),
            _ => Vec::new(),
        };
        let work = args.get(work_index).and_then(|v| v.as_str().map(str::to_string));
        let exe = files::find_program(&program);
        let fault = if program.contains('\0') || list.iter().any(|a| a.contains('\0')) {
            "the program or an argument contains a NUL character".to_string()
        } else if let Some(why) = files::path_fault(&program) {
            why.to_string()
        } else if let Some(dir) = work.as_ref().filter(|d| files::path_fault(d).is_some() || !std::path::Path::new(d).is_dir()) {
            format!("working directory {dir} does not exist")
        } else if exe.is_none() {
            "program not found".to_string()
        } else if exe.as_deref().is_some_and(files::is_batch) && list.iter().any(|a| a.contains(['\r', '\n'])) {
            // cmd.exe bricht die Zeile dort ab
            "an argument for a batch file must not contain a line break".to_string()
        } else {
            String::new()
        };
        let Some(exe) = exe.filter(|_| fault.is_empty()) else {
            return self.io_error(format!("{program}: {fault}"), &program).map(Err);
        };
        let mut command = files::launch(&exe, &list);
        if let Some(dir) = work {
            command.current_dir(dir);
        }
        if bind {
            bind_to_caller::before_spawn(&mut command);
        }
        files::exec_itself(&mut command);
        Ok(Ok(command))
    }

    pub(crate) fn exit_code(status: std::process::ExitStatus) -> i32 {
        match status.code() {
            Some(code) => code,
            None => {
                #[cfg(unix)]
                {
                    use std::os::unix::process::ExitStatusExt;
                    128 + status.signal().unwrap_or(0)
                }
                #[cfg(not(unix))]
                {
                    -1
                }
            }
        }
    }

    /// `Process::call(program, args, workDir)` (R-13.43): erbt die Standardströme, liefert den Exit-Code.
    fn process_call(&mut self, args: &[Value]) -> R<Value> {
        let program = args.first().map(to_text).unwrap_or_default();
        let mut command = match self.process_command(args, 2, true)? {
            Ok(command) => command,
            Err(v) => return Ok(v),
        };
        let mut child = match command.spawn() {
            Ok(child) => child,
            Err(e) => return self.io_error(format!("{program}: {e}"), &program),
        };
        bind_to_caller::after_spawn(&child);
        match self.wait_process(&mut child)? {
            Ok(status) => Ok(Value::I32(Self::exit_code(status))),
            Err(e) => self.io_error(format!("{program}: {e}"), &program),
        }
    }

    /// `Process::run(program, args, input, workDir)` (R-13.43): Standardein- und -ausgaben über
    /// temporäre Dateien. Große Ein- und Ausgaben verklemmen so nicht, und das Warten endet mit dem
    /// Prozess, nicht erst mit seinen Kindprozessen, denen die Ausgabe noch offen steht.
    fn process_run(&mut self, args: &[Value]) -> R<Value> {
        use std::io::{Seek, Write};
        let program = args.first().map(to_text).unwrap_or_default();
        let input = args.get(2).map(to_text).unwrap_or_default();
        let mut command = match self.process_command(args, 3, false)? {
            Ok(command) => command,
            Err(v) => return Ok(v),
        };
        let mut start = || -> std::io::Result<(std::process::Child, [std::fs::File; 2])> {
            let mut source = files::temp_file()?;
            source.write_all(input.as_bytes())?;
            source.rewind()?;
            let outputs = [files::temp_file()?, files::temp_file()?];
            command.stdin(source).stdout(outputs[0].try_clone()?).stderr(outputs[1].try_clone()?);
            Ok((command.spawn()?, outputs))
        };
        let done = match start() {
            Ok((mut child, outputs)) => self.wait_process(&mut child)?.and_then(|status| {
                let text = |file| files::content(file).map(|bytes| String::from_utf8_lossy(&bytes).into_owned());
                Ok((status, [text(&outputs[0])?, text(&outputs[1])?]))
            }),
            Err(e) => Err(e),
        };
        let (status, [stdout, stderr]) = match done {
            Ok(done) => done,
            Err(e) => return self.io_error(format!("{program}: {e}"), &program),
        };
        let Some(d) = self.p.std_def("cres.process.ProcessResult") else { return Err(self.internal("ProcessResult is missing")) };
        let fields = vec![Value::I32(Self::exit_code(status)), str_value(stdout), str_value(stderr)];
        Ok(Value::Obj(self.raw_object(d, fields), Form::Own))
    }

    /// Text eines `StringBuilder`: die angehängten Stücke stehen der Reihe nach in den Fächern
    /// (M17, damit `append` nicht jedes Mal den ganzen Text kopiert).
    /// Legt Bytes an den Anfang eines Bereichs oder Vektors (Ziel einer eingebauten Methode).
    fn put_bytes(target: &Value, bytes: &[u8]) {
        let (v, start) = match target {
            Value::Slice(v, a, _) => (v, *a),
            Value::Obj(v, _) => (v, 0),
            _ => return,
        };
        let mut slots = v.slots.borrow_mut();
        for (i, b) in bytes.iter().enumerate() {
            slots[start + i] = Value::Byte(*b);
        }
    }

    fn sb_text(o: &ORef) -> String {
        let slots = o.slots.borrow();
        let mut s = String::with_capacity(slots.iter().map(|v| v.as_str().map_or(0, str::len)).sum());
        for v in slots.iter() {
            if let Some(x) = v.as_str() {
                s.push_str(x);
            }
        }
        s
    }

    /// Hashwert eines Schlüssels: eingebaut für primitive Werte und Strings, sonst `hash()` (R-13.8).
    fn hash_value(&mut self, v: &Value) -> R<i64> {
        // M63 (R-4.50): Ein geteilter Wert hasht nach seinem Inhalt
        if v.cell().is_some() {
            let held = self.lend([v]);
            let inner = v.clone().opened();
            let r = self.hash_value(&inner);
            Self::release_all(&held);
            return r;
        }
        if let Value::Tuple(xs) = v {
            // M50 (R-4.50): aus den Hashwerten der Elemente
            let mut h: i64 = 17;
            for x in xs {
                h = h.wrapping_mul(31).wrapping_add(self.hash_value(x)?);
            }
            return Ok(h);
        }
        if prim_of_value(v).is_some() || matches!(v, Value::Enum(..)) {
            return Ok(self.prim_mixin("hash", v, &[]).and_then(|r| r.ok()).and_then(|x| x.as_i128()).unwrap_or(0) as i64);
        }
        let Some(d) = v.obj().and_then(|o| o.class) else { return Ok(0) };
        let m = self.p.methods_of(&Ty::Named(d, Vec::new()), "hash").into_iter().find(|m| m.params.is_empty() && m.has_body);
        match m {
            Some(m) => {
                let held = self.lend([v]);
                let r = self.call_method(&m, Some(v.view()), &mut []);
                Self::release_all(&held);
                Ok(r?.as_i128().unwrap_or(0) as i64)
            }
            None => Ok(0),
        }
    }

    /// Schlüssel des Eintrags am Platz `i` (Map) bzw. das Element (Set).
    fn key_at(o: &ORef, i: usize, map: bool) -> Value {
        let it = o.slots.borrow()[i].view();
        // Map-Einträge und die geteilten Set-Einträge für nicht kopierbare Werte
        // besitzen den Schlüssel im ersten Feld. Einfache Set-Werte liegen direkt im Slot.
        if map || matches!(it, Value::Obj(..)) {
            it.obj().map(|e| e.slots.borrow()[0].view()).unwrap_or(Value::Null)
        } else {
            it
        }
    }

    /// `hash`, `equals` oder die Factory endet mit `e`: Die übergebenen Werte gehören niemandem mehr
    /// und werden in der Reihenfolge von `vs` freigegeben (R-12.11), ein Wert vor seinem Schlüssel.
    fn give_back<T>(&mut self, e: Flow, vs: impl IntoIterator<Item = Value>) -> R<T> {
        let mut r = Err(e);
        for x in vs {
            let d = self.drop_value(x);
            r = self.after_drop(r, d);
        }
        r
    }

    /// Set.add: nimmt `x` auf, wenn es fehlt; sonst wird `x` freigegeben.
    fn set_add(&mut self, o: &ORef, x: Value) -> R<()> {
        let (h, found) = match self.locate(o, &x, false) {
            Ok(found) => found,
            Err(e) => return self.give_back(e, [x]),
        };
        if found.is_some() {
            return self.drop_value(x);
        }
        Self::add_to_index(o, h);
        let entry = if self.plain_value(&x) {
            x
        } else {
            let holder = self.new_vec(vec![x]);
            holder.rc.set(1);
            Value::Obj(holder, Form::Shared)
        };
        o.slots.borrow_mut().push(entry);
        Ok(())
    }

    /// Platz des Eintrags mit dem Schlüssel (Map) bzw. des Elements (Set), über den Hash-Index.
    fn find(&mut self, o: &ORef, key: &Value, map: bool) -> R<Option<usize>> {
        Ok(self.locate(o, key, map)?.1)
    }

    /// Wie `find`, mit dem Hashwert des Schlüssels: `hash` läuft je Operation einmal (R-13.17)
    fn locate(&mut self, o: &ORef, key: &Value, map: bool) -> R<(i64, Option<usize>)> {
        let h = self.hash_value(key)?;
        Ok((h, self.find_hashed(o, h, key, map)?))
    }

    /// Wie `find`, mit dem Hashwert `h` des Schlüssels
    fn find_hashed(&mut self, o: &ORef, h: i64, key: &Value, map: bool) -> R<Option<usize>> {
        let cands = o.index.borrow().at.get(&h).cloned().unwrap_or_default();
        if self.several_cmp() {
            let def = self.p.std_def(if map { "cres.collections.Map" } else { "cres.collections.Set" });
            self.cmp_ty = def.and_then(|d| self.args_of(o, d).into_iter().next());
        }
        for i in cands {
            let k = Self::key_at(o, i, map);
            if self.equal_as(&k, key, true)? {
                return Ok(Some(i));
            }
        }
        Ok(None)
    }

    /// Trägt den nächsten Platz unter dem Hashwert `h` ein
    fn add_to_index(o: &ORef, h: i64) {
        let pos = o.slots.borrow().len();
        o.index.borrow_mut().at.entry(h).or_default().push(pos);
    }

    pub(crate) fn native(&mut self, name: &str, m: &MethodInfo, this: Option<Value>, args: &mut [Value]) -> R<Value> {
        let text = |args: &[Value], i: usize| args.get(i).map(to_text).unwrap_or_default();
        let o = this.as_ref().and_then(|t| t.obj().cloned());
        let int = |args: &[Value], i: usize| args.get(i).and_then(Value::as_i128).unwrap_or(0);
        // R-16.6: Ein Methodenaufruf ist eine Abbruchstelle. cres.sync prüft an seinen eigenen
        // Stellen; dort und in cres.native gehen Werte mit own hinein.
        if self.w.cancelled() && !name.starts_with("cres.sync.") && !name.starts_with("cres.native.") {
            self.cancel_point()?;
        }
        if let Some(method) = name.strip_prefix("cres.text.StringView.") {
            return self.string_view(method, m.owner, &o.unwrap(), args);
        }
        if let Some(method) = name.strip_prefix("cres.process.").filter(|m| !m.starts_with("Process.") || *m == "Process.start") {
            return self.native_child(method, o, args);
        }
        if let Some(method) = name.strip_prefix("cres.sync.") {
            return self.native_sync(method, m, o, args);
        }
        if let Some(method) = name.strip_prefix("cres.net.Sockets.") {
            return self.native_net(method, args);
        }
        if let Some(method) = name.strip_prefix("cres.tls.TlsSockets.") {
            return self.native_tls(method, args);
        }
        for i in 0..files::path_arguments(name) {
            let path = text(args, i);
            match files::path_fault(&path) {
                Some(_) if name.ends_with(".exists") => return Ok(Value::Bool(false)),
                Some(why) => return self.io_error(format!("{path}: {why}"), &path),
                None => {}
            }
        }
        match name {
            // ---------------------------------------------------------------- cres.native (R-13.94, R-13.95)
            "cres.native.Parcel.put" => {
                // Alle Threads des Interpreters teilen sich dieselben Werte: Das Paket ist ein Fach.
                let Some(o) = o else { return Err(self.internal("Parcel without an object")) };
                let value = args.first_mut().map(take_argument).unwrap_or(Value::Null);
                let mut slots = o.slots.borrow_mut();
                slots[0] = value;
                slots[1] = Value::Bool(true);
                Ok(Value::Void)
            }
            "cres.native.Parcel.open" => {
                let Some(o) = o else { return Err(self.internal("Parcel without an object")) };
                if !matches!(o.slots.borrow()[1], Value::Bool(true)) {
                    return Err(self.fatal("NativeError", "The parcel is empty"));
                }
                let mut slots = o.slots.borrow_mut();
                slots[1] = Value::Bool(false);
                Ok(std::mem::replace(&mut slots[0], Value::I64(0)))
            }
            "cres.native.Native.callDepth" => {
                // nie weniger als die garantierten Aufrufe (R-12.10), höchstens eine Million
                let depth = (int(args, 0).clamp(MAX_DEPTH as i128, 1_000_000)) as usize;
                CALL_DEPTH.store(depth, std::sync::atomic::Ordering::Relaxed);
                Ok(Value::Void)
            }
            "cres.native.NativeLibrary.isAvailable" | "cres.native.NativeLibrary.problem" | "cres.native.NativeLibrary.file" => {
                // R-13.97: die erste Frage lädt die optionale Bibliothek (R-15.22)
                let lib = text(args, 0);
                let natives = self.w.st().natives.clone();
                let Some(answer) = natives.as_ref().and_then(|n| n.ask(self.p, &lib)) else {
                    return Err(self.fatal("NativeError", format!("\"{lib}\" is not an optional C library of this program")));
                };
                Ok(match (name, answer) {
                    ("cres.native.NativeLibrary.isAvailable", a) => Value::Bool(a.is_ok()),
                    ("cres.native.NativeLibrary.problem", Err(m)) => Value::Str(Rc::from(m.as_str())),
                    ("cres.native.NativeLibrary.file", Ok(f)) => Value::Str(Rc::from(f.as_str())),
                    _ => Value::Null,
                })
            }
            n if n.starts_with("cres.native.Native.") => {
                Err(self.fatal("NativeError", format!("{} is only available in crescc", &n[12..])))
            }
            // ---------------------------------------------------------------- cres.io
            "cres.io.Console.write" => {
                self.output(&text(args, 0))?;
                Ok(Value::Void)
            }
            "cres.io.Console.error" => {
                self.w.st().console.write_stderr(&format!("{}\n", text(args, 0)));
                Ok(Value::Void)
            }
            "cres.io.Console.readLine" => {
                Ok(self.read_line_threads()?.map_or(Value::Null, str_value))
            }
            "cres.io.Console.read" => {
                let Some(Value::I64(count)) = args.first() else { return Err(self.internal("Console.read without a count")) };
                if *count < 0 {
                    return self.std_throw("cres.core.ArgumentException", &mut [str_value("Console::read needs a count of at least 0")]);
                }
                let count = *count as usize;
                Ok(str_value(self.read_bytes_threads(count)?))
            }
            "cres.io.File.open" => {
                let path = text(args, 0);
                if !std::path::Path::new(&path).is_file() {
                    return self.io_error(format!("File not found: {path}"), &path);
                }
                // R-13.19: Ob sich die Datei zum Lesen öffnen lässt, zeigt sich schon bei open.
                let file = match std::fs::File::open(&path) {
                    Ok(file) => file,
                    Err(e) => return self.io_error(format!("{path}: {e}"), &path),
                };
                let object = self.raw_object(m.owner, vec![str_value(&path)]);
                self.w.st().files.insert(Rc::as_ptr(&object), file);
                Ok(Value::Obj(object, Form::Own))
            }
            "cres.io.File.close" => {
                self.w.st().files.remove(&Rc::as_ptr(&o.unwrap()));
                Ok(Value::Void)
            }
            "cres.io.FileLines.open" => {
                let path = text(args, 0);
                let file = match files::open_input(&path) {
                    Ok(file) => file,
                    Err(e) => return self.io_error(format!("{path}: {e}"), &path),
                };
                let Some(class) = self.p.std_def("cres.io.FileLines") else { return Err(self.internal("FileLines is missing")) };
                let object = self.raw_object(class, vec![str_value(&path)]);
                self.w.st().text_readers.insert(Rc::as_ptr(&object), files::LineFile::new(file));
                Ok(Value::Obj(object, Form::Own))
            }
            "cres.io.FileLines.close" => {
                self.w.st().text_readers.remove(&Rc::as_ptr(&o.unwrap()));
                Ok(Value::Void)
            }
            "cres.io.FileLines.readRest" => {
                let object = o.unwrap();
                let Some(reader) = self.w.st().text_readers.get_mut(&Rc::as_ptr(&object)) else {
                    return Err(self.internal("TextReader without a file"));
                };
                let rest = match reader.read_rest() {
                    Ok(rest) => rest,
                    Err(e) => {
                        let path = Self::sb_text(&object);
                        return self.io_error(format!("{path}: {e}"), &path);
                    }
                };
                match String::from_utf8(rest) {
                    Ok(s) => Ok(str_value(s)),
                    Err(e) => {
                        // R-13.140: readAll verbraucht dann nichts, readLine liefert danach Zeile für Zeile
                        reader.unread(e.into_bytes());
                        self.std_throw("cres.core.FormatException", &mut [str_value(format!("{}: Invalid UTF-8", Self::sb_text(&object)))])
                    }
                }
            }
            "cres.io.FileLines.readLine" => {
                let object = o.unwrap();
                let Some(reader) = self.w.st().text_readers.get_mut(&Rc::as_ptr(&object)) else {
                    return Err(self.internal("TextReader without a file"));
                };
                let mut line = match reader.read_line() {
                    Ok(line) if line.is_empty() => return Ok(Value::Null),
                    Ok(line) => line,
                    Err(e) => {
                        let path = Self::sb_text(&object);
                        return self.io_error(format!("{path}: {e}"), &path);
                    }
                };
                if line.last() == Some(&b'\n') {
                    line.pop();
                    if line.last() == Some(&b'\r') { line.pop(); }
                }
                match String::from_utf8(line) {
                    Ok(s) => Ok(str_value(s)),
                    Err(_) => self.std_throw("cres.core.FormatException", &mut [str_value(format!("{}: Invalid UTF-8", Self::sb_text(&object)))]),
                }
            }
            // ---------------------------------------------------------------- Byteströme (Abschnitt 33)
            "cres.io.File.openReader" => {
                let path = text(args, 0);
                let file = match files::open_input(&path) {
                    Ok(file) => file,
                    Err(e) => return self.io_error(format!("{path}: {e}"), &path),
                };
                let Some(class) = self.p.std_def("cres.io.FileReader") else { return Err(self.internal("FileReader is missing")) };
                let object = self.raw_object(class, vec![str_value(&path)]);
                self.w.st().file_readers.insert(Rc::as_ptr(&object), file);
                Ok(Value::Obj(object, Form::Own))
            }
            "cres.io.File.openWriter" | "cres.io.File.openAppender" => {
                let path = text(args, 0);
                let mut options = std::fs::OpenOptions::new();
                if name.ends_with("Appender") { options.append(true).create(true); } else { options.write(true).create(true).truncate(true); }
                let file = match options.open(&path) {
                    Ok(file) => file,
                    Err(e) => return self.io_error(format!("{path}: {e}"), &path),
                };
                let Some(class) = self.p.std_def("cres.io.FileWriter") else { return Err(self.internal("FileWriter is missing")) };
                let object = self.raw_object(class, vec![str_value(&path)]);
                self.w.st().file_writers.insert(Rc::as_ptr(&object), std::io::BufWriter::with_capacity(65536, file));
                Ok(Value::Obj(object, Form::Own))
            }
            "cres.io.FileReader.close" => {
                self.w.st().file_readers.remove(&Rc::as_ptr(&o.unwrap()));
                Ok(Value::Void)
            }
            "cres.io.FileReader.readInto" | "cres.io.FileReader.position" | "cres.io.FileReader.size" | "cres.io.FileReader.seekTo" => {
                use std::io::{Read, Seek};
                let object = o.unwrap();
                let path = Self::sb_text(&object);
                let wanted = match args.first() {
                    Some(Value::Slice(_, a, b)) => b - a,
                    Some(Value::Obj(v, _)) => v.slots.borrow().len(),
                    Some(Value::I64(pos)) => *pos as usize,
                    _ => 0,
                };
                let Some(file) = self.w.st().file_readers.get_mut(&Rc::as_ptr(&object)) else {
                    return Err(self.internal("FileReader without a file"));
                };
                let result = match name {
                    "cres.io.FileReader.position" => file.stream_position().map(|n| Value::I64(n as i64)),
                    "cres.io.FileReader.size" => file.metadata().map(|m| Value::I64(m.len() as i64)),
                    "cres.io.FileReader.seekTo" => file.seek(std::io::SeekFrom::Start(wanted as u64)).map(|_| Value::Void),
                    _ => {
                        let mut bytes = vec![0u8; wanted];
                        let got = loop {
                            match file.read(&mut bytes) {
                                Err(e) if e.kind() == std::io::ErrorKind::Interrupted => continue,
                                other => break other,
                            }
                        };
                        got.map(|n| {
                            Self::put_bytes(&args[0], &bytes[..n]);
                            Value::I64(n as i64)
                        })
                    }
                };
                match result {
                    Ok(v) => Ok(v),
                    Err(e) => self.io_error(format!("{path}: {e}"), &path),
                }
            }
            "cres.io.FileWriter.close" => {
                // Das Schließen schreibt aus, was noch im Puffer liegt; ein Fehler geht verloren (wie fclose).
                self.w.st().file_writers.remove(&Rc::as_ptr(&o.unwrap()));
                Ok(Value::Void)
            }
            "cres.io.FileWriter.writeBytes" | "cres.io.FileWriter.sync" => {
                use std::io::Write;
                let object = o.unwrap();
                let path = Self::sb_text(&object);
                let data = args.first().map(file_data).unwrap_or_default();
                let Some(file) = self.w.st().file_writers.get_mut(&Rc::as_ptr(&object)) else {
                    return Err(self.internal("FileWriter without a file"));
                };
                let result = if name.ends_with(".sync") { file.flush() } else { file.write_all(&data) };
                match result {
                    Ok(()) => Ok(Value::Void),
                    Err(e) => self.io_error(format!("{path}: {e}"), &path),
                }
            }
            "cres.io.Streams.copyBytes" => {
                let source = file_data(&args[1]);
                let room = match &args[0] {
                    Value::Slice(_, a, b) => b - a,
                    Value::Obj(v, _) => v.slots.borrow().len(),
                    _ => 0,
                };
                let n = room.min(source.len());
                Self::put_bytes(&args[0], &source[..n]);
                Ok(Value::I64(n as i64))
            }
            "cres.io.Streams.zeros" => {
                let n = int(args, 0);
                if n < 0 {
                    return self.std_throw("cres.core.ArgumentException", &mut [str_value(format!("the number of bytes must be at least 0: {n}"))]);
                }
                Ok(Value::Obj(self.new_vec(vec![Value::Byte(0); n as usize]), Form::Own))
            }
            "cres.io.Streams.lossy" => Ok(str_value(String::from_utf8_lossy(&file_data(&args[0])))),
            "cres.io.Streams.consoleRead" => {
                let room = match &args[0] {
                    Value::Slice(_, a, b) => b - a,
                    Value::Obj(v, _) => v.slots.borrow().len(),
                    _ => 0,
                };
                if room == 0 {
                    return Ok(Value::I64(0));
                }
                let bytes = match self.read_some_threads(room)? {
                    Ok(bytes) => bytes,
                    Err(e) => return self.io_error(format!("stdin: {e}"), "stdin"),
                };
                Self::put_bytes(&args[0], &bytes);
                Ok(Value::I64(bytes.len() as i64))
            }
            "cres.io.Streams.consoleWrite" => {
                let error = matches!(args.first(), Some(Value::Bool(true)));
                let st = self.w.st();
                if !error && st.output_lost {
                    return Ok(Value::Void);
                }
                match st.console.write_bytes(error, &file_data(&args[1])) {
                    Ok(()) => Ok(Value::Void),
                    Err(e) => {
                        let which = if error { "stderr" } else { "stdout" };
                        self.io_error(format!("{which}: {e}"), which)
                    }
                }
            }
            "cres.io.Streams.consoleFlush" => Ok(Value::Void),
            "cres.io.Console.input" => {
                let Some(class) = self.p.std_def("cres.io.ConsoleReader") else { return Err(self.internal("ConsoleReader is missing")) };
                Ok(Value::Obj(self.raw_object(class, Vec::new()), Form::Own))
            }
            "cres.io.Console.output" | "cres.io.Console.errorOutput" => {
                let Some(class) = self.p.std_def("cres.io.ConsoleWriter") else { return Err(self.internal("ConsoleWriter is missing")) };
                Ok(Value::Obj(self.raw_object(class, vec![Value::Bool(name.ends_with("errorOutput"))]), Form::Own))
            }
            "cres.io.File.readAllText" | "cres.io.File.readAllBytes" => {
                let object = o.unwrap();
                let path = Self::sb_text(&object);
                let Some(file) = self.w.st().files.get(&Rc::as_ptr(&object)) else { return Err(self.internal("File without a file")) };
                let bytes = match files::read_whole(file) {
                    Ok(b) => b,
                    Err(e) => return self.io_error(format!("{path}: {e}"), &path),
                };
                if name.ends_with("Bytes") {
                    let v: Vec<Value> = bytes.into_iter().map(Value::Byte).collect();
                    return Ok(Value::Obj(self.new_vec(v), Form::Own));
                }
                match String::from_utf8(bytes) {
                    Ok(s) => Ok(str_value(s)),
                    Err(_) => self.std_throw("cres.core.FormatException", &mut [str_value(format!("{path}: Invalid UTF-8"))]),
                }
            }
            "cres.io.File.writeText" | "cres.io.File.writeBytes" => {
                let path = text(args, 0);
                let data = file_data(&args[1]);
                match std::fs::write(&path, data) {
                    Ok(()) => Ok(Value::Void),
                    Err(e) => self.io_error(format!("{path}: {e}"), &path),
                }
            }
            // ---------------------------------------------------------------- cres.io Datei-Operationen (R-13.31)
            "cres.io.File.appendText" => {
                let path = text(args, 0);
                let data = text(args, 1);
                let r = std::fs::OpenOptions::new().append(true).create(true).open(&path)
                    .and_then(|mut f| std::io::Write::write_all(&mut f, data.as_bytes()));
                match r {
                    Ok(()) => Ok(Value::Void),
                    Err(e) => self.io_error(format!("{path}: {e}"), &path),
                }
            }
            "cres.io.File.copyFile" => {
                let (from, to) = (text(args, 0), text(args, 1));
                match files::copy(&from, &to) {
                    Ok(n) => Ok(Value::I64(n)),
                    Err((at_target, e)) => {
                        let path = if at_target { to } else { from };
                        self.io_error(format!("{path}: {e}"), &path)
                    }
                }
            }
            "cres.io.File.moveFile" => {
                let (from, to) = (text(args, 0), text(args, 1));
                match files::rename(&from, &to) {
                    Ok(()) => Ok(Value::Void),
                    Err((at_target, e)) => {
                        let path = if at_target { to } else { from };
                        self.io_error(format!("{path}: {e}"), &path)
                    }
                }
            }
            "cres.io.File.delete" => {
                let path = text(args, 0);
                match files::delete(&path) {
                    Ok(()) => Ok(Value::Void),
                    Err(e) => self.io_error(format!("{path}: {e}"), &path),
                }
            }
            // R-13.52
            "cres.io.File.modifiedNanos" => {
                let path = text(args, 0);
                match std::fs::metadata(&path).and_then(|md| md.modified()) {
                    Ok(t) => Ok(Value::I64(clock::epoch_nanos(t))),
                    Err(e) => self.io_error(format!("{path}: {e}"), &path),
                }
            }
            "cres.io.File.size" => {
                let path = text(args, 0);
                match files::size(&path) {
                    Ok(n) => Ok(Value::I64(n)),
                    Err(e) => self.io_error(format!("{path}: {e}"), &path),
                }
            }
            "cres.io.SaveFile.open" => {
                let path = text(args, 0);
                match save_file::SaveFile::open(&path) {
                    Ok(save) => {
                        let object = self.raw_object(m.owner, vec![str_value(&path)]);
                        self.w.st().save_files.insert(Rc::as_ptr(&object), save);
                        Ok(Value::Obj(object, Form::Own))
                    }
                    Err(e) => self.io_error(format!("{path}: {e}"), &path),
                }
            }
            "cres.io.SaveFile.writeText" | "cres.io.SaveFile.writeBytes" | "cres.io.SaveFile.commit" | "cres.io.SaveFile.cancel" => {
                let object = o.unwrap();
                let key = Rc::as_ptr(&object);
                if name.ends_with(".cancel") {
                    self.w.st().save_files.remove(&key);
                    return Ok(Value::Void);
                }
                let path = Self::sb_text(&object);
                let result = if name.ends_with(".commit") {
                    self.w.st().save_files.remove(&key).map(|save| save.commit())
                } else {
                    self.w.st().save_files.get_mut(&key).map(|save| save.write(&file_data(&args[0])))
                };
                match result {
                    Some(Ok(())) => Ok(Value::Void),
                    Some(Err(e)) => {
                        self.w.st().save_files.remove(&key);
                        self.io_error(format!("{path}: {e}"), &path)
                    }
                    None => self.io_error(format!("{path}: the save is already finished"), &path),
                }
            }
            "cres.io.Dir.list" => {
                let path = text(args, 0);
                match files::entries(&path) {
                    Ok(entries) => {
                        let v = entries.into_iter().map(|(name, _)| str_value(name)).collect();
                        Ok(Value::Obj(self.new_vec(v), Form::Own))
                    }
                    Err(e) => self.io_error(format!("{path}: {e}"), &path),
                }
            }
            "cres.io.Dir.entries" => {
                let dir = text(args, 0);
                let Some(entry_class) = self.p.std_def("cres.io.DirEntry") else { return Err(self.internal("DirEntry is missing")) };
                let Some(kind_enum) = self.p.std_def("cres.io.FileType") else { return Err(self.internal("FileType is missing")) };
                let entries = match files::entries(&dir) {
                    Ok(entries) => entries,
                    Err(e) => return self.io_error(format!("{dir}: {e}"), &dir),
                };
                let mut values = Vec::with_capacity(entries.len());
                for (name, variant) in entries {
                    let Some(i) = self.p.defs[kind_enum].variants.iter().position(|v| v.name == variant) else {
                        return Err(self.internal(format!("FileType.{variant} is missing")));
                    };
                    let path = files::entry_path(&dir, &name);
                    let fields = vec![str_value(name), str_value(path), Value::Enum(kind_enum, i, Vec::new())];
                    values.push(Value::Obj(self.raw_object(entry_class, fields), Form::Own));
                }
                Ok(Value::Obj(self.new_vec(values), Form::Own))
            }
            // V-13.8
            "cres.io.File.exists" => Ok(Value::Bool(std::path::Path::new(&text(args, 0)).is_file())),
            "cres.io.Path.absolute" => Ok(str_value(files::absolute(&text(args, 0)))),
            "cres.io.Path.normalizedText" => {
                let p = cres_sema::project::lexical_path(&text(args, 0));
                Ok(str_value(if p.as_os_str().is_empty() { ".".into() } else { cres_sema::project::slash_path(&p) }))
            }
            "cres.io.Path.relativeText" => {
                Ok(cres_sema::project::relative_to(&text(args, 0), &text(args, 1)).map(str_value).unwrap_or(Value::Null))
            }
            "cres.io.Dir.exists" => Ok(Value::Bool(std::path::Path::new(&text(args, 0)).is_dir())),
            // R-13.45
            "cres.io.Dir.removeAll" => {
                let path = text(args, 0);
                // ohne Trenner am Ende: "verweis/" wäre unter POSIX das Ziel, und dessen Inhalt bleibt
                let p = std::path::Path::new(files::bare(&path));
                let is_dir = std::fs::symlink_metadata(p).map(|m| m.is_dir()).unwrap_or(false);
                if !is_dir {
                    return self.io_error(format!("{path}: is not a directory"), &path);
                }
                match std::fs::remove_dir_all(p) {
                    Ok(()) => Ok(Value::Void),
                    Err(e) => self.io_error(format!("{path}: {e}"), &path),
                }
            }
            "cres.io.Dir.create" => {
                let path = text(args, 0);
                match self.create_directory(|| files::create_all(std::path::Path::new(&path)))? {
                    Ok(()) => Ok(Value::Void),
                    Err(e) => self.io_error(format!("{path}: {e}"), &path),
                }
            }
            // R-13.96
            "cres.io.Dir.createNew" => {
                let path = text(args, 0);
                match self.create_directory(|| files::create_new(&path))? {
                    Ok(made) => Ok(Value::Bool(made)),
                    Err(e) => self.io_error(format!("{path}: {e}"), &path),
                }
            }
            "cres.io.Path.join" => {
                let (a, b) = (slash(&text(args, 0)), slash(&text(args, 1)));
                Ok(str_value(if a.is_empty() {
                    b
                } else if a.ends_with('/') {
                    format!("{a}{b}")
                } else {
                    format!("{a}/{b}")
                }))
            }
            "cres.io.Path.fileName" => {
                let p = slash(&text(args, 0));
                Ok(str_value(p.rsplit('/').next().unwrap_or("")))
            }
            "cres.io.Path.extension" => {
                let p = slash(&text(args, 0));
                let file = p.rsplit('/').next().unwrap_or("");
                Ok(str_value(match file.rfind('.') {
                    Some(i) if i > 0 => &file[i + 1..],
                    _ => "",
                }))
            }
            "cres.io.Path.parent" => Ok(str_value(files::parent(&text(args, 0)))),
            // ---------------------------------------------------------------- cres.env
            // R-13.107: Was in einem Wert kein Text ist, wird U+FFFD.
            "cres.env.Env.get" => {
                let key = text(args, 0);
                let value = if key.is_empty() || key.contains('\0') { None } else { std::env::var_os(&key) };
                Ok(value.map_or(Value::Null, |v| str_value(v.to_string_lossy())))
            }
            // M36 (R-13.103)
            "cres.env.Env.set" | "cres.env.Env.unset" => {
                let key = text(args, 0);
                let value = if name.ends_with("unset") { None } else { Some(text(args, 1)) };
                if key.is_empty() || key.contains(['=', '\0']) {
                    return self.throw_std("cres.core.ArgumentException", "Invalid name of an environment variable");
                }
                if value.as_ref().is_some_and(|v| v.contains('\0')) {
                    return self.throw_std("cres.core.ArgumentException", "Invalid value of an environment variable");
                }
                // R-13.107: Unter Windows haben Name und Wert höchstens 32 767 Einheiten.
                let long = |s: &str| cfg!(windows) && s.encode_utf16().count() > 32767;
                if value.as_ref().is_some_and(|v| long(&key) || long(v)) {
                    return self.throw_std("cres.core.ArgumentException", "Could not set the environment variable");
                }
                // Der Interpreter führt Cres-Threads mit einer Sperre aus (world.rs); kein anderer
                // Thread liest die Umgebung, während sie sich ändert.
                match value {
                    Some(v) => std::env::set_var(&key, v),
                    None if long(&key) => {}
                    None => std::env::remove_var(&key),
                }
                Ok(Value::Void)
            }
            "cres.env.Env.varNames" => {
                let mut names: Vec<String> = std::env::vars_os()
                    .map(|(k, _)| k.to_string_lossy().into_owned())
                    .filter(|k| !k.is_empty() && !k.starts_with('='))
                    .collect();
                names.sort();
                let items: Vec<Value> = names.iter().map(|n| str_value(n.as_str())).collect();
                Ok(Value::Obj(self.new_vec(items), Form::Own))
            }
            "cres.io.Dir.remove" => {
                let path = text(args, 0);
                match files::remove_directory(&path) {
                    Ok(()) => Ok(Value::Void),
                    Err(e) => self.io_error(format!("{path}: {e}"), &path),
                }
            }
            // R-13.44
            "cres.env.Env.executablePath" => {
                let exe = std::env::current_exe().map(|p| cres_sema::project::normalize(&p)).unwrap_or_default();
                Ok(str_value(cres_sema::project::slash_path(&exe)))
            }
            // ---------------------------------------------------------------- cres.process (R-13.43)
            "cres.process.Process.run" => self.process_run(args),
            "cres.process.Process.call" => self.process_call(args),
            "cres.env.ElapsedTimer.monotonicNanos" | "cres.time.Clock.monotonicNanos" => Ok(Value::I64(clock::monotonic_nanos())),
            // ---------------------------------------------------------------- cres.time (R-13.48 bis R-13.50)
            "cres.time.Clock.systemNanos" => Ok(Value::I64(clock::system_nanos())),
            "cres.time.Clock.localOffsetSeconds" => Ok(Value::I64(clock::local_offset(int(args, 0) as i64))),
            "cres.env.Env.os" => {
                let Some(d) = self.p.std_def("cres.env.Os") else { return Err(self.internal("Os is missing")) };
                let name = if cfg!(windows) {
                    "Windows"
                } else if cfg!(target_os = "macos") {
                    "MacOS"
                } else {
                    "Linux"
                };
                let i = self.p.defs[d].variants.iter().position(|v| v.name == name).unwrap_or(0);
                Ok(Value::Enum(d, i, Vec::new()))
            }
            // ---------------------------------------------------------------- cres.fmt
            "cres.fmt.Fmt.padLeft" | "cres.fmt.Fmt.padRight" => {
                let s = text(args, 0);
                let w = int(args, 1).max(0) as usize;
                let n = s.chars().count();
                let pad = crate::memory::filler(' ', w.saturating_sub(n));
                Ok(str_value(if name.ends_with("Left") { format!("{pad}{s}") } else { format!("{s}{pad}") }))
            }
            "cres.fmt.Fmt.hex" => Ok(str_value(match args.first() {
                Some(Value::U64(x)) => format!("{x:x}"),
                Some(Value::I64(x)) => format!("{x:x}"),
                Some(v) => format!("{:x}", v.as_i128().unwrap_or(0) as i64),
                None => String::new(),
            })),
            "cres.fmt.Fmt.fixed" => {
                let x = args.first().and_then(Value::as_f64).unwrap_or(0.0);
                let d = int(args, 1);
                if d < 0 {
                    return self.throw_std("cres.core.ArgumentException", &format!("digits must be at least 0: {d}"));
                }
                if !x.is_finite() {
                    return Ok(str_value(crate::fmt_f64(x)));
                }
                // hinter der 1074. Nachkommastelle hat kein f64 mehr eine Ziffer außer 0
                let places = d.min(1074) as usize;
                let zeros = crate::memory::filler('0', d as usize - places);
                Ok(str_value(format!("{x:.places$}{zeros}")))
            }
            // ---------------------------------------------------------------- cres.math
            "cres.math.Math.sqrt" => {
                let x = args.first().and_then(Value::as_f64).unwrap_or(0.0);
                Ok(Value::F64(x.sqrt()))
            }
            "cres.math.Math.pow" => {
                let x = args.get(0).and_then(Value::as_f64).unwrap_or(0.0);
                let y = args.get(1).and_then(Value::as_f64).unwrap_or(0.0);
                Ok(Value::F64(x.powf(y)))
            }
            "cres.math.Math.exp" => {
                let x = args.first().and_then(Value::as_f64).unwrap_or(0.0);
                Ok(Value::F64(x.exp()))
            }
            "cres.math.Math.log" => {
                let x = args.first().and_then(Value::as_f64).unwrap_or(0.0);
                Ok(Value::F64(x.ln()))
            }
            "cres.math.Math.sin" => {
                let x = args.first().and_then(Value::as_f64).unwrap_or(0.0);
                Ok(Value::F64(x.sin()))
            }
            "cres.math.Math.cos" => {
                let x = args.first().and_then(Value::as_f64).unwrap_or(0.0);
                Ok(Value::F64(x.cos()))
            }
            "cres.math.Math.tan" => {
                let x = args.first().and_then(Value::as_f64).unwrap_or(0.0);
                Ok(Value::F64(x.tan()))
            }
            "cres.math.Math.log10" => {
                let x = args.first().and_then(Value::as_f64).unwrap_or(0.0);
                Ok(Value::F64(x.log10()))
            }
            "cres.math.Math.hypot" => {
                let x = args.get(0).and_then(Value::as_f64).unwrap_or(0.0);
                let y = args.get(1).and_then(Value::as_f64).unwrap_or(0.0);
                Ok(Value::F64(x.hypot(y)))
            }
            "cres.math.Math.atan2" => {
                let y = args.get(0).and_then(Value::as_f64).unwrap_or(0.0);
                let x = args.get(1).and_then(Value::as_f64).unwrap_or(0.0);
                Ok(Value::F64(y.atan2(x)))
            }
            "cres.math.Math.sinh" => {
                let x = args.first().and_then(Value::as_f64).unwrap_or(0.0);
                Ok(Value::F64(x.sinh()))
            }
            "cres.math.Math.cosh" => {
                let x = args.first().and_then(Value::as_f64).unwrap_or(0.0);
                Ok(Value::F64(x.cosh()))
            }
            "cres.math.Math.tanh" => {
                let x = args.first().and_then(Value::as_f64).unwrap_or(0.0);
                Ok(Value::F64(x.tanh()))
            }
            // ---------------------------------------------------------------- cres.text
            "cres.text.StringBuilder.length" => Ok(Value::I64(o.as_ref().map(|o| Self::sb_text(o).chars().count()).unwrap_or(0) as i64)),
            "cres.text.StringBuilder.toString" => {
                let Some(o) = o else { return Ok(str_value("")) };
                // die Stücke zu einem zusammenfassen, damit wiederholtes toString linear bleibt
                let v = str_value(Self::sb_text(&o));
                let old = std::mem::replace(&mut *o.slots.borrow_mut(), vec![v.clone()]);
                for x in old {
                    self.drop_value(x)?;
                }
                Ok(v)
            }
            // appendInt, appendFloat: M37 (R-13.108)
            "cres.text.StringBuilder.append"
            | "cres.text.StringBuilder.appendChar"
            | "cres.text.StringBuilder.appendInt"
            | "cres.text.StringBuilder.appendFloat"
            | "cres.text.StringBuilder.appendLine"
            | "cres.text.StringBuilder.clear" => {
                let Some(o) = o else { return Err(self.internal("StringBuilder without an object")) };
                let mut piece = String::new();
                match name.rsplit('.').next().unwrap_or("") {
                    "clear" => {
                        let old = std::mem::take(&mut *o.slots.borrow_mut());
                        for x in old {
                            self.drop_value(x)?;
                        }
                        return Ok(Value::Void);
                    }
                    "appendLine" => {
                        piece.push_str(&text(args, 0));
                        piece.push('\n');
                    }
                    _ => piece.push_str(&text(args, 0)),
                }
                // Stück anhängen statt den ganzen Text neu zu bauen (M17)
                if !piece.is_empty() {
                    o.slots.borrow_mut().push(str_value(piece));
                }
                Ok(Value::Void)
            }
            // ---------------------------------------------------------------- cres.collections
            // R-13.27 (M33): die privaten Hilfen von Vectors::retain und Vectors::dedup. Ein leerer
            // Platz hält Value::Moved, bis closeGap ihn entfernt.
            "cres.collections.Vectors.dropSlot" => {
                let Some(v) = args[0].obj().cloned() else { return Err(self.internal("dropSlot without a vector")) };
                let i = int(args, 1) as usize;
                if i >= v.slots.borrow().len() {
                    return Err(self.internal("dropSlot outside the vector"));
                }
                let x = std::mem::replace(&mut v.slots.borrow_mut()[i], Value::Moved);
                self.drop_value(x)?;
                Ok(Value::Void)
            }
            "cres.collections.Vectors.closeGap" => {
                let Some(v) = args[0].obj().cloned() else { return Err(self.internal("closeGap without a vector")) };
                let (from, to) = (int(args, 1) as usize, int(args, 2) as usize);
                let mut slots = v.slots.borrow_mut();
                if to > slots.len() {
                    return Err(self.internal("closeGap outside the vector"));
                }
                if from < to {
                    let tail = slots.split_off(to);
                    let mid = slots.split_off(from);
                    slots.extend(mid.into_iter().filter(|x| !matches!(x, Value::Moved)));
                    slots.extend(tail);
                }
                Ok(Value::Void)
            }
            _ if name.starts_with("cres.collections.") => {
                let Some(o) = o else { return Err(self.internal(format!("{name} without an object"))) };
                let map = name.starts_with("cres.collections.Map.");
                let method = name.rsplit('.').next().unwrap_or("");
                let len = o.index.borrow().count(o.slots.borrow().len());
                match method {
                    "length" => Ok(Value::I64(len as i64)),
                    "begin" => Ok(Value::I64(0)),
                    "done" => Ok(Value::Bool(int(args, 0) >= len as i128)),
                    "next" => Ok(Value::I64(int(args, 0) as i64 + 1)),
                    "at" if !m.mut_this && m.params.first().is_some_and(|p| matches!(p.ty, Ty::Prim(P::I64))) => {
                        let i = int(args, 0);
                        if i < 0 || i as usize >= len {
                            return Err(self.fatal("IndexError", format!("Cursor {i} is outside 0..{len}")));
                        }
                        let p = o.index.borrow().place(i as usize);
                        Ok(if map { o.slots.borrow()[p].view() } else { Self::key_at(&o, p, false) })
                    }
                    "contains" => Ok(Value::Bool(self.find(&o, &args[0], map)?.is_some())),
                    "getOrPut" => {
                        // R-13.33: Wert zum Schlüssel, sonst factory() einsetzen.
                        let mut args = args.iter_mut().rev().map(take_argument);
                        let factory = args.next().unwrap_or(Value::Null);
                        let key = args.next().unwrap_or(Value::Null);
                        // wirft hash, equals oder die Factory, wird der übergebene Schlüssel freigegeben
                        let (h, found) = match self.locate(&o, &key, true) {
                            Ok(found) => found,
                            Err(e) => return self.give_back(e, [key]),
                        };
                        let i = match found {
                            Some(i) => { self.drop_value(key)?; i }
                            None => {
                                let made = match &factory {
                                    Value::Func(c) => self.call_closure(c, &mut []),
                                    _ => Err(self.internal("getOrPut without a factory")),
                                };
                                let value = match made {
                                    Ok(value) => value,
                                    Err(e) => return self.give_back(e, [key]),
                                };
                                let Some(d) = self.p.std_def("cres.collections.Entry") else { return Err(self.internal("Entry is missing")) };
                                Self::add_to_index(&o, h);
                                let pos = o.slots.borrow().len();
                                let e = self.raw_object(d, vec![key, value]);
                                o.slots.borrow_mut().push(Value::Obj(e, Form::Own));
                                pos
                            }
                        };
                        let e = o.slots.borrow()[i].obj().cloned();
                        Ok(e.map(entry_place).unwrap_or(Value::Null))
                    }
                    "get" | "at" => {
                        let found = self.find(&o, &args[0], true)?;
                        match found {
                            Some(i) => {
                                let e = o.slots.borrow()[i].obj().cloned();
                                // M40: at liefert den Ort eines Grundwerts oder Strings
                                let f = if method == "at" { entry_place } else { |e: ORef| e.slots.borrow()[1].view() };
                                Ok(e.map(f).unwrap_or(Value::Null))
                            }
                            None if method == "get" => Ok(Value::Null),
                            None => Err(self.fatal("IndexError", "The key is missing from the map")),
                        }
                    }
                    "put" => {
                        let mut args = args.iter_mut().rev().map(take_argument);
                        let value = args.next().unwrap_or(Value::Null);
                        let key = args.next().unwrap_or(Value::Null);
                        // wirft hash oder equals, werden die übergebenen Werte freigegeben
                        let (h, found) = match self.locate(&o, &key, true) {
                            Ok(found) => found,
                            Err(e) => return self.give_back(e, [value, key]),
                        };
                        match found {
                            // R-13.17: ersetzt den Wert, behält die Position; der alte Wert wird freigegeben
                            Some(i) => {
                                let e = o.slots.borrow()[i].obj().cloned();
                                let old = e.map(|e| std::mem::replace(&mut e.slots.borrow_mut()[1], value));
                                self.drop_values(old.into_iter().chain([key]))?;
                            }
                            None => {
                                let Some(d) = self.p.std_def("cres.collections.Entry") else { return Err(self.internal("Entry is missing")) };
                                Self::add_to_index(&o, h);
                                let e = self.raw_object(d, vec![key, value]);
                                o.slots.borrow_mut().push(Value::Obj(e, Form::Own));
                            }
                        }
                        Ok(Value::Void)
                    }
                    "add" => {
                        let x = args.last_mut().map(take_argument).unwrap_or(Value::Null);
                        self.set_add(&o, x)?;
                        Ok(Value::Void)
                    }
                    // M37 (R-13.105): Kopien in der Reihenfolge des Einfügens (nur kopierbare Typen)
                    "keys" | "values" | "toVector" => {
                        let mut items = Vec::with_capacity(len);
                        for i in (0..len).map(|i| o.index.borrow().place(i)) {
                            let x = if method == "values" {
                                let e = o.slots.borrow()[i].view();
                                e.obj().map(|e| e.slots.borrow()[1].view()).unwrap_or(Value::Null)
                            } else {
                                Self::key_at(&o, i, map)
                            };
                            items.push(self.own_copy(x));
                        }
                        Ok(Value::Obj(self.new_vec(items), Form::Own))
                    }
                    "addAll" => {
                        let (from, a, b) = match &args[0] {
                            Value::Obj(so, _) => (so.clone(), 0, so.slots.borrow().len()),
                            Value::Slice(so, a, b) => (so.clone(), *a, *b),
                            _ => return Err(self.internal("addAll ohne Bereich")),
                        };
                        for i in a..b {
                            // je Element eine Kopie: Wirft hash oder equals, bleibt keine übrig
                            let x = self.own_copy(from.slots.borrow()[i].view());
                            self.set_add(&o, x)?;
                        }
                        Ok(Value::Void)
                    }
                    "appendEntry" => {
                        let source = args[0].obj().unwrap();
                        let i = source.index.borrow().place(int(args, 1) as usize);
                        let key = Self::key_at(source, i, false);
                        let h = self.hash_value(&key)?;
                        Self::add_to_index(&o, h);
                        let entry = self.own_copy(source.slots.borrow()[i].clone());
                        o.slots.borrow_mut().push(entry);
                        Ok(Value::Void)
                    }
                    "remove" => {
                        let (h, found) = self.locate(&o, &args[0], map)?;
                        let Some(i) = found else { return Ok(if map { Value::Null } else { Value::Void }) };
                        let item = o.index.borrow_mut().remove(&mut o.slots.borrow_mut(), h, i);
                        if !map {
                            self.drop_value(item)?;
                            return Ok(Value::Void);
                        }
                        // den Wert herausnehmen, den Eintrag (mit dem Schlüssel) freigeben
                        let value = match item.obj() {
                            Some(e) => std::mem::replace(&mut e.slots.borrow_mut()[1], Value::Moved),
                            None => Value::Null,
                        };
                        match self.drop_value(item) {
                            Ok(()) => Ok(value),
                            Err(e) => self.give_back(e, [value]),
                        }
                    }
                    "clear" => {
                        o.index.borrow_mut().clear();
                        let items = std::mem::take(&mut *o.slots.borrow_mut());
                        self.drop_values(items)?;
                        Ok(Value::Void)
                    }
                    _ => Err(self.internal(format!("{name} is not built in"))),
                }
            }
            _ => Err(self.internal(format!("{name} is not built in"))),
        }
    }

    /// Ordnung von `compareTo` (R-13.7): bei Gleitkommazahlen die von `sort` (R-13.16), NaN hinter
    /// allen Zahlen und zwei NaN gleich (M46); Tupel lexikographisch (M50, R-4.50)
    pub(crate) fn order(&mut self, v: &Value, w: &Value) -> R<Ordering> {
        match (super::float_of(v), super::float_of(w)) {
            (Some(x), Some(y)) if x.is_nan() || y.is_nan() => Ok(x.is_nan().cmp(&y.is_nan())),
            _ => self.compare(v, w),
        }
    }

    /// `hash`, `equals`, `compareTo` und `less` für primitive Werte und Strings (R-13.6 bis R-13.8).
    pub(crate) fn prim_mixin(&mut self, name: &str, v: &Value, args: &[Value]) -> Option<R<Value>> {
        Some(match name {
            "hash" if matches!(v, Value::Tuple(_)) => self.hash_value(v).map(Value::I64),
            "hash" => Ok(Value::I64(match v {
                Value::Str(s) => {
                    // FNV-1a über die UTF-8-Bytes
                    let mut h: u64 = 0xcbf29ce484222325;
                    for b in s.bytes() {
                        h ^= b as u64;
                        h = h.wrapping_mul(0x100000001b3);
                    }
                    h as i64
                }
                Value::Bool(b) => *b as i64,
                Value::Char(c) => *c as i64,
                Value::Byte(b) => *b as i64,
                // +0 und -0 sind gleich (R-13.6) und haben deshalb denselben Hashwert, ebenso alle
                // NaN (als Schlüssel gleich, R-13.17)
                Value::F32(x) if x.is_nan() => f32::NAN.to_bits() as i64,
                Value::F64(x) if x.is_nan() => f64::NAN.to_bits() as i64,
                Value::F32(x) => if *x == 0.0 { 0 } else { x.to_bits() as i64 },
                Value::F64(x) => if *x == 0.0 { 0 } else { x.to_bits() as i64 },
                // R-13.8: ein Enum ohne Daten nach der Nummer seiner Variante
                Value::Enum(_, i, _) => *i as i64,
                other => other.as_i128().unwrap_or(0) as i64,
            })),
            "equals" => self.equal(v, args.first()?).map(Value::Bool),
            // M46 (R-13.7): compareTo auf Gleitkommazahlen folgt der Ordnung von sort (R-13.16):
            // NaN hinter allen Zahlen, zwei NaN gleich
            "compareTo" | "less" => self.order(v, args.first()?).map(|o| {
                if name == "less" {
                    Value::Bool(o == Ordering::Less)
                } else {
                    Value::I32(match o {
                        Ordering::Less => -1,
                        Ordering::Equal => 0,
                        Ordering::Greater => 1,
                    })
                }
            }),
            _ => return None,
        })
    }
}

/// Uhren und lokaler Versatz für `cres.time` (R-13.48 bis R-13.50), wie in `cres_rt.c`.
mod clock {
    use std::time::{Instant, SystemTime, UNIX_EPOCH};

    /// Dieselbe monotone Uhr für `ElapsedTimer` und `Instant`.
    pub fn monotonic_nanos() -> i64 {
        static ORIGIN: std::sync::OnceLock<Instant> = std::sync::OnceLock::new();
        let elapsed = ORIGIN.get_or_init(Instant::now).elapsed();
        i64::try_from(elapsed.as_nanos()).unwrap_or(i64::MAX)
    }

    pub fn epoch_nanos(t: SystemTime) -> i64 {
        match t.duration_since(UNIX_EPOCH) {
            Ok(d) => i64::try_from(d.as_nanos()).unwrap_or(i64::MAX),
            Err(e) => i64::try_from(e.duration().as_nanos()).map(|n| -n).unwrap_or(i64::MIN),
        }
    }

    pub fn system_nanos() -> i64 {
        epoch_nanos(SystemTime::now())
    }

    #[repr(C)]
    #[derive(Default)]
    struct Tm {
        sec: i32,
        min: i32,
        hour: i32,
        mday: i32,
        mon: i32,
        year: i32,
        wday: i32,
        yday: i32,
        isdst: i32,
        // glibc und macOS: tm_gmtoff und tm_zone; Platz genug für jede Bibliothek
        extra: [u64; 4],
    }

    #[cfg(windows)]
    extern "C" {
        fn _localtime64_s(tm: *mut Tm, time: *const i64) -> i32;
    }
    #[cfg(not(windows))]
    extern "C" {
        fn localtime_r(time: *const std::ffi::c_long, tm: *mut Tm) -> *mut Tm;
    }

    fn civil_days(year: i64, month: i64, day: i64) -> i64 {
        let y = if month <= 2 { year - 1 } else { year };
        let era = y.div_euclid(400);
        let yoe = y - era * 400;
        let mp = if month > 2 { month - 3 } else { month + 9 };
        let doy = (153 * mp + 2) / 5 + day - 1;
        let doe = yoe * 365 + yoe / 4 - yoe / 100 + doy;
        era * 146097 + doe - 719468
    }

    /// Versatz der lokalen Zeitzone in Sekunden zum Zeitpunkt `secs`; 0, wenn unbekannt.
    pub fn local_offset(secs: i64) -> i64 {
        let mut tm = Tm::default();
        #[cfg(windows)]
        let ok = unsafe { _localtime64_s(&mut tm, &secs) == 0 };
        #[cfg(not(windows))]
        let ok = {
            let t = secs as std::ffi::c_long;
            unsafe { !localtime_r(&t, &mut tm).is_null() }
        };
        if !ok {
            return 0;
        }
        let local = civil_days(tm.year as i64 + 1900, tm.mon as i64 + 1, tm.mday as i64) * 86400
            + tm.hour as i64 * 3600
            + tm.min as i64 * 60
            + tm.sec as i64;
        local - secs
    }
}

/// `Process::call` (R-13.43): Der gestartete Prozess endet mit dem Aufrufer, seine eigenen
/// Kindprozesse nicht. Unter Linux über `PR_SET_PDEATHSIG`, unter Windows über einen Job, den
/// das System schließt, wenn der Aufrufer endet; sonst ohne Wirkung.
mod bind_to_caller {
    use std::process::{Child, Command};

    #[cfg(target_os = "linux")]
    pub(super) fn before_spawn(command: &mut Command) {
        use std::os::unix::process::CommandExt;
        extern "C" {
            fn prctl(option: i32, ...) -> i32;
            fn getppid() -> i32;
        }
        const PR_SET_PDEATHSIG: i32 = 1;
        const SIGKILL: std::ffi::c_ulong = 9;
        let caller = std::process::id() as i32;
        // SAFETY: Zwischen fork und exec laufen nur prctl und getppid, beide dort erlaubt.
        unsafe {
            command.pre_exec(move || {
                prctl(PR_SET_PDEATHSIG, SIGKILL);
                if getppid() != caller {
                    return Err(std::io::Error::from_raw_os_error(3));
                }
                Ok(())
            });
        }
    }

    #[cfg(not(target_os = "linux"))]
    pub(super) fn before_spawn(_command: &mut Command) {}

    #[cfg(windows)]
    pub(super) fn after_spawn(child: &Child) {
        use std::ffi::c_void;
        use std::os::windows::io::AsRawHandle;
        use std::sync::OnceLock;

        #[repr(C)]
        struct BasicLimits {
            per_process_user_time_limit: i64,
            per_job_user_time_limit: i64,
            limit_flags: u32,
            minimum_working_set_size: usize,
            maximum_working_set_size: usize,
            active_process_limit: u32,
            affinity: usize,
            priority_class: u32,
            scheduling_class: u32,
        }
        #[repr(C)]
        struct ExtendedLimits {
            basic: BasicLimits,
            io_counters: [u64; 6],
            process_memory_limit: usize,
            job_memory_limit: usize,
            peak_process_memory_used: usize,
            peak_job_memory_used: usize,
        }
        extern "system" {
            fn CreateJobObjectW(attributes: *mut c_void, name: *const u16) -> *mut c_void;
            fn SetInformationJobObject(job: *mut c_void, class: i32, info: *const c_void, length: u32) -> i32;
            fn AssignProcessToJobObject(job: *mut c_void, process: *mut c_void) -> i32;
        }
        const EXTENDED_LIMIT_INFORMATION: i32 = 9;
        const KILL_ON_JOB_CLOSE: u32 = 0x2000;
        const SILENT_BREAKAWAY_OK: u32 = 0x1000;
        // Ein Job für alle Aufrufe; das Handle bleibt bis zum Ende des Programms offen.
        static JOB: OnceLock<usize> = OnceLock::new();
        let job = *JOB.get_or_init(|| {
            // SAFETY: Aufrufe der Windows-API mit gültigen Zeigern; die Struktur ist mit Nullen gefüllt.
            unsafe {
                let job = CreateJobObjectW(std::ptr::null_mut(), std::ptr::null());
                if job.is_null() {
                    return 0;
                }
                let mut info: ExtendedLimits = std::mem::zeroed();
                info.basic.limit_flags = KILL_ON_JOB_CLOSE | SILENT_BREAKAWAY_OK;
                let size = std::mem::size_of::<ExtendedLimits>() as u32;
                if SetInformationJobObject(job, EXTENDED_LIMIT_INFORMATION, &info as *const ExtendedLimits as *const c_void, size) == 0 {
                    return 0;
                }
                job as usize
            }
        });
        if job != 0 {
            // SAFETY: Beide Handles sind gültig, solange child lebt.
            unsafe {
                AssignProcessToJobObject(job as *mut c_void, child.as_raw_handle() as *mut c_void);
            }
        }
    }

    #[cfg(not(windows))]
    pub(super) fn after_spawn(_child: &Child) {}
}
