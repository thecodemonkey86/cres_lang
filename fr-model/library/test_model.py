"""Checks of the reference model of the pure functions of chapter 13 (M70).

Run:  python -X utf8 fr-model/library/test_model.py

  (a) the examples in the text of the rules
  (b) the model against other implementations of the same standards: the numbers of Python, its base64, its codecs, its
      json, its calendar and its addresses
  (c) laws: reading what was written gives the value back, a part found is at its position, the padding has its width
  (d) every row of the table has a defined rule, and its arguments can be drawn without leaving the scope of the model
  (e) every function of the classes of the library that compute is in the table or has a reason why it is not
"""

import base64
import datetime
import ipaddress
import json
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.dirname(HERE))

from library import data as d  # noqa: E402
from library import model as m  # noqa: E402
from library import table  # noqa: E402

DRAWS = 300
CHAPTERS = ["Cres Standard Library", "Cres Types", "Cres Statements and Expressions"]
STD = os.path.join(ROOT, "cresc", "std", "cres")
CLASSES = {"math/Math": ["Math"], "text/Text": ["Text"], "fmt/Fmt": ["Fmt"], "hash/Sha256": ["Sha256"],
           "encoding/Encoding": ["Base64", "Hex", "Utf16", "Charsets"]}
LEFT_OUT = {
    "Math::pow": "transcendental: the last bits depend on the platform (R-13.37)",
    "Math::exp": "transcendental (R-13.37)", "Math::log": "transcendental (R-13.37)",
    "Math::sin": "transcendental (R-13.37)", "Math::cos": "transcendental (R-13.37)",
    "Math::tan": "transcendental (R-13.37)", "Math::log10": "transcendental (R-13.41)",
    "Math::hypot": "transcendental (R-13.41)", "Math::atan2": "transcendental (R-13.41)",
    "Math::sinh": "transcendental (R-13.41)", "Math::cosh": "transcendental (R-13.41)",
    "Math::tanh": "transcendental (R-13.41)",
}

failures, done = [], {}


def check(part, name, got, want):
    done[part] = done.get(part, 0) + 1
    same = got == want or (got != got and want != want)
    if not same or isinstance(got, float) and got == got and math.copysign(1, got) != math.copysign(1, want):
        failures.append(f"({part}) {name}: {got!r}, expected {want!r}")


def result(f, *args):
    """the value or the name of the exception or program error"""
    try:
        return f(*args)
    except (m.Thrown, m.Failed) as e:
        return e.name


ROWS = {r[0]: r for r in table.ROWS}


def call(name, *args):
    return result(ROWS[name][5], *args)


# ---- (a)

EXAMPLES = [
    ("f64.toString", [0.1], "0.1"), ("f64.toString", [1e21], "1" + "0" * 21), ("f64.toString", [5e-324], "0." + "0" * 323 + "5"),
    ("f64.toString", [-0.0], "-0"), ("f64.toString", [math.nan], "NaN"), ("f64.toString", [-math.inf], "-Infinity"),
    ("i32::parse", ["2147483648"], "FormatException"), ("i32::parse", ["-2147483648"], -2147483648),
    ("i64::parse", ["0x1F"], 31), ("i64::parse", ["+5"], "FormatException"), ("i64::parse", ["1_000"], "FormatException"),
    ("i64::parse", ["-0x10"], -16), ("f64::parse", ["1."], "FormatException"), ("f64::parse", [".5"], "FormatException"),
    ("i64::parse(radix)", [2, "101"], 5), ("i64::parse(radix)", [37, "1"], "ArgumentException"),
    ("i64.toString(radix)", [-255, 16], "-ff"), ("i32.leadingZeros", [0], 32), ("i8.popCount", [-1], 8),
    ("i32.trailingZeros", [0], 32), ("i64.sign", [-7], -1),
    ("string.toUpper", ["stra\u00dfe"], "STRASSE"), ("char.toUpper", ["\u00df"], "\u00df"),
    ("char.toUpper", ["\u1f80"], "\u1f88"), ("string.toUpper", ["\u1f80"], "\u1f08\u0399"),
    ("string.toLower", ["\u039f\u03a3"], "\u03bf\u03c2"),
    ("string.indexOf", ["abc", ""], 0), ("string.replace", ["abc", "", "-"], "-a-b-c-"),
    ("string.split", ["a,,b", ","], ["a", "", "b"]), ("string.split", ["", ","], [""]),
    ("string.lastIndexOf", ["abab", "ab"], 2), ("string.lastIndexOf", ["abc", ""], 3),
    ("string.substring", ["abc", 2, 1], "IndexError"),
    ("StringView.splitOnce", ["a=b=c", "="], ["a", "b=c"]),
    ("Fmt::hex(i64)", [-1], "f" * 16), ("Fmt::hex(ui32)", [255], "ff"),
    ("Fmt::fixed", [2.5, 0], "2"), ("Fmt::fixed", [0.125, 2], "0.12"), ("Fmt::fixed", [-0.001, 2], "-0.00"),
    ("Fmt::fixed", [1.0, -1], "ArgumentException"),
    ("Fmt::padZero", ["-42", 5], "-0042"), ("Fmt::padZero", ["NaN", 5], "  NaN"),
    ("Fmt::forceSign", ["5"], "+5"), ("Fmt::forceSign", ["NaN"], "NaN"), ("Fmt::forceSign", ["0"], "+0"),
    ("Fmt::padLeft", ["abcd", 2], "abcd"), ("Fmt::padLeft", ["a", -1], "a"),
    ("Math::round", [2.5], 3.0), ("Math::round", [-2.5], -3.0), ("Math::ceil", [-0.5], -0.0),
    ("Math::floor", [0.5], 0.0), ("Math::sqrt", [-1.0], math.nan), ("Math::sqrt", [-0.0], -0.0),
    ("Math::clamp", [5.0, 1.0, 3.0], 3.0), ("Math::clamp", [5.0, 3.0, 1.0], "FailError"),
    ("Math::clamp", [5.0, math.nan, 1.0], "FailError"),
    ("Math::powInt", [2, 10], 1024), ("Math::powInt", [0, 0], 1), ("Math::gcd", [-12, 18], 6), ("Math::gcd", [0, 0], 0),
    ("Text::lines", ["a\nb\n"], ["a", "b"]), ("Text::lines", ["a\r\n\n"], ["a", ""]), ("Text::lines", [""], []),
    ("Text::splitLimit", ["a,b,c", ",", 2], ["a", "b,c"]), ("Text::splitLimit", ["a", ",", 0], "FailError"),
    ("Text::repeat", ["ab", 0], ""), ("Text::repeat", ["a", -1], "FailError"),
    ("Text::substringBefore", ["a.b", "."], "a"), ("Text::substringAfter", ["ab", "."], ""),
    ("Base64::encode", [b"A"], "QQ=="), ("Base64::encodeUrl", [b"A"], "QQ"), ("Base64::encodeUrl", [b"\xfb\xff"], "-_8"),
    ("Base64::decode", ["QQ"], "EncodingException"), ("Base64::decodeUrl", ["QQ"], b"A"), ("Base64::decodeUrl", ["QQ=="], b"A"),
    ("Hex::decode", ["00g"], "EncodingException"), ("Hex::encode", [b"\x0a\xff"], "0aff"),
    ("Utf16::encode", [True, "\U0001f600"], b"\xd8\x3d\xde\x00"), ("Utf16::decode", [True, b"\xfe\xff\x00A"], "\ufeffA"),
    ("Charsets::decode", ["Windows1252", b"\x80"], "\u20ac"), ("Charsets::decode", ["Windows1252", b"\x81"], "EncodingException"),
    ("Charsets::encode", ["Latin1", "\u20ac"], "EncodingException"), ("Charsets::detect", [b"\xff\xfeA"], "Utf16Le"),
    ("Charsets::detect", [b"\xef\xbb"], None), ("Charsets::bom", ["Ascii"], b""),
    ("Path::join", ["a", "/b"], "a//b"), ("Path::join", ["a", ""], "a/"), ("Path::join", ["", ""], ""),
    ("Path::extension", ["a.tar.gz"], "gz"), ("Path::extension", [".bashrc"], ""), ("Path::extension", ["a."], ""),
    ("Path::parent", ["a/b"], "a"), ("Path::parent", ["a/b/"], "a/b"), ("Path::parent", ["a"], ""), ("Path::parent", ["/a"], "/"),
    ("Path::parent", ["C:/Windows"], "C:/"), ("Path::parent", ["//server/share/a"], "//server/share/"),
    ("Path.toString", [""], "."), ("Path.toString", ["../a/./b//../c"], "../a/c"), ("Path.toString", ["/../a"], "/a"),
    ("Path.relativeTo", ["app", "app/src/main.cres"], "src/main.cres"), ("Path.relativeTo", ["app", "app"], "."),
    ("Path.relativeTo", ["app", "b"], None), ("Path.relativeTo", ["app", "App/a"], None),
    ("CommandLineParser.parse", [["a", "-5"]], ["error"]), ("CommandLineParser.parse", [["a", "-"]], ["ok", "a", "-"]),
    ("CommandLineParser.parse", [["a", "--", "-h"]], ["ok", "a", "-h"]), ("CommandLineParser.parse", [["--x", "-h"]], ["help"]),
    ("CommandLineParser.addFlag", ["-"], "ArgumentException"),
    ("Json::parse", [' {"a" : [1.0, null]} '], '{"a":[1.0,null]}'), ("Json::parse", ["[1,]"], "JsonParseException"),
    ("Json::parse", ['{"a":1,"\\u0061":2}'], "JsonParseException"), ("Json::parse", ['"\\ud83d\\ude00"'], '"\U0001f600"'),
    ("Json::parse", ["[" * 128 + "]" * 128], "[" * 128 + "]" * 128), ("Json::parse", ["[" * 129 + "]" * 129], "JsonParseException"),
    ("Json::fromNumber", [" 1"], "JsonParseException"), ("Json::fromNumber", ["1E400"], "1E400"),
    ("Json::fromString", ['"\\/\n\x7f'], '"\\"\\\\/\\u000a\x7f"'),
    ("Sha256::hexText", ["abc"], "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"),
    ("Duration.toString", [0], "PT0S"), ("Duration.toString", [-90 * 10**9], "-PT1M30S"), ("Duration.toString", [90000 * 10**9], "PT25H"),
    ("Duration.toString", [1500 * 10**6], "PT1.5S"), ("Duration.millis", [-1999999], -1), ("SystemTime.epochMillis", [-1], -1),
    ("SystemTime.toString", [0], "1970-01-01T00:00:00Z"), ("SystemTime.toString", [-2**63], "1677-09-21T00:12:43.145224192Z"),
    ("SystemTime.toString", [2**63 - 1], "2262-04-11T23:47:16.854775807Z"),
    ("DateTime::of", [2024, 2, 29, 0, 0, 0, 0, 0], ["2024-02-29T00:00:00Z", "4", "60", "1709164800000000000"]),
    ("DateTime::of", [1900, 2, 29, 0, 0, 0, 0, 0], "ArgumentException"),
    ("SystemTime::parse", ["1970-01-01T00:00:00-00:00"], 0), ("SystemTime::parse", ["1970-01-01t00:00:00Z"], "FormatException"),
    ("SystemTime::parse", ["1970-01-01T00:00Z"], "FormatException"), ("SystemTime::parse", ["1970-01-01T00:00:00.1234567890Z"], "FormatException"),
    ("TextReader::of", [b"a\r\nb\r", 0], ["=a\r\nb\r", "=", "null"]), ("TextReader::of", [b"a\r\nb\r", 2], ["=a", "=b\r", "=", "=", "null"]),
    ("TextReader::of", [b"\xff\nb", 0], ["!FormatException", "!FormatException", "!FormatException", "=b", "null"]),
    ("TextReader::of(charset)", ["Utf16Be", b"\x00a\x0a\x0d\x00\n\x00", 2], ["=a\u0a0d", "!EncodingException 6", "=", "=", "null"]),
    ("TextReader::detect", [b"\xfe\xff\x00a", 1], ["=a", "=", "=", "null"]),
    ("BufferedWriter", [4, [4, 1, 9, -1]], ["4", "1", "9", "flush"]), ("BufferedReader", [4, 9, [1, 5, 5, 4]], ["1", "3", "5", "0"]),
    ("IpAddress::parse", ["2001:DB8:0:0:1:0:0:1"], ["2001:db8::1:0:0:1", "v6", "-"]), ("IpAddress::parse", ["01.2.3.4"], None),
    ("IpAddress::parse", ["::ffff:1.2.3.4"], ["::ffff:102:304", "v6", "-"]), ("IpAddress::parse", ["::1%1"], None),
    ("SocketAddress::parse", ["[::1]:80"], "[::1]:80"), ("SocketAddress::parse", ["::1:80"], None), ("SocketAddress::of", [65536], "ArgumentException"),
]


def position(f, *args):
    try:
        f(*args)
    except m.Thrown as e:
        return e.position
    return None


POSITIONS = [                             # R-13.59, R-13.60
    (m.hex_decode, ["00g"], 2), (m.hex_decode, ["abc"], 3), (m.from_units, [[0x41, 0xDC00]], 1),
    (m.utf16_decode, [b"\x00A\xdc\x00", True], 2), (m.utf16_decode, [b"\x00A\xdc", True], 2),
    (d.json_parse, ["1\r\n\r\n x"], "3:2"), (d.json_parse, ["[1"], "1:3"), (d.json_parse, ['{"a":1, "a":2}'], "1:9"),
    (d.json_parse, ["[" * 129], "1:129"), (d.json_parse, ["\U0001f600"], "1:1"), (d.json_parse, ['"\U0001f600'], "1:3"),
]


def examples():
    for name, args, want in EXAMPLES:
        check("a", f"{name}{tuple(args)!r}", call(name, *args), want)
    for f, args, want in POSITIONS:
        check("a", f"position of {f.__name__}{tuple(args)!r}", position(f, *args), want)


# ---- (b) and (c)

def digits(s):
    """the digits of a number and the power of ten of the last one"""
    s = s.lower().lstrip("-")
    s, _, e = s.partition("e")
    whole, _, part = s.partition(".")
    d, e = (whole + part).lstrip("0"), int(e or 0) - len(part)
    return (d.rstrip("0"), e + len(d) - len(d.rstrip("0"))) if d.strip("0") else ("", 0)


def standards(draw):
    x = draw.f64()
    if math.isfinite(x):
        check("b", f"digits of {x!r}", digits(m.float_text("f64", x)), digits(repr(x)))
        k = draw.r.randint(0, 20)
        check("b", f"fixed({x!r}, {k})", m.fixed(x, k), "%.*f" % (k, x))
    data = draw.blob()
    check("b", f"base64 {data.hex()}", m.base64_encode(data), base64.b64encode(data).decode())
    text = draw.text()
    for charset, codec in (("Utf8", "utf-8"), ("Utf16Le", "utf-16-le"), ("Utf16Be", "utf-16-be")):
        check("b", f"{charset} of {text!r}", m.charset_encode(charset, text), text.encode(codec))
    byte = bytes([draw.r.randrange(256)])
    for charset, codec in (("Latin1", "latin-1"), ("Windows1252", "cp1252"), ("Ascii", "ascii")):
        try:
            want = byte.decode(codec)
        except UnicodeDecodeError:
            want = "EncodingException"
        check("b", f"{charset} {byte.hex()}", result(m.charset_decode, charset, byte), want)
    json_standard(draw.json())
    t = draw.moment()
    at = datetime.datetime(1970, 1, 1) + datetime.timedelta(seconds=t // d.SECOND)
    check("b", f"calendar {t}", d.date_time_text(t, 0)[:19], at.isoformat())
    check("b", f"day of {t}", d.date_time_of(*at.timetuple()[:6], 0, 0)[1:3] if t - t % d.SECOND >= d.LO else None,
          [str(at.isoweekday()), str(at.timetuple().tm_yday)] if t - t % d.SECOND >= d.LO else None)
    a = draw.address()
    try:
        want = ipaddress.ip_address(a) if "%" not in a else None
    except ValueError:
        want = None
    got = d.ip_bytes(a)
    check("b", f"address {a!r}", got, want and want.packed)
    if got and not (len(got) == 16 and want.ipv4_mapped):      # newer versions of Python write these with an IPv4 part
        check("b", f"text of {a!r}", d.ip_text(got), str(want))


def members(pairs):
    if len(dict(pairs)) < len(pairs):
        raise ValueError("a key occurs twice")
    return dict(pairs)


def no_constant(c):
    raise ValueError(c)


def json_standard(text):
    """the json of Python: it takes a BOM, single surrogates and any depth, which the rule does not"""
    try:
        want = json.loads(text, object_pairs_hook=members, parse_constant=no_constant, parse_int=lambda s: ("number", s),
                          parse_float=lambda s: ("number", s))
        if re.search("[\ud800-\udfff]", str(want).encode("utf-16", "surrogatepass").decode("utf-16", "replace")) \
                or "\\ud" in ascii(want):
            return
    except ValueError:
        want = "JsonParseException"
    got = result(d.json_parse, text)
    if got == "JsonParseException" and (text.count("[") > 99 or text.count("{") > 99):
        return
    check("b", f"json {text!r}", got, want)
    if want != "JsonParseException":
        check("c", f"json {text!r} written and read", d.json_parse(d.json_write(got)), got)


def laws(draw):
    for n in m.FLOATS:
        x = getattr(draw, n)()
        check("c", f"{n}::parse of the text of {x!r}", m.float_parse(n, m.float_text(n, x)), x)
    for n in m.INTS:
        x, r = draw.integer(n), draw.r.randint(2, 36)
        check("c", f"{n}::parse of the text of {x} to the base {r}", m.int_parse(n, m.int_text(x, r), r), x)
    data, text = draw.blob(), draw.text()
    check("c", f"base64 {data.hex()}", m.base64_decode(m.base64_encode(data)), data)
    check("c", f"base64 url {data.hex()}", m.base64_decode(m.base64_encode(data, m.URL, ""), m.URL, False), data)
    check("c", f"hex {data.hex()}", m.hex_decode(data.hex().upper()), data)
    check("c", f"units of {text!r}", m.from_units(m.units_of(text)), text)
    s, p = draw.args("repeated part")
    for f in (m.index_of, m.last_index_of):
        i = f(s, p)
        check("c", f"{f.__name__} {s!r} {p!r}", p in s if i is None else s[i:i + len(p)] == p, i is not None)
    check("c", f"split {s!r} {p!r}", p.join(m.split(s, p)), s)
    t, z = draw.moment(), draw.r.randint(-1439, 1439)
    check("c", f"time {t} at {z}", d.date_time_parse(d.date_time_text(t, z))[1], str(t))
    p = draw.path()
    for windows in (False, True):
        q = d.path_text(p, windows)
        check("c", f"normalised path {p!r}", d.path_text(q, windows), q)
        below = d.path_join(p, "x/y")
        if d.split_root(below, windows)[0] == d.split_root(p, windows)[0]:      # `//a` and `x/y` give a share
            check("c", f"path below {p!r}", d.path_relative(below, p, windows), "x/y")
    w = draw.small()
    check("c", f"pad {s!r} {w}", [len(f(s, w)) for f in (m.pad_left, m.pad_right, m.pad_zero)], [max(len(s), w)] * 3)


# ---- (d) and (e)

def defined():
    rules = []
    for lang in ("", ".de"):
        text = "".join(open(os.path.join(ROOT, f"{c}{lang}.md"), encoding="utf-8").read() for c in CHAPTERS)
        rules.append(set(re.findall(r"^\*\*(R-\d+\.\d+)[ .]", text, re.M)))
    return rules


KINDS = {"text": str, "bytes": bytes, "bool": bool, "texts": list, "units": list, "int": int, "f64": float, "f32": float}


def rows():
    rules = defined()
    for name, rule, kinds, kind, _, f in table.ROWS:
        for r in re.findall(r"R-\d+\.\d+", rule):
            check("d", f"{name}: {r} is defined in both languages", [r in s for s in rules], [True, True])
        draw = table.Draw(name)
        values = 0
        for _ in range(DRAWS):
            args = draw.args(kinds)
            try:
                v = f(*args)
            except (m.Thrown, m.Failed):
                continue
            values += 1
            if not (v is None and kind.endswith("?") or isinstance(v, KINDS.get(kind.rstrip("?"), object))):
                check("d", f"{name}{tuple(args)!r} is a {kind}", v, kind)
                break
        check("d", f"{name}: most draws give a value", values * 4 > DRAWS, True)


def complete():
    named = set()
    for row in table.ROWS:
        named.update(re.findall(r"\b([A-Z]\w+::\w+)\(", row[4]))
        named.add(row[0].split("(")[0])
    for path, classes in CLASSES.items():
        source = open(os.path.join(STD, *(path + ".cres").split("/")), encoding="utf-8").read()
        for cls in classes:
            body = source[source.index(f"export class {cls} "):].split("\n}")[0]
            public, seen = False, set()
            for ln in body.splitlines():
                public = ln.startswith("public:") or public and not ln.startswith("private:")
                f = re.match(r"    (?:nodiscard )?static (?:nodiscard )?[\w<>\[\]?]+ (\w+)\(", ln)
                if public and f:
                    seen.add(f"{cls}::{f[1]}")
            check("e", f"functions found in {cls}", len(seen) > 1, True)
            for fn in sorted(seen):
                check("e", f"{fn} is in the table or left out with a reason", (fn in named) != (fn in LEFT_OUT), True)


def main():
    examples()
    draw = table.Draw("laws")
    for _ in range(3000):
        standards(draw)
        laws(draw)
    rows()
    complete()
    for f in failures[:40]:
        print(f)
    parts = ", ".join(f"({p}) {n}" for p, n in sorted(done.items()))
    print(f"library/test_model: {len(table.ROWS)} functions, checks {parts}: {len(failures)} failures")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
