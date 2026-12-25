#!/bin/sh
# M52: crescc und cresi unter Sanitizern (T-8.7), nach dem Bootstrap. Befehle, auch mehrere:
#
#   build-asan   baut cres-compiler/build/asan/crescc mit address,undefined
#   build-asan-cresi  baut cres-compiler/build/asani/cresi mit address,undefined, daneben eine
#                Kopie von build/crescc (crescc test --interp nimmt den cresi neben crescc)
#   build-tsan   baut cres-compiler/build/tsan/crescc mit thread
#   check-asan   asan/crescc über den Compiler (diagnose, c --release, test --check-only)
#   check-tools  check.py lsp, dap, fmt, jobs und cache mit asan/crescc; nur lokal, nicht in der
#                CI (lsp und jobs in WSL mit 24 Kernen je fast 20 Minuten)
#   check-tsan   tsan/crescc mit CRES_JOBS=8: diagnose, c --release, build
#   check-tsan-lsp  check.py lsp mit tsan/crescc und CRES_JOBS=8; nur lokal, nicht in der CI
#                (in WSL mit 24 Kernen über eine halbe Stunde)
#   threads      Kapitel 16 und die Tests zu Prozessen, Netz, Strömen über TCP und TLS (M61) und zur
#                Lesegrenze (M62) unter
#                thread (mit build/crescc)
#   tests-1      Konformitätstests der Kapitel 4 bis 11 unter address,undefined (mit Lecks)
#   tests-2      ebenso die Kapitel 12, 15 und 16
#   tests-3, tests-4  ebenso Kapitel 13, die Tests mit gerader und mit ungerader Nummer (die CI teilt
#                die Tests auf vier Jobs)
#   interp-1 bis interp-4  dieselben Tests mit asani/cresi (test --interp, ohne
#                Leckprüfung)
#
# Die gebauten Programme finden Standardbibliothek und Laufzeit über ihren Ort. Ein Befund
# beendet ein Programm mit Exit-Code 99.
set -eu

root=$(cd "$(dirname "$0")/../.." && pwd)
build="$root/cres-compiler/build"
std="$root/cresc/std"
compiler="$root/cres-compiler"

step() {
    echo "== $*"
    start=$(date +%s)
    "$@"
    echo "   $(( $(date +%s) - start )) s"
}

# Kopien der Kapitel von Teil $1 nach $2/conformance; crescc test folgt keinen symbolischen Links
copy_part() {
    mkdir -p "$2/conformance"
    for chapter in "$root"/conformance/ch*; do
        case "$(basename "$chapter")" in
        ch12_*|ch15_*|ch16_*) part=2 ;;
        ch13_*) part=34 ;;
        *) part=1 ;;
        esac
        case "$part" in
        *"$1"*) cp -r "$chapter" "$2/conformance/" ;;
        esac
    done
    # Kapitel 13 geteilt nach der letzten Ziffer der Nummer: So wachsen beide Teile gleich
    case "$1" in
    3) other='[13579]' ;;
    4) other='[02468]' ;;
    *) return 0 ;;
    esac
    for test in "$2"/conformance/ch13_*/*/*; do
        if basename "$test" | grep -q "^[a-z]*[0-9]*${other}_"; then
            rm -r "$test"
        fi
    done
}

for cmd in "$@"; do
    case "$cmd" in
    build-asan)
        mkdir -p "$build/asan"
        step env CRES_SANITIZE=address,undefined "$build/crescc" build --release -o "$build/asan/crescc" "$compiler"
        ;;
    build-asan-cresi)
        mkdir -p "$build/asani"
        cp "$build/crescc" "$build/asani/crescc"
        step env CRES_SANITIZE=address,undefined "$build/crescc" build --release -o "$build/asani/cresi" "$compiler/interp"
        ;;
    build-tsan)
        mkdir -p "$build/tsan"
        step env CRES_SANITIZE=thread "$build/crescc" build --release -o "$build/tsan/crescc" "$compiler"
        ;;
    check-asan)
        out=$(mktemp -d)
        step "$build/asan/crescc" diagnose "$std" "$compiler"
        step "$build/asan/crescc" c --release "$std" "$compiler" "$out/gen.c"
        cmp "$out/gen.c" "$build/gen1.c"
        step "$build/asan/crescc" test --check-only "$root"
        rm -rf "$out"
        ;;
    check-tools)
        for check in lsp dap fmt jobs cache; do
            step python3 "$root/.github/scripts/check.py" "$check" --compiler "$build/asan/crescc"
        done
        ;;
    check-tsan)
        out=$(mktemp -d)
        step env CRES_JOBS=8 "$build/tsan/crescc" diagnose "$std" "$compiler"
        step env CRES_JOBS=8 "$build/tsan/crescc" c --release "$std" "$compiler" "$out/gen.c"
        cmp "$out/gen.c" "$build/gen1.c"
        step env CRES_JOBS=8 CRES_BUILD_CACHE=off "$build/tsan/crescc" build --release -o "$out/cresi" "$compiler/interp"
        rm -rf "$out"
        ;;
    check-tsan-lsp)
        # der Sprachserver unter ThreadSanitizer braucht für Antworten und Beenden ein Vielfaches
        step env CRES_JOBS=8 CRES_CHECK_TIME_SCALE=20 python3 "$root/.github/scripts/check.py" lsp --compiler "$build/tsan/crescc"
        ;;
    threads)
        # Kopien: crescc test folgt keinen symbolischen Links
        t=$(mktemp -d)
        mkdir -p "$t/conformance/ch13_standard_library/runtime"
        cp -r "$root/conformance/ch16_threads" "$t/conformance/ch16_threads"
        for name in process net_ stream_t stream_g read_timeout thread tls_ peer; do
            for f in "$root"/conformance/ch13_standard_library/runtime/l*_"$name"*.cres; do
                cp "$f" "$t/conformance/ch13_standard_library/runtime/"
            done
        done
        # M60: auch die Tests aus Kapitel 15 mit Threads (Rückruf aus einem fremden Thread,
        # optionale Bibliothek, die mehrere Threads zugleich laden)
        mkdir -p "$t/conformance/ch15_c_interop/runtime"
        cp -r "$root/conformance/ch15_c_interop/native" "$t/conformance/ch15_c_interop/native"
        rm -rf "$t/conformance/ch15_c_interop/native/build"
        cp -r "$root"/conformance/ch15_c_interop/runtime/l*thread* "$t/conformance/ch15_c_interop/runtime/"
        step env CRES_SANITIZE=thread "$build/crescc" test "$t"
        rm -rf "$t"
        ;;
    tests-[1-4])
        t=$(mktemp -d)
        copy_part "${cmd#tests-}" "$t"
        step env CRES_SANITIZE=address,undefined "$build/crescc" test "$t"
        rm -rf "$t"
        ;;
    interp-[1-4])
        # cresi hält in einigen Tests Zyklen aus shared (Objekte des Interpreters, R-12.11), die
        # LeakSanitizer als indirekte Lecks meldet; geprüft werden hier Zugriffe und UB
        t=$(mktemp -d)
        copy_part "${cmd#interp-}" "$t"
        step env ASAN_OPTIONS=detect_leaks=0 "$build/asani/crescc" test --interp "$t"
        rm -rf "$t"
        ;;
    *)
        echo "usage: $0 build-asan|build-asan-cresi|build-tsan|check-asan|check-tools|check-tsan|check-tsan-lsp|threads|tests-N|interp-N..." >&2
        exit 2
        ;;
    esac
done
echo "sanitized-compiler.sh $*: no report"
