#!/bin/bash
# Local logic test for ps4-fan-curve.sh with a simulated temperature sequence.
cd "$(dirname "$0")"
bash -n ps4-fan-curve.sh && echo syntax-ok
T=$(mktemp); C=$(mktemp); echo 50000 > "$T"; echo 75000 > "$C"
TEMP_FILE=$T CRIT_FILE=$C INTERVAL=0.2 MIN_HOLD=1 bash ps4-fan-curve.sh > out.log 2>&1 &
P=$!
for t in 50 60 65 70 73 75 70 67 65 66 63 59 57 55 66 72 rm; do
    if [ "$t" = rm ]; then rm -f "$T"; else echo "${t}000" > "$T"; fi
    sleep 0.7
done
sleep 0.5; kill -TERM "$P"; wait "$P"
cat out.log; echo "final crit: $(cat "$C")"; rm -f "$C" out.log
