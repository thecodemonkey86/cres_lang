"""Reference model of the pure functions of chapter 13, second part (M70): paths, the command line, random numbers, JSON,
SHA-256, durations and calendar time, text readers and buffers over streams in memory, addresses of the network.

Written from the text of the rules only, like `model.py`, whose values and errors it uses. A function whose result is not
one of these values gives a list of texts, one for each thing that a program can observe.

Left out, with the reason:

  what depends on the system: files, directories, processes, sockets, the clocks, the local time zone
  the wording of `message` (V-13.12)
"""

import hashlib
import os
import re
from fractions import Fraction

from library import model as m

WINDOWS = os.name == "nt"


# --- paths as text (R-13.20) -------------------------------------------------------------------------------------------

def is_sep(c):
    return c in "/\\"


def last_sep(p):
    return max(p.rfind("/"), p.rfind("\\"))


def path_join(a, b):
    """every separator of the result is `/` (F-130)"""
    return (a + b if a == "" or is_sep(a[-1]) else a + "/" + b).replace("\\", "/")


def path_file_name(p):
    return p[last_sep(p) + 1:]


def path_extension(p):
    name = path_file_name(p)
    dot = name.rfind(".")
    return name[dot + 1:] if dot > 0 else ""


def root_length(p):
    """the length of the root with its separator: `/`, `C:/`, `//server/share/` and `//server/share`; 0 without one"""
    unc = re.match(r"[/\\]{2}[^/\\]+[/\\][^/\\]+(?:[/\\]|$)", p)
    if unc:
        return unc.end()
    if re.match(r"[A-Za-z]:[/\\]", p):
        return 3
    return 1 if p and is_sep(p[0]) else 0


def path_parent(p):
    i, root = last_sep(p), root_length(p)
    return ("" if i < 0 else p[:max(i, root)]).replace("\\", "/")


def split_root(p, windows):
    """the root of a path as `toString` writes it, and the rest; the roots follow the rules of the platform"""
    p = p.replace("\\", "/")
    if windows:
        unc = re.match(r"//([^/]+)/([^/]+)(/|$)", p)
        if unc:
            return f"//{unc[1]}/{unc[2]}/", p[unc.end():]
        drive = re.match(r"[A-Za-z]:/?", p)
        if drive:                         # `C:a` is relative to the directory of this drive
            return drive[0], p[drive.end():]
    return ("/", p[1:]) if p.startswith("/") else ("", p)


def path_parts(p, windows):
    root, rest = split_root(p, windows)
    parts = []
    for name in rest.split("/"):
        if name in ("", "."):
            continue
        if name == ".." and parts and parts[-1] != "..":
            parts.pop()
        elif name != ".." or not root.endswith("/"):
            parts.append(name)
    return root, parts


def path_text(p, windows=WINDOWS):
    root, parts = path_parts(p, windows)
    return root + "/".join(parts) or "."


def path_relative(p, base, windows=WINDOWS):
    """the remaining components below `base`, `.` for the same path, None outside of it or with another root"""
    (ra, a), (rb, b) = path_parts(p, windows), path_parts(base, windows)
    if re.match("[A-Za-z]:", ra):         # the letter of a drive is compared without case
        ra = ra.upper()
    if re.match("[A-Za-z]:", rb):
        rb = rb.upper()
    if ra != rb or a[:len(b)] != b or ".." in a[len(b):]:
        return None
    return "/".join(a[len(b):]) or "."


# --- the command line (R-13.22) ----------------------------------------------------------------------------------------

def command_line(flags, positionals, args):
    """`parse` of a parser with these flags and required arguments: what the result holds"""
    words = args[:args.index("--")] if "--" in args else args
    if "-h" in words or "--help" in words:
        return ["help"]
    values, seen, plain = [], set(), False
    for a in args:
        if plain or not a.startswith("-") or a == "-":
            values.append(a)
        elif a == "--":
            plain = True
        elif a in flags:
            seen.add(a)
        else:
            return ["error"]
    if len(values) != len(positionals):
        return ["error"]
    return ["ok", *values, *(f for f in flags if f in seen)]


def flag_name(n):
    """`addFlag`: the name begins with `-` and has at least one more character; the names of the help are taken"""
    if not n.startswith("-") or len(n) < 2 or n in ("--", "-h", "--help"):
        raise m.Thrown("ArgumentException")
    return n


# --- random numbers (R-13.23 to R-13.25) --------------------------------------------------------------------------------

M64 = 2**64 - 1


def rotl(x, k):
    return (x << k | x >> (64 - k)) & M64


class Random:
    def __init__(self, seed):
        z, self.s = seed, []
        for _ in range(4):
            z = (z + 0x9E3779B97F4A7C15) & M64
            w = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9 & M64
            w = (w ^ (w >> 27)) * 0x94D049BB133111EB & M64
            self.s.append(w ^ (w >> 31))

    def next(self):
        s = self.s
        result = rotl(s[1] * 5 & M64, 7) * 9 & M64
        t = s[1] << 17 & M64
        s[2] ^= s[0]
        s[3] ^= s[1]
        s[1] ^= s[2]
        s[0] ^= s[3]
        s[2] ^= t
        s[3] = rotl(s[3], 45)
        return result

    def below(self, bound):
        if bound <= 0:
            raise m.Failed("FailError")
        threshold = (M64 % bound + 1) % bound
        while True:
            x = self.next()
            if x >= threshold:
                return x % bound


def random_numbers(seed, n):
    r = Random(seed)
    return [str(r.next()) for _ in range(n)]


def random_below(seed, bound):
    r = Random(seed)
    return [str(r.below(bound)) for _ in range(5)]


def random_mixed(seed):
    """a float, a bool and a number, in this order from one generator"""
    r = Random(seed)
    x = float(Fraction(r.next() >> 11, 2**53))
    return [m.float_text("f64", x), "true" if r.next() >> 63 else "false", str(r.next())]


def random_shuffle(seed, n):
    r, v = Random(seed), list(range(n))
    for i in range(n - 1, 0, -1):
        j = r.below(i + 1)
        v[i], v[j] = v[j], v[i]
    return [str(x) for x in v]


# --- JSON (R-13.34 to R-13.36) ------------------------------------------------------------------------------------------

DEPTH = 128


class JsonText:
    """reads one value; an error is at the first character with which the text cannot become a valid one any more"""

    def __init__(self, text):
        self.t, self.i = text, 0

    def error(self, at):
        """line and column of the position `at`: CR, LF and CRLF each end a line"""
        line, column, before = 1, 1, self.t[:at]
        for i, c in enumerate(before):
            if c == "\n" and i and before[i - 1] == "\r":
                continue
            if c in "\r\n":
                line, column = line + 1, 1
            else:
                column += 1
        raise m.Thrown("JsonParseException", f"{line}:{column}")

    def peek(self):
        return self.t[self.i] if self.i < len(self.t) else ""

    def space(self):
        while self.peek() and self.peek() in " \t\r\n":
            self.i += 1

    def expect(self, c):
        if self.peek() != c:
            self.error(self.i)
        self.i += 1

    def value(self, depth=0):
        self.space()
        c = self.peek()
        if c == "{":
            return self.object(depth)
        if c == "[":
            return self.array(depth)
        if c == '"':
            return self.string()
        if c and c in "-0123456789":
            return self.number()
        for word, v in (("null", None), ("true", True), ("false", False)):
            if c and word[0] == c:
                for w in word:
                    self.expect(w)
                return v
        self.error(self.i)

    def digits(self):
        if not self.peek() or self.peek() not in "0123456789":
            self.error(self.i)
        while self.peek() and self.peek() in "0123456789":
            self.i += 1

    def number(self):
        start = self.i
        if self.peek() == "-":
            self.i += 1
        if self.peek() == "0":
            self.i += 1
        else:
            self.digits()
        if self.peek() == ".":
            self.i += 1
            self.digits()
        if self.peek() and self.peek() in "eE":
            self.i += 1
            if self.peek() and self.peek() in "+-":
                self.i += 1
            self.digits()
        return ("number", self.t[start:self.i])

    def unit(self):
        """four hexadecimal digits"""
        v = 0
        for _ in range(4):
            c = self.peek()
            if not c or c not in "0123456789abcdefABCDEF":
                self.error(self.i)
            v, self.i = v * 16 + int(c, 16), self.i + 1
        return v

    def string(self):
        self.expect('"')
        out = []
        while True:
            c = self.peek()
            if not c or ord(c) < 0x20:
                self.error(self.i)
            self.i += 1
            if c == '"':
                return "".join(out)
            if c != "\\":
                out.append(c)
                continue
            e = self.peek()
            if e and e in '"\\/bfnrt':
                out.append(dict(zip('"\\/bfnrt', '"\\/\b\f\n\r\t'))[e])
                self.i += 1
                continue
            self.expect("u")
            at = self.i
            u = self.unit()
            if 0xDC00 <= u <= 0xDFFF:     # no surrogate before it: the digits are the error
                self.error(at)
            if 0xD800 <= u <= 0xDBFF:
                self.expect("\\")
                self.expect("u")
                at = self.i
                low = self.unit()
                if not 0xDC00 <= low <= 0xDFFF:
                    self.error(at)
                u = 0x10000 + (u - 0xD800) * 0x400 + (low - 0xDC00)
            out.append(chr(u))

    def open(self, depth):
        if depth == DEPTH:
            self.error(self.i)
        self.i += 1
        self.space()

    def array(self, depth):
        self.open(depth)
        out = []
        if self.peek() == "]":
            self.i += 1
            return out
        while True:
            out.append(self.value(depth + 1))
            self.space()
            if self.peek() == "]":
                self.i += 1
                return out
            self.expect(",")

    def object(self, depth):
        self.open(depth)
        out = {}
        if self.peek() == "}":
            self.i += 1
            return out
        while True:
            self.space()
            at = self.i
            key = self.string()
            if key in out:
                self.error(at)
            self.space()
            self.expect(":")
            out[key] = self.value(depth + 1)
            self.space()
            if self.peek() == "}":
                self.i += 1
                return out
            self.expect(",")


def json_parse(text):
    t = JsonText(text)
    v = t.value()
    t.space()
    if t.i < len(text):
        t.error(t.i)
    return v


def json_string(s):
    return '"' + "".join("\\" + c if c in '"\\' else "\\u%04x" % ord(c) if ord(c) < 0x20 else c for c in s) + '"'


def json_write(v):
    if v is None or v is True or v is False:
        return {None: "null", True: "true", False: "false"}[v]
    if isinstance(v, tuple):
        return v[1]
    if isinstance(v, str):
        return json_string(v)
    if isinstance(v, list):
        return "[" + ",".join(map(json_write, v)) + "]"
    return "{" + ",".join(json_string(k) + ":" + json_write(x) for k, x in v.items()) + "}"


def json_round(text):
    return json_write(json_parse(text))


def json_number(text):
    t = JsonText(text)
    if not text or text[0] not in "-0123456789":
        t.error(0)
    t.number()
    if t.i < len(text):
        t.error(t.i)
    return text


# --- SHA-256 (R-13.46) --------------------------------------------------------------------------------------------------

def sha256(*parts):
    h = hashlib.sha256()
    for p in parts:
        h.update(p if isinstance(p, bytes) else p.encode("utf-8"))
    return h.hexdigest()


# --- durations and calendar time (R-13.47 to R-13.51) -------------------------------------------------------------------

SECOND = 10**9
LO, HI = m.INTS["i64"]


def nanos(v):
    return m.overflow("i64", v)


def of_unit(n, unit):
    return nanos(n * unit)


def cut(a, b):
    """towards zero"""
    return a // b if a >= 0 else -(-a // b)


def fraction(n):
    return ("." + str(n).rjust(9, "0").rstrip("0")) if n else ""


def duration_text(n):
    if n == 0:
        return "PT0S"
    s, rest = divmod(abs(n), SECOND)
    out = "-PT" if n < 0 else "PT"
    out += f"{s // 3600}H" * (s >= 3600) + f"{s // 60 % 60}M" * (s // 60 % 60 > 0)
    return out + f"{s % 60}{fraction(rest)}S" * (s % 60 > 0 or rest > 0)


def leap(y):
    return y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)


def month_days(y, mo):
    return 29 if mo == 2 and leap(y) else (31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)[mo - 1]


def days_before_year(y):
    """days from 1970-01-01 to the first day of the year"""
    y -= 1
    return y * 365 + y // 4 - y // 100 + y // 400 - 719162


def day_of_year(y, mo, d):
    return sum(month_days(y, k) for k in range(1, mo)) + d


def date_of(day):
    y = 1970 + day // 366 - 1
    while days_before_year(y + 1) <= day:
        y += 1
    day -= days_before_year(y)
    mo = 1
    while day >= month_days(y, mo):
        day, mo = day - month_days(y, mo), mo + 1
    return y, mo, day + 1


def date_time(y, mo, d, h, mi, s, n, offset):
    """the nanoseconds since 1970 of a checked date; None if a part or the time itself is outside its range"""
    if not (1 <= mo <= 12 and 1 <= d <= month_days(y, mo) and 0 <= h <= 23 and 0 <= mi <= 59 and 0 <= s <= 59
            and 0 <= n < SECOND and -1439 <= offset <= 1439):
        return None
    days = days_before_year(y) + day_of_year(y, mo, d) - 1
    t = ((days * 24 + h) * 60 + mi - offset) * 60 + s
    return m.in_range("i64", t * SECOND + n)


def date_time_of(*parts):
    """`DateTime::of`: the text, the day of the week, the day of the year and the time"""
    t = date_time(*parts)
    if t is None:
        raise m.Thrown("ArgumentException")
    y, mo, d = parts[:3]
    week = (days_before_year(y) + day_of_year(y, mo, d) - 1 + 3) % 7 + 1      # 1970-01-01 was a Thursday
    return [date_time_text(t, parts[7]), str(week), str(day_of_year(y, mo, d)), str(t)]


def date_time_text(t, offset):
    """`atOffset(offset).toString()` of a time"""
    if not -1439 <= offset <= 1439:
        raise m.Thrown("ArgumentException")
    s, n = divmod(t + offset * 60 * SECOND, SECOND)
    day, s = divmod(s, 86400)
    y, mo, d = date_of(day)
    zone = "Z" if offset == 0 else "%s%02d:%02d" % ("-" if offset < 0 else "+", abs(offset) // 60, abs(offset) % 60)
    return "%04d-%02d-%02dT%02d:%02d:%02d%s%s" % (y, mo, d, s // 3600, s // 60 % 60, s % 60, fraction(n), zone)


ISO = re.compile(r"([0-9]{4})-([0-9]{2})-([0-9]{2})T([0-9]{2}):([0-9]{2}):([0-9]{2})(?:\.([0-9]{1,9}))?"
                 r"(?:(Z)|([+-])([0-9]{2}):([0-9]{2}))")


def date_time_parse(text):
    """`DateTime::parse(text)`: the text it writes again, and the time"""
    f = ISO.fullmatch(text)
    if not f:
        raise m.Thrown("FormatException")
    offset = 0
    if not f[8]:
        if int(f[11]) > 59:
            raise m.Thrown("FormatException")
        offset = (int(f[10]) * 60 + int(f[11])) * (-1 if f[9] == "-" else 1)
    t = date_time(*(int(f[k]) for k in range(1, 7)), int((f[7] or "").ljust(9, "0")), offset)
    if t is None:
        raise m.Thrown("FormatException")
    return [date_time_text(t, offset), str(t)]


# --- readers and buffers over streams in memory (R-13.128 to R-13.147) ---------------------------------------------------

class Lines:
    """a `TextReader` over bytes; `charset` None: UTF-8 with a FormatException"""

    def __init__(self, data, charset=None, start=0):
        self.b, self.charset, self.i = data, charset, start
        self.wide = charset in ("Utf16Le", "Utf16Be")

    def decode(self, a, b):
        part = self.b[a:b]
        if self.charset is None:
            return m.from_utf8(part)
        try:
            return m.charset_decode(self.charset, part)
        except m.Thrown as e:
            raise m.Thrown(e.name, a + e.position)

    def unit(self, c):
        return bytes([c]) if not self.wide else bytes([0, c]) if self.charset == "Utf16Be" else bytes([c, 0])

    def read_line(self):
        if self.i >= len(self.b):
            return None
        w, start = 2 if self.wide else 1, self.i
        k = start
        while k + w <= len(self.b) and self.b[k:k + w] != self.unit(10):
            k += w
        found = self.b[k:k + w] == self.unit(10)
        end, self.i = (k, k + w) if found else (len(self.b), len(self.b))
        if found and end - w >= start and self.b[end - w:end] == self.unit(13):
            end -= w
        return self.decode(start, end)

    def read_all(self):
        s = self.decode(self.i, len(self.b))
        self.i = len(self.b)
        return s


def shown_error(e):
    return f"!{e.name}" + ("" if e.position is None else f" {e.position}")


def observed(f):
    try:
        s = f()
        return "null" if s is None else "=" + s
    except m.Thrown as e:
        return shown_error(e)


def text_lines(data, charset, first):
    """reads `first` lines, then everything twice, then lines until the end"""
    r = Lines(data, charset)
    return follow(r, first)


def follow(r, first):
    out = [observed(r.read_line) for _ in range(first)]
    out += [observed(r.read_all) for _ in range(2)]
    while True:
        s = observed(r.read_line)
        out.append(s)
        if s == "null":
            return out


def text_detect(data, first):
    c = m.charset_detect(data)
    return follow(Lines(data, c or "Utf8", len(m.BOMS[c]) if c else 0), first)


def buffered_writes(capacity, sizes):
    """the pieces that a `BufferedWriter` over `capacity` bytes gives to its stream; -1 stands for `flush()`, the end for
    the release"""
    if capacity < 1:
        raise m.Thrown("ArgumentException")
    held, out = 0, []

    def give():
        nonlocal held
        if held:
            out.append(str(held))
        held = 0
    for n in sizes:
        if n < 0:
            give()
            out.append("flush")
            continue
        if held + n <= capacity:
            held += n
            continue
        give()
        if n >= capacity:
            out.append(str(n))
        else:
            held = n
    give()
    return out


def buffered_reads(capacity, length, sizes):
    """the results of `readInto` of a `BufferedReader` over a stream of `length` bytes that always gives as much as fits,
    and the sizes it asks the stream for"""
    if capacity < 1:
        raise m.Thrown("ArgumentException")
    held, left, out = 0, length, []
    for n in sizes:
        if n == 0:
            out.append("0")
            continue
        if not held:
            if n >= capacity:
                got = min(n, left)
                left -= got
                out.append(f"{got}")
                continue
            held = min(capacity, left)
            left -= held
        got = min(n, held)
        held -= got
        out.append(str(got))
    return out


# --- addresses (R-13.71) ------------------------------------------------------------------------------------------------

def v4(text):
    parts = text.split(".")
    if len(parts) != 4 or any(not re.fullmatch("0|[1-9][0-9]{0,2}", p) or int(p) > 255 for p in parts):
        return None
    return bytes(map(int, parts))


def v6(text):
    head, double, tail = text.partition("::")
    if "::" in tail:
        return None

    def groups(s, last):
        out = []
        if s == "":
            return out
        for i, g in enumerate(parts := s.split(":")):
            if last and i == len(parts) - 1 and "." in g:
                b = v4(g)
                if b is None:
                    return None
                out += [b[0] << 8 | b[1], b[2] << 8 | b[3]]
            elif re.fullmatch("[0-9a-fA-F]{1,4}", g):
                out.append(int(g, 16))
            else:
                return None
        return out
    a, b = groups(head, not double), groups(tail, True)
    if a is None or b is None or (len(a) + len(b) > 7 if double else len(a) != 8):
        return None
    return b"".join(g.to_bytes(2, "big") for g in a + [0] * (8 - len(a) - len(b)) + b)


def ip_bytes(text):
    return v4(text) or v6(text)


def ip_text(b):
    if len(b) == 4:
        return ".".join(map(str, b))
    g = [b[i] << 8 | b[i + 1] for i in range(0, 16, 2)]
    best, at = 1, None
    for i in range(8):
        n = 0
        while i + n < 8 and g[i + n] == 0:
            n += 1
        if n > best:
            best, at = n, i
    hexa = ["%x" % x for x in g]
    return ":".join(hexa) if at is None else ":".join(hexa[:at]) + "::" + ":".join(hexa[at + best:])


def ip(text):
    """`IpAddress::parse`: the canonical text, `isV4` and `isLoopback`"""
    b = ip_bytes(text)
    if b is None:
        return None
    loop = b[0] == 127 if len(b) == 4 else b == bytes(15) + b"\x01"
    return [ip_text(b), "v4" if len(b) == 4 else "v6", "loop" if loop else "-"]


def socket_address(text):
    """`SocketAddress::parse`: its text again, or None"""
    f = re.fullmatch(r"(?:\[([^\[\]]*)\]|([^:\[\]]*)):(0|[1-9][0-9]{0,4})", text)
    if not f or int(f[3]) > 65535:
        return None
    b = v6(f[1]) if f[1] is not None else v4(f[2])
    if b is None:
        return None
    return ("[%s]:%s" if len(b) == 16 else "%s:%s") % (ip_text(b), f[3])


def socket_port(port):
    """`SocketAddress::of(::1, port)`"""
    if not 0 <= port <= 65535:
        raise m.Thrown("ArgumentException")
    return f"[::1]:{port}"
