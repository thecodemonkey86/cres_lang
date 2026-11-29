//! cres.sync (Kapitel 16): Threads, Bereiche, Pools und Kanäle im Interpreter.
//!
//! Ein Cres-Thread läuft in einem eigenen Thread des Betriebssystems mit einem eigenen `Interp`;
//! Cres-Code führt immer nur der Thread aus, der die Sperre der `World` hält (siehe `world.rs`).
//! Die Objekte `Thread`, `Task`, `Scope`, `ThreadPool`, `Sender` und `Receiver` tragen in ihrem Feld `id`
//! die Nummer des Eintrags in der `World`.

use super::*;
use crate::world::{Chan, Group, Pending, SendBox, State, ThreadRec};
use std::collections::VecDeque;
use std::sync::atomic::Ordering;
use std::time::{Duration, Instant};

fn obj_id(o: &ORef) -> i64 {
    match o.slots.borrow().first() {
        Some(Value::I64(v)) => *v,
        _ => 0,
    }
}

impl Interp {
    fn thread_error(&self, msg: impl Into<String>) -> Flow {
        self.fatal("ThreadError", msg)
    }

    /// Wartet mit abgegebener Sperre, bis `ready` gilt (R-16.19: Warten alle Threads, ohne dass
    /// sich noch etwas ändern kann, ist das ein Programmfehler). Ein Thread, der schon wegen
    /// eines Programmfehlers abgewickelt wird, wartet ohne weitere Fehler.
    fn wait_until(&mut self, ready: impl Fn(&State) -> bool) -> R<()> {
        loop {
            if ready(self.w.st()) {
                return Ok(());
            }
            let unwinding = self.fatals.get() > 0;
            if self.w.cancelled() && !unwinding {
                return Err(self.cancelled());
            }
            let seen = self.w.generation();
            let st = self.w.st();
            if !self.w.cancelled() {
                st.waiting.insert(self.tid, seen);
                if st.waiting.len() >= st.alive && st.waiting.values().all(|g| *g == seen) {
                    st.waiting.remove(&self.tid);
                    // welcher Thread die Verklemmung bemerkt, ist Zufall: ohne Stacktrace
                    let mut f = self.thread_error("Deadlock: every thread is waiting for another one");
                    if let Flow::Fatal(fatal) = &mut f {
                        fatal.trace.clear();
                    }
                    if let Some(first) = self.w.st().first_fatal.as_mut().filter(|first| first.tid == self.tid) {
                        first.trace.clear();
                    }
                    return Err(f);
                }
            }
            self.w.wait_change(seen, None);
            self.w.st().waiting.remove(&self.tid);
        }
    }

    /// Ist der Thread fertig? Beim Abwickeln nach einem Programmfehler gilt auch ein Thread als
    /// fertig, der auf Eingabe wartet (R-16.6).
    fn thread_done(st: &State, id: i64, unwinding: bool) -> bool {
        st.threads.get(&id).is_none_or(|t| t.done) || (unwinding && st.external.contains(&id))
    }

    /// Nimmt einen Thread an, der `body` ausführt (R-16.2), und liefert seine Nummer. Gehört er
    /// zu einem vollen Pool oder Bereich, wartet er, bis dort ein Platz frei wird (R-16.25, R-16.28).
    fn start_thread(&mut self, body: Rc<Closure>, input: Option<Value>, group: Option<i64>) -> R<i64> {
        let w = self.w;
        let st = w.st();
        let id = st.next_id;
        st.next_id += 1;
        st.threads.insert(id, ThreadRec { done: false, result: None, joined: false, group });
        w.active.store(true, Ordering::Relaxed);
        if let Some(g) = group.and_then(|g| st.groups.get_mut(&g)) {
            g.unfinished += 1;
            if g.limit > 0 && g.running >= g.limit {
                g.queue.push_back(Pending { id, body, input });
                return Ok(id);
            }
            g.running += 1;
        }
        st.alive += 1;
        if let Err(e) = self.launch(Pending { id, body, input }) {
            let st = self.w.st();
            st.threads.remove(&id);
            st.alive -= 1;
            if let Some(g) = group.and_then(|g| st.groups.get_mut(&g)) {
                g.unfinished -= 1;
                g.running -= 1;
            }
            return Err(self.thread_error(format!("The thread cannot be started: {e}")));
        }
        Ok(id)
    }

    /// Startet einen Thread des Betriebssystems für `job`. Endet sein Thread und wartet in
    /// dessen Pool oder Bereich ein weiterer, läuft dieser im selben Thread des Betriebssystems.
    fn launch(&mut self, job: Pending) -> std::io::Result<()> {
        let w = self.w;
        let (p, release) = (self.p, self.release);
        let pack = SendBox(job);
        let spawned = std::thread::Builder::new().stack_size(2 << 30).spawn(move || {
            let pack = pack;
            let mut job = Some(pack.0);
            w.acquire();
            while let Some(Pending { id, body, input }) = job.take() {
                let run = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| {
                    let mut it = Interp::new(p, release, w, id);
                    let mut args: Vec<Value> = input.into_iter().collect();
                    let r = it.call_closure(&body, &mut args);
                    let d = it.drop_value(Value::Func(body));
                    match (r, d) {
                        (Err(Flow::Fatal(f)), _) | (_, Err(Flow::Fatal(f))) => Err(Flow::Fatal(f)),
                        (r, _) => r,
                    }
                }));
                let st = w.st();
                let result = match run {
                    Ok(Ok(v)) => Some(Ok(v)),
                    Ok(Err(Flow::Throw(ex, trace))) => Some(Err((ex, trace))),
                    Ok(Err(Flow::Fatal(_))) => None,
                    Ok(Err(_)) => Some(Ok(Value::Void)),
                    Err(e) => {
                        let msg = e.downcast_ref::<String>().cloned().or_else(|| e.downcast_ref::<&str>().map(|s| s.to_string())).unwrap_or_default();
                        if st.first_fatal.is_none() {
                            st.first_fatal = Some(world::FirstFatal { tid: id, name: "InternalError", msg, trace: Vec::new() });
                        }
                        w.cancel.store(true, Ordering::Relaxed);
                        None
                    }
                };
                let mut group = None;
                if let Some(t) = st.threads.get_mut(&id) {
                    t.result = result;
                    t.done = true;
                    group = t.group;
                }
                st.alive -= 1;
                st.waiting.remove(&id);
                if let Some(gid) = group {
                    if let Some(g) = st.groups.get_mut(&gid) {
                        g.unfinished -= 1;
                        g.running -= 1;
                        if let Some(next) = g.queue.pop_front() {
                            g.running += 1;
                            st.alive += 1;
                            job = Some(next);
                        } else if g.released && g.unfinished == 0 {
                            st.groups.remove(&gid);
                        }
                    }
                }
                w.bump();
            }
            w.release();
        });
        spawned.map(|_| ())
    }

    fn new_group(&mut self, limit: usize) -> i64 {
        let st = self.w.st();
        let id = st.next_id;
        st.next_id += 1;
        st.groups.insert(id, Group { ids: Vec::new(), limit, running: 0, queue: VecDeque::new(), unfinished: 0, released: false });
        id
    }

    /// Gehört der laufende Thread zum Pool `gid`?
    fn in_group(&self, gid: i64) -> bool {
        self.w.st().threads.get(&self.tid).is_some_and(|t| t.group == Some(gid))
    }

    /// `ThreadPool.wait` und die Freigabe eines Pools (R-16.26, R-16.27)
    fn pool_wait(&mut self, gid: i64, releasing: bool) -> R<Value> {
        if !self.w.st().groups.contains_key(&gid) {
            return Ok(Value::Void);
        }
        if self.in_group(gid) {
            if releasing {
                if let Some(g) = self.w.st().groups.get_mut(&gid) {
                    g.released = true;
                }
                return Err(self.thread_error("A task of a pool cannot release its own pool"));
            }
            return Err(self.thread_error("A task of a pool cannot wait for its own pool"));
        }
        let mut failed = None;
        if let Err(e) = self.wait_until(|st| st.groups.get(&gid).is_none_or(|g| g.unfinished == 0)) {
            if !releasing {
                return Err(e);
            }
            failed = Some(e);
            let _ = self.wait_until(|st| st.groups.get(&gid).is_none_or(|g| g.unfinished == 0));
        }
        // Ein Programmfehler in einer Aufgabe bricht auch diesen Thread ab (R-16.6).
        if failed.is_none() && self.w.cancelled() && self.fatals.get() == 0 {
            let e = self.cancelled();
            if !releasing {
                return Err(e);
            }
            failed = Some(e);
        }
        let ids = self.w.st().groups.get_mut(&gid).map(|g| std::mem::take(&mut g.ids)).unwrap_or_default();
        let mut first: Option<(Value, Vec<String>)> = None;
        let mut left = Vec::new();
        for id in ids {
            let st = self.w.st();
            if !st.threads.get(&id).is_some_and(|t| t.done) {
                left.push(id);
                continue;
            }
            let result = st.threads.remove(&id).and_then(|t| t.result);
            match result {
                Some(Err(ex)) if first.is_none() => first = Some(ex),
                Some(Err((ex, _))) | Some(Ok(ex)) => {
                    let _ = self.drop_value(ex);
                }
                None => {}
            }
        }
        if let Some(g) = self.w.st().groups.get_mut(&gid) {
            g.ids = left;
        }
        if releasing {
            let st = self.w.st();
            if st.groups.get(&gid).is_some_and(|g| g.unfinished == 0) {
                st.groups.remove(&gid);
            } else if let Some(g) = st.groups.get_mut(&gid) {
                g.released = true;
            }
        }
        if let Some(e) = failed {
            if let Some((ex, _)) = first {
                let _ = self.drop_value(ex);
            }
            return Err(e);
        }
        let Some((ex, trace)) = first else { return Ok(Value::Void) };
        if self.fatals.get() > 0 {
            let _ = self.drop_value(ex);
            return Ok(Value::Void);
        }
        if !releasing {
            return Err(Flow::Throw(ex, trace));
        }
        let name = ex.obj().and_then(|o| o.class).map(|d| self.p.defs[d].name.clone()).unwrap_or_default();
        let msg = self.describe(&ex);
        let _ = self.drop_value(ex);
        Err(self.thread_error(format!("A task of a pool ended with an exception that nobody retrieved with wait: {name}: {msg}")))
    }

    /// Ende von `main` mit Threads (R-16.6, R-16.20): warten, bis alle Threads geendet haben;
    /// nach einem Programmfehler in einem anderen Thread dessen Meldung und Exit-Code 2.
    pub(crate) fn end_threads(&mut self, r: &R<Value>) -> Option<i32> {
        loop {
            let st = self.w.st();
            // Nur nach einem Programmfehler bleibt ein Thread zurück, der auf Eingabe wartet
            // oder in C-Code steckt (R-16.6); sonst wartet main auf alle (R-16.20).
            let stuck = if self.w.cancelled() { st.external.iter().filter(|t| **t != self.tid).count() } else { 0 };
            if st.alive <= 1 + stuck {
                break;
            }
            let seen = self.w.generation();
            self.w.wait_change(seen, Some(Duration::from_millis(200)));
        }
        let st = self.w.st();
        let first = st.first_fatal.as_ref()?;
        if first.tid == self.tid && matches!(r, Err(Flow::Fatal(_))) {
            return None;
        }
        if first.name == "InvariantViolation" {
            st.console.write_stderr(&format!("Internal error (invariant checking): {}\n", first.msg));
            return Some(3);
        }
        st.console.write_stderr(&format!("{}: {}\n", first.name, first.msg));
        if !self.release {
            for t in &first.trace {
                st.console.write_stderr(&format!("    at {t}\n"));
            }
        }
        Some(2)
    }

    /// `Console::readLine` mit mehreren Threads: Die Sperre ist während des Lesens abgegeben.
    pub(crate) fn read_line_threads(&mut self) -> R<Option<String>> {
        if !self.w.is_active() || !matches!(self.w.st().console, console::Console::Stdio) {
            return Ok(self.w.st().console.read_line());
        }
        self.w.st().external.insert(self.tid);
        self.w.bump();
        self.w.release();
        let line = console::Console::Stdio.read_line();
        self.w.acquire();
        self.w.st().external.remove(&self.tid);
        if self.w.cancelled() && self.fatals.get() == 0 {
            return Err(self.cancelled());
        }
        Ok(line)
    }

    /// Console::read with threads: like read_line_threads (R-13.21, M20).
    pub(crate) fn read_bytes_threads(&mut self, count: usize) -> R<String> {
        if !self.w.is_active() || !matches!(self.w.st().console, console::Console::Stdio) {
            return Ok(self.w.st().console.read_bytes(count));
        }
        self.w.st().external.insert(self.tid);
        self.w.bump();
        self.w.release();
        let text = console::Console::Stdio.read_bytes(count);
        self.w.acquire();
        self.w.st().external.remove(&self.tid);
        if self.w.cancelled() && self.fatals.get() == 0 {
            return Err(self.cancelled());
        }
        Ok(text)
    }

    fn sync_object(&mut self, class: &str, id: i64) -> R<Value> {
        let Some(d) = self.p.std_def(class) else { return Err(self.internal(format!("{class} fehlt"))) };
        Ok(Value::Obj(self.raw_object(d, vec![Value::I64(id)]), Form::Own))
    }

    /// Thread- oder Task-Handle freigeben (R-16.4).
    fn release_handle(&mut self, id: i64) -> R<Value> {
        let Some(t) = self.w.st().threads.get(&id) else { return Ok(Value::Void) };
        if !t.joined {
            if id == self.tid {
                self.w.st().threads.get_mut(&id).unwrap().joined = true;
                return Err(self.thread_error("A thread cannot wait for itself"));
            }
            let unwinding = self.fatals.get() > 0;
            self.wait_until(|st| Self::thread_done(st, id, unwinding))?;
            let result = self.w.st().threads.get_mut(&id).and_then(|t| t.result.take());
            match result {
                Some(Ok(v)) => self.drop_value(v)?,
                Some(Err((ex, _))) => {
                    let failed = self.fatals.get() == 0;
                    let name = ex.obj().and_then(|o| o.class).map(|d| self.p.defs[d].name.clone()).unwrap_or_default();
                    let msg = if failed { self.describe(&ex) } else { String::new() };
                    let _ = self.drop_value(ex);
                    if failed {
                        self.w.st().threads.remove(&id);
                        return Err(self.thread_error(format!("A thread ended with an exception that nobody retrieved with join: {name}: {msg}")));
                    }
                }
                None => {}
            }
        }
        let st = self.w.st();
        if st.threads.get(&id).is_some_and(|t| t.done) {
            st.threads.remove(&id);
        }
        Ok(Value::Void)
    }

    fn join(&mut self, id: i64) -> R<Value> {
        match self.w.st().threads.get(&id) {
            Some(t) if !t.joined => {}
            _ => return Err(self.thread_error("The thread has already been joined")),
        }
        if id == self.tid {
            return Err(self.thread_error("A thread cannot join itself"));
        }
        self.wait_until(|st| Self::thread_done(st, id, false))?;
        let Some(t) = self.w.st().threads.get_mut(&id) else { return Ok(Value::Void) };
        t.joined = true;
        match t.result.take() {
            Some(Ok(v)) => Ok(v),
            Some(Err((ex, trace))) => Err(Flow::Throw(ex, trace)),
            None => Err(self.cancelled()),
        }
    }

    /// `Thread::scope` (R-16.11, R-16.13)
    fn scope(&mut self, body: Rc<Closure>, limit: usize) -> R<Value> {
        let sid = self.new_group(limit);
        let scope = self.sync_object("cres.sync.Scope", sid)?;
        let r = self.call_closure(&body, &mut [scope.view()]);
        let ids = self.w.st().groups.get(&sid).map(|g| g.ids.clone()).unwrap_or_default();
        // Alle Threads des Bereichs enden vor seinem Ende; ein Fehler beim Warten (Abbruch,
        // Verklemmung) wickelt diesen Thread ab, gewartet wird trotzdem.
        let mut failed = None;
        for id in &ids {
            let unwinding = self.fatals.get() > 0;
            if let Err(e) = self.wait_until(|st| Self::thread_done(st, *id, unwinding)) {
                failed.get_or_insert(e);
                let _ = self.wait_until(|st| Self::thread_done(st, *id, true));
            }
        }
        let mut first: Option<(Value, Vec<String>)> = None;
        for id in &ids {
            let done = self.w.st().threads.get(&id).is_some_and(|t| t.done);
            let result = self.w.st().threads.get_mut(&id).and_then(|t| t.result.take());
            if done {
                self.w.st().threads.remove(id);
            }
            match result {
                Some(Err(ex)) if first.is_none() && r.is_ok() && failed.is_none() => first = Some(ex),
                Some(Err((ex, _))) => {
                    let _ = self.drop_value(ex);
                }
                Some(Ok(v)) => {
                    let _ = self.drop_value(v);
                }
                None => {}
            }
        }
        self.w.st().groups.remove(&sid);
        let d = self.drop_value(scope);
        match (r, failed, first) {
            (Err(Flow::Fatal(f)), _, _) => Err(Flow::Fatal(f)),
            (r, Some(e), _) => {
                if let Err(Flow::Throw(ex, _)) = r {
                    let _ = self.drop_value(ex);
                }
                Err(e)
            }
            (Err(e), None, _) => Err(e),
            (Ok(_), None, Some((ex, trace))) => Err(Flow::Throw(ex, trace)),
            (Ok(_), None, None) => d.map(|_| Value::Void),
        }
    }

    /// Wartet höchstens `nanos`, bis `ready` gilt (R-16.32). Das zählt bei R-16.19 nicht als
    /// Warten (V-16.19); eine Abbruchstelle ist es (R-16.6).
    fn wait_timed(&mut self, nanos: i64, ready: impl Fn(&State) -> bool) -> R<bool> {
        let deadline = Instant::now().checked_add(Duration::from_nanos(nanos.max(0) as u64));
        loop {
            if ready(self.w.st()) {
                return Ok(true);
            }
            if self.w.cancelled() && self.fatals.get() == 0 {
                return Err(self.cancelled());
            }
            let rest = match deadline {
                Some(d) => match d.checked_duration_since(Instant::now()) {
                    Some(r) if !r.is_zero() => Some(r),
                    _ => return Ok(false),
                },
                None => None,
            };
            if !self.w.is_active() {
                // ohne andere Threads ändert sich nichts außer der Zeit
                std::thread::sleep(rest.unwrap_or(Duration::from_secs(86400)));
                continue;
            }
            let seen = self.w.generation();
            self.w.wait_change(seen, rest);
        }
    }

    /// Ist der Kanal für `Select` bereit (R-16.37)?
    fn chan_ready(st: &State, id: i64) -> bool {
        st.channels.get(&id).is_some_and(|c| c.receiver && (!c.queue.is_empty() || c.senders == 0))
    }

    /// Index eines bereiten Kanals, beginnend nach dem zuletzt gemeldeten (V-16.21)
    fn select_ready(st: &State, sid: i64) -> Option<usize> {
        let (chans, start) = st.selects.get(&sid)?;
        let n = chans.len();
        (0..n).map(|k| (start + k) % n).find(|i| Self::chan_ready(st, chans[*i]))
    }

    /// `Select.wait()` (nanos < 0) und `Select.waitWithin` (R-16.37); -1 nach Ablauf
    fn select_wait(&mut self, sid: i64, nanos: i64) -> R<Value> {
        let n = self.w.st().selects.get(&sid).map_or(0, |s| s.0.len());
        if nanos < 0 {
            if n == 0 {
                return Err(self.thread_error("Select.wait() without a registered channel would wait forever"));
            }
            self.wait_until(|st| Self::select_ready(st, sid).is_some())?;
        } else if !self.wait_timed(nanos, |st| Self::select_ready(st, sid).is_some())? {
            return Ok(Value::I64(-1));
        }
        let st = self.w.st();
        let Some(i) = Self::select_ready(st, sid) else { return Ok(Value::I64(-1)) };
        if let Some(s) = st.selects.get_mut(&sid) {
            s.1 = (i + 1) % n;
        }
        Ok(Value::I64(i as i64))
    }

    /// `Thread.waitWithin` und `Task.waitWithin` (R-16.34)
    fn wait_thread_timed(&mut self, id: i64, nanos: i64) -> R<Value> {
        match self.w.st().threads.get(&id) {
            Some(t) if !t.joined => {}
            None if id != self.tid => return Ok(Value::Bool(true)),
            _ => return Err(self.thread_error("The thread has already been joined")),
        }
        if id == self.tid {
            return Err(self.thread_error("A thread cannot wait for itself"));
        }
        let done = self.wait_timed(nanos, |st| Self::thread_done(st, id, false))?;
        Ok(Value::Bool(done))
    }

    /// `ThreadPool.waitWithin` (R-16.35): bei `true` wie `wait()`
    fn pool_wait_timed(&mut self, gid: i64, nanos: i64) -> R<Value> {
        if self.in_group(gid) {
            return Err(self.thread_error("A task of a pool cannot wait for its own pool"));
        }
        if !self.wait_timed(nanos, |st| st.groups.get(&gid).is_none_or(|g| g.unfinished == 0))? {
            return Ok(Value::Bool(false));
        }
        self.pool_wait(gid, false)?;
        Ok(Value::Bool(true))
    }

    fn sleep(&mut self, millis: i64) -> R<Value> {
        self.sleep_nanos(millis.max(0).saturating_mul(1_000_000))
    }

    fn sleep_nanos(&mut self, nanos: i64) -> R<Value> {
        let total = Duration::from_nanos(nanos.max(0) as u64);
        if !self.w.is_active() {
            std::thread::sleep(total);
            return Ok(Value::Void);
        }
        let start = Instant::now();
        loop {
            if self.w.cancelled() && self.fatals.get() == 0 {
                return Err(self.cancelled());
            }
            let Some(rest) = total.checked_sub(start.elapsed()) else { return Ok(Value::Void) };
            let seen = self.w.generation();
            self.w.wait_change(seen, Some(rest));
        }
    }

    fn channel(&mut self, id: i64) -> Option<&'static mut Chan> {
        self.w.st().channels.get_mut(&id)
    }

    fn send(&mut self, id: i64, value: Value) -> R<Value> {
        let mut value = Some(value);
        loop {
            let Some(c) = self.channel(id) else { break };
            if !c.receiver {
                break;
            }
            if c.queue.len() < c.cap {
                c.queue.push_back(value.take().unwrap());
                self.w.bump();
                return Ok(Value::Bool(true));
            }
            if let Err(e) = self.wait_until(|st| st.channels.get(&id).is_none_or(|c| !c.receiver || c.queue.len() < c.cap)) {
                let _ = self.drop_value(value.take().unwrap());
                return Err(e);
            }
        }
        // R-16.15: Der Empfänger ist freigegeben.
        self.drop_value(value.take().unwrap())?;
        Ok(Value::Bool(false))
    }

    fn receive(&mut self, id: i64) -> R<Value> {
        loop {
            let Some(c) = self.channel(id) else { return Ok(Value::Null) };
            if let Some(v) = c.queue.pop_front() {
                self.w.bump();
                return Ok(v);
            }
            if c.senders == 0 {
                return Ok(Value::Null);
            }
            self.wait_until(|st| st.channels.get(&id).is_none_or(|c| !c.queue.is_empty() || c.senders == 0))?;
        }
    }

    pub(crate) fn native_sync(&mut self, name: &str, m: &MethodInfo, o: Option<ORef>, args: &mut [Value]) -> R<Value> {
        let id = o.as_ref().map(obj_id).unwrap_or(0);
        self.w.st().sync_used = true;
        match name {
            "Thread.spawn" | "Thread.spawnWith" => {
                let with = name == "Thread.spawnWith";
                let input = with.then(|| take_argument(&mut args[0]));
                let Value::Func(body) = take_argument(&mut args[with as usize]) else { return Err(self.internal("Thread ohne Rumpf")) };
                let id = self.start_thread(body, input, None)?;
                let class = if class_of(&m.ret.ty()).is_some_and(|d| self.p.defs[d].name == "Task") { "cres.sync.Task" } else { "cres.sync.Thread" };
                self.sync_object(class, id)
            }
            "Thread.scope" => {
                let Some(Value::Func(body)) = args.last().cloned() else { return Err(self.internal("Bereich ohne Rumpf")) };
                let mut limit = 0;
                if args.len() == 2 {
                    let n = args[0].as_i128().unwrap_or(0);
                    if n < 1 {
                        return Err(self.thread_error(format!("The limit of a scope must be at least 1, got {n}")));
                    }
                    limit = n as usize;
                }
                self.scope(body, limit)
            }
            "Thread.cores" => Ok(Value::I64(std::thread::available_parallelism().map_or(1, |n| n.get()) as i64)),
            "ThreadPool.open" => {
                let n = args.first().and_then(Value::as_i128).unwrap_or(0);
                if n < 1 {
                    return Err(self.thread_error(format!("A pool needs at least 1 worker thread, got {n}")));
                }
                let gid = self.new_group(n as usize);
                self.sync_object("cres.sync.ThreadPool", gid)
            }
            "ThreadPool.start" | "ThreadPool.submit" => {
                let Value::Func(body) = take_argument(&mut args[0]) else { return Err(self.internal("Aufgabe ohne Rumpf")) };
                if !self.w.st().groups.contains_key(&id) {
                    return Err(self.internal("Pool fehlt"));
                }
                let tid = self.start_thread(body, None, Some(id))?;
                if name == "ThreadPool.submit" {
                    return self.sync_object("cres.sync.Task", tid);
                }
                if let Some(g) = self.w.st().groups.get_mut(&id) {
                    g.ids.push(tid);
                }
                Ok(Value::Void)
            }
            "ThreadPool.wait" => self.pool_wait(id, false),
            "ThreadPool.release" => self.pool_wait(id, true),
            "Thread.sleep" => self.sleep(args.first().and_then(Value::as_i128).unwrap_or(0) as i64),
            "Thread.sleepNanos" => self.sleep_nanos(args.first().and_then(Value::as_i128).unwrap_or(0) as i64),
            "Thread.waitNanos" | "Task.waitNanos" => self.wait_thread_timed(id, args.first().and_then(Value::as_i128).unwrap_or(0) as i64),
            "ThreadPool.waitNanos" => self.pool_wait_timed(id, args.first().and_then(Value::as_i128).unwrap_or(0) as i64),
            "Thread.join" | "Task.join" => self.join(id),
            "Thread.release" | "Task.release" => self.release_handle(id),
            "Scope.spawn" => {
                let Some(Value::Func(body)) = args.first().cloned() else { return Err(self.internal("Thread ohne Rumpf")) };
                let tid = self.start_thread(body, None, Some(id))?;
                if let Some(g) = self.w.st().groups.get_mut(&id) {
                    g.ids.push(tid);
                }
                Ok(Value::Void)
            }
            "Channel.open" => {
                let cap = args.first().and_then(Value::as_i128).unwrap_or(0);
                if cap < 1 {
                    return Err(self.thread_error(format!("The capacity of a channel must be at least 1, got {cap}")));
                }
                let st = self.w.st();
                let id = st.next_id;
                st.next_id += 1;
                st.channels.insert(id, Chan { queue: VecDeque::new(), cap: cap as usize, senders: 1, receiver: true });
                let tx = self.sync_object("cres.sync.Sender", id)?;
                let rx = self.sync_object("cres.sync.Receiver", id)?;
                Ok(Value::Tuple(vec![tx, rx]))
            }
            "Sender.send" => self.send(id, take_argument(&mut args[0])),
            "Sender.clone" => {
                if let Some(c) = self.channel(id) {
                    c.senders += 1;
                }
                self.sync_object("cres.sync.Sender", id)
            }
            "Sender.close" => {
                if let Some(c) = self.channel(id) {
                    c.senders = c.senders.saturating_sub(1);
                    if c.senders == 0 && !c.receiver {
                        self.w.st().channels.remove(&id);
                    }
                    self.w.bump();
                }
                Ok(Value::Void)
            }
            "Receiver.receive" => self.receive(id),
            "Receiver.tryReceive" | "Receiver.receiveNanos" => {
                let nanos = if name == "Receiver.tryReceive" { 0 } else { args.first().and_then(Value::as_i128).unwrap_or(0) as i64 };
                if name == "Receiver.receiveNanos" {
                    self.wait_timed(nanos, |st| st.channels.get(&id).is_none_or(|c| !c.queue.is_empty() || c.senders == 0))?;
                }
                let Some(c) = self.channel(id) else { return Ok(Value::Null) };
                match c.queue.pop_front() {
                    Some(v) => {
                        self.w.bump();
                        Ok(v)
                    }
                    None => Ok(Value::Null),
                }
            }
            "Receiver.isClosed" => Ok(Value::Bool(self.channel(id).is_none_or(|c| c.queue.is_empty() && c.senders == 0))),
            "Select.open" => {
                let st = self.w.st();
                let sid = st.next_id;
                st.next_id += 1;
                st.selects.insert(sid, (Vec::new(), 0));
                self.sync_object("cres.sync.Select", sid)
            }
            "Select.add" => {
                let cid = args.first().and_then(|v| v.obj().map(obj_id)).unwrap_or(0);
                let Some(s) = self.w.st().selects.get_mut(&id) else { return Err(self.internal("Select fehlt")) };
                s.0.push(cid);
                Ok(Value::I64(s.0.len() as i64 - 1))
            }
            "Select.waitNanos" => self.select_wait(id, args.first().and_then(Value::as_i128).unwrap_or(0) as i64),
            "Select.release" => {
                self.w.st().selects.remove(&id);
                Ok(Value::Void)
            }
            "Receiver.close" => {
                let mut left = VecDeque::new();
                if let Some(c) = self.channel(id) {
                    c.receiver = false;
                    left = std::mem::take(&mut c.queue);
                    if c.senders == 0 {
                        self.w.st().channels.remove(&id);
                    }
                    self.w.bump();
                }
                // Werte, die niemand mehr empfängt, werden freigegeben.
                let mut r = Ok(());
                for v in left {
                    r = Self::combine(r, self.drop_value(v));
                }
                r.map(|_| Value::Void)
            }
            _ => Err(self.internal(format!("cres.sync.{name}"))),
        }
    }
}
