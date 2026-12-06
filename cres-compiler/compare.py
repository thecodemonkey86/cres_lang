"""Compare the inspection output of crescc with cresc or with another crescc build.

Run from the repository root:
    python cres-compiler/compare.py (--cresc | --baseline EXE) [--exe EXE] [-v] [-j N]
                                   [--fr N] [tokens pre ast project lock defs diagnose]

--cresc compares with the Rust implementation (cresc/target/debug/cresc, built with
cargo build in cresc/), the independent cross-check. --baseline compares with an
earlier build of crescc, for example the one from the seed before a change.
"""

import argparse
import os
import pathlib
import subprocess
from concurrent.futures import ThreadPoolExecutor
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
DEFAULT_EXE = ROOT / "cres-compiler" / "build" / ("crescc.exe" if sys.platform == "win32" else "crescc")
CRESC = ROOT / "cresc" / "target" / "debug" / ("cresc.exe" if sys.platform == "win32" else "cresc")

LEXER_FAELLE = {
    "kommentar_offen": "class A { }\n/* nie zu",
    "zeichen_unerwartet": "i32 x = 1 # 2;",
    "string_offen": 'string s = "abc\n;',
    "string_escape_am_ende": 'string s = "abc\\',
    "zeichen_zu_lang": "char c = 'ab';",
    "zeichen_leer": "char c = '';",
    "zeichen_escape": "char c = '\\'';\nchar d = '\\\\';",
    "zahlen": "1..3 1.0e10 2.5E-3 1.0e 1_ 0xFF_FF 1e10 0x 7.e2 3.14_15 0x_1 1__2",
    "satzzeichen": "a?.b ?? c :: .. ++ -- && || == != <= >= += -= *= /= %= => >> << ? : ~ ^",
    "umlaute": "string grüße = \"Grüße, Welt\"; // Kommentar mit ä\nchar ß = 'ß';",
    "crlf": "class A {\r\n    i32 x;\r\n}\r\n",
    "leer": "",
    "nur_kommentar": "// nichts\n/* auch nichts */",
    "schluesselwoerter": "main mainx class classy own owner i8 i16 ui64 null nullable",
}

PRE_FAELLE = {
    "verschachtelt": "a\n#if debug && !windows\nb\n#elif linux\nc\n#else\nd\n#endif\ne",
    "elif_kette": "#if windows\nw\n#elif linux || macos\nl\n#elif debug\nd\n#else\ns\n#endif",
    "innen_inaktiv": "#if release\n#if debug\nx\n#else\ny\n#endif\n#endif\nz",
    "klammern": "#if (debug || release) && !(windows && linux)\nja\n#endif",
    "kommentar_nach_direktive": "#if debug // nur im Debugmodus\nx\n#endif // Ende",
    "eingerueckt": "  #if debug\n    x\n  #endif",
    "define": "#define X 1",
    "ohne_endif": "x\n#if debug\ny",
    "klammer_offen": "#if (debug && linux\n#endif",
    "doppeltes_und": "#if debug && && linux\n#endif",
    "bedingung_fehlt": "#if\n#endif",
    "ungueltiges_zeichen": "#if debug + linux\n#endif",
    "elif_nach_else": "#if debug\n#else\n#elif linux\n#endif",
    "else_mit_text": "#if debug\n#else linux\n#endif",
    "endif_allein": "#endif",
    "endif_mit_text": "#if debug\n#endif x",
    "nur_raute": "#\nx",
    "raute_mit_zahl": "#1 if",
    "unerwartet_rest": "#if debug linux\n#endif",
    "crlf": "#if debug\r\nx\r\n#endif\r\n",
    "leer": "",
}

AST_FAELLE = {
    "leer": "",
    "nur_package": "package a.b;",
    "lexerfehler": "class A { i32 x = 1 # 2; }",
    "direktive": "#if debug\nclass A { }\n",
    "ausdruck_als_anweisung": "class A { void m() { 1 + 2; } }",
    "for_kopf": "class A { void m() { for (i32 i = 0; i < 3; i + 1) { } } }",
    "lambda_im_for": "class A { void m() { for (;;) { f((i32 x) => { x; }); } } }",
    "as_und_bedingung": "class A { void m() { bool b = x as Foo ? true : false; } }",
    "verschachtelte_generics": "class A { Map<string, List<i32>> m; void f() { x = a < b > c; } }",
    "schiebung": "class A { void m() { i32 x = a >> 2 << 1; } }",
}

# Grenzfälle für das Laden von Projekten: Inhalt der cres.yaml und weitere Dateien
APP = "name: app\nversion: 0.1.0\ntype: executable\nmain: src/main.cres\nsources:\n  - src\n"
MAIN = {"src/main.cres": "i32 main(string[] args) {\n    return 0;\n}\n"}
LIB_A = {"a/cres.yaml": "name: acme.a\nversion: 1.0.0\ntype: library\nsources: [src]\n",
         "a/src/acme/a/A.cres": "package acme.a;\nexport class A { }\n"}
REG_APP = APP + "registry: registry\n"


def deps(*items):
    """dependencies mit Mindestversionen: (Name, Version) oder fertiger Text eines Eintrags."""
    out = "dependencies:\n"
    for item in items:
        out += item if isinstance(item, str) else f"  - name: {item[0]}\n    version: \"{item[1]}\"\n"
    return out


def reg_lib(name, version, extra="", yaml=None, typ="library"):
    """Eine Version im Verzeichnis registry/ mit einer Klasse X."""
    owner, lib = name.split(".")
    text = yaml if yaml is not None else f"name: {name}\nversion: {version}\ntype: {typ}\nsources: [src]\n" + extra
    base = f"registry/{name}/{version}"
    return {f"{base}/cres.yaml": text, f"{base}/src/{owner}/{lib}/X.cres": f"package {name};\nexport class X {{ }}\n"}


LOCK = "libraries:\n  - name: acme.a\n    version: 1.0.0\n    checksum: sha256:00\n"

# Grenzfälle für das Verzeichnis und cres.lock (M9)
VERZEICHNIS_FAELLE = {
    "vz_einfach": (REG_APP + deps(("acme.a", "1")), {**MAIN, **reg_lib("acme.a", "1.0.0"), **reg_lib("acme.a", "1.2.0")}),
    "vz_mvs_ueberholt": (REG_APP + deps(("acme.a", "1.0"), ("acme.b", "1.0")),
                         {**MAIN, **reg_lib("acme.a", "1.0.0", deps(("acme.c", "1.0"))), **reg_lib("acme.a", "1.1.0"),
                          **reg_lib("acme.b", "1.0.0", deps(("acme.a", "1.1"))), **reg_lib("acme.c", "1.0.0")}),
    "vz_raute": (REG_APP + deps(("acme.a", "1"), ("acme.b", "1")),
                 {**MAIN, **reg_lib("acme.a", "1.0.0", deps(("acme.c", "1.1"))), **reg_lib("acme.b", "1.0.0", deps(("acme.c", "1.2"))),
                  **{k: v for ver in ["1.0.0", "1.1.0", "1.2.0", "1.3.0"] for k, v in reg_lib("acme.c", ver).items()}}),
    "vz_fehlt": (APP + "registry: gibtsnicht\n" + deps(("acme.a", "1")), MAIN),
    "vz_als_liste": (APP + "registry: [x]\n" + deps(("acme.a", "1")), MAIN),
    "vz_ohne_angabe": (APP + deps(("acme.a", "1")), MAIN),
    "vz_ungenutzt": (APP + "registry: gibtsnicht\n", MAIN),
    "vz_namen": (REG_APP + deps(("acme", "1"), ("acme.class", "1"), ("cres.x", "1"), ("a.b.c", "1"), ("acme.9x", "1"),
                                ("ac-me.x", "1"), ("acme._ok", "1")), MAIN),
    "vz_versionen_ungueltig": (REG_APP + deps(("acme.a", "1.x"), ("acme.b", "01"), ("acme.c", ""), ("acme.d", "1.2.3.4"),
                                              "  - name: acme.e\n    version: [1]\n", ("acme.f", "1234567890")), MAIN),
    "vz_lokal_und_verzeichnis": (REG_APP + deps("  - name: acme.a\n    path: a\n", ("acme.a", "1")),
                                 {**MAIN, **LIB_A, **reg_lib("acme.a", "1.0.0")}),
    "vz_hauptversionen_direkt": (REG_APP + deps(("acme.a", "1"), ("acme.a", "2")),
                                 {**MAIN, **reg_lib("acme.a", "1.0.0"), **reg_lib("acme.a", "2.0.0")}),
    "vz_falsche_version": (REG_APP + deps(("acme.a", "1")),
                           {**MAIN, **reg_lib("acme.a", "1.0.0", yaml="name: acme.a\nversion: 1.0.1\ntype: library\nsources: [src]\n")}),
    "vz_falscher_name": (REG_APP + deps(("acme.a", "1")),
                         {**MAIN, **reg_lib("acme.a", "1.0.0", yaml="name: acme.b\nversion: 1.0.0\ntype: library\nsources: [src]\n")}),
    "vz_programm": (REG_APP + deps(("acme.a", "1")),
                    {**MAIN, **reg_lib("acme.a", "1.0.0", yaml="name: acme.a\nversion: 1.0.0\ntype: executable\nmain: src/m.cres\nsources: [src]\n"),
                     "registry/acme.a/1.0.0/src/m.cres": MAIN["src/main.cres"]}),
    "vz_ohne_yaml": (REG_APP + deps(("acme.a", "1")), {**MAIN, "registry/acme.a/1.0.0/src/acme/a/X.cres": "package acme.a;\nclass X { }\n"}),
    "vz_yaml_kaputt": (REG_APP + deps(("acme.a", "1")), {**MAIN, **reg_lib("acme.a", "1.0.0", yaml="name acme.a\n")}),
    "vz_pfad_und_kaputte_version": (REG_APP + deps(("acme.a", "1")),
                                    {**MAIN, **reg_lib("acme.a", "1.0.0", deps("  - name: x\n    path: ../x\n", ("acme.b", "zwei"),
                                                                                "  - name: acme.c\n"))}),
    "vz_zyklus_drei": (REG_APP + deps(("acme.a", "1")),
                       {**MAIN, **reg_lib("acme.a", "1.0.0", deps(("acme.b", "1"))), **reg_lib("acme.b", "1.0.0", deps(("acme.c", "1"))),
                        **reg_lib("acme.c", "1.0.0", deps(("acme.a", "1")))}),
    "vz_selbstbezug": (REG_APP + deps(("acme.a", "1")), {**MAIN, **reg_lib("acme.a", "1.0.0", deps(("acme.a", "1")))}),
    "vz_alle_zurueckgezogen": (REG_APP + deps(("acme.a", "1")),
                               {**MAIN, **reg_lib("acme.a", "1.0.0"), "registry/acme.a/1.0.0.withdrawn": ""}),
    "vz_ordner_ohne_versionen": (REG_APP + deps(("acme.a", "1")),
                                 {**MAIN, "registry/acme.a/notaversion/x.cres": "", "registry/acme.a/1.0/x.cres": "",
                                  "registry/acme.a/1.0.0": "datei statt ordner"}),
    "vz_bibliothek_mit_registry": (REG_APP + deps(("acme.a", "1")),
                                   {**MAIN, **reg_lib("acme.a", "1.0.0", "registry: woanders\n" + deps(("acme.b", "1"))),
                                    **reg_lib("acme.b", "1.0.0")}),
    "vz_ueber_lokale_bibliothek": (REG_APP + deps("  - name: acme.l\n    path: l\n"),
                                   {**MAIN, "l/cres.yaml": "name: acme.l\nversion: 1.0.0\ntype: library\nsources: [src]\n" + deps(("acme.a", "1")),
                                    "l/src/acme/l/L.cres": "package acme.l;\nclass L { }\n", **reg_lib("acme.a", "1.0.0")}),
    "lock_yaml_kaputt": (REG_APP + deps(("acme.a", "1")), {**MAIN, **reg_lib("acme.a", "1.0.0"), "cres.lock": "libraries:\n  - name acme.a\n"}),
    "lock_unbekannt": (REG_APP + deps(("acme.a", "1")), {**MAIN, **reg_lib("acme.a", "1.0.0"), "cres.lock": "libraries: []\nfoo: 1\n"}),
    "lock_leer": (REG_APP + deps(("acme.a", "1")), {**MAIN, **reg_lib("acme.a", "1.0.0"), "cres.lock": "# nichts\n"}),
    "lock_libraries_text": (REG_APP + deps(("acme.a", "1")), {**MAIN, **reg_lib("acme.a", "1.0.0"), "cres.lock": "libraries: acme.a\n"}),
    "lock_doppelt": (REG_APP + deps(("acme.a", "1")), {**MAIN, **reg_lib("acme.a", "1.0.0"), "cres.lock": LOCK + LOCK[11:]}),
    "lock_version_ungueltig": (REG_APP + deps(("acme.a", "1")), {**MAIN, **reg_lib("acme.a", "1.0.0"), "cres.lock": LOCK.replace("1.0.0", "1.0")}),
    "lock_unvollstaendig": (REG_APP + deps(("acme.a", "1")), {**MAIN, **reg_lib("acme.a", "1.0.0"),
                                                             "cres.lock": "libraries:\n  - name: acme.a\n    version: 1.0.0\n"}),
    "lock_eintrag_text": (REG_APP + deps(("acme.a", "1")), {**MAIN, **reg_lib("acme.a", "1.0.0"), "cres.lock": "libraries:\n  - acme.a\n"}),
    "lock_eintrag_unbekannt": (REG_APP + deps(("acme.a", "1")), {**MAIN, **reg_lib("acme.a", "1.0.0"), "cres.lock": LOCK + "    extra: 1\n"}),
    "lock_ohne_abhaengigkeiten": (APP, {**MAIN, "cres.lock": LOCK}),
    "lock_fehlender_eintrag": (REG_APP + deps(("acme.a", "1")), {**MAIN, **reg_lib("acme.a", "1.0.0"), "cres.lock": "libraries: []\n"}),
    "lock_version_fehlt": (REG_APP + deps(("acme.a", "1")), {**MAIN, **reg_lib("acme.a", "1.0.0"), "cres.lock": LOCK.replace("1.0.0", "1.5.0")}),
    "lock_falsche_pruefsumme": (REG_APP + deps(("acme.a", "1")), {**MAIN, **reg_lib("acme.a", "1.0.0"), "cres.lock": LOCK}),
    "lock_falsche_hauptversion": (REG_APP + deps(("acme.a", "2")), {**MAIN, **reg_lib("acme.a", "1.0.0"), **reg_lib("acme.a", "2.0.0"), "cres.lock": LOCK}),
    "lock_kein_verzeichnis": (APP + deps(("acme.a", "1")), {**MAIN, "cres.lock": LOCK}),
    # Verzeichnis im Netz (M18), ohne Server: Prüfung der Adresse und ein nicht erreichbares Verzeichnis
    "netz_http_fremd": (APP + "registry: http://example.org\n" + deps(("acme.a", "1")), MAIN),
    "netz_mit_abfrage": (APP + "registry: https://example.org/?a=1\n" + deps(("acme.a", "1")), MAIN),
    "netz_ohne_rechner": (APP + "registry: https://\n" + deps(("acme.a", "1")), MAIN),
    "netz_mit_benutzer": (APP + "registry: https://me@example.org\n" + deps(("acme.a", "1")), MAIN),
    "netz_unerreichbar": (APP + "registry: http://127.0.0.1:1/\n" + deps(("acme.a", "1")), MAIN),
    "netz_unerreichbar_mit_lock": (APP + "registry: http://127.0.0.1:1\n" + deps(("acme.a", "1")),
                                   {**MAIN, "cres.lock": LOCK.replace("sha256:00", "sha256:" + "0" * 64)}),
}

PROJEKT_FAELLE = {
    "unicode_quellordner": ('name: app\nversion: 1\ntype: library\nsources: ["grün🙂 # eins", ,]\n',
                            {"grün🙂 # eins/app/T.cres": "package app;\nexport class T { }\n"}),
    "einfach": (APP, MAIN),
    "kommentare_und_anfuehrung": ("# Kopf\nname: \"app\"   # Name\nversion: '0.1.0'\ntype: executable # x\nmain: src/main.cres\nsources: [ src , ]\n", MAIN),
    "tabs_und_crlf": (APP.replace("\n", "\r\n").replace("  - src", "\t- src"), MAIN),
    "leer": ("", {}),
    "nur_kommentare": ("# nichts\n\n   # auch nichts\n", {}),
    "unerwartete_einrueckung": ("name: app\n  version: 1\n", {}),
    "einrueckung_am_ende": ("name:\n    - a\n  - b\n", {}),
    "schluessel_erwartet": ("name app\nversion: 1\n", {}),
    "wert_mit_doppelpunkt": (APP.replace("type: executable", "type: executable:extra"), MAIN),
    "leerer_wert": (APP.replace("version: 0.1.0", "version:"), MAIN),
    "fehlender_doppelpunkt": (APP.replace("version: 0.1.0", "version"), MAIN),
    "schluessel_ohne_leerzeichen": ("name:app\n", {}),
    "schluessel_mit_leerzeichen": ("my name: app\n", {}),
    "liste_schluessel_erwartet": ("name: app\ndependencies:\n  - name: acme.a\n    nur text\n", {}),
    "unbekannt_und_fehlend": ("name: app\nfoo: 1\nbar:\n  - x\n", {}),
    "name_schluesselwort": ("name: acme.class\nversion: 1\ntype: library\nsources: [src]\n", {"src/X.cres": "class X { }\n"}),
    "name_leerer_teil": ("name: acme..b\nversion: 1\ntype: library\nsources: [src]\n", {"src/X.cres": "class X { }\n"}),
    "name_als_liste": ("name: [a, b]\nversion: 1\ntype: library\nsources: [src]\n", {"src/.keep.cres": ""}),
    "besitzer_cres": ("name: cres.x\nversion: 1\ntype: library\nsources: []\n", {}),
    "type_falsch": ("name: app\nversion: 1\ntype: programm\nsources: []\n", {}),
    "type_als_liste": ("name: app\nversion: 1\ntype:\n  - executable\nsources: []\n", {}),
    "programm_ohne_main": ("name: app\nversion: 1\ntype: executable\nsources: [src]\n", MAIN),
    "main_mit_punkten": (APP.replace("main: src/main.cres", "main: ./x/../src/main.cres"), MAIN),
    "abhaengigkeit": (APP + "dependencies:\n  - name: acme.a\n    path: a\n", {**MAIN, **LIB_A}),
    "abhaengigkeit_falscher_name": (APP + "dependencies:\n  - name: acme.b\n    path: ./a/\n", {**MAIN, **LIB_A}),
    "abhaengigkeit_fehlt": (APP + "dependencies:\n  - name: acme.z\n    path: z/../zz\n", MAIN),
    "abhaengigkeit_version": (APP + "dependencies:\n  - name: acme.v\n    version: 1.2.0\n", MAIN),
    "abhaengigkeit_ohne_angabe": (APP + "dependencies:\n  - name: acme.v\n  - acme.w\n", MAIN),
    "abhaengigkeit_programm": (APP + "dependencies:\n  - name: app2\n    path: p\n",
                               {**MAIN, "p/cres.yaml": APP.replace("app", "app2"), "p/src/main.cres": MAIN["src/main.cres"]}),
    "abhaengigkeit_doppelt": (APP + "dependencies:\n  - name: acme.a\n    path: a\n  - name: acme.a\n    path: ./a\n", {**MAIN, **LIB_A}),
    "selbstbezug": (APP + "dependencies:\n  - name: app\n    path: .\n", MAIN),
    "leerer_listeneintrag": (APP + "dependencies:\n  -\n    name: acme.a\n    path: a\n  -\n", {**MAIN, **LIB_A}),
    "quellordner_fehlt": (APP.replace("  - src", "  - src\n  - gibtsnicht\n  - [x]"), MAIN),
    "quellen_als_text": (APP.replace("sources:\n  - src\n", "sources: src\n"), MAIN),
    "symbole": (APP + "symbols:\n  debug: [TRACE, 'X']\n  release: [FAST]\n",
                {"src/main.cres": "#if TRACE && X\nclass T { }\n#elif FAST\nclass F { }\n#else\nclass N { }\n#endif\ni32 main(string[] args) {\n    return 0;\n}\n"}),
    "symbole_als_text": (APP + "symbols:\n  debug: TRACE\n", MAIN),
    "symbole_falsche_form": (APP + "symbols:\n  debug: [A]\n  test: [B]\n  release:\n    - C\n    - [D]\n", MAIN),
    "symbole_als_liste": (APP + "symbols: [A]\n", MAIN),
    "abhaengigkeiten_als_text": (APP + "dependencies: acme.a\n", MAIN),
    "pfad_als_liste": (APP + "dependencies:\n  - name: acme.a\n    path: [a]\n", {**MAIN, **LIB_A}),
    "unterordner_mit_projekt": (APP, {"src/z.cres": "class Z { }\n", "src/sub/deep/X.cres": "class X { }\n",
                                       "src/sub/cres.yaml": "name: x\n", "src/sub/Y.cres": "class Y { }\n",
                                       "src/pkg/inner/Y.cres": "package pkg.inner;\nclass Y { }\n",
                                       "src/pkg/notiz.txt": "x", **MAIN, "src/a.cres": "class A { }\n"}),
    "syntaxfehler": (APP, {**MAIN, "src/a/Bad.cres": "package a;\nclass Bad { i32 x = 1 # 2; }\n",
                           "src/a/Dir.cres": "package a;\n#if debug\nclass D { }\n", "src/a/Expr.cres": "package a;\nclass E { void m() { 1 + 2; } }\n"}),
}

# Grenzfälle für die Deklarationsphase (Einzeldateien)
DEFS_FAELLE = {
    "enum_werte": "enum E {\n    A = 0x10,\n    B,\n    C = -3,\n    D = 1_000,\n    E2 = 17,\n    F = 3000000000,\n}\n",
    "enum_doppelt": "enum E {\n    A = 1,\n    B = 1,\n    A,\n    C = 0,\n}\nenum M {\n    X(i32 a),\n    Y = 2,\n    Z(string s, E e),\n}\n",
    "typen": "class A<T> {\npublic:\n    Func<i32, own A<T>, A<T>&, void> f;\n    Func<void, i32> g;\n    Func<i32, string&> h;\n    Slice<i32> s;\n    i32[4][] m;\n    (i32, string?)[] t;\n    shared A<T>? sa;\n    weak A<T> wa;\n    List<void> l;\n    A<i32&> r;\n    A<i32, i32> zu_viele;\n    Unbekannt u;\n    cres.core.Exception e;\n    cres.io.Gibts n;\n    static const T st = x;\n    static const i32 N = 4;\n    i32[N] arr;\n}\n",
    "zyklus": "class A : C { }\nclass B : A { }\nclass C : B { }\nclass D : D { }\nclass E : A { }\n",
    "basis_und_import": "mixin M { }\nenum E { X }\nclass A : M { }\nclass B : E { }\nclass C {\n    import A;\n    import M;\n}\n",
    "constraints": "mixin Box<T : Hashable & Equatable<T>> { }\nclass N<T : new()> { }\nabstract class Abs { }\nclass P {\n    constructor(i32 x) { }\n}\nenum Farbe { Rot }\nenum Daten { D(i32 x) }\nclass U {\n    N<Abs> a;\n    N<P> b;\n    N<U> c;\n    N<i32> d;\n    Box<i32> e;\n    Box<bool> f;\n    Box<Farbe> g;\n    Box<Daten> h;\n    Box<U> i;\n    Box<string?> j;\n}\nclass V<T> {\n    N<T> x;\n    Box<T> y;\n}\n",
    "comparable": "class W<T : Comparable<T>> { }\nenum Farbe { Rot }\nclass K {\n    import Comparable<K>;\npublic:\n    i32 compareTo(K o) { return 0; }\n    bool equals(K o) { return true; }\n    W<i32> a;\n    W<bool> b;\n    W<Farbe> c;\n    W<K> d;\n    W<string> e;\n}\n",
    "ueberschreiben": "class Basis {\npublic:\n    void a() { }\n    virtual void b() { }\n    virtual void c() { }\n    virtual void d(i32 x) { }\n    nodiscard virtual i32 e() { return 1; }\nprotected:\n    virtual void f() { }\npublic:\n    virtual void g() & { }\n    virtual void p() { }\n}\nclass Kind : Basis {\npublic:\n    override void a() { }\n    void b() { }\n    override void c() { }\n    override void d(i32& x) { }\n    override i32 e() { return 2; }\nprivate:\n    override void f() { }\npublic:\n    override void g() { }\n    override void h() { }\n    static void b() { }\nprotected:\n    override void p() { }\n}\n",
    "ueberladen": "class A {\npublic:\n    void m(i32 x) { }\n    void m(i32& x) { }\n    i32 m(i32 y) { return 0; }\n    void m(i32 z) { }\n    void n(own A a) { }\n    void n(A a) { }\n    static void m(i32 x) { }\n    constructor(i32 a) { }\n    constructor(i32 b) { }\n    i32 m;\n    i32 k;\n    i32 k;\n    nodiscard void v() { }\n}\n",
    "mixins": "mixin M1 {\n    void a() { }\n    i32 req();\n}\nmixin M2 {\n    void a() { }\n    import M1;\n}\nmixin M3 {\n    static void s() { }\n    nodiscard void v();\n}\nclass A {\n    import M1;\n    import M2;\n}\nclass B {\n    import M1;\npublic:\n    i32 req() { return 1; }\n    void a() { }\n}\nclass C {\n    import M1;\n    import M2;\npublic:\n    override void a() { }\n    string req() { return \"\"; }\n}\nabstract class D {\n    import M1;\n}\n",
    "abstrakt_copy_ctor": "abstract class A {\npublic:\n    abstract void f();\n    copy(A other) { }\n}\nclass B : A { }\nclass C {\npublic:\n    abstract void g();\n    constructor(i32 x) { }\n}\nclass D : C {\n    constructor() { }\n    copy(D o) { }\n}\nclass E : C { }\nclass F : C {\n    constructor() : base(1) { }\n}\n",
    "export": "class Intern { }\nenum IE { X }\nexport class Aussen : Intern {\npublic:\n    Intern a;\n    Intern b;\n    Intern? c(IE x) { return null; }\n    constructor(Intern[] xs) { }\nprivate:\n    Intern d;\n    Intern e() { return new Intern(); }\n}\nexport enum EE {\n    A(Intern i),\n}\nexport mixin EM {\n    Intern m();\n}\n",
    "usings": "package a.b;\nusing cres.io.File;\nusing cres.io.Fehlt;\nusing F = cres.io.Dir;\nusing X = cres.io.Path;\nusing Y = cres.io.Path;\nusing Eigen = cres.text.StringBuilder;\nusing Z = cres.core.Exception;\nusing W = cres.core.Exception;\nclass Eigen { }\nclass Nutzer {\n    File f;\n    F d;\n    Path p;\n    Z z;\n    W w;\n}\n",
    "mehrdeutig": "using A = cres.io.File;\nusing A = cres.io.Dir;\nclass K {\n    A a;\n    A b;\n}\n",
    "methoden_generisch": "class G {\npublic:\n    T id<T>(T x) { return x; }\n    void f<T : Hashable, U : new()>(T a, U b) { }\n    void g<T : Gibts>(T a) { }\n    ref T& h<T>(T[] xs) & { return xs[0]; }\n    void k(Func<own G, G&, void> f) { }\n}\n",
    "zwei_main": "i32 main(string[] args) {\n    return 0;\n}\ni32 main(string[] args) {\n    return 1;\n}\n",
    "doppelter_typ": "class A { }\nclass A { }\nenum A { X }\n",
}

SYMBOLE = ["debug,linux", "release,windows"]


def make_cases(tmp, sub):
    """Legt die Grenzfälle für Projekte und das Verzeichnis unter tmp/sub an."""
    inputs = []
    for name, (yaml, extra) in {**PROJEKT_FAELLE, **VERZEICHNIS_FAELLE}.items():
        d = tmp / sub / name
        d.mkdir(parents=True)
        (d / "cres.yaml").write_bytes(yaml.encode("utf-8"))
        for rel, text in extra.items():
            f = d / rel
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(text.encode("utf-8"))
        inputs.append((f"Grenzfall {name}", d))
    return inputs


def project_inputs():
    dirs = sorted(p.parent for p in (ROOT / "conformance").rglob("cres.yaml"))
    # nur die äußeren Projekte; Abhängigkeiten werden über sie geladen
    outer = [d for d in dirs if not any(o != d and o in d.parents for o in dirs)]
    singles = sorted((ROOT / "conformance").rglob("*.cres"))
    singles = [f for f in singles if not any(o in f.parents for o in dirs)]
    compiler = ROOT / "cres-compiler"
    return outer + [compiler, compiler / "front", compiler / "interp"] + singles


def defs_inputs():
    grammar = sorted((ROOT / "cres-grammar" / "tests").rglob("*.cres"))
    return project_inputs() + grammar


def files():
    out = []
    for sub in ["conformance", "cres-grammar/tests", "cresc/std", "cres-compiler/src",
                "cres-compiler/front/src", "cres-compiler/interp/src"]:
        out += sorted((ROOT / sub).rglob("*.cres"))
    return out


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", input="")
    if r.returncode != 0:
        return f"Exit-Code {r.returncode}: {r.stderr.strip()[:300]}\n" + r.stdout
    return r.stdout


def both(compilers, part, args):
    baseline, current = compilers
    return run([str(baseline), part, *args]), run([str(current), part, *args])


# Zahl der Threads für die Stufen, die nur lesen (-j); project und lock laufen nacheinander,
# weil sie den gemeinsamen Zwischenspeicher CRES_CACHE beschreiben können.
JOBS = 1


def many(compilers, part, arg_lists):
    """both() für viele Eingaben, in JOBS Threads; Ergebnisse in der Reihenfolge der Eingaben."""
    with ThreadPoolExecutor(JOBS) as pool:
        return list(pool.map(lambda args: both(compilers, part, args), arg_lists))


def report(name, a, b, verbose):
    if a == b:
        if verbose:
            print(f"  ok     {name}")
        return True
    la, lb = a.splitlines(), b.splitlines()
    i = next((k for k in range(max(len(la), len(lb))) if k >= len(la) or k >= len(lb) or la[k] != lb[k]), 0)
    print(f"  MISMATCH {name}: line {i + 1}")
    print(f"     Baseline: {la[i] if i < len(la) else '(<end>)'}")
    print(f"      Current:  {lb[i] if i < len(lb) else '(<end>)'}")
    return False


def projekt(compilers, tmp, verbose):
    ok = bad = 0
    std = str(ROOT / "cresc" / "std")
    inputs = [(str(p.relative_to(ROOT)).replace("\\", "/"), p) for p in project_inputs()]
    inputs += make_cases(tmp, "projekte")
    for name, path in inputs:
        for mode in ([], ["--release"]):
            args = [*mode, std, str(path)]
            a, b = both(compilers, "project", args)
            if name == "Grenzfall unterordner_mit_projekt":
                files = [line.split(" projekt=", 1)[0] for line in b.splitlines()
                         if line.startswith("datei ") and " projekt=1 " in line]
                expected = ["datei src/a.cres", "datei src/main.cres", "datei src/pkg/inner/Y.cres", "datei src/z.cres"]
                if files != expected:
                    print(f"  MISMATCH {name}: expected source files {expected}, got {files}")
                    bad += 1
                    continue
            if report(f"{name} {' '.join(mode)}".strip(), a, b, verbose):
                ok += 1
            else:
                bad += 1
    return ok, bad


def lock(compilers, tmp, verbose):
    ok = bad = 0
    inputs = [(str(p.relative_to(ROOT)).replace("\\", "/"), p) for p in project_inputs() if p.is_dir()]
    inputs += make_cases(tmp, "lock")
    for name, path in inputs:
        a, b = both(compilers, "lock", ["--stdout", str(path)])
        # Bei Fehlern unterscheiden sich die Formen der Meldungen; verglichen wird nur das Scheitern.
        if a.startswith("Exit-Code") and b.startswith("Exit-Code"):
            a, b = a.splitlines()[0], b.splitlines()[0]
        if report(name, a, b, verbose):
            ok += 1
        else:
            bad += 1
    return ok, bad


def defs(compilers, tmp, verbose):
    ok = bad = 0
    std = str(ROOT / "cresc" / "std")
    inputs = [(str(p.relative_to(ROOT)).replace("\\", "/"), p) for p in defs_inputs()]
    for name, text in DEFS_FAELLE.items():
        f = tmp / f"defs_{name}.cres"
        f.write_bytes(text.encode("utf-8"))
        inputs.append((f"Grenzfall {name}", f))
    results = many(compilers, "defs", [[std, str(path)] for _, path in inputs])
    for (name, _), (a, b) in zip(inputs, results):
        if report(name, a, b, verbose):
            ok += 1
        else:
            bad += 1
    return ok, bad


def fr_programs(tmp, count):
    """Übersetzte FCres-Programme als Dateien (wie in fr-model/compare.py)."""
    sys.path.insert(0, str(ROOT / "fr-model"))
    from fcres import ParseError, parse
    from fcres.gen import generate
    from fcres.to_cres import Untranslatable, translate
    progs = []
    for path in sorted((ROOT / "fr-model" / "tests").glob("*/*.fr")):
        try:
            progs.append((f"FCres {path.parent.name}/{path.name}", parse(path.read_text(encoding="utf-8"))))
        except ParseError:
            continue
    for seed in range(count):
        progs.append((f"FCres seed{seed}", generate(seed)))
    out = []
    for name, prog in progs:
        try:
            text, _ = translate(prog)
        except Untranslatable:
            continue
        f = tmp / f"fr_{len(out)}.cres"
        f.write_bytes(text.encode("utf-8"))
        out.append((name, f))
    return out


def pruefe(compilers, tmp, verbose, fr_count):
    ok = bad = 0
    std = str(ROOT / "cresc" / "std")
    inputs = [(p.relative_to(ROOT).as_posix(), p) for p in defs_inputs()]
    inputs += fr_programs(tmp, fr_count)
    results = many(compilers, "diagnose", [[std, str(path)] for _, path in inputs])
    for (name, _), (a, b) in zip(inputs, results):
        if report(name, a, b, verbose):
            ok += 1
        else:
            bad += 1
    return ok, bad


def main():
    stages = ["tokens", "pre", "ast", "project", "lock", "defs", "diagnose"]
    parser = argparse.ArgumentParser(description=__doc__)
    other = parser.add_mutually_exclusive_group(required=True)
    other.add_argument("--cresc", action="store_true", help="compare with cresc")
    other.add_argument("--baseline", type=pathlib.Path, help="compare with this crescc")
    parser.add_argument("--exe", default=DEFAULT_EXE, type=pathlib.Path)
    parser.add_argument("-v", action="store_true")
    parser.add_argument("--fr", type=int, default=300)
    parser.add_argument("-j", type=int, default=min(os.cpu_count() or 4, 16), help="threads (default: processors, at most 16)")
    parser.add_argument("parts", nargs="*", metavar="STAGE")
    options = parser.parse_intermixed_args()
    baseline = CRESC if options.cresc else options.baseline
    compilers = (baseline.resolve(), options.exe.resolve())
    if options.cresc and not CRESC.is_file():
        parser.error(f"{CRESC} was not found. Run cargo build in cresc/ first.")
    for compiler in compilers:
        if not compiler.is_file():
            parser.error(f"{compiler} was not found. Build crescc with the bootstrap script first.")
    if compilers[0] == compilers[1]:
        parser.error("--baseline and --exe must refer to different builds")
    aliases = {"projekt": "project", "pruefe": "diagnose"}
    parts = [aliases.get(part, part) for part in options.parts] or stages
    for part in parts:
        if part not in stages:
            parser.error(f"unknown stage: {part}")
    verbose, fr_count = options.v, options.fr
    global JOBS
    JOBS = max(1, options.j)
    total = {}
    with tempfile.TemporaryDirectory() as tmp:
        # der lange Pfad: unter Windows kann TEMP einen 8.3-Namen enthalten (RUNNER~1), den
        # cresc zum langen Namen auflöst, crescc aber so ausgibt, wie er übergeben wurde
        tmp = str(pathlib.Path(tmp).resolve())
        # ein leerer Zwischenspeicher für das Verzeichnis im Netz (R-11.35)
        os.environ["CRES_CACHE"] = str(pathlib.Path(tmp) / "cache")
        os.environ.pop("CRES_REGISTRY_TRUST", None)
        cases = {"tokens": LEXER_FAELLE, "pre": PRE_FAELLE, "ast": AST_FAELLE}
        for part in parts:
            ok = bad = 0
            print(f"{part}:")
            if part == "project":
                ok, bad = projekt(compilers, pathlib.Path(tmp), verbose)
                total[part] = (ok, bad)
                continue
            if part == "lock":
                ok, bad = lock(compilers, pathlib.Path(tmp), verbose)
                total[part] = (ok, bad)
                continue
            if part == "defs":
                ok, bad = defs(compilers, pathlib.Path(tmp), verbose)
                total[part] = (ok, bad)
                continue
            if part == "diagnose":
                ok, bad = pruefe(compilers, pathlib.Path(tmp), verbose, fr_count)
                total[part] = (ok, bad)
                continue
            inputs = [(str(f.relative_to(ROOT)).replace("\\", "/"), f) for f in files()]
            for name, text in cases[part].items():
                f = pathlib.Path(tmp) / f"{part}_{name}.cres"
                f.write_bytes(text.encode("utf-8"))
                inputs.append((f"Grenzfall {name}", f))
            labelled = []
            for name, f in inputs:
                variants = [[str(f)]] if part == "tokens" else [[s, str(f)] for s in SYMBOLE]
                for args in variants:
                    labelled.append((name if part == "tokens" else f"{name} [{args[0]}]", args))
            results = many(compilers, part, [args for _, args in labelled])
            for (label, _), (a, b) in zip(labelled, results):
                if report(label, a, b, verbose):
                    ok += 1
                else:
                    bad += 1
            total[part] = (ok, bad)
    print()
    for part, (ok, bad) in total.items():
        print(f"{part:8} matched: {ok}, mismatched: {bad}")
    sys.exit(1 if any(bad for _, bad in total.values()) else 0)


if __name__ == "__main__":
    main()
