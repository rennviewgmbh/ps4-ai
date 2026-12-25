#!/bin/bash
# Bonsai-2-9B vs Qwen3-1.7B on the PS4 GPU: same coding test + same speed benchmark.
# Ends with the Qwen3-1.7B GPU server running. Requires steps 1-4 and /etc/llama-server.env.
set -u
REPO="${REPO:-$(cd "$(dirname "$0")/../.." && pwd)}"   # this repository (for systemd/ units and codetest.py)
OUT=/root/compare-$(date +%Y%m%d-%H%M); mkdir -p "$OUT"
CRIT=$(ls /sys/devices/platform/ps4-fan/hwmon/hwmon*/temp1_crit)
. /etc/llama-server.env; export LLAMA_API_KEY
UNIT=/etc/systemd/system/llama-server.service
ENVV="VK_ICD_FILENAMES=/opt/mesa-ps4-compute/share/vulkan/icd.d/radeon_icd.x86_64.json VK_DRIVER_FILES=/opt/mesa-ps4-compute/share/vulkan/icd.d/radeon_icd.x86_64.json GGML_VK_PREFER_HOST_MEMORY=1"
wait_up() { for i in $(seq 90); do curl -s -m 3 localhost:8080/health | grep -q ok && return 0; sleep 2; done; return 1; }
trouble() { dmesg | grep -ciE 'ring [a-z_0-9.]+ timeout|gpu reset' || true; }

echo "gpu_trouble_start=$(trouble)" > "$OUT/summary.txt"
install -m 644 "$REPO/systemd/llama-server-bonsai.service" "$UNIT"; systemctl daemon-reload
systemctl restart llama-server

# 1. Coding test: Bonsai (live server)
wait_up && python3 "$REPO/scripts/bench/codetest.py" 8080 bonsai-2-9b "$OUT/code" | tee "$OUT/code_bonsai.txt"

# 2. Speed benchmark: Bonsai, same matrix as Qwen (server stopped, fan medium)
systemctl stop llama-server; sleep 3; sync; echo 3 > /proc/sys/vm/drop_caches
echo 62000 > "$CRIT"
B=/opt/llm/llama.cpp-prism/build-vk/bin/llama-bench
M=/opt/llm/models/Ternary-Bonsai-2-9B-PQ2_0.gguf
env $ENVV timeout 1500 $B -m $M -ngl 99 -t 4 -fa 0 -p 512 -n 128 -r 3 -o json > "$OUT/bonsai_fa0.json" 2> "$OUT/bonsai_fa0.err"
echo "bonsai_fa0 exit=$?" >> "$OUT/summary.txt"; sync; echo 3 > /proc/sys/vm/drop_caches; sleep 15
env $ENVV timeout 2400 $B -m $M -ngl 99 -t 4 -fa 1 -ctk q8_0 -ctv q8_0 -p 512 -n 128 -d 0,2048,4096,8192,16384 -r 1 -o json > "$OUT/bonsai_prod_depth.json" 2> "$OUT/bonsai_prod_depth.err"
echo "bonsai_prod_depth exit=$?" >> "$OUT/summary.txt"; sync; echo 3 > /proc/sys/vm/drop_caches; sleep 15
env $ENVV timeout 1500 $B -m $M -ngl 99 -t 4 -fa 1 -ctk q8_0 -ctv q8_0 -p 64,128,256,512,1024 -n 0 -r 2 -o json > "$OUT/bonsai_prod_pp.json" 2> "$OUT/bonsai_prod_pp.err"
echo "bonsai_prod_pp exit=$?" >> "$OUT/summary.txt"; sync; echo 3 > /proc/sys/vm/drop_caches
echo 75000 > "$CRIT"

# 3. Coding test: Qwen3-1.7B GPU server (restored as the default)
install -m 644 "$REPO/systemd/llama-server-qwen3.service" "$UNIT"; systemctl daemon-reload; systemctl reset-failed llama-server 2>/dev/null
systemctl start llama-server
wait_up && python3 "$REPO/scripts/bench/codetest.py" 8080 qwen3-1.7b "$OUT/code" | tee "$OUT/code_qwen.txt"

echo "gpu_trouble_end=$(trouble)" >> "$OUT/summary.txt"
echo "server=$(systemctl is-active llama-server) fan_curve=$(systemctl is-active ps4-fan-curve)" >> "$OUT/summary.txt"
echo COMPARE_DONE "$OUT"
