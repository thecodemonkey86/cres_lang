"""Bettet die Testzertifikate aus diesem Ordner in Konformitätstests ein.

Laufzeittests laufen in einem frischen Arbeitsverzeichnis (V-14.3) und können keine Dateien aus
dem Repository lesen. Jeder Test, der TLS braucht, enthält deshalb eine Klasse TestCerts zwischen
den Zeilen BEGIN und END unten; dieses Skript schreibt sie aus den PEM-Dateien neu:

    python conformance/tls/embed.py

Die Zertifikate gelten nur für Tests: ca.pem ist eine Test-Zertifizierungsstelle, localhost.pem
ein von ihr ausgestelltes Zertifikat für den Namen localhost mit dem Schlüssel localhost.key,
other-ca.pem eine zweite Zertifizierungsstelle und localhost-other.pem ein Zertifikat für
localhost von ihr. Die Schlüssel der Zertifizierungsstellen sind nicht aufbewahrt.

Tests einer Zertifikatskette enthalten dazu eine Klasse TestChain zwischen eigenen Zeilen:
chain-root.pem ist die Wurzel, chain-middle.pem die Stelle dazwischen und chain-leaf.pem das von
ihr ausgestellte Zertifikat für localhost mit dem Schlüssel chain-leaf.key.
"""
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
BEGIN = "// BEGIN Testzertifikate (conformance/tls/embed.py)"
END = "// END Testzertifikate"
CHAIN_BEGIN = "// BEGIN Testkette (conformance/tls/embed.py)"
CHAIN_END = "// END Testkette"

CERTS = [
    ("CA", "ca.pem"),
    ("OTHER_CA", "other-ca.pem"),
    ("LOCALHOST", "localhost.pem"),
    ("LOCALHOST_KEY", "localhost.key"),
    ("LOCALHOST_OTHER", "localhost-other.pem"),
]
CHAIN = [
    ("ROOT", "chain-root.pem"),
    ("MIDDLE", "chain-middle.pem"),
    ("LEAF", "chain-leaf.pem"),
    ("LEAF_KEY", "chain-leaf.key"),
]


def literal(text: str) -> str:
    return '"' + text.strip().replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '\\n"'


def block(begin: str, name: str, parts: list, end: str) -> str:
    lines = [begin, f"class {name} {{", "public:"]
    for constant, file in parts:
        text = (HERE / file).read_text(encoding="ascii").replace("\r\n", "\n")
        lines.append(f"    static const string {constant} = {literal(text)};")
    lines += ["}", end]
    return "\n".join(lines)


def main() -> None:
    blocks = [(BEGIN, END, block(BEGIN, "TestCerts", CERTS, END)),
              (CHAIN_BEGIN, CHAIN_END, block(CHAIN_BEGIN, "TestChain", CHAIN, CHAIN_END))]
    for p in sorted(ROOT.rglob("*.cres")):
        raw = p.read_bytes()
        text = raw.decode("utf-8")
        crlf = "\r\n" in text
        t = text.replace("\r\n", "\n")
        for begin, end, new in blocks:
            a = t.find(begin)
            if a >= 0:
                t = t[:a] + new + t[t.find(end, a) + len(end):]
        if crlf:
            t = t.replace("\n", "\r\n")
        if t.encode("utf-8") != raw:
            p.write_bytes(t.encode("utf-8"))
            print("geschrieben:", p.relative_to(ROOT))


if __name__ == "__main__":
    main()
