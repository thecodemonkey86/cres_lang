"""The pure functions of chapter 13 in the runtimes against the reference model, with random arguments (M70).

  python -X utf8 fr-model/library/compare.py --count 1000
      --count N          arguments for each function
      --first SEED       seed (default 0)
      --only TEXT        only functions whose name or rule contains TEXT
      --impls LIST       cresc, interp (cresi), debug, release (native); default: all four
      --errors N         program errors to check for each function, each in a run of its own (default 2)
      --keep DIR         keep the program and its input there
      --cresc EXE, --crescc EXE   other builds (crescc needs the environment of a C compiler for debug and release)
      --list             the functions and their rules

One program in Cres (written by `program`) reads a line per case, calls the function and writes the result; the model
computes the same line. An argument that ends in a program error (R-9.2) ends the program, so a few of those run alone
and must end with exit code 2 and the name of the error.

Exit code 0: no deviation, 1: deviations, 2: the tool could not run.
"""

import argparse
import collections
import os
import re
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.dirname(HERE))

from library import model, table  # noqa: E402

EXE = ".exe" if os.name == "nt" else ""
CHARSET_NUMBER = {c: str(i) for i, c in enumerate(model.CHARSETS)}

# kinds of arguments: how the program reads them from its line
READ = {"f64": "f64::parse({0})", "f32": "f32::parse({0})", "text": "Value::text({0})", "char": "Value::text({0})[0]",
        "bytes": "Hex::decode({0})", "units": "Value::units({0})", "flag": '({0} == "true")',
        "charset": "Value::charset({0})", "radix": "i32::parse({0})", "places": "i32::parse({0})",
        "ui64": "ui64::parse({0})", "words": "Value::words({0})", "sizes": "Value::sizes({0})"}
KINDS = {"letter": "char", "assigned": "char", "char": "char", "f64": "f64", "f32": "f32", "flag": "flag",
         "charset": "charset", "units": "units", "radix": "radix", "places": "places",
         "blob": "bytes", "utf8": "bytes", "utf16": "bytes", "charset_bytes": "bytes", "head": "bytes",
         "text_bytes": "bytes", "bom_bytes": "bytes", "words": "words", "sizes": "sizes", "write_sizes": "sizes"}
NUMBERS = {"small": "i64", "position": "i64", "exponent": "i64", "base": "i64", "seed": "ui64", "bound": "i64",
           "count": "i64", "span": "i64", "factor": "i64", "moment": "i64", "zone": "i32", "year": "i32", "calendar": "i32",
           "lines_first": "i64", "capacity": "i64", "length": "i64", "port": "i32"}
# results: how the program writes them
WRITE = {"int": "({0}).toString()", "f64": "({0}).toString()", "f32": "({0}).toString()", "bool": "({0}).toString()",
         "text": "Value::hex({0})", "bytes": "Hex::encode({0})", "units": "Value::unitsHex({0})",
         "texts": "Value::list({0})", "texts?": "Value::listOrNull({0})", "charset?": "Value::charsetText({0})",
         "text?": "Value::hexOrNull({0})", "int?": "({0})?.toString() ?? \"null\"", "f64?": "({0})?.toString() ?? \"null\"",
         "f32?": "({0})?.toString() ?? \"null\""}

HEAD = """// written by fr-model/library/compare.py
using cres.encoding.Base64;
using cres.encoding.Charset;
using cres.encoding.Charsets;
using cres.encoding.EncodingException;
using cres.encoding.Hex;
using cres.encoding.Utf16;
using cres.env.CommandLineParser;
using cres.env.CommandLineResult;
using cres.fmt.Fmt;
using cres.hash.Sha256;
using cres.io.BufferedReader;
using cres.io.BufferedWriter;
using cres.io.ByteReader;
using cres.io.BytesReader;
using cres.io.BytesWriter;
using cres.io.ByteWriter;
using cres.io.Console;
using cres.io.Path;
using cres.io.TextReader;
using cres.io.TextWriter;
using cres.json.Json;
using cres.json.JsonParseException;
using cres.math.Math;
using cres.net.IpAddress;
using cres.net.SocketAddress;
using cres.random.Random;
using cres.text.StringBuilder;
using cres.text.StringView;
using cres.text.Text;
using cres.time.DateTime;
using cres.time.Duration;
using cres.time.SystemTime;

// what arrives at the stream below a buffer
class Pieces {
public:
    string[] sizes = [];
}

class Sink {
    import ByteWriter;
private:
    shared Pieces pieces;
public:
    constructor(shared Pieces pieces) { this.pieces = pieces; }
    void writeBytes(Slice<byte> data) mut { pieces.sizes.push(data.length.toString()); }
    override void flush() mut { pieces.sizes.push("flush"); }
}

class Value {
public:
    static string text(string hex) { return string::fromUtf8(Hex::decode(hex)); }
    static string hex(string s) { return Hex::encode(s.bytes()); }

    static ui16[] units(string hex) {
        ui16[] out = [];
        for (i64 i = 0; i < hex.length; i += 4) { out.push(ui16::parse(hex.substring(i, i + 4), 16)); }
        return out;
    }

    static string unitsHex(Slice<ui16> units) {
        StringBuilder b = new StringBuilder();
        for (ui16 u : units) { b.append(Fmt::padLeft(u.toString(16), 4, '0')); }
        return b.toString();
    }

    static string list(Slice<string> parts) {
        StringBuilder b = new StringBuilder();
        for (string p : parts) { b.append("[" + Value::hex(p) + "]"); }
        return b.toString() + ".";
    }

    static string listOrNull(string[]? parts) { return parts == null ? "null" : Value::list(parts); }

    static string[] texts(Slice<StringView> parts) {
        string[] out = [];
        for (StringView p : parts) { out.push(p.toString()); }
        return out;
    }

    static string[]? pair((StringView, StringView)? p) {
        if (p == null) { return null; }
        return [p.0.toString(), p.1.toString()];
    }

    static string joined(Slice<char> cs) {
        StringBuilder b = new StringBuilder();
        for (char c : cs) { b.appendChar(c); }
        return b.toString();
    }

    static i32 order(string a, string b) { return a < b ? -1 : a > b ? 1 : a == b ? 0 : 2; }

    static string build(string s, char c, i64 n, f64 x) {
        StringBuilder b = new StringBuilder();
        b.append("gone");
        b.clear();
        b.append(s);
        b.appendChar(c);
        b.appendLine(s);
        b.appendInt(n);
        b.appendFloat(x);
        return b.length() == b.toString().length && b.isEmpty() == (b.length() == 0) ? b.toString() : "wrong length";
    }

    static string cut(string s, i64 n) {
        StringBuilder b = new StringBuilder();
        b.append(s);
        b.truncate(n);
        return b.toString();
    }

    static Charset charset(string n) {
        switch (n) {
            case "0": return Charset::Utf8;
            case "1": return Charset::Utf16Le;
            case "2": return Charset::Utf16Be;
            case "3": return Charset::Latin1;
            case "4": return Charset::Windows1252;
            default: return Charset::Ascii;
        }
    }

    static string charsetText(Charset? c) {
        if (c == null) { return "null"; }
        return cast<i32>(c).toString();
    }

    static string hexOrNull(string? s) { return s == null ? "null" : Value::hex(s); }

    static string[] words(string hex) {
        string[] out = [];
        if (hex == "") { return out; }
        for (string w : hex.split(",")) { out.push(Value::text(w.substring(1, w.length))); }
        return out;
    }

    static i64[] sizes(string text) {
        i64[] out = [];
        if (text == "") { return out; }
        for (string n : text.split(",")) { out.push(i64::parse(n)); }
        return out;
    }

    static string[] commandLine(string[] args) {
        CommandLineParser p = new CommandLineParser("tool", "a tool");
        p.addFlag("-v", "more output");
        p.addPositional("first");
        p.addFlag("--all", "everything");
        p.addPositional("second");
        CommandLineResult r = p.parse(args);
        if (r.helpRequested) { return [r.error == null ? "help" : "help with an error"]; }
        if (r.error != null) { return ["error"]; }
        string[] out = ["ok"];
        for (string a : r.positional) { out.push(a); }
        for (string f : ["-v", "--all"]) {
            if (r.isSet(f)) { out.push(f); }
        }
        return out;
    }

    static string flagName(string name) {
        CommandLineParser p = new CommandLineParser("tool", "a tool");
        p.addFlag(name, "help");
        return p.parse([name]).isSet(name) ? name : "not set";
    }

    static string[] randomNumbers(ui64 seed, i64 n) {
        Random r = new Random(seed);
        string[] out = [];
        for (i64 i = 0; i < n; i++) { out.push(r.nextUi64().toString()); }
        return out;
    }

    static string[] randomBelow(ui64 seed, i64 bound) {
        Random r = new Random(seed);
        string[] out = [];
        for (i64 i = 0; i < 5; i++) { out.push(r.nextInt(bound).toString()); }
        return out;
    }

    static string[] randomMixed(ui64 seed) {
        Random r = new Random(seed);
        string a = r.nextFloat().toString();
        string b = r.nextBool().toString();
        return [a, b, r.nextUi64().toString()];
    }

    static string[] randomShuffle(ui64 seed, i64 n) {
        string[] v = [];
        for (i64 i = 0; i < n; i++) { v.push(i.toString()); }
        Random r = new Random(seed);
        r.shuffle(mut v);
        return v;
    }

    static string hashParts(Slice<byte> data, string text, i64 n) {
        Sha256 h = new Sha256();
        for (i64 i = 0; i < n; i++) {
            h.update(data);
            h.updateText(text);
        }
        return h.finishHex();
    }

    static string[] dateTime(DateTime t) {
        return [t.toString(), t.dayOfWeek().toString(), t.dayOfYear().toString(), t.toSystemTime().epochNanos().toString()];
    }

    static string[] dateText(DateTime t) { return [t.toString(), t.toSystemTime().epochNanos().toString()]; }

    // one reading of a text reader: the text, null or the exception
    static string observed(mut TextReader r, bool all) {
        try {
            if (all) { return "=" + r.readAll(); }
            string? line = r.readLine();
            return line == null ? "null" : "=" + line;
        } catch (EncodingException e) {
            return "!EncodingException " + e.position.toString();
        } catch (FormatException e) {
            return "!FormatException";
        }
    }

    static string[] follow(own TextReader reader, i64 first) {
        TextReader r = reader;
        string[] out = [];
        for (i64 i = 0; i < first; i++) { out.push(Value::observed(mut r, false)); }
        for (i64 i = 0; i < 2; i++) { out.push(Value::observed(mut r, true)); }
        while (true) {
            string s = Value::observed(mut r, false);
            out.push(s);
            if (s == "null") { return out; }
        }
    }

    static byte[] writeText(Charset c, string text) {
        shared Kept kept = new Kept();
        {
            TextWriter w = TextWriter::of(new Keeper(kept), c);
            w.writeLine(text);
            w.write(text);
        }
        return copy(kept.data);
    }

    static byte[] filled(i64 n) {
        byte[] out = [];
        for (i64 i = 0; i < n; i++) { out.push(cast<byte>(cast<ui8>(7))); }
        return out;
    }

    static string[] bufferedWrites(i64 capacity, i64[] sizes) {
        shared Pieces pieces = new Pieces();
        {
            BufferedWriter w = new BufferedWriter(new Sink(pieces), capacity);
            byte[] data = Value::filled(64);
            for (i64 n : sizes) {
                if (n < 0) {
                    w.flush();
                } else {
                    w.writeBytes(data[0..n]);
                }
            }
        }
        return copy(pieces.sizes);
    }

    static string[] bufferedReads(i64 capacity, i64 length, i64[] sizes) {
        BufferedReader r = new BufferedReader(new BytesReader(Value::filled(length)), capacity);
        byte[] buf = Value::filled(64);
        string[] out = [];
        for (i64 n : sizes) { out.push(r.readInto(mut buf[0..n]).toString()); }
        return out;
    }

    static string[]? address(string text) {
        IpAddress? a = IpAddress::parse(text);
        if (a == null) { return null; }
        return [a.toString(), a.isV4() ? "v4" : "v6", a.isLoopback() ? "loop" : "-"];
    }

    static own IpAddress loopback() {
        own IpAddress? a = IpAddress::parse("::1");
        if (a == null) { fail("no address"); }
        return a;
    }
}

class Kept {
public:
    byte[] data = [];
}

class Keeper {
    import ByteWriter;
private:
    shared Kept kept;
public:
    constructor(shared Kept kept) { this.kept = kept; }
    void writeBytes(Slice<byte> data) mut {
        for (byte b : data) { kept.data.push(b); }
    }
}
"""

TAIL = """
i32 main(string[] args) {
    while (true) {
        string? line = Console::readLine();
        if (line == null) { return 0; }
        string[] a = line.split("\\t");
        try {
            print(Cases::run(i32::parse(a[0]), a));
        } catch (EncodingException e) {
            print("!EncodingException " + e.position.toString());
        } catch (JsonParseException e) {
            print("!JsonParseException " + e.line.toString() + ":" + e.column.toString());
        } catch (FormatException e) {
            print("!FormatException");
        } catch (ArgumentException e) {
            print("!ArgumentException");
        }
    }
}
"""


def reading(kind, text):
    name, _, _ = kind.partition(":")
    name = NUMBERS.get(name, name)
    if name in model.INTS:
        return f"{name}::parse({text})"
    return READ[KINDS.get(name, "text")].format(text)


def program(rows):
    """blocks of 40 functions, so that no function of the program grows too large for a C compiler"""
    out, blocks = [HEAD, "class Cases {\npublic:"], []
    for k in range(0, len(rows), 40):
        blocks.append(k)
        out.append(f"    static string run{k}(i32 n, string[] a) {{\n        switch (n) {{")
        for i, (name, _, kinds, result, cres, _) in enumerate(rows[k:k + 40], start=k):
            lets = []
            for j, kind in enumerate(kinds.split()):
                lets.append(f"var x{j} = {reading(kind, f'a[{j + 1}]')};")
                cres = cres.replace(f"${j}", f"x{j}")
            out.append(f"            case {i}: {{ {' '.join(lets)} return {WRITE[result].format(cres)}; }}  // {name}")
        out.append("            default: return \"?\";\n        }\n    }\n")
    out.append("    static string run(i32 n, string[] a) {")
    out += [f"        if (n < {k + 40}) {{ return Cases::run{k}(n, a); }}" for k in blocks]
    out.append("        return \"?\";\n    }\n}")
    return "\n".join(out) + TAIL


def written(v, kind):
    """an argument of this kind as the program reads it"""
    name = kind.partition(":")[0]
    if name == "charset":
        return CHARSET_NUMBER[v]
    if name == "words":
        return ",".join("-" + w.encode("utf-8").hex() for w in v)
    if name in ("sizes", "write_sizes"):
        return ",".join(map(str, v))
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        if v != v or v in (float("inf"), float("-inf")):
            return model.float_text("f64", v)
        r = repr(v)
        return r if "e" not in r or "." in r else r.replace("e", ".0e")
    if isinstance(v, bytes):
        return v.hex()
    if isinstance(v, list):
        return "".join(f"{u:04x}" for u in v)
    return v.encode("utf-8").hex()


def shown(result, v):
    """a result as the program writes it"""
    if v is None:
        return "null"
    kind = result.rstrip("?")
    if kind == "bool":
        return "true" if v else "false"
    if kind in ("f64", "f32"):
        return model.float_text(kind, v)
    if kind == "text":
        return v.encode("utf-8").hex()
    if kind == "bytes":
        return v.hex()
    if kind == "units":
        return "".join(f"{u:04x}" for u in v)
    if kind == "texts":
        return "".join(f"[{p.encode('utf-8').hex()}]" for p in v) + "."
    return CHARSET_NUMBER[v] if kind == "charset" else str(v)


Case = collections.namedtuple("Case", "row args line debug release")     # an expected line, or Failed


def cases(rows, count, first):
    out = []
    for i, r in enumerate(rows):
        draw = table.Draw(f"{first} {r[0]}")
        for _ in range(count):
            args = list(draw.args(r[2]))
            try:
                debug = release = shown(r[3], r[5](*args))
            except model.Thrown as e:
                debug = release = f"!{e.name}" + ("" if e.position is None else f" {e.position}")
            except model.Failed as e:
                debug, release = e, shown(r[3], e.release) if e.debug else e
            line = "\t".join([str(i)] + [written(a, kind) for a, kind in zip(args, r[2].split())])
            out.append(Case(r, args, line, debug, release))
    return out


def readable(t):
    """a line of output with its texts decoded"""
    try:
        return f"{t} ({bytes.fromhex(t).decode('utf-8')!r})" if re.fullmatch("([0-9a-f]{2})+", t) else t
    except UnicodeDecodeError:
        return t


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--count", type=int, default=1000)
    ap.add_argument("--first", type=int, default=0)
    ap.add_argument("--only", default="")
    ap.add_argument("--impls", default="cresc,interp,debug,release")
    ap.add_argument("--errors", type=int, default=2)
    ap.add_argument("--keep")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--cresc", default=os.path.join(ROOT, "cresc", "target", "debug", "cresc" + EXE))
    ap.add_argument("--crescc", default=os.path.join(ROOT, "cres-compiler", "build", "crescc" + EXE))
    o = ap.parse_args()
    rows = [r for r in table.ROWS if o.only in r[0] or o.only in r[1]]
    if o.list or not rows:
        for r in rows:
            print(f"{r[1]:<28} {r[0]}")
        return 0 if rows else 2
    work = o.keep or tempfile.mkdtemp(prefix="library")
    os.makedirs(work, exist_ok=True)
    path = os.path.join(work, "functions.cres")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(program(rows))
    todo = cases(rows, o.count, o.first)
    print(f"{len(rows)} functions, {len(todo)} cases", flush=True)
    env = dict(os.environ, CRES_HOME=os.environ.get("CRES_HOME", ROOT))
    bad = 0
    for impl in o.impls.split(","):
        start, release = time.time(), impl == "release"
        if impl == "cresc":
            command = [o.cresc, "run", path]
        elif impl == "interp":
            command = [o.crescc, "run", "--interp", path]
        else:
            exe = os.path.join(work, impl + EXE)
            r = subprocess.run([o.crescc, "build"] + ["--release"] * release + ["-o", exe, path], capture_output=True,
                               text=True, encoding="utf-8", errors="replace", env=env)
            if r.returncode:
                print(f"{impl}: the program does not build\n{(r.stdout + r.stderr)[:3000]}")
                return 2
            command = [exe]
        plain = [c for c in todo if isinstance(c.release if release else c.debug, str)]
        failing = [c for c in todo if not isinstance(c.release if release else c.debug, str)]
        text = "".join(c.line + "\n" for c in plain)
        with open(os.path.join(work, "input.txt"), "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        r = subprocess.run(command, input=text.encode("utf-8"), capture_output=True, env=env)
        lines = r.stdout.decode("utf-8", "replace").replace("\r\n", "\n").split("\n")[:-1]
        if r.returncode == 1 and b"Error [" in r.stdout + r.stderr:
            print(f"{impl}: the program is rejected\n{(r.stdout + r.stderr).decode('utf-8', 'replace')[:3000]}")
            return 2
        if r.returncode or len(lines) != len(plain):
            at = plain[len(lines)] if len(lines) < len(plain) else None
            print(f"{impl}: exit code {r.returncode} after {len(lines)} of {len(plain)} cases"
                  + (f", at {at.row[0]} {at.args!r}" if at else ""))
            print(r.stderr.decode("utf-8", "replace")[:1500] or r.stdout.decode("utf-8", "replace")[-1500:])
            bad += 1
        wrong = collections.defaultdict(list)
        for c, got in zip(plain, lines):
            want = c.release if release else c.debug
            if got != want:
                wrong[c.row[0]].append((c, want, got))
        alone = collections.Counter()
        for c in failing:
            if alone[c.row[0]] >= o.errors:
                continue
            alone[c.row[0]] += 1
            e = c.release if release else c.debug
            r = subprocess.run(command, input=(c.line + "\n").encode("utf-8"), capture_output=True, env=env)
            err = r.stderr.decode("utf-8", "replace")
            if r.returncode != 2 or e.name not in err:
                wrong[c.row[0]].append((c, f"program error {e.name}", f"exit code {r.returncode}, "
                                        + (readable(r.stdout.decode('utf-8', 'replace').strip()) or err.strip()[:200])))
        for name, found in wrong.items():
            print(f"{impl}: {name} ({found[0][0].row[1]}): {len(found)} deviations")
            for c, want, got in sorted(found, key=lambda f: len(f[0].line))[:4]:
                print(f"    {c.args!r}\n      model   {readable(want)}\n      runtime {readable(got)}")
        bad += len(wrong)
        print(f"{impl}: {len(plain)} results and {sum(alone.values())} program errors compared, {len(wrong)} functions "
              f"with deviations, {time.time() - start:.0f} s", flush=True)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
