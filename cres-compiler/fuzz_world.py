"""Profile `world` of fuzz_lang.py (M60, part 2): random programs that work with files and
directories in the current working directory.

    python cres-compiler/fuzz_lang.py --profile world [options of fuzz_lang.py]
    python cres-compiler/fuzz_world.py --show SEED

fuzz_lang.py runs every program in an empty directory of its own and appends the file tree after
the run (paths, sizes, the start of every file) to the compared output (WORLD_PROFILES). The
generator keeps a model of the files and directories, so that an operation that should succeed
finds its parent directory and its source; operations that must fail (a missing file, a missing
or non-empty directory) stand in a try with `catch (IOException e)` and print only that they
failed, never the message of the operating system. Paths are relative and use `/`; some names
contain non-ASCII letters. Nothing prints a time.

M61: op_stream works with the same files through the byte streams of section 33 (FileWriter,
FileReader with seek, BufferedReader/BufferedWriter with small buffers, TextReader::of,
TextWriter::of, copyTo into a file, a SaveFile or memory). What it prints are counts, positions
and sums of bytes, never text cut in the middle of a character.
"""

import collections
import random
import sys

NAMES = ["a.txt", "b.dat", "neu.txt", "x", "daten.csv", "ä.txt", "über", "z.log", "c d.txt", "readme"]
DIRS = ["d", "sub", "baum", "ö", "tmp", "k"]
TEXTS = ["Hallo", "", "eins\nzwei\n", "a\r\nb", "ü€𝄞", "x" * 40, "line 1\nline 2\nline 3", "\n\n", "tab\tend",
         "1,2,3\n4,5,6\n"]


ESC = """class Esc {
public:
    static string show(string s) {
        return "<" + s.replace("\\r", "\\\\r").replace("\\n", "\\\\n").replace("\\t", "\\\\t") + ">";
    }
}"""


STREAMS = """class Streams2 {
public:
    static byte[] zeros(i64 n) {
        byte[] b = [];
        for (i64 i = 0; i < n; i++) {
            b.push(cast<byte>(cast<ui8>(0)));
        }
        return b;
    }
    static i64 sum(Slice<byte> data) {
        i64 s = 0;
        for (i64 i = 0; i < data.length; i++) {
            s = (s * 31 + cast<ui8>(data[i])) % 1000003;
        }
        return s;
    }
}"""


def lit(s):
    out = []
    for ch in s:
        if ch == "\\":
            out.append("\\\\")
        elif ch == '"':
            out.append('\\"')
        elif ch == "\n":
            out.append("\\n")
        elif ch == "\r":
            out.append("\\r")
        elif ch == "\t":
            out.append("\\t")
        else:
            out.append(ch)
    return '"' + "".join(out) + '"'


class Gen:
    def __init__(self, seed):
        self.rng = random.Random(seed * 104729 + 61)
        self.used = collections.Counter()
        self.files = {}          # path -> content
        self.dirs = set()        # directories (without "")
        self.lines = []
        self.n = 0

    def r(self, a, b):
        return self.rng.randint(a, b)

    def chance(self, p):
        return self.rng.random() < p

    def emit(self, line):
        self.lines.append("    " + line)

    def label(self):
        self.n += 1
        return f"o{self.n}"

    # ------------------------------------------------------------ model

    def parents_ok(self, path):
        parts = path.split("/")[:-1]
        cur = ""
        for p in parts:
            cur = p if not cur else cur + "/" + p
            if cur not in self.dirs:
                return False
        return True

    def free(self, path):
        return path not in self.files and path not in self.dirs and \
            not any(f.startswith(path + "/") for f in list(self.files) + list(self.dirs))

    def some_dir(self, allow_root=True):
        ds = sorted(self.dirs)
        if allow_root:
            ds = [""] + ds
        return self.rng.choice(ds) if ds else ""

    def new_path(self):
        d = self.some_dir()
        for _ in range(10):
            name = self.rng.choice(NAMES)
            p = name if not d else d + "/" + name
            if p not in self.dirs and not any(x.startswith(p + "/") for x in self.files):
                return p
        return None

    def existing(self):
        return self.rng.choice(sorted(self.files)) if self.files else None

    def missing(self):
        for _ in range(10):
            p = self.rng.choice(["fehlt.txt", "nix/da.txt", "q.bin", "d/fehlt"])
            if p not in self.files and p not in self.dirs:
                return p
        return "nie/da"

    def children(self, d):
        pre = d + "/" if d else ""
        names = set()
        for p in list(self.files) + list(self.dirs):
            if p.startswith(pre) and p != d:
                rest = p[len(pre):]
                names.add(rest.split("/")[0])
        return sorted(names)

    # ------------------------------------------------------------ operations

    def op_write(self):
        p = self.new_path()
        if p is None:
            return
        t = self.rng.choice(TEXTS)
        self.emit(f"File::writeText({lit(p)}, {lit(t)});")
        self.files[p] = t
        self.used["writeText"] += 1

    def op_append(self):
        p = self.existing() if self.files and self.chance(0.7) else self.new_path()
        if p is None:
            return
        t = self.rng.choice(TEXTS)
        self.emit(f"File::appendText({lit(p)}, {lit(t)});")
        self.files[p] = self.files.get(p, "") + t
        self.used["appendText"] += 1

    def op_read(self):
        p = self.existing()
        if p is None:
            return self.op_fail()
        how = self.r(0, 3)
        if how == 0:
            self.emit(f'print("r " + Esc::show(File::readText({lit(p)})));')
        elif how == 1:
            self.emit("{")
            self.emit(f"    File f = File::open({lit(p)});")
            self.emit('    print("o " + f.readAllText().length.toString());')
            self.emit("}")
        elif how == 2:
            self.emit(f'print("b " + File::readBytes({lit(p)}).length.toString());')
        else:
            self.emit("{")
            self.emit(f"    TextReader tr = File::openTextReader({lit(p)});")
            self.emit("    i64 count = 0;")
            self.emit('    string last = "";')
            self.emit("    string? line = tr.readLine();")
            self.emit("    while (line != null) { count++; last = line; line = tr.readLine(); }")
            self.emit('    print("lines " + count.toString() + " " + Esc::show(last));')
            self.emit("}")
            self.used["TextReader"] += 1
        self.used["read"] += 1

    def op_size(self):
        p = self.existing()
        if p is None:
            return
        self.emit(f'print("size " + File::size({lit(p)}).toString());')
        self.used["size"] += 1

    def op_copy(self):
        a = self.existing()
        b = self.new_path()
        if a is None or b is None or a == b:
            return
        self.emit(f'print("copy " + File::copyFile({lit(a)}, {lit(b)}).toString());')
        self.files[b] = self.files[a]
        self.used["copyFile"] += 1

    def op_move(self):
        a = self.existing()
        b = self.new_path()
        if a is None or b is None or a == b:
            return
        self.emit(f"File::moveFile({lit(a)}, {lit(b)});")
        self.files[b] = self.files.pop(a)
        self.used["moveFile"] += 1

    def op_delete(self):
        p = self.existing()
        if p is None:
            return
        self.emit(f"File::delete({lit(p)});")
        del self.files[p]
        self.used["delete"] += 1

    def op_exists(self):
        p = self.rng.choice(sorted(self.files) + sorted(self.dirs) + [self.missing()])
        self.emit(f'print("e " + File::exists({lit(p)}).toString() + " " + Dir::exists({lit(p)}).toString());')
        self.used["exists"] += 1

    def op_mkdir(self):
        base = self.some_dir()
        depth = self.r(1, 2)
        p = base
        for _ in range(depth):
            name = self.rng.choice(DIRS)
            p = name if not p else p + "/" + name
        if p in self.files or any(f == q for f in self.files for q in self.prefixes(p)):
            return
        if self.chance(0.4):
            if not self.parents_ok(p):
                return
            self.emit(f'print("new " + Dir::createNew({lit(p)}).toString());')
            self.used["createNew"] += 1
        else:
            self.emit(f"Dir::create({lit(p)});")
            self.used["create"] += 1
        for q in self.prefixes(p):
            self.dirs.add(q)

    @staticmethod
    def prefixes(p):
        parts = p.split("/")
        return ["/".join(parts[:k]) for k in range(1, len(parts) + 1)]

    def op_list(self):
        d = self.some_dir()
        arg = d if d else "."
        if self.chance(0.5):
            self.emit(f'print("ls " + string::join(",", Dir::list({lit(arg)})));')
            self.used["list"] += 1
        else:
            self.emit("{")
            self.emit('    string s = "";')
            self.emit(f"    for (DirEntry e : Dir::entries({lit(arg)})) {{")
            self.emit('        s += " " + e.name + (e.kind == FileType::Directory ? "/" : "");')
            self.emit("    }")
            self.emit('    print("entries" + s);')
            self.emit("}")
            self.used["entries"] += 1

    def op_rmdir(self):
        if not self.dirs:
            return
        d = self.rng.choice(sorted(self.dirs))
        if not self.children(d):
            self.emit(f"Dir::remove({lit(d)});")
            self.dirs.discard(d)
            self.used["remove"] += 1
        else:
            self.emit(f"Dir::removeAll({lit(d)});")
            for p in list(self.files):
                if p.startswith(d + "/"):
                    del self.files[p]
            for p in list(self.dirs):
                if p == d or p.startswith(d + "/"):
                    self.dirs.discard(p)
            self.used["removeAll"] += 1

    def op_save(self):
        p = self.new_path()
        if p is None:
            return
        t1, t2 = self.rng.choice(TEXTS), self.rng.choice(TEXTS)
        commit = self.chance(0.7)
        self.emit("{")
        self.emit(f"    SaveFile sf = SaveFile::open({lit(p)});")
        self.emit(f"    sf.writeText({lit(t1)});")
        self.emit(f"    sf.writeText({lit(t2)});")
        self.emit("    sf.commit();" if commit else "    sf.cancel();")
        self.emit("}")
        if commit:
            self.files[p] = t1 + t2
        self.used["SaveFile " + ("commit" if commit else "cancel")] += 1

    def pieces(self, t):
        """The UTF-8 bytes of t as Cres expressions of slices, cut at random byte positions."""
        data = t.encode("utf-8")
        cuts = sorted({self.r(0, len(data)) for _ in range(self.r(0, 3))} | {0, len(data)})
        return [f"data[{a}..{b}]" for a, b in zip(cuts, cuts[1:])] or ["data[0..0]"]

    def op_stream(self):
        kind = self.r(0, 6)
        if kind <= 1:
            # write or append through a FileWriter, perhaps behind a small buffer
            append = kind == 1 and self.files and self.chance(0.7)
            p = self.existing() if append else self.new_path()
            if p is None:
                return
            t = self.rng.choice(TEXTS)
            open_ = f"File::{'openAppender' if append else 'openWriter'}({lit(p)})"
            self.emit("{")
            self.emit(f"    byte[] data = {lit(t)}.bytes();")
            if self.chance(0.5):
                self.emit(f"    BufferedWriter w = new BufferedWriter({open_}, {self.r(1, 9)});")
            else:
                self.emit(f"    FileWriter w = {open_};")
            for piece in self.pieces(t):
                self.emit(f"    w.writeBytes({piece});")
            if self.chance(0.4):
                self.emit("    w.flush();")
                self.emit(f'    print("fl " + File::size({lit(p)}).toString());')
            self.emit("}")
            self.files[p] = (self.files.get(p, "") if append else "") + t
            self.used["FileWriter append" if append else "FileWriter"] += 1
        elif kind == 2:
            # text through TextWriter::of
            p = self.new_path()
            if p is None:
                return
            ts = [self.rng.choice(TEXTS) for _ in range(self.r(1, 3))]
            self.emit("{")
            self.emit(f"    TextWriter w = TextWriter::of(File::openWriter({lit(p)}));")
            out = ""
            for t in ts:
                if self.chance(0.5):
                    self.emit(f"    w.writeLine({lit(t)});")
                    out += t + "\n"
                else:
                    self.emit(f"    w.write({lit(t)});")
                    out += t
            self.emit("}")
            self.files[p] = out
            self.used["TextWriter"] += 1
        elif kind == 3:
            # read through a FileReader: pieces, a seek, the rest
            p = self.existing()
            if p is None:
                return self.op_fail()
            size = len(self.files[p].encode("utf-8"))
            self.emit("{")
            self.emit(f"    FileReader r = File::openReader({lit(p)});")
            self.emit(f"    byte[] buf = Streams2::zeros({self.r(1, 12)});")
            self.emit("    i64 n = r.readInto(mut buf[0..]);")
            self.emit('    print("fr " + n.toString() + " " + Streams2::sum(buf[0..n]).toString() + " " + r.position().toString() + "/" + r.size().toString());')
            pos = self.r(0, size + 1)
            self.emit("    try {")
            self.emit(f"        r.seek({pos});")
            self.emit('        byte[] rest = r.readToEnd();')
            self.emit('        print("fs " + rest.length.toString() + " " + Streams2::sum(rest[0..]).toString() + " " + r.position().toString());')
            self.emit("    } catch (ArgumentException e) {")
            self.emit('        print("fs arg");')
            self.emit("    }")
            self.emit(f'    print("fk " + r.skip({self.r(0, 5)}).toString() + " " + (r.readByte() == null).toString());')
            self.emit("}")
            self.used["FileReader"] += 1
        elif kind == 4:
            # copyTo into a file, a SaveFile or memory
            a = self.existing()
            b = self.new_path()
            if a is None or b is None or a == b:
                return
            src = f"File::openReader({lit(a)})"
            if self.chance(0.5):
                src = f"new BufferedReader({src}, {self.r(1, 7)})"
                self.emit("{")
                self.emit(f"    BufferedReader r = {src};")
            else:
                self.emit("{")
                self.emit(f"    FileReader r = {src};")
            target = self.r(0, 2)
            if target == 0:
                self.emit(f"    FileWriter w = File::openWriter({lit(b)});")
                self.emit('    print("cp " + r.copyTo(mut w).toString());')
                self.files[b] = self.files[a]
            elif target == 1:
                commit = self.chance(0.7)
                self.emit(f"    SaveFile w = SaveFile::open({lit(b)});")
                self.emit('    print("cs " + r.copyTo(mut w).toString());')
                self.emit("    w.commit();" if commit else "    w.cancel();")
                if commit:
                    self.files[b] = self.files[a]
            else:
                self.emit("    BytesWriter w = new BytesWriter();")
                self.emit('    print("cm " + r.copyTo(mut w).toString() + " " + Streams2::sum(w.take()[0..]).toString());')
            self.emit("}")
            self.used["copyTo " + ("file", "SaveFile", "memory")[target]] += 1
        elif kind == 5:
            # lines over a stream against the built-in reader
            p = self.existing()
            if p is None:
                return self.op_fail()
            self.emit("{")
            self.emit(f"    TextReader tr = TextReader::of(new BufferedReader(File::openReader({lit(p)}), {self.r(1, 9)}));")
            self.emit("    i64 count = 0;")
            self.emit('    string last = "";')
            self.emit("    string? line = tr.readLine();")
            if self.chance(0.3):
                self.emit('    print("sl rest " + Esc::show(tr.readAll()));')
            self.emit("    while (line != null) { count++; last = line; line = tr.readLine(); }")
            self.emit('    print("sl " + count.toString() + " " + Esc::show(last));')
            self.emit("}")
            self.used["TextReader::of"] += 1
        else:
            m = self.missing()
            lab = self.label()
            call = self.rng.choice([f"FileReader r = File::openReader({lit(m)});",
                                    f"FileWriter w = File::openWriter({lit(m + '/x')});",
                                    f"FileWriter w = File::openAppender({lit(m + '/x')});"])
            self.emit("try {")
            self.emit("    " + call)
            self.emit(f'    print("{lab} no exception");')
            self.emit("} catch (IOException e) {")
            self.emit(f'    print("{lab} io");')
            self.emit("}")
            self.used["failing stream"] += 1

    def op_bytes(self):
        a = self.existing()
        b = self.new_path()
        if a is None or b is None or a == b:
            return
        self.emit(f"File::writeBytes({lit(b)}, File::readBytes({lit(a)}));")
        self.files[b] = self.files[a]
        self.used["writeBytes"] += 1

    def op_path(self):
        p = self.rng.choice(sorted(self.files) + ["a/b/../c.txt", "./x//y.tar.gz", "ö/ä.d/", "..", "a\\b.c"])
        f = self.rng.choice(["fileName", "extension", "parent", "stem", "toString"])
        if self.chance(0.3):
            self.emit(f'print("p " + Path::join({lit(p)}, {lit(self.rng.choice(NAMES))}));')
        else:
            if f == "toString":
                self.emit(f'print("p path " + new Path({lit(p)}).toString());')
            else:
                self.emit(f'print("p {f} " + Path::{f}({lit(p)}));')
        self.used["Path"] += 1

    def op_fail(self):
        """An operation that must fail with IOException."""
        m = self.missing()
        kind = self.r(0, 7)
        calls = [f"discard File::readText({lit(m)});", f"File::delete({lit(m)});",
                 f"discard File::size({lit(m)});", f"File::moveFile({lit(m)}, \"ziel.txt\");",
                 f"Dir::removeAll({lit(m)});", f"discard Dir::entries({lit(m)});",
                 f"discard File::copyFile({lit(m)}, \"ziel2.txt\");", None]
        call = calls[kind]
        if call is None:
            full = [d for d in sorted(self.dirs) if self.children(d)]
            if not full:
                return
            call = f"Dir::remove({lit(self.rng.choice(full))});"
        lab = self.label()
        self.emit("try {")
        self.emit("    " + call)
        self.emit(f'    print("{lab} no exception");')
        self.emit("} catch (IOException e) {")
        self.emit(f'    print("{lab} io");')
        self.emit("}")
        self.used["failing"] += 1

    OPS = [("op_write", 6), ("op_append", 3), ("op_read", 4), ("op_size", 2), ("op_copy", 2), ("op_move", 2),
           ("op_delete", 2), ("op_exists", 2), ("op_mkdir", 3), ("op_list", 2), ("op_rmdir", 1), ("op_save", 1),
           ("op_bytes", 1), ("op_path", 2), ("op_fail", 2), ("op_stream", 6)]

    def program(self):
        names = [n for n, _ in self.OPS]
        weights = [w for _, w in self.OPS]
        loop = self.chance(0.25)
        for _ in range(self.r(4, 18)):
            getattr(self, self.rng.choices(names, weights)[0])()
        body = list(self.lines)
        if loop:
            # the same sequence twice through a method: the second round sees the first's files
            k = self.r(2, 3)
            body = ["    for (i64 round = 0; round < %d; round++) {" % k,
                    '        print("round " + round.toString());',
                    "        try {",
                    "            Steps::run();",
                    "        } catch (IOException e) {",
                    '            print("round io");',
                    "        }",
                    "    }"]
            self.used["rounds"] += 1
        out = ["using cres.io.File;", "using cres.io.Dir;", "using cres.io.DirEntry;", "using cres.io.FileType;",
               "using cres.io.Path;", "using cres.io.SaveFile;", "using cres.io.TextReader;",
               "using cres.io.TextWriter;", "using cres.io.FileReader;", "using cres.io.FileWriter;",
               "using cres.io.BufferedReader;", "using cres.io.BufferedWriter;", "using cres.io.BytesWriter;",
               "using cres.core.ArgumentException;", "",
               ESC, "", STREAMS, ""]
        if loop:
            out.append("class Steps {\npublic:\n    static void run() {")
            out += ["    " + ln for ln in self.lines]
            out.append("    }\n}\n")
        out.append("i32 main(string[] args) {")
        out += body
        out.append('    print("end");')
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
