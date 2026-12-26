#!/bin/bash

SIM="./dpm_simulator"
PSM="example/psm.txt"
PY_SCRIPT="coefficient_extimation.py"
OUT_CSV="results_history.csv"

WORKLOADS=(
    "../workloads/workload_1.txt"
    "../workloads/workload_2.txt"
)

THR_IDLE_LIST=(0.0 0.8 4.0 5.0)
THR_SLEEP_LIST=(73.41 100.0 120.0 500.0 1000.0)

# Intestazione CSV
echo "workload,K,K1,K2,K3,thr_idle,thr_sleep,n_trans,t_run,t_idle,t_sleep,t_wait,e_dpm,over_pred,under_pred,mae" > "$OUT_CSV"

for WL in "${WORKLOADS[@]}"; do
    WL_NAME=$(basename "$WL")
    echo ">>> Elaborazione $WL_NAME ..."

    #coeffificient exstimation
    PY_OUT=$(python3 "$PY_SCRIPT" "$WL" 3)
    K=$(echo "$PY_OUT"  | grep "K  =" | awk '{print $3}')
    K1=$(echo "$PY_OUT" | grep "K1 =" | awk '{print $3}')
    K2=$(echo "$PY_OUT" | grep "K2 =" | awk '{print $3}')
    K3=$(echo "$PY_OUT" | grep "K3 =" | awk '{print $3}')

    echo "    Coeff: K=$K K1=$K1 K2=$K2 K3=$K3"

    # 2. Sweep sulle soglie
    for THR_I in "${THR_IDLE_LIST[@]}"; do
        for THR_S in "${THR_SLEEP_LIST[@]}"; do
            OUT=$("$SIM" -h "$K" "$K1" "$K2" "$K3" "$THR_I" "$THR_S" -psm "$PSM" -wl "$WL")

    N_TRANS=$(echo "$OUT" | grep "N. of transitions"        | awk -F'= ' '{print $2}' | awk '{print $1}')
    T_RUN=$(echo "$OUT"   | grep "Total time in state Run"   | awk -F'= ' '{print $2}' | tr -d 's')
    T_IDLE=$(echo "$OUT"  | grep "Total time in state Idle"  | awk -F'= ' '{print $2}' | tr -d 's')
    T_SLEEP=$(echo "$OUT" | grep "Total time in state Sleep" | awk -F'= ' '{print $2}' | tr -d 's')
    T_WAIT=$(echo "$OUT"  | grep "Timeout waiting time"      | awk -F'= ' '{print $2}' | tr -d 's')
    E_DPM=$(echo "$OUT"   | grep "Tot. Energy w/o DPM"       | awk -F'= ' '{print $3}' | tr -d 'J')
    OVER=$(echo "$OUT"    | grep "Over-predictions"          | awk -F'= ' '{print $2}')
    UNDER=$(echo "$OUT"   | grep "Under-predictions"         | awk -F'= ' '{print $2}')
    MAE=$(echo "$OUT"     | grep "\[sim\] MAE ="             | awk -F'= ' '{print $2}' | tr -d 'ms')

            OVER=${OVER:-NA}
            UNDER=${UNDER:-NA}
            MAE=${MAE:-NA}

            echo "$WL_NAME,$K,$K1,$K2,$K3,$THR_I,$THR_S,$N_TRANS,$T_RUN,$T_IDLE,$T_SLEEP,$T_WAIT,$E_DPM,$OVER,$UNDER,$MAE" >> "$OUT_CSV"
        done
    done
done

echo ">>> Fatto! Risultati salvati in $OUT_CSV"