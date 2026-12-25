#!/bin/bash
# Step 1: build mainline llama.cpp for the PS4 CPU (Jaguar: AVX + F16C, no AVX2/FMA).
# Run as root on the PS4 (Ubuntu 24.04). Takes ~30 min on 8 Jaguar cores.
# Run it detached so an SSH drop does not kill it, e.g.:
#   systemd-run --unit=llama-build --collect -p StandardOutput=file:/root/llama-build.log \
#     -p StandardError=file:/root/llama-build.log /bin/bash 01-build-llama-cpu.sh
set -euo pipefail
LLAMA_TAG="${LLAMA_TAG:-v1.2.0}"            # tested: v1.2.0 = commit 7b923e60af99
PREFIX="${PREFIX:-/opt/llm}"
JOBS="${JOBS:-4}"                            # -j4 is RAM-safe on ~6 GiB; stop llama-server first

export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq build-essential cmake git libcurl4-openssl-dev ccache

mkdir -p "$PREFIX" && cd "$PREFIX"
[ -d llama.cpp ] || git clone --depth 1 --branch "$LLAMA_TAG" https://github.com/ggml-org/llama.cpp.git
cd llama.cpp
git log -1 --format='%H %cd' | tee "$PREFIX/llama.cpp.commit"
cmake -B build -DCMAKE_BUILD_TYPE=Release -DGGML_NATIVE=ON -DGGML_VULKAN=OFF -DLLAMA_CURL=ON -DLLAMA_BUILD_TESTS=OFF
cmake --build build -j "$JOBS" --target llama-server llama-cli llama-bench
echo "CPU build done: $PREFIX/llama.cpp/build/bin"
