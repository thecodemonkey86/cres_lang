"""Reference model of the pure functions of chapter 13 (M70): numbers, text, formats and encodings.

Written from the text of the rules only, never from an implementation. Every function carries the rule it follows, and
computes with exact arithmetic (Fraction) where the rule speaks of exact values. `FUNCTIONS` names each function with the
kinds of its arguments; `compare.py` draws random arguments of these kinds and compares the results with the runtimes.

Values: int, float (an f64; an f32 is a float that f32 represents), str without surrogates, bytes, bool, None, list and
tuple. Errors:

  Thrown(name, position)   an exception that a program can catch
  Failed(name)             a program error (R-9.2); `debug` is True if only the debug mode reports it

Out of the scope of the model, with the reason:

  isLetter of a character of the categories Mn, Mc and So: the property Other_Alphabetic is not in Python
  characters that Unicode added after version 15.0: the version of Python decides what it knows
  pow, exp, log, sin and the others of R-13.37 and R-13.41: depends on the platform (R-13.37)
"""

import math
import struct
import unicodedata
from fractions import Fraction

INTS = {"i8": (-2**7, 2**7 - 1), "i16": (-2**15, 2**15 - 1), "i32": (-2**31, 2**31 - 1), "i64": (-2**63, 2**63 - 1),
        "ui8": (0, 2**8 - 1), "ui16": (0, 2**16 - 1), "ui32": (0, 2**32 - 1), "ui64": (0, 2**64 - 1)}
BITS = {"i8": 8, "i16": 16, "i32": 32, "i64": 64, "ui8": 8, "ui16": 16, "ui32": 32, "ui64": 64}
# bits of the mantissa with the hidden one, and the exponent of the smallest subnormal number
FLOATS = {"f32": (24, -149, 2**128 - 2**104), "f64": (53, -1074, 2**1024 - 2**971)}


class Thrown(Exception):
    def __init__(self, name, position=None):
        self.name, self.position = name, position


class Failed(Exception):
    def __init__(self, name, debug=False, release=None):
        self.name, self.debug, self.release = name, debug, release


# --- numbers (R-13.11, R-13.101) ---------------------------------------------------------------------------------------

def overflow(ty, v):
    """R-4.14: a program error in debug mode, modulo 2^n in release mode"""
    lo, hi = INTS[ty]
    if lo <= v <= hi:
        return v
    w = v % 2**BITS[ty]
    raise Failed("OverflowError", debug=True, release=w if w <= hi else w - 2**BITS[ty])


def digit(c):
    return "0123456789abcdefghijklmnopqrstuvwxyz".find(c.lower()) if c.isascii() else -1


def int_parse(ty, s, radix=None):
    """an optional `-` (no `+`), decimal digits or `0x` and hex digits; with a radix only digits, no prefix"""
    if radix is not None and not 2 <= radix <= 36:
        raise Thrown("ArgumentException")
    neg, t = s.startswith("-"), s[1:] if s.startswith("-") else s
    if radix is None:
        radix = 10
        if t.startswith("0x"):
            radix, t = 16, t[2:]
    if not t or any(not 0 <= digit(c) < radix for c in t):
        raise Thrown("FormatException")
    v = 0
    for c in t:
        v = v * radix + digit(c)
    v = -v if neg else v
    if not INTS[ty][0] <= v <= INTS[ty][1]:
        raise Thrown("FormatException")
    return v


def int_text(v, radix=10):
    if not 2 <= radix <= 36:
        raise Thrown("ArgumentException")
    out, n = "", abs(v)
    while n or not out:
        out, n = "0123456789abcdefghijklmnopqrstuvwxyz"[n % radix] + out, n // radix
    return "-" + out if v < 0 else out


def in_range(ty, v):
    """tryAdd, trySub, tryMul: the mathematical result, or null"""
    return v if INTS[ty][0] <= v <= INTS[ty][1] else None


def pattern(ty, v):
    return v % 2**BITS[ty]


def leading_zeros(ty, v):
    return BITS[ty] - pattern(ty, v).bit_length()


def trailing_zeros(ty, v):
    p = pattern(ty, v)
    return BITS[ty] if p == 0 else (p & -p).bit_length() - 1


def sign(v):
    return (v > 0) - (v < 0)


def negative(x):
    return math.copysign(1.0, x) < 0


def round_to(ty, q):
    """the nearest number of the type to the fraction q >= 0, a middle to the even mantissa; None if it is not finite"""
    p, low, top = FLOATS[ty]
    if q == 0:
        return 0.0
    e = q.numerator.bit_length() - q.denominator.bit_length() - p      # 2^(p-1) <= q / 2^e < 2^(p+1)
    while q >= Fraction(2) ** (e + p):
        e += 1
    e = max(e, low)
    m = q / Fraction(2) ** e
    n = m.numerator // m.denominator
    rest = m - n
    if rest > Fraction(1, 2) or rest == Fraction(1, 2) and n % 2:
        n += 1
    v = Fraction(n) * Fraction(2) ** e
    return None if v > top else float(v)


def float_parse(ty, s):
    """like an integer, or digits, point, digits and an optional exponent, or NaN, Infinity and -Infinity"""
    if s in ("NaN", "Infinity", "-Infinity"):
        return float(s)
    neg, t = s.startswith("-"), s[1:] if s.startswith("-") else s
    digits = lambda u: u != "" and all(c in "0123456789" for c in u)  # noqa: E731
    if t.startswith("0x") and t[2:] and all(0 <= digit(c) < 16 for c in t[2:]):
        q = Fraction(int(t[2:], 16))
    elif digits(t):
        q = Fraction(int(t))
    else:
        mantissa, exponent = t, 0
        for mark in "eE":
            if mark in t:
                mantissa, _, x = t.partition(mark)
                if not digits(x[1:] if x[:1] in ("+", "-") else x):
                    raise Thrown("FormatException")
                exponent = int(x)
        whole, point, part = mantissa.partition(".")
        if not point or not digits(whole) or not digits(part):
            raise Thrown("FormatException")
        size = len((whole + part).lstrip("0")) + exponent - len(part)     # q < 10^size
        if int(whole + part) == 0 or size < -400:
            q = Fraction(0)
        elif size > 400:
            raise Thrown("FormatException")
        else:
            q = Fraction(int(whole + part)) * Fraction(10) ** (exponent - len(part))
    v = round_to(ty, q)
    if v is None:
        raise Thrown("FormatException")
    return -v if neg else v


def neighbours(ty, x):
    """(lower end, upper end, whether the ends round to x) of the numbers that parse rounds to x > 0"""
    p, low, top = FLOATS[ty]
    m, e = math.frexp(x)
    q = Fraction(x)
    e = max(e - p, low)
    n = q / Fraction(2) ** e
    assert n.denominator == 1
    n = n.numerator
    half = Fraction(2) ** e / 2
    below = half / 2 if n == 2 ** (p - 1) and e > low else half
    return q - below, q + half, n % 2 == 0


def float_text(ty, x):
    """the fewest digits among the decimals that parse rounds to x, of several the nearest, of two the even one"""
    if x != x:
        return "NaN"
    if math.isinf(x):
        return "-Infinity" if x < 0 else "Infinity"
    minus = "-" if negative(x) else ""
    if x == 0:
        return minus + "0"
    q = Fraction(abs(x))
    lo, hi, ends = neighbours(ty, abs(x))
    high = math.floor(math.log10(abs(x))) + 1
    while q >= Fraction(10) ** high:
        high += 1
    while q < Fraction(10) ** (high - 1):
        high -= 1                         # 10^(high-1) <= q < 10^high
    for count in range(1, 800):
        unit = Fraction(10) ** (high - count)
        n = (q / unit).numerator // (q / unit).denominator
        fit = [k for k in (n, n + 1) if (lo <= k * unit <= hi if ends else lo < k * unit < hi)]
        if fit:
            k = min(fit, key=lambda k: (abs(k * unit - q), k % 2))
            break
    digits = str(k)
    exp = high - count
    while digits.endswith("0"):
        digits, exp = digits[:-1], exp + 1
    if exp >= 0:
        return minus + digits + "0" * exp
    digits = digits.rjust(-exp + 1, "0")
    return minus + digits[:exp] + "." + digits[exp:]


def float_min(a, b):
    """NaN as soon as one is NaN; of two equal ones the receiver"""
    return math.nan if a != a or b != b else b if b < a else a


def float_max(a, b):
    return math.nan if a != a or b != b else b if b > a else a


# --- characters (R-13.12) ------------------------------------------------------------------------------------------------

WHITE = set(map(chr, [*range(9, 14), 0x20, 0x85, 0xA0, 0x1680, *range(0x2000, 0x200B), 0x2028, 0x2029, 0x202F, 0x205F,
                      0x3000]))
# characters whose full mapping has several characters and that have a simple one too (UnicodeData, field 12)
SIMPLE_UPPER = {0x1FB3: 0x1FBC, 0x1FC3: 0x1FCC, 0x1FF3: 0x1FFC}
for _a, _b in ((0x1F80, 0x1F88), (0x1F90, 0x1F98), (0x1FA0, 0x1FA8)):
    SIMPLE_UPPER.update({_a + _i: _b + _i for _i in range(8)})


def capitalize(s):
    """R-13.40: the first character in upper case, the rest on its own in lower case"""
    return s[:1].upper() + s[1:].lower()


def char_upper(c):
    if ord(c) in SIMPLE_UPPER:
        return chr(SIMPLE_UPPER[ord(c)])
    u = c.upper()
    return u if len(u) == 1 else c


def char_lower(c):
    if c == "\u0130":
        return "i"                        # the simple mapping of the capital I with a dot
    u = c.lower()
    return u if len(u) == 1 else c


def is_letter(c):
    cat = unicodedata.category(c)
    assert cat not in ("Mn", "Mc", "So"), "out of scope"
    return cat[0] == "L" or cat == "Nl"


def digit_value(c, radix):
    if not 2 <= radix <= 36:
        raise Thrown("ArgumentException")
    d = digit(c)
    return d if 0 <= d < radix else None


# --- text (R-13.13, R-13.98, R-13.148) ---------------------------------------------------------------------------------

def check_index(i, n):
    """a position from 0 to n"""
    if not 0 <= i <= n:
        raise Failed("IndexError")


def substring(s, start, end):
    if not 0 <= start <= end <= len(s):
        raise Failed("IndexError")
    return s[start:end]


def index_of(s, part, start=0):
    check_index(start, len(s))
    i = s.find(part, start)
    return None if i < 0 else i


def last_index_of(s, part, start=None):
    if start is not None:
        check_index(start, len(s))
    for i in range(len(s) if start is None else start, -1, -1):
        if s.startswith(part, i):
            return i
    return None


def split(s, sep):
    """empty parts stay; the empty separator hits before every character and at the end"""
    if sep == "":
        return [""] + list(s) + [""]
    return s.split(sep)


def split_once(s, sep):
    i = s.find(sep)
    return None if i < 0 else (s[:i], s[i + len(sep):])


def trim_start(s):
    i = 0
    while i < len(s) and s[i] in WHITE:
        i += 1
    return s[i:]


def trim_end(s):
    n = len(s)
    while n and s[n - 1] in WHITE:
        n -= 1
    return s[:n]


def from_utf8(b):
    try:
        return b.decode("utf-8")
    except UnicodeDecodeError:
        raise Thrown("FormatException") from None


def compare_ignore_case(a, b):
    x, y = [char_lower(c) for c in a], [char_lower(c) for c in b]
    return (x > y) - (x < y)


# --- Text (R-13.30, R-13.40) ---------------------------------------------------------------------------------------------

def lines(s):
    """`\\n` separates, a `\\r` right before it is left out; a final `\\n` adds no line"""
    if s == "":
        return []
    parts = s.split("\n")
    last = parts.pop()
    return [p[:-1] if p.endswith("\r") else p for p in parts] + ([last] if last else [])


def repeat(s, n):
    if n < 0:
        raise Failed("FailError")
    return s * n


def split_limit(s, sep, limit):
    if limit < 1 or sep == "":
        raise Failed("FailError")
    return s.split(sep, limit - 1)


def substring_before(s, d):
    if d == "":
        raise Failed("FailError")
    return s.split(d, 1)[0]


def substring_after(s, d):
    if d == "":
        raise Failed("FailError")
    return s.split(d, 1)[1] if d in s else ""


# --- Fmt (R-13.15, R-13.101) -----------------------------------------------------------------------------------------------

def pad_left(s, width, fill=" "):
    return fill * (width - len(s)) + s


def pad_right(s, width, fill=" "):
    return s + fill * (width - len(s))


def hex_i64(n):
    return "%x" % (n % 2**64)


def fixed(x, digits):
    """the exact value with this number of decimals, a middle to the even digit; the sign stays, also before zero"""
    if digits < 0:
        raise Thrown("ArgumentException")
    if x != x or math.isinf(x):
        return float_text("f64", x)
    q = Fraction(abs(x)) * 10**digits
    n = q.numerator // q.denominator
    rest = q - n
    if rest > Fraction(1, 2) or rest == Fraction(1, 2) and n % 2:
        n += 1
    t = str(n).rjust(digits + 1, "0")
    if digits:
        t = t[:-digits] + "." + t[-digits:]
    return ("-" if negative(x) else "") + t


def pad_zero(s, width):
    """zeros behind a leading sign; a text that does not go on with a digit gets spaces"""
    head = s[:1] if s[:1] in ("-", "+") else ""
    rest = s[len(head):]
    if not ("0" <= rest[:1] <= "9"):
        return pad_left(s, width)
    return head + "0" * (width - len(s)) + rest


def force_sign(s):
    return s if s.startswith("-") or s == "NaN" else "+" + s


def fmt_value(ty, v, minus, plus, zero, width, places, hexa):
    """a placeholder with a format (R-13.115): first the text, then `+`, last the padding"""
    if places is not None:
        t = fixed(v, places)
    elif hexa:
        t = int_text(v, 16)
    elif ty in FLOATS:
        t = float_text(ty, v)
    else:
        t = v if ty == "string" else int_text(v)
    if plus:
        t = force_sign(t)
    if width is None:
        return t
    return pad_zero(t, width) if zero else pad_right(t, width) if minus else pad_left(t, width)


# --- Math (R-13.28, R-13.29, R-13.41, R-13.101) ------------------------------------------------------------------------------

def to_whole(x, f):
    """a rounding function: NaN, the infinities and the zeros stay; a negative value that gives zero gives -0"""
    if x != x or math.isinf(x) or x == 0:
        return x
    return math.copysign(float(f(Fraction(x))), x)


def half_away(q):
    n = math.floor(abs(q) + Fraction(1, 2))
    return n if q >= 0 else -n


def clamp(x, lo, hi):
    if not lo <= hi:
        raise Failed("FailError")
    return x if x != x else lo if x < lo else hi if x > hi else x


def pow_int(x, n):
    if n < 0:
        raise Failed("FailError")
    if n > 4096 and abs(x) > 1:           # the exact value would be too long; modulo 2^64 is enough
        w = pow(x, n, 2**64)
        raise Failed("OverflowError", debug=True, release=w if w < 2**63 else w - 2**64)
    return overflow("i64", (x ** n if abs(x) > 1 or n < 2 else x if n % 2 else x * x))


def gcd(a, b):
    return overflow("i64", math.gcd(a, b))


# --- encodings (R-13.58 to R-13.60, R-13.143, R-13.144) -----------------------------------------------------------------

STANDARD = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
URL = STANDARD[:-2] + "-_"


def base64_encode(data, alphabet=STANDARD, pad="="):
    out = ""
    for i in range(0, len(data), 3):
        g = data[i:i + 3]
        n = int.from_bytes(g + bytes(3 - len(g)), "big")
        t = "".join(alphabet[n >> s & 63] for s in (18, 12, 6, 0))
        out += t[:len(g) + 1] + pad * (3 - len(g))
    return out


def base64_decode(s, alphabet=STANDARD, padded=True):
    """Strict (V-13.52): the padding is needed (`padded`) or may be left out, unused bits are 0, nothing else is allowed.
    The position is that of the first character that does not fit, text.length if something is missing; if the form is
    right and only the unused bits are not 0, that of the last digit."""
    digits = 0
    while digits < len(s) and s[digits] in alphabet:
        digits += 1
    rest = digits % 4
    pad = 4 - rest if rest > 1 else 0
    if pad and (padded or digits < len(s)):
        for i in range(digits, digits + pad):
            if i == len(s) or s[i] != "=":
                raise Thrown("EncodingException", i)
        digits += pad
    if rest == 1 or digits < len(s):
        raise Thrown("EncodingException", digits)
    digits -= pad if len(s) == digits and s.endswith("=") else 0
    bits = 0
    for c in s[:digits]:
        bits = bits << 6 | alphabet.index(c)
    unused = digits * 6 % 8
    if bits & (1 << unused) - 1:
        raise Thrown("EncodingException", digits - 1)
    return (bits >> unused).to_bytes(digits * 6 // 8, "big")


def hex_decode(s):
    for i, c in enumerate(s):
        if c not in "0123456789abcdefABCDEF":
            raise Thrown("EncodingException", i)
    if len(s) % 2:
        raise Thrown("EncodingException", len(s))
    return bytes(int(s[i:i + 2], 16) for i in range(0, len(s), 2))


def units_of(s):
    out = []
    for c in map(ord, s):
        out += [c] if c < 0x10000 else [0xD800 + (c - 0x10000 >> 10), 0xDC00 + (c - 0x10000 & 0x3FF)]
    return out


def from_units(units, size=1):
    """the position counts in the units of the input (F-53): size 1 in ui16, 2 in bytes"""
    out, i = "", 0
    while i < len(units):
        u = units[i]
        if 0xD800 <= u < 0xDC00 and i + 1 < len(units) and 0xDC00 <= units[i + 1] < 0xE000:
            out += chr(0x10000 + (u - 0xD800 << 10) + units[i + 1] - 0xDC00)
            i += 2
        elif 0xD800 <= u < 0xE000:
            raise Thrown("EncodingException", i * size)
        else:
            out += chr(u)
            i += 1
    return out


def utf16_encode(s, big):
    return b"".join(u.to_bytes(2, "big" if big else "little") for u in units_of(s))


def utf16_decode(data, big):
    units = [int.from_bytes(data[i:i + 2], "big" if big else "little") for i in range(0, len(data) - 1, 2)]
    if len(data) % 2:
        from_units(units, 2)              # an earlier error comes first
        raise Thrown("EncodingException", len(data) - 1)
    return from_units(units, 2)


def first_bad_utf8(b):
    """the first byte of the first sequence that RFC 3629 does not allow"""
    i = 0
    while i < len(b):
        for n in range(1, 5):
            try:
                b[i:i + n].decode("utf-8")
                break
            except UnicodeDecodeError:
                continue
        else:
            return i
        i += n
    return None


CP1252 = dict(zip([0x80, *range(0x82, 0x8D), 0x8E, *range(0x91, 0x9D), 0x9E, 0x9F],
                  "\u20ac\u201a\u0192\u201e\u2026\u2020\u2021\u02c6\u2030\u0160\u2039\u0152\u017d\u2018\u2019\u201c\u201d"
                  "\u2022\u2013\u2014\u02dc\u2122\u0161\u203a\u0153\u017e\u0178"))
CHARSETS = ("Utf8", "Utf16Le", "Utf16Be", "Latin1", "Windows1252", "Ascii")
BOMS = {"Utf8": b"\xef\xbb\xbf", "Utf16Le": b"\xff\xfe", "Utf16Be": b"\xfe\xff"}


def table(charset):
    """byte -> character"""
    if charset == "Ascii":
        return {v: chr(v) for v in range(0x80)}
    t = {v: chr(v) for v in range(0x100)}
    if charset == "Windows1252":
        for v in range(0x80, 0xA0):
            del t[v]
        t.update(CP1252)
    return t


def charset_decode(charset, data):
    if charset == "Utf8":
        bad = first_bad_utf8(data)
        if bad is not None:
            raise Thrown("EncodingException", bad)
        return data.decode("utf-8")
    if charset.startswith("Utf16"):
        return utf16_decode(data, charset == "Utf16Be")
    t = table(charset)
    for i, v in enumerate(data):
        if v not in t:
            raise Thrown("EncodingException", i)
    return "".join(t[v] for v in data)


def charset_encode(charset, s):
    if charset == "Utf8":
        return s.encode("utf-8")
    if charset.startswith("Utf16"):
        return utf16_encode(s, charset == "Utf16Be")
    t = {c: v for v, c in table(charset).items()}
    for i, c in enumerate(s):
        if c not in t:
            raise Thrown("EncodingException", i)
    return bytes(t[c] for c in s)


def charset_detect(head):
    return next((c for c, b in BOMS.items() if head.startswith(b)), None)
