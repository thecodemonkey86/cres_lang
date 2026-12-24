"""Checks of `crescc dap` on small programs, run by `check.py dap`: one function per part of
chapter 5 of "Cres Tools". Lines are named by a piece of their text. Each group compares all its
cases and then reports every wrong answer at once."""

import subprocess
import tempfile
import time
from pathlib import Path

from lsp_checks import Cases


class Session:
    """A program under the debugger, with the answers to its breakpoints."""

    def __init__(self, check, crescc, program, breakpoints=(), *, early=False, filters=("uncaught", "errors"),
                 **launch):
        self.text = program.read_text(encoding="utf-8")
        self.lines = self.text.split("\n")
        self.path = program
        self.client = client = check.DapClient(crescc)
        client.request("initialize", {"adapterID": "cres"})
        client.event("initialized")
        if early:
            self.answers = self.set(breakpoints)
        if not client.request("launch", dict(launch, program=str(program)))["success"]:
            raise RuntimeError("launch failed")
        if not early:
            self.answers = self.set(breakpoints)
        client.request("setExceptionBreakpoints", {"filters": list(filters)})
        client.request("configurationDone")
        self.thread = 1

    def line(self, piece):
        """The number of the only line with this piece of text; a number stays as it is."""
        if isinstance(piece, int):
            return piece
        found = [n + 1 for n, text in enumerate(self.lines) if piece in text]
        assert len(found) == 1, (piece, found)
        return found[0]

    def set(self, breakpoints, path=None):
        """Sets the breakpoints ({"at": piece of text or line, …}) and returns the answers."""
        items = [dict({k: v for k, v in b.items() if k != "at"}, line=self.line(b["at"])) for b in breakpoints]
        answer = self.client.request("setBreakpoints", {"source": {"path": str(path or self.path)}, "breakpoints": items})
        return answer["body"]["breakpoints"]

    def halt(self, *reasons):
        """Waits until the program stops or ends: the text of its line, or None at the end."""
        client = self.client
        while True:
            for index, message in enumerate(client.events):
                if message.get("event") in ("stopped", "exited"):
                    client.events.pop(index)
                    if message["event"] == "exited":
                        self.code = message["body"]["exitCode"]
                        return None
                    if reasons and message["body"]["reason"] not in reasons:
                        raise RuntimeError(f"stopped with {message['body']!r}, expected {reasons!r}")
                    self.thread = message["body"]["threadId"]
                    self.top = client.frames(self.thread)[0]
                    return self.lines[self.top["line"] - 1].strip()
            client.events.append(client._next())

    def go(self, command="continue"):
        self.client.request(command, {"threadId": self.thread})
        return self.halt()

    def value(self, expression):
        """What evaluate shows, or the error."""
        return self.client.evaluate(self.top["id"], expression)[1]

    def shown(self):
        """The variables of the top frame as {name: value}."""
        return {name: v["value"] for name, v in self.client.locals(self.top["id"]).items()}

    def close(self):
        self.client.close()


def program(folder, name, text):
    path = folder / name
    path.write_text(text, encoding="utf-8", newline="\n")
    return path


# ---------------------------------------------------------------- stepping (T-5.5)

STEPS = """class Run {
public:
    static i32 twice(i32 n) {
        return n * 2;
    }
}

i32 main(string[] args) {
    i32 s = 0;
    for (i32 i = 0; i < 3; i++) {
        s += i;
    }
    while (s < 6) {
        s++;
    }
    do {
        s--;
    } while (s > 4);
    for (i32 x : [1, 2]) {
        s += Run::twice(x);
    }
    for (i32 k = 0; k < 2; k++) { s += k; }
    i32 a = 1; i32 b = 2;
    for (i32 j = 0; j < 2; j++) {
        a += j; b += j;
    }
    print(s.toString() + " " + (a + b).toString());
    return 0;
}
"""

FIRST = ["for (i32 i = 0; i < 3; i++) {", "s += i;", "s += i;", "s += i;", "while (s < 6) {", "s++;", "s++;", "s++;",
         "do {", "s--;", "s--;", "for (i32 x : [1, 2]) {"]
LAST = ["for (i32 k = 0; k < 2; k++) { s += k; }", "i32 a = 1; i32 b = 2;", "for (i32 j = 0; j < 2; j++) {",
        "a += j; b += j;", "a += j; b += j;", 'print(s.toString() + " " + (a + b).toString());', "return 0;"]


def steps(check, crescc, folder):
    """Every pass of a loop is a stop, also with its body on one line; a step skips the other
    statements of its line."""
    cases = Cases("stepping", "crescc dap")
    path = program(folder, "steps.cres", STEPS)
    call = "s += Run::twice(x);"
    for command, middle in (("next", [call, call]), ("stepIn", [call, "return n * 2;", call, "return n * 2;"])):
        s = Session(check, crescc, path, [{"at": "i32 s = 0;"}])
        s.halt("breakpoint")
        seen = []
        while len(seen) < 60 and (not seen or seen[-1] != "return 0;"):
            seen.append(s.go(command))
        cases.same(f"lines with {command}", seen, FIRST + middle + LAST)
        s.go()
        cases.same(f"output after {command}", s.client.output("stdout"), "11 5\n")
        s.close()
    s = Session(check, crescc, path, [{"at": "return n * 2;"}])
    s.halt("breakpoint")
    cases.same("stepOut", s.go("stepOut"), call)
    s.close()
    return cases.finish()


# ---------------------------------------------------------------- input and output (T-5.2)

STREAMS = """using cres.io.Console;
using cres.io.ConsoleReader;
using cres.io.ConsoleWriter;

class Show {
public:
    static void text(string name, string? s) {
        print(name + " [" + (s ?? "null").replace("\\r", "<CR>").replace("\\n", "<LF>") + "]");
    }

    static void pieces(mut ConsoleWriter out, string s) {
        byte[] all = s.bytes();
        for (i64 i = 0; i < all.length; i++) {
            out.writeBytes(all[i..i + 1]);
        }
    }
}

i32 main(string[] args) {
    i64 n = i64::parse(Console::readLine() ?? "0");
    Show::text("blank", Console::readLine());
    Show::text("body", Console::read(n));
    Show::text("rest", Console::readLine());
    try {
        Show::text("negative", Console::read(-1));
    } catch (ArgumentException e) {
        print(e.message);
    }
    Show::text("nothing", Console::read(0));
    Show::text("inner CR", Console::readLine());
    Show::text("bytes", Console::read(5));
    {
        ConsoleReader input = Console::input();
        byte[] some = input.readBytes(3);
        print(some.length.toString() + " " + string::fromUtf8(some[0..]));
    }
    Show::text("line", Console::readLine());
    Show::text("last", Console::readLine());
    Show::text("end", Console::readLine());
    Show::text("after the end", Console::read(4));
    ConsoleWriter out = Console::output();
    Show::pieces(mut out, "J\\u{F6}rg \\u{20AC} \\u{1F600}\\n");
    byte[] half = "\\u{F6}".bytes();
    out.writeBytes(half[0..1]);
    print(" cut");
    ConsoleWriter err = Console::errorOutput();
    Show::pieces(mut err, "\\u{D6}l\\n");
    out.writeBytes(half[0..1]);
    return 3;
}
"""

BODY = '{"name":"Jörg","ort":"Köln"}'.encode("utf-8")
INPUT = b"%d\r\n\r\n" % len(BODY) + BODY + b"WEITER\r\n" + b"a\rb\r\r\n" + b"\xffxy\r\n" + b"abcdef\n" + b"end\r"


def streams(check, crescc, folder):
    """The program reads the bytes of the file input and writes bytes, both as without the
    debugger."""
    cases = Cases("input and output", "crescc dap")
    path = program(folder, "streams.cres", STREAMS)
    source = folder / "input.bin"
    for name, data in (("a protocol", INPUT), ("no line end", b"3\n\na"), ("nothing", b"0")):
        source.write_bytes(data)
        with source.open("rb") as stdin:
            plain = subprocess.run([str(crescc), "run", "--interp", str(path)], stdin=stdin, capture_output=True,
                                   timeout=120)
        s = Session(check, crescc, path, input=str(source))
        s.halt()
        cases.same(f"exit code with {name}", s.code, plain.returncode)
        cases.same(f"output with {name}", s.client.output("stdout"), plain.stdout.decode("utf-8", "replace"))
        cases.same(f"error output with {name}", s.client.output("stderr"), plain.stderr.decode("utf-8", "replace"))
        if data is INPUT:
            cases.holds("the body as sent", "body [" + BODY.decode("utf-8") + "]\nrest [WEITER]\n" in
                        plain.stdout.decode("utf-8", "replace"), plain.stdout)
        s.close()
    return cases.finish()


# ---------------------------------------------------------------- evaluation and variables (T-5.4, T-5.6)

VALUES = """using S = cres.core.Seq;

class Shape {
public:
    i64 id = 1;

    virtual i64 area() {
        return 0;
    }
}

class Circle : Shape {
public:
    i64 r;

    constructor(i64 r) {
        this.r = r;
    }

    override i64 area() {
        return r * r * 3;
    }
}

class Quad : Shape {
public:
    string label = "quad";
    i64 side;

    constructor(i64 side) {
        this.side = side;
    }

    override i64 area() {
        return side * side;
    }
}

class Work {
public:
    static i64 use(own Shape s) {
        return s.area();
    }

    static void each(i64[] items, Func<i64, void> f) {
        for (i64 e : items) {
            f(e);
        }
    }

    static i64 pick<T>(T[] items, T? other) {
        T? none = null;
        return items.length + (other == null ? 0 : 1) + (none == null ? 0 : 1);
    }
}

i32 main(string[] args) {
    string? full = "da";
    string? empty = null;
    Shape shape = new Circle(5);
    Shape? maybe = new Circle(6);
    Shape? nobody = null;
    shared Shape? common = new Quad(2);
    Shape[] shapes = [new Circle(1), new Quad(7)];
    i64[] v = [10, 20, 30];
    i64[] none = [];
    (string?, i64) pair = (null, 4);
    Func<i64, i64> next = own (i64 x) => x + 1;
    Shape gone = new Quad(3);
    i64 used = Work::use(gone);
    i32 number;
    f64 real;
    bool flag;
    string text;
    i64 total = v.seq().filter((i64 x) => x > 10).sum();
    print(total.toString() + used.toString() + next(1).toString());
    number = 4;
    (real, flag) = (2.5, true);
    text = "t";
    print(number.toString() + real.toString() + flag.toString() + text);
    for (i32 i = 0; i < 2; i++) {
        i64 inner;
        print("before");
        inner = 7;
        print(inner.toString());
    }
    i64 seen = 0;
    Work::each(v, (i64 e) => {
        seen += e;
        print((empty ?? "none") + seen.toString());
    });
    print(Work::pick(v, 8).toString());
    return 0;
}
"""

# at the line that prints total: (expression, answer); an error is named by its beginning
AT_TOTAL = [
    ("empty == null", "true"), ("empty != null", "false"), ("full == null", "false"), ("full != null", "true"),
    ('full ?? "x"', '"da"'), ('empty ?? "x"', '"x"'), ("full?.length", "2"), ("empty?.length", "null"),
    ("full != null && full.length == 2", "true"), ("empty == null || empty.length == 0", "true"),
    ("full.length", "2"), ("full.nothing", "[R-7.1]"), ("empty.length", "[R-6.23]"),
    ("shape.r", "5"), ("shape.area()", "75"), ("(shape as Circle)?.r", "5"), ("(shape as Quad)?.side", "null"),
    ("(shape as Quad) == null", "true"), ("maybe.r", "6"), ("maybe != null && maybe.r > 5", "true"),
    ("(maybe as Quad)?.side", "null"), ("nobody == null", "true"), ("nobody?.area()", "null"),
    ("common == null", "false"), ("common?.area()", "4"),
    ("shapes[1].area()", "49"), ("(shapes[1] as Quad)?.side", "7"), ("(shapes[0] as Quad)?.side", "null"),
    ("shapes[1].side", "[R-7.1]"), ("pair.1", "4"), ("pair.0 == null", "true"), ("next(1)", "2"),
    ("v.seq().sum()", "60"), ("(v.seq().sum())", "60"), ("v.seq().sum() + 1", "61"), ("v.seq().count()", "3"),
    ("v.seq().map((i64 e) => e * 2).sum()", "120"), ("Seq::range(0, 3).sum()", "3"), ("S::range(0, 4).sum()", "6"),
    ('$"{v.seq().sum()} and {full}"', '"60 and da"'), ('$"{empty}"', "[R-"), ('$"{v.seq().sum()} and {full ?? empty ?? "x"}"', '"60 and da"'),
    ("none.seq().sum()", "0"), ("none.length", "0"),
    ("gone", "moved"), ("gone.id", "[R-5.3]"), ("number", "not initialized"), ("number + 1", "[R-4.46]"),
    ("real", "not initialized"), ("flag", "not initialized"), ("text", "not initialized"), ("nix", "[R-8.16]"),
    ("used = 1", "[R-8.19]"), ("v.seq()", "[R-13.109]"),
]


def answers(cases, session, where, wanted):
    for expression, want in wanted:
        got = session.value(expression)
        cases.holds(f"{expression} {where}: expected {want}", got.startswith(want) if want.startswith("[") else got == want, got)


def values(check, crescc, folder):
    """Expressions of the source text give the value the program would see; a variable without a
    value says so."""
    cases = Cases("evaluation and variables", "crescc dap")
    path = program(folder, "values.cres", VALUES)
    s = Session(check, crescc, path, [
        {"at": "print(total.toString()"}, {"at": "text = "}, {"at": 'print("before");'}, {"at": "print(inner.toString());"},
        {"at": "print((empty ??"}, {"at": "return items.length"}])
    s.halt("breakpoint")
    answers(cases, s, "at total", AT_TOTAL)
    shown = s.shown()
    unset = "not initialized"
    cases.same("variables without a value", {n: shown.get(n) for n in ("number", "real", "flag", "text", "gone", "total")},
               {"number": unset, "real": unset, "flag": unset, "text": unset, "gone": "moved", "total": "50"})
    cases.same("names no program can write", [n for n in shown if n.startswith("$")], [])
    s.go()
    shown = s.shown()
    cases.same("after the assignments", {n: shown.get(n) for n in ("number", "real", "flag", "text")},
               {"number": "4", "real": "2.5", "flag": "true", "text": unset})
    inner = []
    for _ in range(4):
        s.go()
        inner.append((s.shown().get("inner"), s.value("inner")))
    cases.same("a variable of a loop body in each pass", inner, [(unset, unset), ("7", "7")] * 2)
    s.go()
    answers(cases, s, "in a lambda", [("empty == null", "true"), ("seen", "10"), ("e", "10"), ('empty ?? "x"', '"x"')])
    s.set([{"at": "return items.length"}])
    s.go()
    answers(cases, s, "in a generic method", [("other == null", "false"), ("none == null", "true"), ("other ?? 0", "8"),
                                              ("items.length", "3"), ("items[0] + 1", "11"), ("items.seq().sum()", "60")])
    s.go()
    cases.same("exit code", s.code, 0)
    s.close()
    return cases.finish()


# ---------------------------------------------------------------- breakpoints (T-5.3)

LINES = """class Point {
public:
    i32 x = 1;

    // a comment
    ref string name() {
        return label;
    }

private:
    string label = "p";
}

i32 main(string[] args) {
    i32 sum = 0;
    Point p = new Point();
    for (i32 i = 1; i <= 6; i++) {
        sum += 1;
        sum += 2;
        sum += 3;
        sum += 4;
        sum += 5;
        sum += 6;
        sum += 7;
        sum += 8;
        sum += 9;
        if (i == 7) {
            sum += 10;
        } else {
            sum += 11;
        }
        switch (i) {
            case 1:
                sum += 12;
                break;
            default: sum += 13;
        }
    }
    print(sum.toString() +
        p.name());
    return 0;
}
"""


def breakpoints(check, crescc, folder):
    """A breakpoint that can never stop says so; conditions, counts and messages."""
    cases = Cases("breakpoints", "crescc dap")
    path = program(folder, "lines.cres", LINES)
    other = program(folder, "other.cres", "i32 main(string[] args) {\n    return 0;\n}\n")

    # which lines have a statement
    never = ["// a comment", "i32 x = 1;", "ref string name() {", "} else {", "case 1:", "p.name());", "class Point {", 9999]
    can = ["return label;", "i32 sum = 0;", "for (i32 i", "sum += 1;", "if (i == 7)", "sum += 11;", "switch (i)",
           "default: sum += 13;", "print(sum", "return 0;"]
    s = Session(check, crescc, path, [{"at": "i32 sum = 0;"}])
    answers_ = s.set([{"at": at} for at in never + can])
    cases.same("lines without and with a statement", [b["verified"] for b in answers_], [False] * len(never) + [True] * len(can))
    cases.same("the reason", {b.get("message") for b in answers_[:len(never)]}, {"No statement starts at this line"})
    got = s.set([{"at": 2}], path=other)
    cases.same("a file outside the program", (got[0]["verified"], got[0].get("message")),
               (False, "The file does not belong to the program"))
    bad = ["abc", "-1", "0", "> x", "=> 3", "%0", "3 4"]
    got = s.set([{"at": "sum += 1;", "hitCondition": h} for h in bad])
    cases.same("hit conditions that are none", [b["verified"] for b in got], [False] * len(bad))
    cases.holds("the reason names the forms", all("Invalid hit condition" in b.get("message", "") for b in got), got)
    s.set([])
    s.halt("breakpoint")
    cases.same("no stop at a rejected breakpoint", s.go(), None)
    s.close()

    # set before launch: answered as not verified, corrected by an event once the program is loaded
    s = Session(check, crescc, path, [{"at": "sum += 1;", "condition": "i == 3"}, {"at": "case 1:"}], early=True)
    cases.same("before launch", [b["verified"] for b in s.answers], [False, False])
    changed = [s.client.event("breakpoint")["body"] for _ in range(2)]
    cases.same("events after launch", [(c["reason"], c["breakpoint"]["id"], c["breakpoint"]["verified"]) for c in changed],
               [("changed", s.answers[0]["id"], True), ("changed", s.answers[1]["id"], False)])
    s.halt("breakpoint")
    cases.same("the early breakpoint stops", s.value("i"), "3")
    s.close()

    # hit conditions, one per line of the loop
    counts = [("sum += 1;", "3", [3]), ("sum += 2;", "== 3", [3]), ("sum += 3;", "> 4", [5, 6]), ("sum += 4;", ">=5", [5, 6]),
              ("sum += 5;", "< 3", [1, 2]), ("sum += 6;", "<= 2", [1, 2]), ("sum += 7;", "%2", [2, 4, 6]),
              ("sum += 8;", "% 3", [3, 6]), ("sum += 9;", " 6 ", [6])]
    s = Session(check, crescc, path, [{"at": at, "hitCondition": h} for at, h, _ in counts])
    stops = {at: [] for at, _, _ in counts}
    while (at := s.halt("breakpoint")) is not None:
        stops[at].append(int(s.value("i")))
        s.client.request("continue", {"threadId": s.thread})
    for at, h, want in counts:
        cases.same(f"hit condition {h}", stops[at], want)
    s.close()

    # several breakpoints on a line, conditions that are not bool, messages
    s = Session(check, crescc, path, [
        {"at": "sum += 1;", "condition": "i == 2"}, {"at": "sum += 1;", "condition": "i == 4"},
        {"at": "sum += 2;", "logMessage": 'a {"}"} b {$"<{i}>"} c {{i}} d {i} e } {'},
        {"at": "sum += 2;", "logMessage": "second {i * 2}", "condition": "i > 4"},
        {"at": "print(sum", "condition": "sum"}, {"at": "return 0;", "condition": "null"}])
    stops = []
    while (at := s.halt("breakpoint")) is not None:
        stops.append((at, s.value("i") if at == "sum += 1;" else ""))
        s.client.request("continue", {"threadId": s.thread})
    cases.same("two conditions on one line", stops, [("sum += 1;", "2"), ("sum += 1;", "4"), ("print(sum.toString() +", ""),
                                                     ("return 0;", "")])
    want = "".join(f"a }} b <{i}> c {{i}} d {i} e }} {{\n" + (f"second {i * 2}\n" if i > 4 else "") for i in range(1, 7))
    want += "Breakpoint condition: a condition must be bool, got i32\nBreakpoint condition: a condition must be bool, got null\n"
    cases.same("messages", s.client.output("console"), want)
    s.close()

    # setting the breakpoints of the file again: an unchanged one goes on counting
    third = {"at": "sum += 3;", "hitCondition": "3"}
    s = Session(check, crescc, path, [third, {"at": "sum += 1;", "condition": "i == 3"}])
    s.halt("breakpoint")
    first = s.answers[0]["id"]
    cases.same("the number of an unchanged breakpoint", s.set([{"at": "return 0;"}, third])[1]["id"], first)
    cases.same("it goes on counting", (s.go(), s.value("i")), ("sum += 3;", "3"))
    s.close()
    return cases.finish()


# ---------------------------------------------------------------- deep recursion (T-5.6)

DEEP = """class Deep {
public:
    static i64 down(i64 n) {
        if (n == 0) {
            return 0;
        }
        return down(n - 1) + 1;
    }
}

i32 main(string[] args) {
    print(Deep::down(11000).toString());
    return 0;
}
"""


def deep(check, crescc, folder):
    """Every frame of a deep recursion has its variables, and a message costs the same at every
    depth."""
    cases = Cases("deep recursion", "crescc dap")
    path = program(folder, "deep.cres", DEEP)
    s = Session(check, crescc, path, [{"at": "if (n == 0)", "logMessage": "{n}"}, {"at": 5}])
    client = s.client
    times = []
    while not any(e.get("event") == "stopped" for e in client.events):
        message = client._next()
        if message.get("event") == "output":
            times.append(time.monotonic())
        else:
            client.events.append(message)
    s.halt("breakpoint")
    cases.same("messages", len(times), 11001)
    if len(times) == 11001:
        # the quickest of several blocks: another program on the machine disturbs only some
        blocks = [times[i + 500] - times[i] for i in range(0, 11000, 500)]
        early, late = min(blocks[:6]), min(blocks[-6:])
        cases.holds("a message at depth 9000 takes as long as at the top", late < 10 * max(early, 0.005), (early, late))
    frames = client.frames(s.thread)
    cases.same("frames", len(frames), 11002)
    cases.same("numbers of the frames", len({f["id"] for f in frames}), len(frames))
    for index, want in ((0, "0"), (1, "1"), (9999, "9999"), (10000, "10000"), (11000, "11000")):
        cases.same(f"variables of frame {index}", {n: v["value"] for n, v in client.locals(frames[index]["id"]).items()}, {"n": want})
        cases.same(f"evaluation in frame {index}", client.evaluate(frames[index]["id"], "n + 1"), (True, str(int(want) + 1)))
    cases.same("the frame of main", (frames[11001]["name"], list(client.locals(frames[11001]["id"]))), ("main", ["args"]))
    answer = client.request("evaluate", {"expression": "n", "context": "repl"})
    cases.same("evaluation without a frame", answer.get("body", {}).get("result"), "0")
    s.close()
    return cases.finish()


# ---------------------------------------------------------------- the end (T-5.7)

def ending(check, crescc, folder):
    """After disconnect or terminate the adapter ends, although its input stays open."""
    cases = Cases("end", "crescc dap")
    path = program(folder, "end.cres", "i32 main(string[] args) {\n    print(\"a\");\n    return 4;\n}\n")
    cresi = crescc.with_name("cresi" + crescc.suffix)

    def ended(name, client):
        try:
            cases.same(name, client.process.wait(timeout=30 * check.TIME_SCALE), 0)
        except subprocess.TimeoutExpired:
            cases.same(name, "still running", 0)
            client.process.kill()

    for exe in (crescc, cresi):
        for command in ("disconnect", "terminate"):
            client = check.DapClient(exe)
            client.request("initialize", {"adapterID": "cres"})
            client.request(command)
            ended(f"{exe.stem}: {command} before launch", client)
            s = Session(check, exe, path, [{"at": 2}])
            s.halt("breakpoint")
            s.client.request(command)
            s.client.event("terminated")
            ended(f"{exe.stem}: {command} at a breakpoint", s.client)
            s = Session(check, exe, path)
            s.halt()
            cases.same("exit code of the program", s.code, 4)
            s.client.event("terminated")
            s.client.request(command)
            ended(f"{exe.stem}: {command} after the end of the program", s.client)
    return cases.finish()


GROUPS = {"steps": steps, "streams": streams, "values": values, "breakpoints": breakpoints, "deep": deep, "ending": ending}


def run(check, crescc, only=None):
    """All groups, or the ones named in only."""
    done = []
    for name, group in GROUPS.items():
        if only and name not in only:
            continue
        with tempfile.TemporaryDirectory(prefix="cres-dap-") as tmp:
            done.append(group(check, crescc, Path(tmp)))
    print("crescc dap: " + ", ".join(done))
