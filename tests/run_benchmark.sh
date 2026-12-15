#!/usr/bin/env bash
set -e

cd "$(dirname "$0")/.."
mkdir -p logs/bench docs/grafikler

# Deneyin Batarya (BAT) modunda basladigindan emin ol
mkdir -p mock_sysfs/power_supply/AC0
echo "0" > mock_sysfs/power_supply/AC0/online

DURATION=20

run_case() {
    local SCENARIO=$1
    local CLASS_NAME=$2
    local WORKERS=$3
    local LOAD_PCT=$4

    echo "=========================================================="
    echo ">>> SENARYO $SCENARIO | Uygulama: $CLASS_NAME | CPU Yuku: %$LOAD_PCT ($WORKERS cekirdek)"
    echo "=========================================================="

    echo "[1/2] Standart Pardus (Baseline) olculuyor (${DURATION}s)..."
    stress-ng --cpu "$WORKERS" --cpu-load "$LOAD_PCT" --timeout "$((DURATION + 2))s" --quiet &
    STRESS_PID=$!
    ./pardus-powerd --baseline --test-class="$CLASS_NAME" --duration="$DURATION" --csv="logs/bench/${SCENARIO}_baseline.csv" > /dev/null
    wait "$STRESS_PID" 2>/dev/null || true

    sleep 2

    echo "[2/2] Onerilen Sistem (Context-Aware) olculuyor (${DURATION}s)..."
    stress-ng --cpu "$WORKERS" --cpu-load "$LOAD_PCT" --timeout "$((DURATION + 2))s" --quiet &
    STRESS_PID=$!
    ./pardus-powerd --test-class="$CLASS_NAME" --duration="$DURATION" --csv="logs/bench/${SCENARIO}_smart.csv" > /dev/null
    wait "$STRESS_PID" 2>/dev/null || true

    sleep 2
}

run_case "A_okuma"   "evince"  2 45
run_case "B_web"     "firefox" 2 60
run_case "C_derleme" "code"    3 85

echo "=========================================================="
echo ">>> TUM DENEYLER TAMAMLANDI! Grafikler ve ozet tablo uretiliyor..."
python3 tests/plot_results.py
