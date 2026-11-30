#!/usr/bin/env python3
"""Verify the bytecode cache and measure startup with zero-work benchmark copies."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import shutil
import statistics
import subprocess
import time
import uuid


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
EXE = ".exe" if os.name == "nt" else ""
MISS = b"bytecode cache: miss"
HIT = b"bytecode cache: hit"


def run(exe, source, directory, home=ROOT):
    env = dict(os.environ, CRES_HOME=str(home), CRES_BYTECODE_CACHE=str(directory),
               CRES_BYTECODE_CACHE_TRACE="1")
    start = time.perf_counter()
    result = subprocess.run([exe, "run", "--bytecode", source], cwd=ROOT, env=env,
                            capture_output=True, timeout=30)
    return result, time.perf_counter() - start


def check(exe, source, directory, status, expected, home=ROOT, exit_code=0):
    result, seconds = run(exe, source, directory, home)
    if (result.returncode, result.stdout, result.stderr.strip()) != (exit_code, expected, status):
        raise RuntimeError((source.name, status, result))
    return seconds


def regression_checks(exe, work):
    source = work / "cache_contract.cres"
    cache = work / "contract"
    body = ('i32 main(string[] args) { print("old"); '
            'i64 x = cast<i64>(0.10000000000000002 * 100000000000000000.0); '
            'print(x.toString()); return 0; }\n')
    changed = body.replace('"old"', '"new"')
    source.write_text(body, encoding="utf-8")
    expected, _ = run(exe, source, "off")
    if expected.returncode != 0 or expected.stderr:
        raise RuntimeError(expected)
    output = expected.stdout
    check(exe, source, cache, MISS, output)
    check(exe, source, cache, HIT, output)

    stamp = source.stat()
    source.write_text(changed, encoding="utf-8")
    os.utime(source, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
    output = output.replace(b"old", b"new")
    check(exe, source, cache, MISS, output)
    check(exe, source, cache, HIT, output)

    entry, = cache.glob("*.json")
    record = json.loads(entry.read_text(encoding="utf-8"))
    record[2] = record[2] + " "
    entry.write_text(json.dumps(record), encoding="utf-8")
    check(exe, source, cache, MISS, output)
    check(exe, source, cache, HIT, output)

    record = json.loads(entry.read_text(encoding="utf-8"))
    record[2] = "{}"
    record[1] = hashlib.sha256(record[2].encode("utf-8")).hexdigest()
    entry.write_text(json.dumps(record), encoding="utf-8")
    check(exe, source, cache, MISS, output)
    check(exe, source, cache, HIT, output)

    invalid = changed + 'class Bad { public: static i64 unused() { return "wrong"; } }\n'
    source.write_text(invalid, encoding="utf-8")
    diagnosed, _ = run(exe, source, "off")
    if diagnosed.returncode != 1 or b"error" not in diagnosed.stdout:
        raise RuntimeError(diagnosed)
    check(exe, source, cache, MISS, diagnosed.stdout, exit_code=1)
    source.write_text(changed, encoding="utf-8")
    check(exe, source, cache, HIT, output)

    home = work / "other-home"
    shutil.copytree(ROOT / "cresc/std", home / "cresc/std")
    runtime = home / "cres-compiler/runtime"
    runtime.mkdir(parents=True)
    shutil.copyfile(ROOT / "cres-compiler/runtime/cres_rt.c", runtime / "cres_rt.c")
    check(exe, source, cache, MISS, output, home)
    check(exe, source, cache, HIT, output, home)
    std = home / "cresc/std/cres/io/Io.cres"
    stamp = std.stat()
    original = std.read_bytes()
    modified = original.replace(b"Standardbibliothek", b"standardbibliothek", 1)
    if original == modified:
        raise RuntimeError("standard library edit did not change the file")
    std.write_bytes(modified)
    os.utime(std, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
    check(exe, source, cache, MISS, output, home)
    check(exe, source, cache, HIT, output, home)

    parallel = work / "parallel"
    with ThreadPoolExecutor(max_workers=4) as pool:
        runs = list(pool.map(lambda _: run(exe, source, parallel), range(4)))
    for result, _ in runs:
        status = result.stderr.splitlines()
        if result.returncode or result.stdout != output or status not in (
            [HIT], [MISS], [MISS, b"bytecode cache: write unavailable"]
        ):
            raise RuntimeError(result)
    check(exe, source, parallel, HIT, output)
    signed_zero = work / "signed_zero.cres"
    signed_zero.write_text(
        "i32 main(string[] args) { f64 zero = -0.0; i64 x = cast<i64>(1.0 / zero); return 0; }\n",
        encoding="utf-8",
    )
    expected_error, _ = run(exe, signed_zero, "off")
    if expected_error.returncode != 2 or b"-infinity" not in expected_error.stderr.lower():
        raise RuntimeError(expected_error)
    for marker in (MISS, HIT):
        result, _ = run(exe, signed_zero, cache)
        status, _, error = result.stderr.partition(b"\n")
        if (result.returncode, result.stdout, status.rstrip(), error) != (
            2, expected_error.stdout, marker, expected_error.stderr
        ):
            raise RuntimeError(result)
    print("Cache checks passed", flush=True)


def starts(exe, work, name, initial, edited, runs):
    source = work / (name + ".cres")
    times = {"cold": [], "warm": [], "edited": [], "warm_after_edit": [], "disabled": []}
    source.write_text(initial, encoding="utf-8")
    before, _ = run(exe, source, "off")
    source.write_text(edited, encoding="utf-8")
    after, _ = run(exe, source, "off")
    if before.returncode or after.returncode or before.stderr or after.stderr or before.stdout == after.stdout:
        raise RuntimeError((before, after))
    for index in range(runs):
        directory = work / f"{name}-{index}"
        source.write_text(initial, encoding="utf-8")
        times["cold"].append(check(exe, source, directory, MISS, before.stdout))
        times["warm"].append(check(exe, source, directory, HIT, before.stdout))
        times["disabled"].append(check(exe, source, "off", b"", before.stdout))
        source.write_text(edited, encoding="utf-8")
        times["edited"].append(check(exe, source, directory, MISS, after.stdout))
        times["warm_after_edit"].append(check(exe, source, directory, HIT, after.stdout))
    return {phase: {"median_ms": statistics.median(sample) * 1000, "seconds": sample}
            for phase, sample in times.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--crescc", type=Path, default=ROOT / "cres-compiler" / "build" / ("crescc" + EXE))
    parser.add_argument("--runs", type=int, default=15)
    parser.add_argument("--checks-only", action="store_true")
    args = parser.parse_args()
    if args.runs < 1:
        parser.error("--runs must be positive")
    exe = args.crescc.resolve()
    work = HERE / "out" / "bytecode-cache" / uuid.uuid4().hex
    work.mkdir(parents=True)
    regression_checks(exe, work)
    if args.checks_only:
        return
    results = {}
    b01 = (HERE / "b01_numbers.cres").read_text(encoding="utf-8").replace("100000000;", "0;")
    b02 = (HERE / "b02_recursion.cres").read_text(encoding="utf-8")
    b02 = b02.replace("fib(32)", "fib(0)").replace("tak(24, 16, 8)", "tak(0, 0, 0)").replace("i < 2000000;", "i < 0;")
    for name, initial, edited in (("b01_numbers", b01, b01.replace('"s "', '"S "')),
                                   ("b02_recursion", b02, b02.replace('"gcd "', '"GCD "'))):
        results[name] = starts(exe, work, name, initial, edited, args.runs)
        print(name, {phase: round(row["median_ms"], 2) for phase, row in results[name].items()}, flush=True)
    target = work / "startup.json"
    target.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    print(target)


if __name__ == "__main__":
    main()
