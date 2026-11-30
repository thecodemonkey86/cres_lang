"""Bettet die Testzertifikate aus diesem Ordner in Konformitätstests ein.

Laufzeittests laufen in einem frischen Arbeitsverzeichnis (V-14.3) und können keine Dateien aus
dem Repository lesen. Jeder Test, der TLS braucht, enthält deshalb eine Klasse TestCerts zwischen
den Zeilen BEGIN und END unten; dieses Skript schreibt sie aus den PEM-Dateien neu:

    python conformance/tls/embed.py

Die Zertifikate gelten nur für Tests: ca.pem ist eine Test-Zertifizierungsstelle, localhost.pem
ein von ihr ausgestelltes Zertifikat für den Namen localhost mit dem Schlüssel localhost.key,
other-ca.pem eine zweite Zertifizierungsstelle und localhost-other.pem ein Zertifikat für
localhost von ihr. Die Schlüssel der Zertifizierungsstellen sind nicht aufbewahrt.
"""
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
BEGIN = "// BEGIN Testzertifikate (conformance/tls/embed.py)"
END = "// END Testzertifikate"


def literal(text: str) -> str:
    return '"' + text.strip().replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '\\n"'


def block() -> str:
    parts = [
        ("CA", "ca.pem"),
        ("OTHER_CA", "other-ca.pem"),
        ("LOCALHOST", "localhost.pem"),
        ("LOCALHOST_KEY", "localhost.key"),
        ("LOCALHOST_OTHER", "localhost-other.pem"),
    ]
    lines = [BEGIN, "class TestCerts {", "public:"]
    for name, file in parts:
        text = (HERE / file).read_text(encoding="ascii").replace("\r\n", "\n")
        lines.append(f"    static const string {name} = {literal(text)};")
    lines += ["}", END]
    return "\n".join(lines)


def main() -> None:
    new = block()
    for p in sorted(ROOT.rglob("*.cres")):
        raw = p.read_bytes()
        text = raw.decode("utf-8")
        crlf = "\r\n" in text
        t = text.replace("\r\n", "\n")
        a = t.find(BEGIN)
        if a < 0:
            continue
        b = t.find(END, a)
        t = t[:a] + new + t[b + len(END):]
        if crlf:
            t = t.replace("\n", "\r\n")
        if t.encode("utf-8") != raw:
            p.write_bytes(t.encode("utf-8"))
            print("geschrieben:", p.relative_to(ROOT))


if __name__ == "__main__":
    main()
