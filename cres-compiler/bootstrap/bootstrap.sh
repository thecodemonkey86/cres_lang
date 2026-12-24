#!/bin/sh
# Baut crescc ohne Rust aus dem eingecheckten C-Startpunkt (Meilenstein M8).
#
#   cres-compiler/bootstrap/bootstrap.sh [--check-seed]
#
# 1. Stufe 0: bootstrap/crescc.c mit der C-Laufzeit übersetzen, Teil für Teil parallel (M30).
# 2. Stufe 0 übersetzt den Compiler aus dem Quelltext (C-Code gen1, Stufe 1).
# 3. Stufe 1 übersetzt ihn noch einmal (gen2). Fixpunkt: gen1 und gen2 sind gleich.
#    Ist gen1 gleich dem Startpunkt, wird Stufe 1 nicht neu übersetzt (gleicher C-Code).
# Mit --check-seed muss außerdem gen1 gleich dem Startpunkt sein (er ist aktuell).
# 4. Das neue crescc baut den Interpreter und Debugger cresi aus cres-compiler/interp (M32);
#    cresi hat keinen eigenen Startpunkt.
# Ergebnis: cres-compiler/build/crescc und cres-compiler/build/cresi. Der C-Compiler ist $CC,
# sonst cc.
set -eu

here=$(cd "$(dirname "$0")" && pwd)
compiler=$(dirname "$here")
root=$(dirname "$compiler")
runtime="$compiler/runtime"
build="$compiler/build"
cc=${CC:-cc}
flags="-std=c17 -O2 -ffp-contract=off -D_POSIX_C_SOURCE=200809L -pthread"
jobs=$(getconf _NPROCESSORS_ONLN 2>/dev/null || echo 4)
if [ -n "${CRES_JOBS:-}" ] && [ "$CRES_JOBS" -ge 1 ] 2>/dev/null && [ "$CRES_JOBS" -lt "$jobs" ]; then
    jobs=$CRES_JOBS
fi

check_seed=0
if [ "${1:-}" = "--check-seed" ]; then
    check_seed=1
fi

# compile_parts SOURCE OUTDIR EXE: übersetzt eine Datei aus `crescc c` Teil für Teil parallel
# und bindet sie. Jeder Block "#if !defined(CRES_PART) || CRES_PART == k" ... "#endif" wird
# eine eigene Datei mit #include "head.h"; die größten Teile laufen zuerst.
compile_parts() {
    parts="$2/parts"
    rm -rf "$parts"
    mkdir -p "$parts"
    # Ein "#endif" wird zurückgehalten: steht danach (nach Leerzeilen) eine Marke oder das
    # Dateiende, schließt es den Teil und entfällt.
    awk -v dir="$parts" '
        NR == 1 { next }
        /^#if !defined\(CRES_PART\) \|\| CRES_PART == [0-9]+$/ {
            if (file != "") close(file)
            file = dir "/part_" $NF ".c"
            print "#include \"head.h\"" > file
            held = ""
            next
        }
        file == "" { print > (dir "/head.h"); next }
        held != "" && $0 == "" { held = held "\n"; next }
        held != "" { print held > file; held = "" }
        $0 == "#endif" { held = $0; next }
        { print > file }
    ' "$1"
    # shellcheck disable=SC2086
    "$cc" $flags -I "$runtime" -c "$runtime/cres_rt.c" -o "$parts/cres_rt.o" &
    rt=$!
    # shellcheck disable=SC2016
    (cd "$parts" && ls -S part_*.c) | xargs -P "$jobs" -I {} sh -c '"$0" $1 -I "$2" -c "$3/{}" -o "$3/{}.o"' "$cc" "$flags" "$runtime" "$parts"
    wait "$rt"
    # shellcheck disable=SC2086
    "$cc" $flags "$parts"/part_*.c.o "$parts/cres_rt.o" -lm -ldl -o "$3"
}

mkdir -p "$build/stage0" "$build/stage1"

echo "Stage 0: building the seed with $cc, part by part in parallel ($jobs jobs)"
compile_parts "$here/crescc.c" "$build/stage0" "$build/stage0/crescc"

echo "Stage 1: the seed compiles cres-compiler"
"$build/stage0/crescc" c --release "$root/cresc/std" "$compiler" "$build/gen1.c"
if cmp -s "$here/crescc.c" "$build/gen1.c"; then
    # Gleicht gen1 dem Startpunkt, entstünde Stufe 1 aus demselben C-Code wie Stufe 0;
    # Stufe 0 dient dann als Stufe 1, Stufe 2 prüft weiterhin den Fixpunkt.
    echo "gen1 equals the seed; stage 0 serves as stage 1"
    cp "$build/stage0/crescc" "$build/stage1/crescc"
else
    compile_parts "$build/gen1.c" "$build/stage1" "$build/stage1/crescc"
fi

echo "Stage 2: stage 1 compiles cres-compiler again"
"$build/stage1/crescc" c --release "$root/cresc/std" "$compiler" "$build/gen2.c"

if ! cmp -s "$build/gen1.c" "$build/gen2.c"; then
    echo "No fixpoint: stage 1 and stage 2 generated different C code" >&2
    exit 1
fi
echo "Fixpoint reached: stage 1 and stage 2 generate the same C code."

if ! cmp -s "$here/crescc.c" "$build/gen1.c"; then
    if [ "$check_seed" = 1 ]; then
        echo "The seed bootstrap/crescc.c is out of date; refresh it with" >&2
        echo "  cres-compiler/build/crescc c --release cresc/std cres-compiler cres-compiler/bootstrap/crescc.c" >&2
        cp "$build/stage1/crescc" "$build/crescc"
        exit 1
    fi
    echo "Note: the seed differs from the current compiler (refresh bootstrap/crescc.c)."
else
    echo "The seed is up to date."
fi

cp "$build/stage1/crescc" "$build/crescc"
echo "Built $build/crescc"

echo "Building cresi (interpreter and debugger) with the new crescc"
CRES_CC="$cc" "$build/crescc" build --release -o "$build/cresi" "$compiler/interp"
echo "Built $build/cresi"
