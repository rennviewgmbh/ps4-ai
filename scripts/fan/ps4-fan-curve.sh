#!/bin/bash
# ps4-fan-curve: temperature-driven fan control for the PS4 while llama-server runs.
# The PS4 southbridge spins the fan to hold the APU at a target temperature
# (ps4_fan hwmon temp1_crit, 20-85 C). This loop picks the target from the
# current APU temperature with hysteresis and a minimum hold time.
set -u

TEMP_FILE="${TEMP_FILE:-}"
CRIT_FILE="${CRIT_FILE:-}"
INTERVAL="${INTERVAL:-5}"     # seconds between readings
MIN_HOLD="${MIN_HOLD:-30}"    # seconds a level is held before moving down

# Fan targets (millidegrees C) per level.
TARGET_QUIET=75000
TARGET_MEDIUM=62000
TARGET_MAX=45000
# Thresholds (degrees C).
UP_MAX=72       # quiet/medium -> max
UP_MEDIUM=64    # quiet -> medium
DOWN_MEDIUM=66  # max -> medium
DOWN_QUIET=58   # medium -> quiet

hw=$(ls -d /sys/devices/platform/ps4-fan/hwmon/hwmon* 2>/dev/null | head -1)
[ -n "$TEMP_FILE" ] || TEMP_FILE="$hw/temp1_input"
[ -n "$CRIT_FILE" ] || CRIT_FILE="$hw/temp1_crit"
[ -r "$TEMP_FILE" ] && [ -w "$CRIT_FILE" ] || { echo "ps4_fan hwmon not found" >&2; exit 1; }

level=""
since=0

set_level() {
    local new=$1 temp=$2 target
    case $new in
        quiet)  target=$TARGET_QUIET ;;
        medium) target=$TARGET_MEDIUM ;;
        max)    target=$TARGET_MAX ;;
    esac
    if echo "$target" > "$CRIT_FILE"; then
        echo "APU ${temp} C -> ${new} (fan target $((target / 1000)) C)"
        level=$new
        since=$(date +%s)
    else
        echo "failed to write fan target $target" >&2
    fi
}

restore() {
    echo "$TARGET_QUIET" > "$CRIT_FILE" 2>/dev/null
    echo "stopping: fan target restored to $((TARGET_QUIET / 1000)) C"
    exit 0
}
trap restore TERM INT

echo "ps4-fan-curve started (interval ${INTERVAL}s, hold ${MIN_HOLD}s)"
while :; do
    raw=$(cat "$TEMP_FILE" 2>/dev/null) || raw=""
    if [ -z "$raw" ]; then
        # Cannot read temperature: fail safe to full fan.
        [ "$level" = max ] || set_level max "?"
        sleep "$INTERVAL" & wait $!
        continue
    fi
    t=$((raw / 1000))
    now=$(date +%s)
    held=$((now - since))

    if [ -z "$level" ]; then
        if   [ "$t" -ge "$UP_MAX" ];    then set_level max "$t"
        elif [ "$t" -ge "$UP_MEDIUM" ]; then set_level medium "$t"
        else                                 set_level quiet "$t"; fi
    else
        case $level in
            quiet)
                if   [ "$t" -ge "$UP_MAX" ];    then set_level max "$t"
                elif [ "$t" -ge "$UP_MEDIUM" ]; then set_level medium "$t"; fi ;;
            medium)
                if   [ "$t" -ge "$UP_MAX" ]; then set_level max "$t"
                elif [ "$t" -le "$DOWN_QUIET" ] && [ "$held" -ge "$MIN_HOLD" ]; then set_level quiet "$t"; fi ;;
            max)
                if [ "$t" -le "$DOWN_QUIET" ] && [ "$held" -ge "$MIN_HOLD" ]; then set_level quiet "$t"
                elif [ "$t" -le "$DOWN_MEDIUM" ] && [ "$held" -ge "$MIN_HOLD" ]; then set_level medium "$t"; fi ;;
        esac
    fi
    sleep "$INTERVAL" & wait $!
done
