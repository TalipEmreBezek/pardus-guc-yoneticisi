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
    local LOAD_PCT=$3

    echo "=========================================================="
    echo ">>> SENARYO $SCENARIO | Uygulama: $CLASS_NAME | Hedef CPU Yuku: %$LOAD_PCT"
    echo "=========================================================="

    echo "[1/2] Standart Pardus (Baseline) olculuyor (${DURATION}s)..."
    python3 tests/cpu_load.py "$LOAD_PCT" "$((DURATION + 2))" &
    LOAD_PID=$!
    sleep 1
    ./pardus-powerd --baseline --test-class="$CLASS_NAME" --duration="$DURATION" --csv="logs/bench/${SCENARIO}_baseline.csv" > /dev/null
    wait "$LOAD_PID" 2>/dev/null || true

    sleep 2

    echo "[2/2] Onerilen Sistem (Context-Aware) olculuyor (${DURATION}s)..."
    python3 tests/cpu_load.py "$LOAD_PCT" "$((DURATION + 2))" &
    LOAD_PID=$!
    sleep 1
    ./pardus-powerd --test-class="$CLASS_NAME" --duration="$DURATION" --csv="logs/bench/${SCENARIO}_smart.csv" > /dev/null
    wait "$LOAD_PID" 2>/dev/null || true

    sleep 2
}

run_case "A_okuma"   "evince"  45
run_case "B_web"     "firefox" 65
run_case "C_derleme" "code"    85

echo "=========================================================="
echo ">>> TUM DENEYLER TAMAMLANDI! Grafikler ve ozet tablo uretiliyor..."
python3 tests/plot_results.py
