#!/usr/bin/env bash
set -euo pipefail

BENCH_BIN="./bench_native"
OUT_BASE="results/native"
REPEATS=5
CORE_ID=0

mkdir -p "$OUT_BASE"

for page in 4kb 2mb; do
    for dist in uniform zipf; do
        exp_name="native_page_${page}_dist_${dist}"
        out_dir="${OUT_BASE}/${exp_name}"
        mkdir -p "$out_dir"

        echo "=========================================================="
        echo "Executando ensaio nativo (ROI isolada): ${exp_name}"
        echo "=========================================================="

        for r in $(seq 1 $REPEATS); do
            FIFO_IN=$(mktemp -u)
            FIFO_OUT=$(mktemp -u)
            mkfifo "$FIFO_IN" "$FIFO_OUT"
            exec 3<> "$FIFO_IN"
            exec 4<> "$FIFO_OUT"
            rm -f "$FIFO_IN" "$FIFO_OUT"

            perf stat -x, \
                --delay=-1 \
                --control fd:3,4 \
                -e cpu_core/cycles/,cpu_core/instructions/,cpu_core/dTLB-loads/,cpu_core/dTLB-load-misses/,cpu_core/dtlb_load_misses.walk_completed/ \
                -o "${out_dir}/perf_run_${r}.csv" \
                taskset -c $CORE_ID "$BENCH_BIN" \
                --vocab 250000 \
                --dim 1024 \
                --queries 1000000 \
                --dist "$dist" \
                --page "$page" \
                --seed $((40 + r)) > "${out_dir}/stdout_${r}.log"

            exec 3>&- 4>&-
        done
    done
done
