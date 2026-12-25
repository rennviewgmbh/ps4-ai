#!/bin/bash
# Step 3: build the PrismML llama.cpp fork (Vulkan) for ternary models such as
# Ternary-Bonsai-2-9B (PQ2_0). Mainline llama.cpp lacks the ternary Vulkan shaders.
# Requires step 2 (patched Mesa). Run as root on the PS4 with llama-server stopped.
set -euo pipefail
SRC="${SRC:-/opt/llm/llama.cpp-prism}"
PIN="${PIN:-f70247610e588c7f843349f769c9a6fe7f683695}"   # proven on the PS4 (gfx7) GPU
JOBS="${JOBS:-4}"

if [ ! -d "$SRC/.git" ]; then
  git clone --filter=blob:none https://github.com/PrismML-Eng/llama.cpp.git "$SRC"
fi
cd "$SRC" && git fetch --depth 1 origin "$PIN" && git checkout -q "$PIN"
git log -1 --format='%H %cd' | tee "$SRC.commit"
cmake -B build-vk -DCMAKE_BUILD_TYPE=Release -DGGML_NATIVE=ON -DGGML_VULKAN=ON -DLLAMA_CURL=OFF -DLLAMA_BUILD_TESTS=OFF
cmake --build build-vk -j "$JOBS" --target llama-server llama-bench
echo "PrismML build done: $SRC/build-vk/bin"
