"""The functions of chapter 13 that the model computes (M70), with random arguments and the Cres expression of each.

A row: name, rule, arguments, result, expression in Cres, function of the model. `$0`, `$1` … are the arguments. The
arguments are a space-separated list of kinds; each kind is a function of `Draw` that returns a value, with the values
drawn before it at hand (a position in the text that came first, a part of it).
"""

import math
import random
import struct
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from library import data as d  # noqa: E402
from library import model as m  # noqa: E402

LETTERS = "abcXYZ019"
SPECIAL = ("\u00df\u0130\u0131\u0149\u01c4\u01c5\u01f0\u0390\u03a3\u03c3\u03c2\u0587\u1e9e\u1f80\u1f88\u1fb3\u1fbc\u1fb7"
           "\ufb01\ufb03\ufb13\u00e4\u00c4\u00ff\u0178\u017f\u212a\u2126\u10d0\u1c90\u13a0\uab70\u24b6\u24d0\u2160\u2170")
SPACES = " \t\n\r\x0b\x0c\u0085\u00a0\u1680\u2003\u2028\u202f\u3000"
NO_SPACES = "\u200b\u180e\u2060\ufeff\x1c\x1f"
MARKS = "\u0301\u0308\u0345\u20dd\u0903"
ASTRAL = "\U0001f600\U00010400\U00010428\U0001d54f\U0010ffff\U00010000"
OTHER = "\x00\u0663\u0966\uff11\u4e2d\u05d0\ud7ff\ue000\ufffd\uffff.-+=/_"
POOLS = (LETTERS, LETTERS, LETTERS, SPACES, SPECIAL, NO_SPACES, MARKS, ASTRAL, OTHER)


# Characters of these blocks whose properties changed after Unicode 15.0: Python brings the tables of its own version
# (3.12: 15.0), the runtimes those of Unicode 16 (R-13.12), so neither side is asked about them.
CHANGED = "\u019b\u0264\u0277\u027c\u0295"


class Draw:
    def __init__(self, seed):
        self.r = random.Random(seed)
        self.done = []

    # numbers
    def integer(self, ty):
        r, (lo, hi) = self.r, m.INTS[ty]
        k = r.random()
        if k < 0.3:
            return r.choice([v for v in (0, 1, -1, 2, lo, lo + 1, hi, hi - 1, lo // 2, hi // 2 + 1) if lo <= v <= hi])
        if k < 0.5:
            return min(hi, max(lo, r.randint(-40, 40)))
        v = r.getrandbits(r.randint(1, m.BITS[ty]))
        return min(hi, max(lo, -v if lo and r.random() < 0.5 else v))

    def radix(self):
        return self.r.choice([0, 1, 37, -1, 2, 36, 10, 16]) if self.r.random() < 0.3 else self.r.randint(2, 36)

    def f64(self):
        r, k = self.r, self.r.random()
        if k < 0.15:
            return r.choice([0.0, -0.0, 1.0, -1.0, 0.5, -0.5, 1.5, 2.5, -2.5, math.inf, -math.inf, math.nan, 5e-324,
                             2.2250738585072014e-308, 1.7976931348623157e308, -1.7976931348623157e308, 0.1, 0.125])
        if k < 0.35:
            return r.randint(-4000, 4000) / 2 ** r.randint(0, 9)
        if k < 0.5:
            return round(r.uniform(-1e4, 1e4), r.randint(0, 6))
        if k < 0.6:
            return math.ldexp(1.0, r.randint(-1074, 1023)) * r.choice([1, -1])
        if k < 0.7:
            return r.choice([1, -1]) * (2.0 ** r.randint(45, 64) + r.randint(-3, 3))
        return struct.unpack("d", r.randbytes(8))[0]

    def f32(self):
        k = self.r.random()
        if k < 0.6:
            x = self.f64()
            try:
                return struct.unpack("f", struct.pack("f", x))[0]
            except OverflowError:
                return math.copysign(math.inf, x)
        return struct.unpack("f", self.r.randbytes(4))[0]

    def small(self):
        return self.r.randint(-3, 24)

    def places(self):
        return self.r.choice([0, 1, 2, 3, 6, 17, 40, -1, 330]) if self.r.random() < 0.5 else self.r.randint(0, 12)

    def exponent(self):
        return self.r.choice([-1, 0, 1, 2, 3, 62, 63, 64, 65, 2**40, 2**63 - 1]) if self.r.random() < 0.5 \
            else self.r.randint(0, 20)

    def base(self):
        return self.r.choice([0, 1, -1, 2, -2, 10]) if self.r.random() < 0.5 else self.r.randint(-60, 60)

    # text
    def char(self):
        return self.r.choice(self.r.choice(POOLS))

    def letter(self):
        """a character whose letter property Python knows"""
        while True:
            c = self.char() if self.r.random() < 0.5 else self.assigned()
            if m.unicodedata.category(c) not in ("Mn", "Mc", "So", "Cn", "Co"):
                return c

    def assigned(self):
        """any character of an old block"""
        while True:
            c = chr(self.r.choice([self.r.randrange(0, 0x590), self.r.randrange(0x1E00, 0x2000),
                                   self.r.randrange(0x2C00, 0x2E00), self.r.randrange(0x4E00, 0x5000),
                                   self.r.randrange(0x10400, 0x10450), self.r.randrange(0x1D400, 0x1D600)]))
            if m.unicodedata.category(c) != "Cn" and c not in CHANGED:
                return c

    def text(self, most=9):
        n = 0 if self.r.random() < 0.08 else self.r.randint(1, most)
        pool = self.r.choice(POOLS) if self.r.random() < 0.4 else None
        return "".join(self.r.choice(pool) if pool else self.char() for _ in range(n))

    def repeated(self):
        """a text of few characters, so that parts occur several times"""
        return "".join(self.r.choice("ab\u00e4\U0001f600") for _ in range(self.r.randint(0, 9)))

    def part(self):
        s = self.done[0]
        if self.r.random() < 0.15:
            return ""
        if s and self.r.random() < 0.75:
            i = self.r.randrange(len(s))
            return s[i:i + self.r.randint(1, 3)]
        return self.r.choice(["ab", "a", "ba", "\u00e4", "x", self.text(2)])

    def position(self):
        n = len(self.done[0])
        return self.r.choice([-1, n + 1, 2**63 - 1, -2**63]) if self.r.random() < 0.06 else self.r.randint(0, n)

    def line(self):
        return "".join(self.r.choice(["\n", "\r\n", "\r", "a", "b", "\u00e4", ""]) for _ in range(self.r.randint(0, 8)))

    def other_case(self):
        s = self.done[0]
        s = "".join(self.r.choice([c, m.char_upper(c), m.char_lower(c)]) for c in s)
        return s if self.r.random() < 0.7 else s + self.text(2)

    def number_text(self, ty, radix=10):
        r = self.r
        v = self.integer(ty) if r.random() < 0.7 else self.integer(ty) + r.choice([-1, 1, 2**64, -2**64, m.INTS[ty][1]])
        digits = m.int_text(abs(v), radix)
        if radix != 10 and r.random() < 0.4:
            digits = digits.upper()
        if r.random() < 0.2:
            digits = "0" * r.randint(1, 30) + digits
        if radix == 10 and r.random() < 0.3:
            digits = "0x" + "".join(r.choice([c, c.upper()]) for c in "%x" % abs(v))
        s = ("-" if v < 0 else "") + digits
        return self.spoil(s) if r.random() < 0.3 else s

    def radix_text(self, ty):
        return self.number_text(ty, self.done[0] if 2 <= self.done[0] <= 36 else 10)

    def float_digits(self, ty):
        r, k = self.r, self.r.random()
        if k < 0.1:
            return r.choice(["NaN", "Infinity", "-Infinity", "nan", "inf", "+Infinity", "-NaN", "1.", ".5", "1e5", "1.0e",
                             "1.0e+5", "1.0E-5", "0.0", "-0.0", "-0", "0x1F", "-0x10", "0x", "1.0f", "1_0.0", "1.0e99999",
                             "1.0e-99999", "340282356779733661637539395458142568448.0", "340282346638528859811704183484516925440.0"])
        if k < 0.35:                      # a number between two neighbours, or right beside their middle
            x = abs(self.f32() if ty == "f32" else self.f64())
            if x != x or math.isinf(x) or x == 0:
                x = 1.5
            lo, hi, _ = m.neighbours(ty, x)
            q = r.choice([lo, hi])
            d = r.choice([0, 0, 1, -1])
            num, den, places = q.numerator, q.denominator, 0
            while den % 2 == 0 and den > 1:
                den, num, places = den // 2, num * 5, places + 1
            num, places = num * 1000 + d, places + 3
            t = str(num).rjust(places + 1, "0")
            s = t[:-places] + "." + t[-places:]
        elif k < 0.6:
            x = self.f32() if ty == "f32" else self.f64()
            s = m.float_text(ty, x)
            if "." not in s and s[-1].isdigit() and r.random() < 0.5:
                s += ".0"
        else:
            s = "".join(r.choice("0123456789") for _ in range(r.randint(1, 25)))
            s += "." + "".join(r.choice("0123456789") for _ in range(r.randint(1, 25)))
            if r.random() < 0.6:
                s += r.choice("eE") + r.choice(["", "+", "-"]) + str(r.choice([r.randint(0, 20), r.randint(20, 330)]))
        if r.random() < 0.2:
            s = "-" + s
        return self.spoil(s) if r.random() < 0.15 else s

    def spoil(self, s):
        """one character more, less or other"""
        i, k = self.r.randint(0, len(s)), self.r.random()
        c = self.r.choice("+- _.0xXeE9gZ\x00\n\u0663\uff11=a")
        return s[:i] + c + s[i:] if k < 0.5 else s[:i] + s[i + 1:] if k < 0.75 else s[:i] + c + s[i + 1:]

    def number_like(self):
        return self.r.choice(["5", "-5", "+5", "0", "-0", "-0.00", "3.14", "NaN", "Infinity", "-Infinity", "", "-", "+", "abc",
                              "-x", "--5", "\u0663"]) if self.r.random() < 0.6 else m.fixed(self.f64(), 2)

    # bytes
    def blob(self):
        return self.r.randbytes(0 if self.r.random() < 0.05 else self.r.randint(1, 12))

    def utf8(self):
        b = self.text().encode("utf-8")
        if self.r.random() < 0.5:
            return b
        i = self.r.randint(0, len(b))
        extra = self.r.choice([b"\xff", b"\xc0\x80", b"\xed\xa0\x80", b"\xf4\x90\x80\x80", b"\xe2\x82", b"\xf0\x9f\x98",
                               b"\x80", b"\xe0\x80\x80", b"\xf8\x88\x80\x80\x80", b"\xc3"])
        return b[:i] + extra + b[i:] if self.r.random() < 0.7 else b[:i] + b[i + 1:]

    def base64(self, url):
        alphabet = m.URL if url else m.STANDARD
        s = m.base64_encode(self.blob(), alphabet, "=" if not url or self.r.random() < 0.5 else "")
        k = self.r.random()
        if k < 0.3 or not s:
            return s
        if k < 0.45:                      # unused bits that are not 0
            i = len(s.rstrip("=")) - 1
            return s[:i] + self.r.choice(alphabet) + s[i + 1:]
        if k < 0.55:
            return s + s
        return self.spoil(s)

    def hexa(self):
        s = "".join(self.r.choice([c, c.upper()]) for c in self.blob().hex())
        return s if self.r.random() < 0.4 else self.spoil(s)

    def units(self):
        u = m.units_of(self.text())
        for _ in range(self.r.randint(0, 2)):
            u.insert(self.r.randint(0, len(u)), self.r.choice([0xD800, 0xDBFF, 0xDC00, 0xDFFF, 0x41]))
        return u

    def utf16(self):
        big = self.done[0]
        b = b"".join(u.to_bytes(2, "big" if big else "little") for u in self.units())
        return b[:-1] if self.r.random() < 0.2 else b

    def flag(self):
        return self.r.random() < 0.5

    def charset(self):
        return self.r.choice(m.CHARSETS)

    def charset_bytes(self):
        c = self.done[0]
        if c == "Utf8":
            return self.utf8()
        if c.startswith("Utf16"):
            b = b"".join(u.to_bytes(2, "big" if c == "Utf16Be" else "little") for u in self.units())
            return b[:-1] if self.r.random() < 0.2 else b
        return self.blob() if self.r.random() < 0.4 else bytes(self.r.choice([0x41, 0x7F, 0xE4, 0x80, 0x81, 0x9F, 0xA0])
                                                               if self.r.random() < 0.3 else self.r.randrange(0x20, 0x7F)
                                                               for _ in range(self.r.randint(0, 9)))

    def charset_text(self):
        pool = "abc\x7f\x80\x9f\xa0\xe4\xff" + "\u20ac\u0178\u2122\u0152" * (self.r.random() < 0.5)
        return "".join(self.r.choice(pool) for _ in range(self.r.randint(0, 6))) if self.r.random() < 0.6 else self.text()

    def head(self):
        b = self.r.choice([*m.BOMS.values(), b"\xff", b"\xef\xbb", b"\xfe", b"\xff\xfe\x00\x00", b""])
        return b + self.blob() if self.r.random() < 0.5 else b

    # paths, words of a command line
    def path(self):
        r = self.r
        if r.random() < 0.04:
            return r.choice(["", ".", "..", "/", "\\", "//", "a/", "C:", "C:a", "C:/", "c:\\", "//a", "//a/", "//a/b", "//a/b/", "/.."])
        start = r.choice(["", "", "", "./", "../", "/", "\\", "C:/", "c:\\", "D:/", "//srv/share/", "\\\\srv\\share\\"])
        names = [r.choice(["a", "b", "c", "a.tar.gz", ".bashrc", "x.", "..", "..", ".", "", "\u00e4 b", "...", "A"])
                 for _ in range(r.randint(0, 5))]
        return start + "".join(n + r.choice("///\\") for n in names[:-1]) + "".join(names[-1:]) + r.choice(["", "", "/"])

    def below(self):
        """a path below the first one, or beside it"""
        base, r = self.done[0], self.r
        k = r.random()
        if k < 0.6:
            return d.path_join(base, r.choice(["a", "a/b", "..", "../a", ".", "", "b//c/./d", "a/../b"]))
        return base.swapcase() if k < 0.75 else self.path()

    def words(self):
        return [self.r.choice(["a", "b c", "", "-", "--", "-v", "--all", "--all", "--x", "-5", "-h", "--help", "-va", "--all=1"]
                              if self.r.random() < 0.6 else ["a", "x", "-v", "--all"]) for _ in range(self.r.randint(0, 5))]

    def flag_word(self):
        return self.r.choice(["-v", "--all", "-", "--", "", "-h", "--help", "x", "---", "-\u00e4", "all", "-5", "--h", "-H"])

    # random numbers
    def seed(self):
        return self.r.choice([0, 1, 2**63, 2**64 - 1, 42]) if self.r.random() < 0.3 else self.r.getrandbits(64)

    def bound(self):
        r = self.r
        return r.choice([1, 2, 2**62, 2**62 + 1, 2**63 - 1, 3, 0, -1]) if r.random() < 0.4 else r.randint(1, 2**r.randint(1, 63) - 1)

    def count(self):
        return self.r.randint(0, 12)

    # JSON
    def json_ws(self):
        return "".join(self.r.choice(" \t\n\r") for _ in range(self.r.randint(1, 3))) if self.r.random() < 0.2 else ""

    def json_number(self):
        r = self.r
        s = "-" * (r.random() < 0.3) + r.choice(["0", "1", "10", "907", "12345678901234567890123", str(r.randint(1, 10**6))])
        s += "." + r.choice(["0", "5", "00", "125"]) if r.random() < 0.4 else ""
        s += r.choice("eE") + r.choice(["", "+", "-"]) + r.choice(["0", "5", "05", "400"]) if r.random() < 0.3 else ""
        return self.spoil_json(s) if r.random() < 0.3 else s

    def json_text(self):
        r = self.r
        return '"' + "".join(r.choice(["a", "b", "\u00e4", "\U0001f600", "\x7f", "\\\"", "\\\\", "\\/", "\\b", "\\f", "\\n",
                                       "\\r", "\\t", "\\u0041", "\\u00e4", "\\u00E4", "\\ud83d\\ude00", "\\u0000", "\\uffff"])
                             for _ in range(r.randint(0, 4))) + '"'

    def json_value(self, depth=0):
        r, k = self.r, self.r.random()
        w = self.json_ws
        if depth < 3 and k < 0.25:
            return "[" + w() + ",".join(w() + self.json_value(depth + 1) + w() for _ in range(r.randint(0, 3))) + "]"
        if depth < 3 and k < 0.5:
            return "{" + w() + ",".join(w() + r.choice(['"a"', '"b"', '"\\u0061"', self.json_text()]) + w() + ":" + w()
                                        + self.json_value(depth + 1) + w() for _ in range(r.randint(0, 3))) + "}"
        return self.json_number() if k < 0.7 else self.json_text() if k < 0.9 else r.choice(["null", "true", "false"])

    def spoil_json(self, s):
        i, k = self.r.randint(0, len(s)), self.r.random()
        c = self.r.choice("+-.0eE,:[]{}\"\\utnf \n\r\x00\x1f/'\ufeff\u00a0\u0663aD8")
        return s[:i] + c + s[i:] if k < 0.5 else s[:i] + s[i + 1:] if k < 0.7 else s[:i] + c + s[i + 1:] if k < 0.9 else s[:i]

    def json(self):
        r = self.r
        if r.random() < 0.04:
            n = r.choice([127, 128, 129, 130])
            return r.choice(["[" * n + "]" * n, '{"a":' * n + "1" + "}" * n, "[" * n])
        if r.random() < 0.08:                 # escapes of surrogates
            return '"' + "".join(r.choice(["\\ud800", "\\udc00", "\\udbff", "\\udfff", "\\uD83D", "\\uDE00", "x", "\\n", "\\u0041"])
                                 for _ in range(r.randint(1, 3))) + '"'
        s = self.json_ws() + self.json_value() + self.json_ws()
        return self.spoil_json(s) if r.random() < 0.35 else s

    # time
    def span(self):
        """nanoseconds near the units of a duration"""
        r = self.r
        if r.random() < 0.2:
            return self.integer("i64")
        v = r.choice([0, 1, 59, 60, 3600, 3599, 86400, r.randint(0, 10**7)]) * d.SECOND
        v += r.choice([0, 0, 1, -1, 5 * 10**8, 10**6, 120, r.randint(0, d.SECOND)])
        return min(d.HI, max(d.LO, -v if r.random() < 0.5 else v))

    def factor(self):
        return self.integer("i64") if self.r.random() < 0.2 else self.r.randint(-1000, 1000)

    def moment(self):
        """nanoseconds since 1970: near the ends of the range, of a year, of a month"""
        r = self.r
        if r.random() < 0.3:
            return self.integer("i64")
        y, mo = r.choice([1677, 1678, 1900, 1969, 1970, 2000, 2024, 2100, 2262, r.randint(1678, 2261)]), r.randint(1, 12)
        t = d.date_time(y, mo, r.choice([1, 28, d.month_days(y, mo)]), 0, 0, 0, 0, 0)
        t = (t or 0) + r.choice([0, -1, 1, r.randint(0, 86400 * d.SECOND), r.randint(-10**9, 10**9) * 1000])
        return min(d.HI, max(d.LO, t))

    def zone(self):
        r = self.r
        return r.choice([0, 0, 60, -60, 330, 1439, -1439, 1440, -1440, 1, -1]) if r.random() < 0.7 else r.randint(-1500, 1500)

    def year(self):
        return self.r.choice([1677, 1678, 1900, 1970, 2000, 2024, 2100, 2262, 2263, 0, -1, 9999, 10000, 4]) \
            if self.r.random() < 0.5 else self.r.randint(1678, 2261)

    def calendar(self, kind):
        """a part of a date or time; now and then just outside of its range"""
        lo, hi = {"month": (1, 12), "day": (1, 31), "hour": (0, 23), "minute": (0, 59), "nano": (0, d.SECOND - 1)}[kind]
        r = self.r
        if r.random() < 0.05:
            return r.choice([lo - 1, hi + 1])
        return r.choice([lo, hi, 28, 29]) if r.random() < 0.4 and kind != "month" else r.randint(lo, hi)

    def iso(self):
        r = self.r
        s = d.date_time_text(self.moment(), r.choice([0, 0, 60, -330, 1439, -1]))
        k = r.random()
        if k < 0.3:
            return s
        if k < 0.5:                       # other parts of the same width
            i = r.choice([i for i, c in enumerate(s) if c.isdigit()])
            return s[:i] + r.choice("0123456789") + s[i + 1:]
        if k < 0.7:
            body, z = (s[:-1], "Z") if s.endswith("Z") else (s[:-6], s[-6:])
            z = r.choice([z, "Z", "z", "+00:00", "-00:00", "", "+24:00", "+23:59", "-23:60", "+1:00", "+0100", "+01"])
            return body.split(".")[0] + r.choice(["", ".", ".5", ".500", ".123456789", ".1234567890", ",5", ".0", ".000000000"]) + z
        if k < 0.8:
            return r.choice([s.lower(), s.replace("T", " "), s[:10], s[:16] + "Z", s[2:], "+" + s, " " + s, s + " ",
                             s.replace("-", ""), "1-" + s])
        return self.spoil(s)

    # streams in memory
    def text_bytes(self, charset=""):
        """lines in a character set, now and then broken; the charset is the one drawn before"""
        r, c = self.r, charset or self.done[0]
        text = "".join(r.choice(["a", "b", "\u00e4", "\n", "\r\n", "\r", "\n", "\u0a0d", "\u0d0a", "\U0001f600"]) for _ in range(r.randint(0, 9)))
        if c not in ("Utf8", "Utf16Le", "Utf16Be"):
            text = text.replace("\u0a0d", "").replace("\u0d0a", "").replace("\U0001f600", "")
        b = text.encode({"Utf8": "utf-8", "Utf16Le": "utf-16-le", "Utf16Be": "utf-16-be"}.get(c, "latin-1"))
        if r.random() < 0.3:
            i = r.randint(0, len(b))
            b = b[:i] + r.choice([b"\xff", b"\x81", b"\xd8", b"\x00", b"\xe2\x82", b"\n"]) + b[i:]
        return b

    def bom_bytes(self):
        c = self.r.choice(["Utf8", "Utf16Le", "Utf16Be"])
        bom = m.BOMS[c]
        k = self.r.random()
        return (bom if k < 0.6 else bom[:1] if k < 0.7 else b"") + self.text_bytes(c)

    def lines_first(self):
        return self.r.randint(0, 3)

    def capacity(self):
        return self.r.choice([0, -1, 1, 2, 3, 8, 8, 8, 16, 65536])

    def sizes(self):
        return [self.r.choice([0, 1, 2, 3, 7, 8, 9, 16, 17, 30]) for _ in range(self.r.randint(0, 6))]

    def write_sizes(self):
        return [-1 if self.r.random() < 0.15 else n for n in self.sizes()]

    def length(self):
        return self.r.randint(0, 60)

    # addresses
    def address(self):
        r, k = self.r, self.r.random()
        if k < 0.35:
            s = ".".join(r.choice(["0", "1", "9", "10", "127", "255", "192"] + ["256", "01", "00", ""] * (r.random() < 0.2)) for _ in range(4))
        else:
            g = [r.choice(["0", "0", "0", "1", "ab", "0DB8", "ffff", "00", "2001"]) for _ in range(8)]
            if r.random() < 0.3:
                g[6:] = [r.choice(["1.2.3.4", "0.0.0.1", "1.2.3", "1.2.3.256"])]
            if r.random() < 0.6:
                i = r.randint(0, len(g))
                n = r.randint(0, len(g) - i)
                a, b = ":".join(g[:i]), ":".join(g[i + n:])
                s = a + "::" + b
            else:
                s = ":".join(g)
        if r.random() < 0.1:
            s = r.choice(["::", "::1", "::1%eth0", "[::1]", "127.0.0.1 ", "1.2.3.4.5", ":::", "1:2:3:4:5:6:7::", "::2:3:4:5:6:7:8",
                          "1::2:3:4:5:6:7:8", ":1:2:3:4:5:6:7", "::ffff:1.2.3.4", "1.2.3.4::", "12345::"])
        if r.random() < 0.15:
            i = r.randint(0, len(s))
            s = s[:i] + r.choice(":.0fg 1%") + s[i + r.randint(0, 1):]
        return s

    def address_port(self):
        r, a = self.r, self.address()
        p = r.choice(["0", "1", "80", "65535", "65536", "080", "-1", "", "+5", "99999", " 1", "00"]) if r.random() < 0.5 else str(r.randint(0, 65535))
        k = r.random()
        return f"[{a}]:{p}" if (":" in a) == (k < 0.9) else f"{a}:{p}"

    def port(self):
        return self.r.choice([0, 1, 80, 65535, 65536, -1, -2**31, 2**31 - 1])

    def args(self, kinds):
        self.done = []
        for k in kinds.split():
            name, _, ty = k.partition(":")
            if name in m.INTS:
                v = self.integer(name)
            elif name == "base64":
                v = self.base64(ty == "url")
            else:
                f = getattr(self, name)
                v = f(ty) if ty else f()
            self.done.append(v)
        return self.done


ROWS = []


def row(name, rule, kinds, result, cres, f):
    ROWS.append((name, rule, kinds, result, cres, f))


def maybe(f):
    """try…: null instead of the FormatException"""
    def g(*a):
        try:
            return f(*a)
        except m.Thrown as e:
            if e.name == "ArgumentException":
                raise
            return None
    return g


for N in m.INTS:
    row(f"{N}.toString", "R-13.11", N, "text", "$0.toString()", m.int_text)
    row(f"{N}::parse", "R-13.11", f"number_text:{N}", "int", f"{N}::parse($0)", lambda s, N=N: m.int_parse(N, s))
    row(f"{N}::tryParse", "R-13.11", f"number_text:{N}", "int?", f"{N}::tryParse($0)",
        maybe(lambda s, N=N: m.int_parse(N, s)))
    row(f"{N}.abs", "R-13.11", N, "int", "$0.abs()", lambda a, N=N: m.overflow(N, abs(a)))
    row(f"{N}.min", "R-13.11", f"{N} {N}", "int", "$0.min($1)", min)
    row(f"{N}.max", "R-13.11", f"{N} {N}", "int", "$0.max($1)", max)
    row(f"{N}.tryAdd", "R-13.11", f"{N} {N}", "int?", "$0.tryAdd($1)", lambda a, b, N=N: m.in_range(N, a + b))
    row(f"{N}.trySub", "R-13.11", f"{N} {N}", "int?", "$0.trySub($1)", lambda a, b, N=N: m.in_range(N, a - b))
    row(f"{N}.tryMul", "R-13.11", f"{N} {N}", "int?", "$0.tryMul($1)", lambda a, b, N=N: m.in_range(N, a * b))
    row(f"{N}::parse(radix)", "R-13.101", f"radix radix_text:{N}", "int", f"{N}::parse($1, $0)",
        lambda r, s, N=N: m.int_parse(N, s, r))
    row(f"{N}::tryParse(radix)", "R-13.101", f"radix radix_text:{N}", "int?", f"{N}::tryParse($1, $0)",
        maybe(lambda r, s, N=N: m.int_parse(N, s, r)))
    row(f"{N}.toString(radix)", "R-13.101", f"{N} radix", "text", "$0.toString($1)", m.int_text)
    row(f"{N}.popCount", "R-13.101", N, "int", "$0.popCount()", lambda a, N=N: m.pattern(N, a).bit_count())
    row(f"{N}.leadingZeros", "R-13.101", N, "int", "$0.leadingZeros()", lambda a, N=N: m.leading_zeros(N, a))
    row(f"{N}.trailingZeros", "R-13.101", N, "int", "$0.trailingZeros()", lambda a, N=N: m.trailing_zeros(N, a))
    row(f"{N}.sign", "R-13.101", N, "int", "$0.sign()", m.sign)
    row(f"{N} format", "R-13.115", N, "text", '$"{$0}|{$0:7}|{$0:-7}|{$0:+}|{$0:07}|{$0:+07}|{$0:x}|{$0:12x}|{$0:012x}"',
        lambda a: "|".join([m.int_text(a), m.fmt_value("i", a, 0, 0, 0, 7, None, 0), m.fmt_value("i", a, 1, 0, 0, 7, None, 0),
                            m.fmt_value("i", a, 0, 1, 0, None, None, 0), m.fmt_value("i", a, 0, 0, 1, 7, None, 0),
                            m.fmt_value("i", a, 0, 1, 1, 7, None, 0), m.fmt_value("i", a, 0, 0, 0, None, None, 1),
                            m.fmt_value("i", a, 0, 0, 0, 12, None, 1), m.fmt_value("i", a, 0, 0, 1, 12, None, 1)]))
row("byte.toString", "R-13.11", "ui8", "text", "cast<byte>($0).toString()", str)

for N in m.FLOATS:
    row(f"{N}.toString", "R-13.11", N, "text", "$0.toString()", lambda x, N=N: m.float_text(N, x))
    row(f"{N}::parse", "R-13.11", f"float_digits:{N}", N, f"{N}::parse($0)", lambda s, N=N: m.float_parse(N, s))
    row(f"{N}::tryParse", "R-13.11", f"float_digits:{N}", N + "?", f"{N}::tryParse($0)",
        maybe(lambda s, N=N: m.float_parse(N, s)))
    row(f"{N}.abs", "R-13.11", N, N, "$0.abs()", abs)
    row(f"{N}.min", "R-13.11", f"{N} {N}", N, "$0.min($1)", m.float_min)
    row(f"{N}.max", "R-13.11", f"{N} {N}", N, "$0.max($1)", m.float_max)
    row(f"{N}.isNaN", "R-13.101", N, "bool", "$0.isNaN()", lambda x: x != x)
    row(f"{N}.isInfinite", "R-13.101", N, "bool", "$0.isInfinite()", math.isinf)
    row(f"{N}.isFinite", "R-13.101", N, "bool", "$0.isFinite()", math.isfinite)
    row(f"{N} format", "R-13.115", N, "text", '$"{$0}|{$0:9}|{$0:-9.2}|{$0:.0}|{$0:+.3}|{$0:09.1}|{$0:+012.2}|{$0:+08}"',
        lambda x, N=N: "|".join([m.float_text(N, x), m.fmt_value(N, x, 0, 0, 0, 9, None, 0),
                                 m.fmt_value(N, x, 1, 0, 0, 9, 2, 0), m.fmt_value(N, x, 0, 0, 0, None, 0, 0),
                                 m.fmt_value(N, x, 0, 1, 0, None, 3, 0), m.fmt_value(N, x, 0, 0, 1, 9, 1, 0),
                                 m.fmt_value(N, x, 0, 1, 1, 12, 2, 0), m.fmt_value(N, x, 0, 1, 1, 8, None, 0)]))

row("char.isLetter", "R-13.12", "letter", "bool", "$0.isLetter()", m.is_letter)
row("char.isDigit", "R-13.12", "assigned", "bool", "$0.isDigit()", lambda c: m.unicodedata.category(c) == "Nd")
row("char.isWhitespace", "R-13.12", "char", "bool", "$0.isWhitespace()", lambda c: c in m.WHITE)
row("char.isUpper", "R-13.12", "assigned", "bool", "$0.isUpper()", str.isupper)
row("char.isLower", "R-13.12", "assigned", "bool", "$0.isLower()", str.islower)
row("char.toUpper", "R-13.12", "assigned", "text", "$0.toUpper().toString()", m.char_upper)
row("char.toLower", "R-13.12", "assigned", "text", "$0.toLower().toString()", m.char_lower)
row("char.digitValue", "R-13.101", "char radix", "int?", "$0.digitValue($1)", m.digit_value)

row("string.substring", "R-13.13", "text position position", "text", "$0.substring($1, $2)", m.substring)
row("string.indexOf", "R-13.13", "repeated part", "int?", "$0.indexOf($1)", m.index_of)
row("string.indexOf(start)", "R-13.13", "repeated part position", "int?", "$0.indexOf($1, $2)", m.index_of)
row("string.startsWith", "R-13.13", "repeated part", "bool", "$0.startsWith($1)", str.startswith)
row("string.endsWith", "R-13.13", "repeated part", "bool", "$0.endsWith($1)", str.endswith)
row("string.contains", "R-13.13", "repeated part", "bool", "$0.contains($1)", lambda s, p: p in s)
row("string.split", "R-13.13", "repeated part", "texts", "$0.split($1)", m.split)
row("string.trim", "R-13.13", "text", "text", "$0.trim()", lambda s: m.trim_end(m.trim_start(s)))
row("string.trimStart", "R-13.98", "text", "text", "$0.trimStart()", m.trim_start)
row("string.trimEnd", "R-13.98", "text", "text", "$0.trimEnd()", m.trim_end)
row("string.toUpper", "R-13.13", "text", "text", "$0.toUpper()", str.upper)
row("string.toLower", "R-13.13", "text", "text", "$0.toLower()", str.lower)
row("string.replace", "R-13.13", "repeated part text", "text", "$0.replace($1, $2)", str.replace)
row("string.bytes", "R-13.13", "text", "bytes", "$0.bytes()", lambda s: s.encode("utf-8"))
row("string::fromUtf8", "R-13.13", "utf8", "text", "string::fromUtf8($0)", m.from_utf8)
row("string::join", "R-13.13", "text text", "text", 'string::join($0, $1.split("a"))', lambda a, b: a.join(m.split(b, "a")))
row("string.compare", "R-4.20", "text other_case", "int", "Value::order($0, $1)", lambda a, b: (a > b) - (a < b))
row("string.lastIndexOf", "R-13.98", "repeated part", "int?", "$0.lastIndexOf($1)", m.last_index_of)
row("string.lastIndexOf(start)", "R-13.98", "repeated part position", "int?", "$0.lastIndexOf($1, $2)", m.last_index_of)
row("string.isEmpty", "R-13.98", "text", "bool", "$0.isEmpty()", lambda s: s == "")
row("string.chars", "R-13.98", "text", "text", "Value::joined($0.chars())", str)
row("string.equalsIgnoreCase", "R-13.98", "text other_case", "bool", "$0.equalsIgnoreCase($1)",
    lambda a, b: m.compare_ignore_case(a, b) == 0)
row("string.compareIgnoreCase", "R-13.98", "text other_case", "int", "$0.compareIgnoreCase($1)", m.compare_ignore_case)

V = "new StringView($0)"
row("StringView.slice", "R-13.148", "text position position", "text", f"{V}.slice($1, $2).toString()", m.substring)
row("StringView.length", "R-13.148", "text position", "int", f"{V}.slice($1, $0.length).length()",
    lambda s, i: len(m.substring(s, i, len(s))))
row("StringView.charAt", "R-13.148", "text position", "text", f"{V}.charAt($1).toString()",
    lambda s, i: m.substring(s, i, i + 1))
row("StringView.indexOf", "R-13.148", "repeated part", "int?", f"{V}.indexOf($1)", m.index_of)
row("StringView.indexOf(start)", "R-13.98", "repeated part position", "int?", f"{V}.indexOf($1, $2)", m.index_of)
row("StringView.lastIndexOf", "R-13.98", "repeated part", "int?", f"{V}.lastIndexOf($1)", m.last_index_of)
row("StringView.contains", "R-13.98", "repeated part", "bool", f"{V}.contains($1)", lambda s, p: p in s)
row("StringView.startsWith", "R-13.148", "repeated part", "bool", f"{V}.startsWith($1)", str.startswith)
row("StringView.endsWith", "R-13.148", "repeated part", "bool", f"{V}.endsWith($1)", str.endswith)
row("StringView.split", "R-13.148", "repeated part", "texts", f"Value::texts({V}.split($1))", m.split)
row("StringView.splitOnce", "R-13.148", "repeated part", "texts?", f"Value::pair({V}.splitOnce($1))",
    lambda s, p: m.split_once(s, p) and list(m.split_once(s, p)))
row("StringView.trim", "R-13.148", "text", "text", f"{V}.trim().toString()", lambda s: m.trim_end(m.trim_start(s)))
row("StringView.trimStart", "R-13.98", "text", "text", f"{V}.trimStart().toString()", m.trim_start)
row("StringView.trimEnd", "R-13.148", "text", "text", f"{V}.trimEnd().toString()", m.trim_end)

row("StringBuilder", "R-13.14, R-13.98, R-13.108", "text char i64 f64", "text", "Value::build($0, $1, $2, $3)",
    lambda s, c, n, x: s + c + s + "\n" + m.int_text(n) + m.float_text("f64", x))
row("StringBuilder.truncate", "R-13.98", "text position", "text", "Value::cut($0, $1)", lambda s, n: m.substring(s, 0, n))

row("Fmt::padLeft", "R-13.15", "text small", "text", "Fmt::padLeft($0, $1)", m.pad_left)
row("Fmt::padRight", "R-13.15", "text small", "text", "Fmt::padRight($0, $1)", m.pad_right)
row("Fmt::padLeft(fill)", "R-13.101", "text small char", "text", "Fmt::padLeft($0, $1, $2)", m.pad_left)
row("Fmt::padRight(fill)", "R-13.101", "text small char", "text", "Fmt::padRight($0, $1, $2)", m.pad_right)
row("Fmt::hex(i64)", "R-13.15", "i64", "text", "Fmt::hex($0)", m.hex_i64)
row("Fmt::hex(ui32)", "R-13.15", "ui32", "text", "Fmt::hex($0)", m.hex_i64)
row("Fmt::hex(ui64)", "R-13.15", "ui64", "text", "Fmt::hex($0)", m.hex_i64)
row("Fmt::fixed", "R-13.15", "f64 places", "text", "Fmt::fixed($0, $1)", m.fixed)
row("Fmt::padZero", "R-13.15", "number_like small", "text", "Fmt::padZero($0, $1)", m.pad_zero)
row("Fmt::forceSign", "R-13.15", "number_like", "text", "Fmt::forceSign($0)", m.force_sign)
row("text format", "R-13.115", "text char flag", "text", '$"{$0:6}|{$0:-6}|{$1:3}|{$1:-3}|{$2:7}"',
    lambda s, c, b: "|".join([m.pad_left(s, 6), m.pad_right(s, 6), m.pad_left(c, 3), m.pad_right(c, 3),
                              m.pad_left("true" if b else "false", 7)]))

row("Math::sqrt", "R-13.28", "f64", "f64", "Math::sqrt($0)", lambda x: math.sqrt(x) if x >= 0 else math.nan)
row("Math::floor", "R-13.28", "f64", "f64", "Math::floor($0)", lambda x: m.to_whole(x, math.floor))
row("Math::ceil", "R-13.28", "f64", "f64", "Math::ceil($0)", lambda x: m.to_whole(x, math.ceil))
row("Math::trunc", "R-13.28", "f64", "f64", "Math::trunc($0)", lambda x: m.to_whole(x, math.trunc))
row("Math::round", "R-13.28", "f64", "f64", "Math::round($0)", lambda x: m.to_whole(x, m.half_away))
row("Math::clamp", "R-13.29", "f64 f64 f64", "f64", "Math::clamp($0, $1, $2)", m.clamp)
row("Math::toDegrees", "R-13.41", "f64", "f64", "Math::toDegrees($0)", lambda x: x * 180 / math.pi)
row("Math::toRadians", "R-13.41", "f64", "f64", "Math::toRadians($0)", lambda x: x * math.pi / 180)
row("Math::powInt", "R-13.101", "base exponent", "int", "Math::powInt($0, $1)", m.pow_int)
row("Math::gcd", "R-13.101", "i64 i64", "int", "Math::gcd($0, $1)", m.gcd)

row("Text::lines", "R-13.30", "line", "texts", "Text::lines($0)", m.lines)
row("Text::removePrefix", "R-13.30", "repeated part", "text", "Text::removePrefix($0, $1)", str.removeprefix)
row("Text::removeSuffix", "R-13.30", "repeated part", "text", "Text::removeSuffix($0, $1)", str.removesuffix)
row("Text::repeat", "R-13.30", "text small", "text", "Text::repeat($0, $1)", m.repeat)
row("Text::splitLimit", "R-13.30", "repeated part small", "texts", "Text::splitLimit($0, $1, $2)", m.split_limit)
row("Text::isBlank", "R-13.40", "text", "bool", "Text::isBlank($0)", lambda s: m.trim_start(s) == "")
row("Text::substringBefore", "R-13.40", "repeated part", "text", "Text::substringBefore($0, $1)", m.substring_before)
row("Text::substringAfter", "R-13.40", "repeated part", "text", "Text::substringAfter($0, $1)", m.substring_after)
row("Text::capitalize", "R-13.40", "text", "text", "Text::capitalize($0)", m.capitalize)
row("Text::toUpperCase", "R-13.40", "text", "text", "Text::toUpperCase($0)", str.upper)
row("Text::toLowerCase", "R-13.40", "text", "text", "Text::toLowerCase($0)", str.lower)

row("Base64::encode", "R-13.58", "blob", "text", "Base64::encode($0)", m.base64_encode)
row("Base64::encodeUrl", "R-13.58", "blob", "text", "Base64::encodeUrl($0)", lambda b: m.base64_encode(b, m.URL, ""))
row("Base64::decode", "R-13.58", "base64:std", "bytes", "Base64::decode($0)", m.base64_decode)
row("Base64::decodeUrl", "R-13.58", "base64:url", "bytes", "Base64::decodeUrl($0)",
    lambda s: m.base64_decode(s, m.URL, False))
row("Hex::encode", "R-13.59", "blob", "text", "Hex::encode($0)", bytes.hex)
row("Hex::decode", "R-13.59", "hexa", "bytes", "Hex::decode($0)", m.hex_decode)
row("Utf16::encode", "R-13.60", "flag text", "bytes", "Utf16::encode($1, $0)", lambda b, s: m.utf16_encode(s, b))
row("Utf16::decode", "R-13.60", "flag utf16", "text", "Utf16::decode($1, $0)", lambda b, d: m.utf16_decode(d, b))
row("Utf16::units", "R-13.60", "text", "units", "Utf16::units($0)", m.units_of)
row("Utf16::fromUnits", "R-13.60", "units", "text", "Utf16::fromUnits($0)", m.from_units)
row("Charsets::decode", "R-13.143", "charset charset_bytes", "text", "Charsets::decode($0, $1)", m.charset_decode)
row("Charsets::encode", "R-13.143", "charset charset_text", "bytes", "Charsets::encode($0, $1)", m.charset_encode)
row("Charsets::detect", "R-13.144", "head", "charset?", "Charsets::detect($0)", m.charset_detect)
row("Charsets::bom", "R-13.144", "charset", "bytes", "Charsets::bom($0)", lambda c: m.BOMS.get(c, b""))

row("Path::join", "R-13.20", "path path", "text", "Path::join($0, $1)", d.path_join)
row("Path::fileName", "R-13.20", "path", "text", "Path::fileName($0)", d.path_file_name)
row("Path::extension", "R-13.20", "path", "text", "Path::extension($0)", d.path_extension)
row("Path::parent", "R-13.20", "path", "text", "Path::parent($0)", d.path_parent)
row("Path.toString", "R-13.20", "path", "text", "new Path($0).toString()", d.path_text)
row("Path.relativeTo", "R-13.20", "path below", "text?", "new Path($1).relativeTo(new Path($0))?.toString()",
    lambda base, p: d.path_relative(p, base))

row("CommandLineParser.parse", "R-13.22", "words", "texts", "Value::commandLine($0)",
    lambda a: d.command_line(["-v", "--all"], ["first", "second"], a))
row("CommandLineParser.addFlag", "R-13.22", "flag_word", "text", "Value::flagName($0)", d.flag_name)

row("Random.nextUi64", "R-13.23", "seed count", "texts", "Value::randomNumbers($0, $1)", d.random_numbers)
row("Random.nextInt", "R-13.24", "seed bound", "texts", "Value::randomBelow($0, $1)", d.random_below)
row("Random.nextFloat", "R-13.24", "seed", "texts", "Value::randomMixed($0)", d.random_mixed)
row("Random.shuffle", "R-13.25", "seed count", "texts", "Value::randomShuffle($0, $1)", d.random_shuffle)

row("Json::parse", "R-13.35, R-13.36", "json", "text", "Json::stringify(Json::parse($0))", d.json_round)
row("Json::fromNumber", "R-13.34", "json_number", "text", "Json::fromNumber($0).asNumberText()", d.json_number)
row("Json::fromString", "R-13.36", "text", "text", "Json::stringify(Json::fromString($0))", d.json_string)

row("Sha256::hex", "R-13.46", "blob", "text", "Sha256::hex($0)", d.sha256)
row("Sha256::hexText", "R-13.46", "text", "text", "Sha256::hexText($0)", d.sha256)
row("Sha256.update", "R-13.46", "blob text count", "text", "Value::hashParts($0, $1, $2)",
    lambda b, t, n: d.sha256(*[b, t] * n))

row("Duration.toString", "R-13.47", "span", "text", "Duration::ofNanos($0).toString()", d.duration_text)
row("Duration.millis", "R-13.47", "span", "int", "Duration::ofNanos($0).millis()", lambda a: d.cut(a, 10**6))
row("Duration.seconds", "R-13.47", "span", "int", "Duration::ofNanos($0).seconds()", lambda a: d.cut(a, d.SECOND))
for name, unit in (("ofMillis", 10**6), ("ofSeconds", d.SECOND), ("ofMinutes", 60 * d.SECOND), ("ofHours", 3600 * d.SECOND)):
    row(f"Duration::{name}", "R-13.47", "factor", "int", f"Duration::{name}($0).nanos()", lambda a, unit=unit: d.of_unit(a, unit))
row("Duration.plus", "R-13.47", "span span", "int", "Duration::ofNanos($0).plus(Duration::ofNanos($1)).nanos()",
    lambda a, b: d.nanos(a + b))
row("Duration.minus", "R-13.47", "span span", "int", "Duration::ofNanos($0).minus(Duration::ofNanos($1)).nanos()",
    lambda a, b: d.nanos(a - b))
row("Duration.times", "R-13.47", "span factor", "int", "Duration::ofNanos($0).times($1).nanos()", lambda a, k: d.nanos(a * k))
row("Duration.negated", "R-13.47", "span", "int", "Duration::ofNanos($0).negated().nanos()", lambda a: d.nanos(-a))
row("Duration.compareTo", "R-13.47", "span span", "int", "Duration::ofNanos($0).compareTo(Duration::ofNanos($1)).sign()",
    lambda a, b: (a > b) - (a < b))

row("SystemTime.toString", "R-13.49", "moment", "text", "SystemTime::ofEpochNanos($0).toString()", lambda t: d.date_time_text(t, 0))
row("SystemTime.epochMillis", "R-13.49", "moment", "int", "SystemTime::ofEpochNanos($0).epochMillis()", lambda t: t // 10**6)
row("SystemTime.epochSeconds", "R-13.49", "moment", "int", "SystemTime::ofEpochNanos($0).epochSeconds()", lambda t: t // d.SECOND)
row("SystemTime::ofEpochMillis", "R-13.49", "factor", "int", "SystemTime::ofEpochMillis($0).epochNanos()",
    lambda a: d.of_unit(a, 10**6))
row("SystemTime::ofEpochSeconds", "R-13.49", "factor", "int", "SystemTime::ofEpochSeconds($0).epochNanos()",
    lambda a: d.of_unit(a, d.SECOND))
row("SystemTime.atOffset", "R-13.49", "moment zone", "text", "SystemTime::ofEpochNanos($0).atOffset($1).toString()", d.date_time_text)
row("SystemTime.plus", "R-13.49", "moment span", "int", "SystemTime::ofEpochNanos($0).plus(Duration::ofNanos($1)).epochNanos()",
    lambda a, b: d.nanos(a + b))
row("SystemTime.minus", "R-13.49", "moment span", "int", "SystemTime::ofEpochNanos($0).minus(Duration::ofNanos($1)).epochNanos()",
    lambda a, b: d.nanos(a - b))
row("SystemTime.since", "R-13.49", "moment moment", "int", "SystemTime::ofEpochNanos($0).since(SystemTime::ofEpochNanos($1)).nanos()",
    lambda a, b: d.nanos(a - b))
row("SystemTime::parse", "R-13.49, R-13.51", "iso", "int", "SystemTime::parse($0).epochNanos()", lambda s: int(d.date_time_parse(s)[1]))

row("DateTime::of", "R-13.50", "year calendar:month calendar:day calendar:hour calendar:minute calendar:minute calendar:nano zone",
    "texts", "Value::dateTime(DateTime::of($0, $1, $2, $3, $4, $5, $6, $7))", d.date_time_of)
row("DateTime::parse", "R-13.51", "iso", "texts", "Value::dateText(DateTime::parse($0))", d.date_time_parse)

row("TextReader::of", "R-13.140", "text_bytes:Utf8 lines_first", "texts", "Value::follow(TextReader::of(new BytesReader($0)), $1)",
    lambda b, n: d.text_lines(b, None, n))
row("TextReader::of(charset)", "R-13.146", "charset text_bytes lines_first", "texts",
    "Value::follow(TextReader::of(new BytesReader($1), $0), $2)", lambda c, b, n: d.text_lines(b, c, n))
row("TextReader::detect", "R-13.146", "bom_bytes lines_first", "texts", "Value::follow(TextReader::detect(new BytesReader($0)), $1)",
    d.text_detect)
row("TextWriter::of(charset)", "R-13.147", "charset charset_text", "bytes", "Value::writeText($0, $1)",
    lambda c, s: m.charset_encode(c, s + "\n") + m.charset_encode(c, s))
row("BufferedWriter", "R-13.138, R-13.139", "capacity write_sizes", "texts", "Value::bufferedWrites($0, $1)", d.buffered_writes)
row("BufferedReader", "R-13.138", "capacity length sizes", "texts", "Value::bufferedReads($0, $1, $2)", d.buffered_reads)

row("IpAddress::parse", "R-13.71", "address", "texts?", "Value::address($0)", d.ip)
row("SocketAddress::parse", "R-13.71", "address_port", "text?", "SocketAddress::parse($0)?.toString()", d.socket_address)
row("SocketAddress::of", "R-13.71", "port", "text", 'SocketAddress::of(Value::loopback(), $0).toString()', d.socket_port)
