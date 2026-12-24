//! cres.process: nebenläufige Prozesse mit Strömen (Standardbibliothek, Abschnitt 24).
//!
//! `Process::start` startet einen Prozess mit drei Pipes. Die Objekte `Child`, `ProcessWriter`
//! und `ProcessReader` tragen in ihrem Feld `id` die Nummer ihres Eintrags in `State::procs`.
//! Gelesen und geschrieben wird mit abgegebener Sperre der `World` (R-16.23); Warten auf einen
//! Prozess fragt ihn in kurzen Abständen ab und ist eine Abbruchstelle (R-13.69).

use super::*;
use std::collections::HashMap;
use std::io::{Read, Write};
use std::process::{Child, ChildStderr, ChildStdin, ChildStdout, Stdio};
use std::time::{Duration, Instant};

/// Laufender Prozess (R-13.62)
pub(crate) struct ProcRec {
    child: Child,
    stdin: Option<ChildStdin>,
    stdout: Option<ChildStdout>,
    stderr: Option<ChildStderr>,
    /// die nicht herausgenommenen Enden sind geschlossen (R-13.64)
    settled: bool,
    exit: Option<i32>,
    program: String,
}

/// Ausgabe eines Prozesses mit den Bytes eines angefangenen UTF-8-Zeichens
pub(crate) struct PipeReader {
    src: Option<Box<dyn Read + Send>>,
    eof: bool,
    program: String,
}

#[derive(Default)]
pub(crate) struct Procs {
    children: HashMap<i64, ProcRec>,
    /// ohne Handle, solange ein Thread schreibt; ohne Eintrag, wenn niemand mehr liest
    writers: HashMap<i64, Option<ChildStdin>>,
    /// Programm je Schreibende, für die Meldung von writeBytes
    writer_programs: HashMap<i64, String>,
    readers: HashMap<i64, PipeReader>,
}

impl Procs {
    /// Ende des Programms, solange noch ein Thread ein `Child` hält, der ohne Abwicklung stehen
    /// bleibt (R-16.6): Kein Prozess überdauert sein `Child` (R-13.68).
    pub(crate) fn kill_all(&mut self) {
        for p in self.children.values_mut() {
            if p.exit.is_none() && !matches!(p.child.try_wait(), Ok(Some(_))) {
                terminate(&mut p.child);
            }
        }
    }
}

/// Exit-Code nach `kill` auf allen Systemen (V-13.58)
#[cfg(windows)]
const KILLED: i32 = 137;
/// Kennung für eine abgelaufene Zeitgrenze in `Child.waitNanos`
const TIMEOUT: i64 = 1 << 32;

#[cfg(windows)]
fn terminate(child: &mut Child) {
    use std::os::windows::io::AsRawHandle;
    #[link(name = "kernel32")]
    unsafe extern "system" {
        fn TerminateProcess(process: *mut std::ffi::c_void, code: u32) -> i32;
    }
    unsafe {
        TerminateProcess(child.as_raw_handle() as *mut std::ffi::c_void, KILLED as u32);
    }
}

#[cfg(not(windows))]
fn terminate(child: &mut Child) {
    // SIGKILL: Exit-Code 128 + 9 (R-13.43)
    let _ = child.kill();
}

impl Interp {
    fn end_object(&mut self, class: &str, slots: Vec<Value>) -> R<Value> {
        let Some(d) = self.p.std_def(class) else { return Err(self.internal(format!("{class} is missing"))) };
        Ok(Value::Obj(self.raw_object(d, slots), Form::Own))
    }

    /// Wartet bis `deadline` (ohne: unbegrenzt) mit abgegebener Sperre; Abbruchstelle (R-16.6).
    fn pause_until(&mut self, deadline: Option<Instant>, step: &mut Duration) -> R<bool> {
        if self.w.cancelled() && self.fatals.get() == 0 {
            return Err(self.cancelled());
        }
        let mut wait = *step;
        if let Some(d) = deadline {
            let now = Instant::now();
            if now >= d {
                return Ok(false);
            }
            wait = wait.min(d - now);
        }
        if self.w.is_active() {
            let seen = self.w.generation();
            self.w.wait_change(seen, Some(wait));
        } else {
            std::thread::sleep(wait);
        }
        *step = (*step * 2).min(Duration::from_millis(20));
        Ok(true)
    }

    /// Nicht herausgenommene Enden schließen; Ausgaben liest dann ein Thread und verwirft sie (R-13.64).
    fn settle(&mut self, id: i64) {
        let Some(p) = self.w.st().procs.children.get_mut(&id) else { return };
        if p.settled {
            return;
        }
        p.settled = true;
        p.stdin = None;
        let drains: Vec<Box<dyn Read + Send>> = [
            p.stdout.take().map(|r| Box::new(r) as Box<dyn Read + Send>),
            p.stderr.take().map(|r| Box::new(r) as Box<dyn Read + Send>),
        ]
        .into_iter()
        .flatten()
        .collect();
        for mut r in drains {
            std::thread::spawn(move || {
                let _ = std::io::copy(&mut r, &mut std::io::sink());
            });
        }
    }

    /// Hat der Prozess geendet? Merkt sich den Exit-Code.
    fn poll_exit(&mut self, id: i64) -> Option<i32> {
        let p = self.w.st().procs.children.get_mut(&id)?;
        if p.exit.is_none() {
            if let Ok(Some(status)) = p.child.try_wait() {
                p.exit = Some(Self::exit_code(status));
            }
        }
        p.exit
    }

    /// Warten auf das Ende (R-13.67); `None` nach Ablauf von `nanos`.
    fn child_wait(&mut self, id: i64, nanos: Option<i64>, cancellable: bool) -> R<Option<i32>> {
        self.settle(id);
        let deadline = nanos.and_then(|n| Instant::now().checked_add(Duration::from_nanos(n.max(0) as u64)));
        let mut step = Duration::from_micros(200);
        loop {
            if let Some(code) = self.poll_exit(id) {
                return Ok(Some(code));
            }
            if !self.w.st().procs.children.contains_key(&id) {
                return Ok(Some(-1));
            }
            if deadline.is_some_and(|d| Instant::now() >= d) {
                return Ok(None);
            }
            if cancellable {
                if !self.pause_until(deadline, &mut step)? {
                    return Ok(None);
                }
            } else {
                // Freigabe: nicht abbrechen, sondern beenden und weiter warten (R-13.68)
                if self.w.cancelled() || self.fatals.get() > 0 {
                    self.child_kill(id);
                }
                std::thread::sleep(step);
                step = (step * 2).min(Duration::from_millis(20));
            }
        }
    }

    fn child_kill(&mut self, id: i64) {
        if self.poll_exit(id).is_some() {
            return;
        }
        if let Some(p) = self.w.st().procs.children.get_mut(&id) {
            terminate(&mut p.child);
        }
    }

    /// `ProcessWriter.write` (R-13.65): mit abgegebener Sperre; `false`, wenn niemand mehr liest.
    fn pipe_write(&mut self, id: i64, text: String) -> R<Value> {
        self.pipe_write_bytes(id, text.as_bytes())
    }

    /// `ProcessWriter.writeBytes` (R-13.137): wie `write`, wirft aber eine `IOException`,
    /// wenn niemand mehr liest.
    fn pipe_write_checked(&mut self, id: i64, data: &[u8]) -> R<Value> {
        let program = self.w.st().procs.writer_programs.get(&id).cloned().unwrap_or_default();
        match self.pipe_write_bytes(id, data)? {
            Value::Bool(true) => Ok(Value::Void),
            _ => self.io_error(format!("{program}: the process has closed its input"), &program),
        }
    }

    fn pipe_write_bytes(&mut self, id: i64, data: &[u8]) -> R<Value> {
        // Schreibt gerade ein anderer Thread, kommt dieser danach dran (R-13.62, R-13.65).
        let mut pipe = loop {
            let Some(slot) = self.w.st().procs.writers.get_mut(&id) else { return Ok(Value::Bool(false)) };
            if let Some(pipe) = slot.take() {
                break pipe;
            }
            self.wait_busy()?;
        };
        let active = self.w.is_active();
        if active {
            self.w.st().external.insert(self.tid);
            self.w.bump();
            self.w.release();
        }
        let ok = pipe.write_all(data).and_then(|_| pipe.flush()).is_ok();
        if active {
            self.w.acquire();
            self.w.st().external.remove(&self.tid);
        }
        if ok {
            if let Some(slot) = self.w.st().procs.writers.get_mut(&id) {
                *slot = Some(pipe);
            }
        } else {
            self.w.st().procs.writers.remove(&id);
        }
        if active {
            self.w.bump();
        }
        if active && self.w.cancelled() && self.fatals.get() == 0 {
            return Err(self.cancelled());
        }
        Ok(Value::Bool(ok))
    }

    /// `ProcessReader.readRaw` (R-13.66, R-13.137): nächstes Stück Bytes, höchstens `max`; leer am Ende.
    fn pipe_read(&mut self, id: i64, max: usize) -> R<Value> {
        let empty = |me: &mut Self| Ok(Value::Obj(me.new_vec(Vec::new()), Form::Own));
        loop {
            let Some(r) = self.w.st().procs.readers.get_mut(&id) else { return empty(self) };
            if r.eof || max == 0 {
                return empty(self);
            }
            let program = r.program.clone();
            let Some(mut src) = r.src.take() else { return empty(self) };
            let active = self.w.is_active();
            if active {
                self.w.st().external.insert(self.tid);
                self.w.bump();
                self.w.release();
            }
            let mut buf = vec![0u8; max.min(65536)];
            let got = src.read(&mut buf);
            if active {
                self.w.acquire();
                self.w.st().external.remove(&self.tid);
            }
            let Some(r) = self.w.st().procs.readers.get_mut(&id) else { return empty(self) };
            r.src = Some(src);
            if active && self.w.cancelled() && self.fatals.get() == 0 {
                return Err(self.cancelled());
            }
            match got {
                Ok(0) => r.eof = true,
                Ok(n) => {
                    let bytes: Vec<Value> = buf[..n].iter().map(|b| Value::Byte(*b)).collect();
                    return Ok(Value::Obj(self.new_vec(bytes), Form::Own));
                }
                Err(e) if e.kind() == std::io::ErrorKind::Interrupted => {}
                // Unter Windows meldet eine geschlossene Pipe das Ende als Fehler.
                Err(e) if e.kind() == std::io::ErrorKind::BrokenPipe => r.eof = true,
                Err(e) => return self.io_error(format!("{program}: {e}"), &program),
            }
        }
    }

    pub(crate) fn native_child(&mut self, name: &str, o: Option<ORef>, args: &mut [Value]) -> R<Value> {
        let id = o.as_ref().and_then(|o| match o.slots.borrow().first() {
            Some(Value::I64(v)) => Some(*v),
            _ => None,
        });
        let id = id.unwrap_or(0);
        match name {
            "Process.start" => {
                let program = args.first().map(to_text).unwrap_or_default();
                let mut command = match self.process_command(args, 2)? {
                    Ok(command) => command,
                    Err(v) => return Ok(v),
                };
                command.stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped());
                let mut child = match command.spawn() {
                    Ok(child) => child,
                    Err(e) => return self.io_error(format!("{program}: {e}"), &program),
                };
                let st = self.w.st();
                let cid = st.next_id;
                st.next_id += 1;
                let rec = ProcRec {
                    stdin: child.stdin.take(),
                    stdout: child.stdout.take(),
                    stderr: child.stderr.take(),
                    child,
                    settled: false,
                    exit: None,
                    program,
                };
                st.procs.children.insert(cid, rec);
                self.end_object("cres.process.Child", vec![Value::I64(cid)])
            }
            "Child.takeInput" => {
                let st = self.w.st();
                let Some(p) = st.procs.children.get_mut(&id) else { return Ok(Value::Null) };
                let Some(pipe) = p.stdin.take() else { return Ok(Value::Null) };
                let program = p.program.clone();
                let wid = st.next_id;
                st.next_id += 1;
                st.procs.writers.insert(wid, Some(pipe));
                st.procs.writer_programs.insert(wid, program);
                self.end_object("cres.process.ProcessWriter", vec![Value::I64(wid)])
            }
            "Child.takeOutput" | "Child.takeErrorOutput" => {
                let st = self.w.st();
                let Some(p) = st.procs.children.get_mut(&id) else { return Ok(Value::Null) };
                let src: Option<Box<dyn Read + Send>> = if name == "Child.takeOutput" {
                    p.stdout.take().map(|r| Box::new(r) as Box<dyn Read + Send>)
                } else {
                    p.stderr.take().map(|r| Box::new(r) as Box<dyn Read + Send>)
                };
                let Some(src) = src else { return Ok(Value::Null) };
                let program = p.program.clone();
                let rid = st.next_id;
                st.next_id += 1;
                st.procs.readers.insert(rid, PipeReader { src: Some(src), eof: false, program });
                // über den Konstruktor: der Leser hat außer id weitere Felder
                let Some(d) = self.p.std_def("cres.process.ProcessReader") else { return Err(self.internal("ProcessReader is missing")) };
                let ctor = self.p.defs[d].ctors.iter().find(|c| c.params.is_empty()).map(|c| Ctor { ast: c.ast, params: c.params.clone() });
                let o = self.new_object(d, ctor, &mut [])?;
                o.slots.borrow_mut()[0] = Value::I64(rid);
                Ok(Value::Obj(o, Form::Own))
            }
            "Child.wait" => Ok(Value::I32(self.child_wait(id, None, true)?.unwrap_or(-1))),
            "Child.waitNanos" => {
                let nanos = args.first().and_then(Value::as_i128).unwrap_or(0) as i64;
                Ok(Value::I64(match self.child_wait(id, Some(nanos), true)? {
                    Some(code) => code as i64,
                    None => TIMEOUT,
                }))
            }
            "Child.kill" => {
                self.child_kill(id);
                Ok(Value::Void)
            }
            "Child.release" => {
                if self.fatals.get() > 0 {
                    self.child_kill(id);
                }
                let _ = self.child_wait(id, None, false)?;
                self.w.st().procs.children.remove(&id);
                Ok(Value::Void)
            }
            "ProcessWriter.write" => {
                let text = args.first().map(to_text).unwrap_or_default();
                self.pipe_write(id, text)
            }
            "ProcessWriter.close" => {
                self.w.st().procs.writers.remove(&id);
                self.w.st().procs.writer_programs.remove(&id);
                Ok(Value::Void)
            }
            "ProcessWriter.writeBytes" => {
                let data = args.first().map(crate::stdlib::file_data).unwrap_or_default();
                self.pipe_write_checked(id, &data)
            }
            "ProcessReader.readRaw" => {
                let max = args.first().and_then(Value::as_i128).unwrap_or(0).max(0) as usize;
                self.pipe_read(id, max)
            }
            "ProcessReader.close" => {
                self.w.st().procs.readers.remove(&id);
                Ok(Value::Void)
            }
            _ => Err(self.internal(format!("cres.process.{name}"))),
        }
    }
}
