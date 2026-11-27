#!/usr/bin/env bash
set -euo pipefail

GEM5_BIN="/home/caioneses/TP_ACIII/gem5-src/build/X86/gem5.opt"
SCRIPT_PY="gem5_configs/run_tlb_exp.py"
BENCH_BIN="./bench_gem5"
OUT_BASE="results/gem5"
JOBS=4

mkdir -p "$OUT_BASE"

run_one() {
    local page="$1"
    local dist="$2"
    local stlb="$3"
    local exp_name="page_${page}_dist_${dist}_stlb_${stlb}"
    local out_dir="${OUT_BASE}/${exp_name}"
    mkdir -p "$out_dir"
    echo "[INICIANDO] ${exp_name}"
    "$GEM5_BIN" \
        --outdir="$out_dir" \
        "$SCRIPT_PY" \
        --bin="$BENCH_BIN" \
        --page-size="$page" \
        --dist="$dist" \
        --stlb-entries="$stlb" \
        --roi-insts=10000000 > "${out_dir}/run.log" 2>&1
    echo "[CONCLUÍDO] ${exp_name}"
}

export -f run_one
export GEM5_BIN SCRIPT_PY BENCH_BIN OUT_BASE

# Gera as 12 combinações e executa 4 por vez
for page in 4KB 2MB; do
    for dist in uniform zipf; do
        for stlb in 512 1024 2048; do
            echo "$page $dist $stlb"
        done
    done
done | xargs -n 3 -P "$JOBS" bash -c 'run_one "$1" "$2" "$3"' _

echo "Todas as 12 simulações no gem5 foram concluídas!"
