#!/usr/bin/env python3
"""Compare the numeric fast path with the general bytecode interpreter."""

import argparse
import os
from pathlib import Path
import subprocess
import time


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
EXE = ".exe" if os.name == "nt" else ""
CASES = (
    ("exit", "", 'print("before"); return 7;', 7),
    ("division", "class M { public: static i32 div(i32 x) { return 12 / x; } }",
     'print("before"); return M::div(0);', 2),
    ("remainder", "", "i64 n = 0; i64 x = 12 % n; return 0;", 2),
    ("overflow_add", "", "i64 x = 9223372036854775807; x = x + 1; return 0;", 2),
    ("overflow_increment", "", "i32 x = 2147483647; x++; return 0;", 2),
    ("overflow_multiply", "", "i64 x = 9223372036854775807; x = x * 2; return 0;", 2),
    ("overflow_divide", "", "i64 x = -9223372036854775808; i64 y = -1; x = x / y; return 0;", 2),
    ("remainder_min", "", "i64 x = -9223372036854775808; i64 y = -1; print((x % y).toString()); return 0;", 0),
    ("shift_count", "", "i64 n = 64; i64 x = 1; x = x << n; return 0;", 2),
    ("signed_shift", "", "i32 x = 1; x = x << 31; print(x.toString()); return 0;", 0),
    ("narrowing_cast", "", "i64 x = 2147483648; i32 y = cast<i32>(x); return 0;", 2),
    ("float_cast", "", "f64 x = 9223372036854775808.0; i64 y = cast<i64>(x); return 0;", 2),
    ("nan_cast", "", "f64 x = 0.0; f64 y = x / x; i64 z = cast<i64>(y); return 0;", 2),
    ("assertion", "", 'assert(false, "halt"); return 0;', 2),
    ("short_circuit", 'class M { public: static bool bad() { fail("wrong"); return false; } }',
     'assert(true || M::bad(), "halt"); return 0;', 0),
    ("scope", "", "{ i64 x = 7; print(x.toString()); } i64 x = 2; print(x.toString()); return 0;", 0),
    ("float_call", "class M { public: static f64 scale(f64 x) { return x * 2.0; } }",
     "f64 x = M::scale(3.0); i64 y = cast<i64>(x); print(y.toString()); return 0;", 0),
    ("type_error", "", 'i64 x = "wrong"; return 0;', 1),
    ("unused_type_error", 'class M { public: static i64 bad() { return "wrong"; } }', "return 0;", 1),
    ("stack_limit", "class M { public: static i32 recurse(i32 x) { return M::recurse(x + 1); } }",
     "return M::recurse(0);", 2),
)


def run(exe, option, source, timeout):
    start = time.perf_counter()
    env = dict(os.environ, CRES_BYTECODE_CACHE="off")
    result = subprocess.run([exe, "run", option, source], cwd=ROOT, env=env, capture_output=True, timeout=timeout)
    return (result.returncode, result.stdout, result.stderr), time.perf_counter() - start


def compare(exe, source, expected_exit, timeout):
    general, general_seconds = run(exe, "--interp", source, timeout)
    bytecode, bytecode_seconds = run(exe, "--bytecode", source, timeout)
    if general != bytecode or general[0] != expected_exit:
        raise SystemExit(
            f"{source.name}: expected exit {expected_exit}, matching stdout and stderr\n"
            f"General  {general[0]} {general[1][:250]!r} {general[2][:250]!r}\n"
            f"Bytecode {bytecode[0]} {bytecode[1][:250]!r} {bytecode[2][:250]!r}"
        )
    return general_seconds, bytecode_seconds


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--crescc", type=Path, default=ROOT / "cres-compiler" / "build" / ("crescc" + EXE))
    parser.add_argument("--checks-only", action="store_true")
    parser.add_argument("--timeout", type=float, default=3600, help="seconds per full benchmark run")
    args = parser.parse_args()
    exe = args.crescc.resolve()
    out = HERE / "out" / "bytecode-checks"
    out.mkdir(parents=True, exist_ok=True)
    for name, definitions, body, expected_exit in CASES:
        source = out / (name + ".cres")
        source.write_text(f"{definitions}\ni32 main(string[] args) {{\n{body}\n}}\n", encoding="utf-8")
        compare(exe, source, expected_exit, 30)
    print(f"{len(CASES)} cases match", flush=True)
    if not args.checks_only:
        for name in ("b01_numbers", "b02_recursion"):
            print(f"Running {name}", flush=True)
            general, bytecode = compare(exe, HERE / (name + ".cres"), 0, args.timeout)
            print(f"{name}: general {general:.3f} s, bytecode {bytecode:.3f} s, factor {general / bytecode:.2f}", flush=True)


if __name__ == "__main__":
    main()
