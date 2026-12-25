#!/bin/bash
# Step 4: download the benchmarked models and verify their SHA-256.
# Sizes/hashes from the Hugging Face API (paths-info, lfs.oid).
# If a DNS filter (e.g. an ad blocker) blocks the Hugging Face CDN
# (us.aws.cdn.hf.co / cas-bridge.xethub.hf.co), allowlist it, or download on
# another machine and copy the files over; the hash check still applies.
set -euo pipefail
DIR="${MODEL_DIR:-/opt/llm/models}"
mkdir -p "$DIR" && cd "$DIR"

fetch() {  # repo file sha256
  local repo=$1 file=$2 sha=$3
  if echo "$sha  $file" | sha256sum -c - >/dev/null 2>&1; then echo "ok (cached) $file"; return; fi
  curl -fL --retry 3 -C - -o "$file.part" "https://huggingface.co/$repo/resolve/main/$file"
  echo "$sha  $file.part" | sha256sum -c - && mv "$file.part" "$file"
}

# Qwen3-1.7B Q4_K_M (Apache-2.0), 1,107,409,472 bytes
fetch unsloth/Qwen3-1.7B-GGUF Qwen3-1.7B-Q4_K_M.gguf b139949c5bd74937ad8ed8c8cf3d9ffb1e99c866c823204dc42c0d91fa181897
# Ternary-Bonsai-2-9B PQ2_0 (Apache-2.0, base Qwen3.5-9B), 2,416,851,840 bytes
fetch prism-ml/Ternary-Bonsai-2-9B-gguf Ternary-Bonsai-2-9B-PQ2_0.gguf 7a89ab48f5038c704480f60781f9b8d4035351f5f6beb7d11fad80001fde23f9
ls -la "$DIR"
