#!/bin/bash
# PS4 Pro LLM benchmark matrix. Runs on the PS4 as root via systemd-run.
# Stops llama-server (frees shared GPU/system memory), pins the fan at full
# speed, logs temperatures, runs llama-bench (JSON), then restores everything.
set -u
OUT=/root/bench-$(date +%Y%m%d-%H%M)
mkdir -p "$OUT"
M=/opt/llm/models/Qwen3-1.7B-Q4_K_M.gguf
CRIT=$(ls /sys/devices/platform/ps4-fan/hwmon/hwmon*/temp1_crit)
APU=/sys/devices/platform/ps4-fan/hwmon/hwmon0/temp1_input
[ -r "$APU" ] || APU=$(ls /sys/devices/platform/ps4-fan/hwmon/hwmon*/temp1_input)
VK_ICD=/opt/mesa-ps4-compute/share/vulkan/icd.d/radeon_icd.x86_64.json

restore() {
    kill "$TP" 2>/dev/null
    echo 75000 > "$CRIT"
    sync; echo 3 > /proc/sys/vm/drop_caches
    systemctl start llama-server
    echo "restored; results in $OUT"
}
trap restore EXIT

systemctl stop llama-server
sleep 3
sync; echo 3 > /proc/sys/vm/drop_caches
echo 45000 > "$CRIT"

# Temperature/memory logger: epoch,apu_c,gtt_mib,mem_avail_mib,phase
echo "t,apu_c,gtt_mib,avail_mib,phase" > "$OUT/thermal.csv"
echo idle > "$OUT/phase"
(
  while :; do
    echo "$(date +%s),$(( $(cat "$APU") / 1000 )),$(( $(cat /sys/class/drm/card0/device/mem_info_gtt_used) / 1048576 )),$(( $(awk '/MemAvailable/{print $2}' /proc/meminfo) / 1024 )),$(cat "$OUT/phase")" >> "$OUT/thermal.csv"
    sleep 5
  done
) &
TP=$!

{
  echo "date=$(date -Is)"
  echo "kernel=$(uname -r)"
  echo "cpu=$(grep -m1 'model name' /proc/cpuinfo | cut -d: -f2 | xargs) x$(nproc)"
  echo "mem_total_mib=$(( $(awk '/MemTotal/{print $2}' /proc/meminfo) / 1024 ))"
  echo "gtt_total_mib=$(( $(cat /sys/class/drm/card0/device/mem_info_gtt_total) / 1048576 ))"
  echo "llama_commit=$(cat /opt/llm/llama.cpp.commit)"
  VK_ICD_FILENAMES=$VK_ICD VK_DRIVER_FILES=$VK_ICD timeout 60 vulkaninfo --summary 2>/dev/null | grep -E 'deviceName|driverInfo|apiVersion' | sed 's/^[[:space:]]*//'
} > "$OUT/system.txt"

sleep 30   # idle baseline

run() {  # name phase build envflag args...
    local name=$1 phase=$2 bin=$3 vk=$4; shift 4
    echo "$phase" > "$OUT/phase"
    if [ "$vk" = 1 ]; then
        VK_ICD_FILENAMES=$VK_ICD VK_DRIVER_FILES=$VK_ICD GGML_VK_PREFER_HOST_MEMORY=1 \
          timeout 1500 "$bin" -m "$M" "$@" -o json > "$OUT/$name.json" 2> "$OUT/$name.err"
    else
        timeout 2400 "$bin" -m "$M" "$@" -o json > "$OUT/$name.json" 2> "$OUT/$name.err"
    fi
    echo "$name exit=$?" >> "$OUT/runs.txt"
    sync; echo 3 > /proc/sys/vm/drop_caches
    echo cooldown > "$OUT/phase"; sleep 20
}

CPU=/opt/llm/llama.cpp/build/bin/llama-bench
GPU=/opt/llm/llama.cpp/build-vk/bin/llama-bench

# 1. CPU thread scaling at depth 0
run cpu_threads cpu "$CPU" 0 -t 2,4,6,8 -p 512 -n 128 -r 2
# 2. GPU, flash attention off, f16 KV (peak speed)
run gpu_fa0 gpu "$GPU" 1 -ngl 99 -t 4 -fa 0 -p 512 -n 128 -r 3
# 3. GPU production config (fa on, q8 K / q4 V) across context depth
run gpu_prod_depth gpu "$GPU" 1 -ngl 99 -t 4 -fa 1 -ctk q8_0 -ctv q4_0 -p 512 -n 128 -d 0,2048,4096,8192,16384 -r 1
# 4. GPU prompt-batch scaling (production config)
run gpu_prod_pp gpu "$GPU" 1 -ngl 99 -t 4 -fa 1 -ctk q8_0 -ctv q4_0 -p 64,128,256,512,1024 -n 0 -r 2
# 5. CPU across context depth (same KV config as production)
run cpu_depth cpu "$CPU" 0 -t 8 -fa 1 -ctk q8_0 -ctv q4_0 -p 512 -n 128 -d 0,2048,4096 -r 1

echo done > "$OUT/phase"
sleep 10
echo "gpu_trouble=$(dmesg | grep -ciE 'ring [a-z_0-9.]+ timeout|gpu reset')" >> "$OUT/system.txt"
echo BENCH_DONE
