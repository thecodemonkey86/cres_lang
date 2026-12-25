"""Profile `threads` of fuzz_lang.py (M60, part 1): random programs with threads that are
deterministic by construction.

    python cres-compiler/fuzz_lang.py --profile threads [options of fuzz_lang.py]
    python cres-compiler/fuzz_threads.py --show SEED

A program is a sequence of steps in `main`, each in a block of its own, each printing check values.
Threads never print themselves: their results reach the main thread through `join`, through a
channel with one sender (order fixed), through a bounded scope with limit 1 (start order, R-16.27)
or through computations whose result does not depend on the order (sums, counts, sorted values,
a counter under a lock or in an atomic). There are no time limits and no `sleep`. Exceptions in
threads are caught where the specification fixes which one arrives (join, R-16.13 for scopes,
the order of acceptance for `ThreadPool.wait`). With a small probability the program ends with a
program error on purpose (index error in a joined thread, a channel of capacity 0, a thread that
ends with an exception and is released without join, a lock requested again); the cleanup after
it is part of what is compared.

Values stay below 10^6 and every multiplication below 10^9, so nothing overflows in debug mode.
"""

import collections
import random
import sys

MOD = 1000003

USINGS = {
    "Thread": "cres.sync.Thread", "Task": "cres.sync.Task", "Scope": "cres.sync.Scope",
    "Channel": "cres.sync.Channel", "Sender": "cres.sync.Sender", "Receiver": "cres.sync.Receiver",
    "ThreadPool": "cres.sync.ThreadPool", "Mutex": "cres.sync.Mutex", "RwLock": "cres.sync.RwLock",
    "AtomicI64": "cres.sync.AtomicI64", "AtomicBool": "cres.sync.AtomicBool", "Select": "cres.sync.Select",
    "Map": "cres.collections.Map", "Set": "cres.collections.Set", "Entry": "cres.collections.Entry",
}


class Gen:
    def __init__(self, seed):
        self.rng = random.Random(seed * 7919 + 16)
        self.seed = seed
        self.used = collections.Counter()
        self.usings = {"Thread"}
        self.helpers = []      # static methods of class H
        self.funcs = []        # (name, kind) of pure functions in class Work
        self.n_helper = 0
        self.cells = False
        self.classes = []

    # ------------------------------------------------------------ small pieces

    def r(self, a, b):
        return self.rng.randint(a, b)

    def chance(self, p):
        return self.rng.random() < p

    def use(self, *names):
        self.usings.update(names)

    def helper(self, text):
        self.helpers.append(text)

    def hname(self, base):
        self.n_helper += 1
        return f"{base}{self.n_helper}"

    def make_funcs(self):
        """Pure functions Work::f<k>(i64) -> i64 and Work::g<k>(i64) -> string."""
        out = []
        for k in range(self.r(2, 4)):
            a, b, loops = self.r(2, 97), self.r(0, 999), self.r(1, 40)
            body = [f"    static i64 f{k}(i64 x) {{",
                    f"        i64 r = x % {MOD};",
                    f"        for (i64 i = 0; i < {loops}; i++) {{",
                    f"            r = (r * {a} + {b} + i) % {MOD};",
                    "        }"]
            if self.chance(0.4):
                c = self.r(2, 9)
                body.append(f"        if (r % {c} == 0) {{ r = r / {c}; }}")
            body += ["        return r;", "    }"]
            out.append("\n".join(body))
            self.funcs.append(f"f{k}")
        for k in range(self.r(1, 2)):
            word = self.rng.choice(["ab", "xyz", "q", "tick", "ä", "mo"])
            out.append(f"    static string g{k}(i64 x) {{\n"
                       f"        string s = \"{word}\";\n"
                       f"        for (i64 i = 0; i < x % 4; i++) {{ s += i.toString(); }}\n"
                       f"        return s + \":\" + (x % 97).toString();\n"
                       "    }")
        self.gcount = k + 1
        return out

    def f(self, arg):
        return f"Work::{self.rng.choice(self.funcs)}({arg})"

    def g(self, arg):
        return f"Work::g{self.r(0, self.gcount - 1)}({arg})"

    def val(self):
        return self.r(0, 5000)

    # ------------------------------------------------------------ steps
    # every step returns lines of main (without the surrounding block) and prints "s<i> ..."

    def st_spawn_tasks(self, i):
        self.use("Task")
        n = self.r(1, 4)
        lines = []
        kinds = []
        for j in range(n):
            kind = self.rng.choice(["i64", "i64", "string", "box", "vec"])
            kinds.append(kind)
            v = self.val()
            lines.append(f"i64 v{j} = {v};")
            if kind == "i64":
                lines.append(f"Task<i64> t{j} = Thread::spawn(own () => {self.f(f'v{j}')});")
            elif kind == "string":
                lines.append(f"Task<string> t{j} = Thread::spawn(own () => {self.g(f'v{j}')});")
            elif kind == "box":
                lines.append(f"Task<Box> t{j} = Thread::spawn(own () => new Box({self.f(f'v{j}')}, {self.g(f'v{j} + 1')}));")
            else:
                m = self.r(0, 5)
                lines.append(f"Task<i64[]> t{j} = Thread::spawn(own () => {{")
                lines.append("    i64[] out = [];")
                lines.append(f"    for (i64 k = 0; k < {m}; k++) {{ out.push({self.f(f'v{j} + k')}); }}")
                lines.append("    return out;")
                lines.append("});")
            lines.append(f"v{j} = 0;")
        order = list(range(n))
        self.rng.shuffle(order)
        shown = {}
        for j in order:
            kind = kinds[j]
            if kind == "i64":
                lines.append(f"i64 r{j} = t{j}.join();")
                shown[j] = f"r{j}.toString()"
            elif kind == "string":
                lines.append(f"string r{j} = t{j}.join();")
                shown[j] = f"r{j}"
            elif kind == "box":
                lines.append(f"Box r{j} = t{j}.join();")
                shown[j] = f"r{j}.n.toString() + \"/\" + r{j}.label"
            else:
                lines.append(f"i64[] r{j} = t{j}.join();")
                shown[j] = f"H::show(r{j})"
        lines.append(f'print("s{i} tasks " + ' + ' + " " + '.join(shown[j] for j in range(n)) + ');')
        return lines

    def st_spawn_with(self, i):
        self.use("Task")
        data = [self.val() for _ in range(self.r(0, 6))]
        push = self.val()
        if self.chance(0.5):
            return [f"i64[] data = [{', '.join(map(str, data))}];",
                    "Task<i64[]> t = Thread::spawnWith(data, own (own i64[] d) => {",
                    "    d.sort();",
                    f"    d.push({push});",
                    "    for (mut i64 x : mut d) { x = x % 1000; }",
                    "    return d;",
                    "});",
                    "i64[] back = t.join();",
                    f'print("s{i} with " + H::show(back));']
        return [f"Box b = new Box({self.val()}, \"in\");",
                "Task<Box> t = Thread::spawnWith(b, own (own Box k) => {",
                f"    k.n = {self.f('k.n')};",
                "    k.label += \"+\";",
                "    return k;",
                "});",
                "Box back = t.join();",
                f'print("s{i} with " + back.n.toString() + " " + back.label);']

    def st_nested(self, i):
        self.use("Task")
        n = self.r(2, 3)
        lines = ["Task<i64> outer = Thread::spawn(own () => {"]
        for j in range(n):
            lines.append(f"    Task<i64> a{j} = Thread::spawn(own () => {self.f(str(self.val()))});")
        lines.append("    return " + " + ".join(f"a{j}.join()" for j in range(n)) + ";")
        lines.append("});")
        lines.append(f'print("s{i} nested " + outer.join().toString());')
        return lines

    def st_scope_sum(self, i):
        self.use("Scope", "Channel", "Sender", "Receiver")
        data = [self.val() for _ in range(self.r(2, 10))]
        k = self.r(1, 4)
        cap = k + self.r(0, 3)
        lines = [f"i64[] data = [{', '.join(map(str, data))}];",
                 f"(Sender<i64> tx, Receiver<i64> rx) = Channel<i64>::open({cap});"]
        limit = self.rng.choice([None, None, 1, 2])
        head = "Thread::scope(" + (f"{limit}, " if limit else "") + "(mut Scope s) => {"
        lines.append(head)
        bounds = sorted(self.rng.sample(range(0, len(data) + 1), 2)) if len(data) > 1 else [0, len(data)]
        parts = []
        for j in range(k):
            a = self.r(0, len(data) - 1)
            b = self.r(a, len(data))
            parts.append((a, b))
            if self.chance(0.7):
                lines.append(f"    s.spawn(() => {{ discard tx.send(H::range(data, {a}, {b})); }});")
            else:
                lines.append("    {")
                lines.append("        Sender<i64> c = tx.clone();")
                lines.append(f"        i64 lo = {a};")
                lines.append(f"        s.spawn(own () => {{ discard c.send(lo * 1000 + {b}); }});")
                lines.append("    }")
        lines.append("});")
        del bounds, parts
        if limit == 1:
            lines.append('string seq = "";')
            lines.append(f"for (i64 j = 0; j < {k}; j++) {{")
            lines.append("    i64? v = rx.receive();")
            lines.append('    seq += " " + (v == null ? "-" : v.toString());')
            lines.append("}")
            lines.append(f'print("s{i} scope in order" + seq);')
        else:
            lines.append("i64 sum = 0;")
            lines.append("i64 got = 0;")
            lines.append(f"for (i64 j = 0; j < {k}; j++) {{")
            lines.append("    i64? v = rx.receive();")
            lines.append("    if (v != null) { sum += v; got++; }")
            lines.append("}")
            lines.append(f'print("s{i} scope " + got.toString() + " " + sum.toString());')
        lines.append("discard data.pop();")
        lines.append(f'print("s{i} after " + data.length.toString());')
        return lines

    def st_channel(self, i):
        self.use("Channel", "Sender", "Receiver")
        cap = self.r(1, 4)
        n = self.r(0, 8)
        if self.chance(0.6):
            ty = self.rng.choice(["i64", "string"])
            item = self.f("j") if ty == "i64" else self.g("j")
            lines = [f"(Sender<{ty}> tx, Receiver<{ty}> rx) = Channel<{ty}>::open({cap});",
                     f"Thread p = Thread::spawnWith(tx, own (own Sender<{ty}> s) => {{",
                     f"    for (i64 j = 1; j <= {n}; j++) {{ discard s.send({item}); }}",
                     "});",
                     'string seen = "";',
                     f"{ty}? v = rx.receive();",
                     "while (v != null) {",
                     "    seen += \" \" + " + ("v.toString()" if ty == "i64" else "v") + ";",
                     "    v = rx.receive();",
                     "}",
                     "p.join();",
                     f'print("s{i} channel" + seen);']
            return lines
        # two producers: per sender in order, total order open
        h = self.hname("prod")
        self.helper(f"    static own Thread {h}(own Sender<i64> tx, i64 id, i64 n) {{\n"
                    "        return Thread::spawnWith(tx, own (own Sender<i64> s) => {\n"
                    "            for (i64 k = 0; k < n; k++) { discard s.send(id * 100 + k); }\n"
                    "        });\n"
                    "    }")
        n2 = self.r(0, 6)
        return [f"(Sender<i64> tx, Receiver<i64> rx) = Channel<i64>::open({cap});",
                "Sender<i64> second = tx.clone();",
                f"Thread a = H::{h}(tx, 1, {n});",
                f"Thread b = H::{h}(second, 2, {n2});",
                "i64 count = 0;",
                "i64 sum = 0;",
                "i64 next1 = 0;",
                "i64 next2 = 0;",
                "bool ordered = true;",
                "i64? v = rx.receive();",
                "while (v != null) {",
                "    count++;",
                "    sum += v;",
                "    if (v / 100 == 1) { ordered = ordered && v % 100 == next1; next1++; }",
                "    else { ordered = ordered && v % 100 == next2; next2++; }",
                "    v = rx.receive();",
                "}",
                "a.join();",
                "b.join();",
                f'print("s{i} producers " + count.toString() + " " + sum.toString() + " " + ordered.toString());']

    def st_select(self, i):
        self.use("Channel", "Sender", "Receiver", "Select")
        n, m = self.r(0, 5), self.r(0, 4)
        c1, c2 = self.r(1, 3), self.r(1, 3)
        return [f"(Sender<i64> ntx, Receiver<i64> nrx) = Channel<i64>::open({c1});",
                f"(Sender<string> wtx, Receiver<string> wrx) = Channel<string>::open({c2});",
                "Select sel = Select::open();",
                "i64 ni = sel.add(nrx);",
                "i64 wi = sel.add(wrx);",
                f"Thread a = Thread::spawnWith(ntx, own (own Sender<i64> tx) => {{ for (i64 k = 1; k <= {n}; k++) {{ discard tx.send({self.f('k')}); }} }});",
                f"Thread b = Thread::spawnWith(wtx, own (own Sender<string> tx) => {{ for (i64 k = 0; k < {m}; k++) {{ discard tx.send({self.g('k')}); }} }});",
                "i64 sum = 0;",
                'string text = "";',
                "bool nd = false;",
                "bool wd = false;",
                "while (!nd || !wd) {",
                "    i64 got = sel.wait();",
                "    if (got == ni) {",
                "        i64? v = nrx.tryReceive();",
                "        if (v != null) { sum += v; } else if (nrx.isClosed()) { nd = true; }",
                "    } else if (got == wi) {",
                "        string? v = wrx.tryReceive();",
                "        if (v != null) { text += v; } else if (wrx.isClosed()) { wd = true; }",
                "    }",
                "}",
                "a.join();",
                "b.join();",
                f'print("s{i} select " + ni.toString() + wi.toString() + " " + sum.toString() + " " + text);']

    def st_pool(self, i):
        self.use("ThreadPool", "Task")
        w = self.r(1, 4)
        n = self.r(0, 7)
        if self.chance(0.55):
            return [f"ThreadPool pool = ThreadPool::open({w});",
                    "Task<i64>[] tasks = [];",
                    f"for (i64 k = 0; k < {n}; k++) {{ tasks.push(pool.submit(own () => {self.f('k * 3')})); }}",
                    'string line = "";',
                    "for (i64 k = 0; k < tasks.length; k++) { line += \" \" + tasks[k].join().toString(); }",
                    f'print("s{i} pool" + line);']
        self.use("Channel", "Sender", "Receiver")
        return [f"(Sender<i64> tx, Receiver<i64> rx) = Channel<i64>::open({n + 1});",
                f"ThreadPool pool = ThreadPool::open({w});",
                f"for (i64 k = 1; k <= {n}; k++) {{",
                "    Sender<i64> c = tx.clone();",
                f"    pool.start(own () => {{ discard c.send({self.f('k')}); }});",
                "}",
                "pool.wait();",
                "i64 sum = 0;",
                f"for (i64 k = 0; k < {n}; k++) {{ i64? v = rx.receive(); if (v != null) {{ sum += v; }} }}",
                f'print("s{i} pool sum " + sum.toString());']

    def st_mutex(self, i):
        self.use("Mutex")
        k, m = self.r(1, 5), self.r(1, 300)
        d = self.r(1, 9)
        h = self.hname("lockers")
        self.helper(f"    static own Thread {h}(own Mutex<Acc> acc, i64 id) {{\n"
                    "        return Thread::spawnWith(acc, own (own Mutex<Acc> c) => {\n"
                    f"            for (i64 q = 0; q < {m}; q++) {{\n"
                    f"                c.lock((mut Acc x) => {{ x.n += {d}; }});\n"
                    "            }\n"
                    "            c.lock((mut Acc x) => { x.items.push(id); });\n"
                    "        });\n"
                    "    }")
        return ["Mutex<Acc> acc = Mutex<Acc>::open(new Acc());",
                "Thread[] ts = [];",
                f"for (i64 q = 0; q < {k}; q++) {{ ts.push(H::{h}(acc.clone(), q)); }}",
                "for (mut Thread t : mut ts) { t.join(); }",
                "i64 total = acc.lock((mut Acc x) => x.n);",
                "string ids = acc.lock((mut Acc x) => H::sortShow(mut x.items));",
                f'print("s{i} mutex " + total.toString() + " " + ids);']

    def st_atomic(self, i):
        self.use("AtomicI64", "AtomicBool")
        k, m = self.r(1, 5), self.r(1, 400)
        d = self.r(1, 7)
        cas = self.chance(0.4)
        h = self.hname("adders")
        step = ("                while (true) {\n"
                "                    i64 old = count.load();\n"
                f"                    if (count.compareSet(old, old + {d})) {{ break; }}\n"
                "                }\n") if cas else f"                discard count.add({d});\n"
        self.helper(f"    static own Thread {h}(own AtomicI64 count, own AtomicBool done) {{\n"
                    "        return Thread::spawn(own () => {\n"
                    f"            for (i64 q = 0; q < {m}; q++) {{\n"
                    + step +
                    "            }\n"
                    "            done.store(true);\n"
                    "        });\n"
                    "    }")
        return ["AtomicI64 count = AtomicI64::open(0);",
                "AtomicBool done = AtomicBool::open(false);",
                "Thread[] ts = [];",
                f"for (i64 q = 0; q < {k}; q++) {{ ts.push(H::{h}(count.clone(), done.clone())); }}",
                "for (mut Thread t : mut ts) { t.join(); }",
                f"i64 old = count.swap({self.r(0, 9)});",
                f'print("s{i} atomic " + old.toString() + " " + count.load().toString() + " " + done.load().toString());']

    def st_rwlock(self, i):
        self.use("RwLock", "AtomicI64")
        w, rd = self.r(1, 4), self.r(0, 4)
        d = self.r(1, 9)
        hw, hr = self.hname("writer"), self.hname("reader")
        self.helper(f"    static own Thread {hw}(own RwLock<Acc> t) {{\n"
                    f"        return Thread::spawn(own () => {{ t.write((mut Acc x) => {{ x.n += {d}; x.items.push({d}); }}); }});\n"
                    "    }")
        self.helper(f"    static own Thread {hr}(own RwLock<Acc> t, own AtomicI64 seen) {{\n"
                    "        return Thread::spawn(own () => {\n"
                    "            i64 n = t.read((Acc x) => x.n);\n"
                    "            discard seen.add(n >= 0 ? 1 : 0);\n"
                    "        });\n"
                    "    }")
        return ["RwLock<Acc> table = RwLock<Acc>::open(new Acc());",
                "AtomicI64 seen = AtomicI64::open(0);",
                "Thread[] ts = [];",
                f"for (i64 q = 0; q < {w}; q++) {{ ts.push(H::{hw}(table.clone())); }}",
                f"for (i64 q = 0; q < {rd}; q++) {{ ts.push(H::{hr}(table.clone(), seen.clone())); }}",
                "for (mut Thread t : mut ts) { t.join(); }",
                "i64 n = table.read((Acc x) => x.n + x.items.length);",
                f'print("s{i} rwlock " + n.toString() + " " + seen.load().toString());']

    def st_queue(self, i):
        self.use("Mutex", "Task")
        n = self.r(1, 5)
        return ["Mutex<Acc> stock = Mutex<Acc>::open(new Acc());",
                "Mutex<Acc> forConsumer = stock.clone();",
                "Task<string> consumer = Thread::spawn(own () => {",
                '    string seen = "";',
                f"    for (i64 q = 0; q < {n}; q++) {{",
                "        i64 item = forConsumer.lockWhen((Acc s) => s.items.length > 0, (mut Acc s) => s.items.remove(0));",
                '        seen += " " + item.toString();',
                "    }",
                "    return seen;",
                "});",
                f"for (i64 q = 1; q <= {n}; q++) {{ stock.lock((mut Acc s) => s.items.push({self.f('q')})); }}",
                f'print("s{i} queue" + consumer.join());']

    def st_exceptions(self, i):
        kind = self.rng.choice(["join", "join", "scope", "pool"])
        if kind == "join":
            self.use("Task")
            x = self.val()
            m = self.r(2, 5)
            h = self.hname("check")
            self.helper(f"    static i64 {h}(i64 x) {{\n"
                        f"        if (x % {m} == 0) {{ throw new Oops(x); }}\n"
                        "        return x + 1;\n"
                        "    }")
            return [f"Task<i64> t = Thread::spawn(own () => H::{h}({x}));",
                    "try {",
                    f'    print("s{i} value " + t.join().toString());',
                    "} catch (Oops e) {",
                    f'    print("s{i} caught " + e.code.toString() + " " + e.message);',
                    "}"]
        if kind == "scope":
            self.use("Scope")
            k = self.r(1, 4)
            lines = ["try {", "    Thread::scope((mut Scope s) => {"]
            for j in range(k):
                if self.chance(0.5):
                    lines.append(f"        s.spawn(own () => {{ throw new Exception(\"e{j}\"); }});")
                else:
                    lines.append(f"        s.spawn(own () => {{ discard {self.f(str(j))}; }});")
            if self.chance(0.3):
                lines.append('        throw new Exception("body");')
            lines += ["    });", f'    print("s{i} scope ok");', "} catch (Exception e) {",
                      f'    print("s{i} scope caught " + e.message);', "}"]
            return lines
        self.use("ThreadPool")
        k = self.r(1, 4)
        lines = [f"ThreadPool pool = ThreadPool::open({self.r(1, 3)});"]
        for j in range(k):
            if self.chance(0.5):
                lines.append(f"pool.start(own () => {{ throw new Exception(\"p{j}\"); }});")
            else:
                lines.append(f"pool.start(own () => {{ discard {self.f(str(j))}; }});")
        lines += ["try {", "    pool.wait();", f'    print("s{i} pool ok");', "} catch (Exception e) {",
                  f'    print("s{i} pool caught " + e.message);', "}", "pool.wait();",
                  f'print("s{i} pool again");']
        return lines

    def st_release(self, i):
        self.use("AtomicI64")
        n = self.r(1, 500)
        h = self.hname("bump")
        self.helper(f"    static own Thread {h}(own AtomicI64 a, i64 n) {{\n"
                    "        return Thread::spawn(own () => { for (i64 q = 0; q < n; q++) { discard a.add(1); } });\n"
                    "    }")
        k = self.r(1, 3)
        lines = ["AtomicI64 a = AtomicI64::open(0);", "{"]
        for j in range(k):
            lines.append(f"    Thread t{j} = H::{h}(a.clone(), {n});")
        lines += ["}", f'print("s{i} released " + a.load().toString());']
        return lines

    def st_map_readers(self, i):
        self.use("Scope", "Channel", "Sender", "Receiver", "Map", "Set", "Entry")
        n = self.r(1, 60)
        k = self.r(1, 5)
        return ["Map<string, i64> m = new Map<string, i64>();",
                "Set<i64> st = new Set<i64>();",
                f"for (i64 q = 0; q < {n}; q++) {{ m.put(\"k\" + q.toString(), {self.f('q')}); st.add(q * 3); }}",
                "i64 expected = H::readMap(m, st);",
                f"(Sender<i64> tx, Receiver<i64> rx) = Channel<i64>::open({k});",
                "Thread::scope((mut Scope sc) => {",
                f"    for (i64 q = 0; q < {k}; q++) {{",
                "        sc.spawn(() => { discard tx.send(H::readMap(m, st)); });",
                "    }",
                "});",
                "i64 same = 0;",
                f"for (i64 q = 0; q < {k}; q++) {{ i64? got = rx.receive(); if (got != null && got == expected) {{ same++; }} }}",
                f'print("s{i} map " + same.toString() + " " + expected.toString());']

    def st_generic(self, i):
        """M60, catalogue cgen-static-typeargs-race: several tasks run the same new of a generic
        class at the same time (the type arguments once lay in a static array)"""
        self.use("ThreadPool", "Task")
        self.cells = True
        w, n, m = self.r(2, 4), self.r(2, 5), self.r(100, 600)
        name = self.hname("cells")
        self.helper(f"""    static i64 {name}(i64 k) {{
        i64 total = 0;
        for (i64 i = 0; i < {m}; i++) {{
            Cell<string> c = new Cell<string>("x" + k.toString());
            Cell<Cell<string>> d = new Cell<Cell<string>>(c);
            total += d.value.value.length + i % 3;
        }}
        return total;
    }}""")
        return [f"ThreadPool pool = ThreadPool::open({w});",
                "Task<i64>[] tasks = [];",
                f"for (i64 k = 0; k < {n}; k++) {{ tasks.push(pool.submit(own () => H::{name}(k * 37))); }}",
                'string line = "";',
                "for (i64 k = 0; k < tasks.length; k++) { line += \" \" + tasks[k].join().toString(); }",
                f'print("s{i} cells" + line);']

    def st_constants(self, i):
        """Catalogue cgen-static-const-race: several tasks read the same static const for the first
        time at once; each sees the finished value"""
        self.use("Scope", "AtomicI64")
        n, w, name = self.r(2, 12), self.r(2, 4), self.hname("Fixed")
        kinds = [self.rng.choice(["string", "f64", "i64"]) for _ in range(n)]
        value = {"string": lambda q: f'"c{q}"', "f64": lambda q: f"{q}.5", "i64": lambda q: str(q * 7 + 1)}
        self.classes.append(f"class {name} {{\npublic:\n" + "\n".join(f"    static const {t} C{q} = {value[t](q)};" for q, t in enumerate(kinds)) + "\n}")
        self.helper(f"    static i64 read{name}() {{\n        i64 wrong = 0;\n"
                    + "\n".join(f"        if ({name}::C{q} != {value[t](q)}) {{ wrong++; }}" for q, t in enumerate(kinds)) + "\n        return wrong;\n    }")
        return ["AtomicI64 ready = AtomicI64::open(0);", "AtomicI64 wrong = AtomicI64::open(0);",
                "Thread::scope((mut Scope sc) => {",
                f"    for (i64 q = 0; q < {w}; q++) {{",
                "        sc.spawn(() => {",
                "            discard ready.add(1);",
                f"            while (ready.load() < {w}) {{ }}",
                f"            discard wrong.add(H::read{name}());",
                "        });",
                "    }",
                "});",
                f'print("s{i} constants " + wrong.load().toString());']

    # deliberate program errors, always the last step

    def end_cleanup(self, i):
        """Catalogue cgen-finally-cancelled: a program error of another thread cancels main neither in a
        finally block nor in a destructor, also not in what they call (R-16.6); the next call or round
        behind them is the end. The thread that fails says so from its own cleanup, so no time limit is
        needed."""
        self.use("AtomicI64")
        self.classes.append("""class Signal {
    AtomicI64 flag;
public:
    constructor(own AtomicI64 flag) { this.flag = flag; }
    destructor() { discard flag.add(1); }
}

class Slow {
    AtomicI64 flag;
    i64 rounds;
public:
    constructor(own AtomicI64 flag, i64 rounds) { this.flag = flag; this.rounds = rounds; }
    destructor() {
        while (flag.load() < 2) { }
        for (i64 q = 0; q < rounds; q++) { H::say("destructor " + q.toString()); }
    }
}""")
        self.helper("    static void say(string text) { print(text); }")
        self.helper("""    static own Thread fails(own AtomicI64 flag) {
        return Thread::spawn(own () => {
            while (flag.load() < 1) { }
            Signal s = new Signal(flag.clone());
            fail("stop");
        });
    }""")
        n = self.r(1, 3)
        body = self.rng.choice([[f"for (i64 q = 0; q < {n}; q++) {{ H::say(\"finally \" + q.toString()); }}"],
                                [f'H::say("finally {q}");' for q in range(n)],
                                ["try {", '    H::say("inner");', '    throw new Exception("e");', "} catch (Exception e) {", '    H::say("caught " + e.message);', "}"]])
        lines = [f'print("s{i} before");', "AtomicI64 flag = AtomicI64::open(0);", "Thread t = H::fails(flag.clone());"]
        if self.chance(0.6):
            lines.append(f"Slow slow = new Slow(flag.clone(), {self.r(1, 3)});")
        lines += ["try {", "    i64 one = 1;", "} finally {", "    discard flag.add(1);", "    while (flag.load() < 2) { }", *["    " + x for x in body], "}"]
        return lines + ['H::say("not reached");']

    def end_error(self, i):
        kind = self.rng.choice(["index", "capacity", "release", "relock", "loop", "loop", "cleanup", "cleanup", "cleanup"])
        self.used["error " + kind] += 1
        if kind == "cleanup":
            return self.end_cleanup(i)
        if kind == "index":
            self.use("Task")
            return [f'print("s{i} before");',
                    "Task<i64> t = Thread::spawn(own () => { i64[] a = [1]; i64 j = 5; return a[j]; });",
                    'print(t.join().toString());']
        if kind == "loop":
            # M60, catalogue cgen-cancel-check-race: a loop without calls is cancelled only at the
            # end of its body (R-16.6)
            return [f'print("s{i} before");',
                    "Thread t = Thread::spawn(own () => { i64[] a = [1]; i64 j = 5; print(a[j].toString()); });",
                    "i64 n = 0;",
                    "while (n >= 0) { n = n + 1; }",
                    'print("not reached");']
        if kind == "capacity":
            self.use("Channel", "Sender", "Receiver")
            return [f'print("s{i} before");',
                    "i64 capacity = 0;",
                    "(Sender<i64> tx, Receiver<i64> rx) = Channel<i64>::open(capacity);",
                    'print("not reached");']
        if kind == "release":
            return [f'print("s{i} before");',
                    "{",
                    '    Thread t = Thread::spawn(own () => { throw new Exception("boom"); });',
                    "}",
                    'print("not reached");']
        self.use("Mutex")
        return [f'print("s{i} before");',
                "Mutex<Acc> acc = Mutex<Acc>::open(new Acc());",
                "Mutex<Acc> other = acc.clone();",
                "acc.lock((mut Acc x) => { other.lock((mut Acc y) => { y.n = 1; }); });",
                'print("not reached");']

    STEPS = [("tasks", "st_spawn_tasks", 4), ("spawnWith", "st_spawn_with", 2), ("nested", "st_nested", 1),
             ("scope", "st_scope_sum", 3), ("channel", "st_channel", 3), ("select", "st_select", 1),
             ("pool", "st_pool", 3), ("mutex", "st_mutex", 2), ("atomic", "st_atomic", 2),
             ("rwlock", "st_rwlock", 1), ("queue", "st_queue", 1), ("exceptions", "st_exceptions", 3),
             ("release", "st_release", 1), ("map readers", "st_map_readers", 1), ("generic", "st_generic", 1),
             ("constants", "st_constants", 1)]

    def program(self):
        work = self.make_funcs()
        names = [n for n, _, _ in self.STEPS]
        weights = [w for _, _, w in self.STEPS]
        body = []
        for i in range(self.r(2, 7)):
            name = self.rng.choices(names, weights)[0]
            meth = dict((n, m) for n, m, _ in self.STEPS)[name]
            self.used[name] += 1
            lines = getattr(self, meth)(i)
            body.append("    {")
            body += ["        " + ln for ln in lines]
            body.append("    }")
        if self.chance(0.2):
            lines = self.end_error(len(body))
            body.append("    {")
            body += ["        " + ln for ln in lines]
            body.append("    }")
        out = [f"using {USINGS[u]};" for u in sorted(self.usings, key=lambda u: USINGS[u])]
        out.append("")
        out.append("class Oops : Exception {\npublic:\n    i64 code;\n    constructor(i64 code) : base(\"oops\") { this.code = code; }\n}")
        out.append("")
        out.append("class Box {\npublic:\n    i64 n;\n    string label;\n    constructor(i64 n, string label) { this.n = n; this.label = label; }\n}")
        out.append("")
        out.append("class Acc {\npublic:\n    i64 n = 0;\n    i64[] items = [];\n}")
        out.append("")
        if self.cells:
            out.append("class Cell<T> {\npublic:\n    T value;\n    constructor(own T value) { this.value = value; }\n}")
            out.append("")
        for c in self.classes:
            out += [c, ""]
        out.append("class Work {\npublic:\n" + "\n\n".join(work) + "\n}")
        out.append("")
        h = ["    static string show(i64[] v) {",
             '        string s = "[";',
             "        for (i64 i = 0; i < v.length; i++) { s += (i > 0 ? \",\" : \"\") + v[i].toString(); }",
             '        return s + "]";',
             "    }",
             "",
             "    static string sortShow(mut i64[] v) {",
             "        v.sort();",
             "        return H::show(v);",
             "    }",
             "",
             "    static i64 range(Slice<i64> data, i64 from, i64 to) {",
             "        i64 sum = 0;",
             "        for (i64 i = from; i < to; i++) { sum += data[i]; }",
             "        return sum;",
             "    }"]
        if "Map" in self.usings:
            h += ["",
                  "    static i64 readMap(Map<string, i64> m, Set<i64> s) {",
                  "        i64 sum = 0;",
                  "        for (Entry<string, i64> e : m) { sum = (sum + e.value + e.key.length) % 1000000007; }",
                  "        for (i64 i = 0; i < 100; i++) {",
                  "            sum = (sum + (m.get(\"k\" + i.toString()) ?? 7)) % 1000000007;",
                  "            if (s.contains(i)) { sum = sum + 1; }",
                  "        }",
                  "        for (i64 x : s) { sum = (sum + x) % 1000000007; }",
                  "        return sum;",
                  "    }"]
        for t in self.helpers:
            h += ["", t]
        out.append("class H {\npublic:\n" + "\n".join(h) + "\n}")
        out.append("")
        out.append("i32 main(string[] args) {")
        out += body
        out.append("    return 0;")
        out.append("}")
        return "\n".join(out) + "\n"


def generate(seed):
    g = Gen(seed)
    return g.program(), g.used


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--show":
        sys.stdout.write(generate(int(sys.argv[2]))[0])
    else:
        print(__doc__)
