# 05 — Models and memory sizing

Scripts: [`scripts/03-build-llama-prism.sh`](../scripts/03-build-llama-prism.sh),
[`scripts/04-download-models.sh`](../scripts/04-download-models.sh)

## Models benchmarked

| Model | File | Bytes | SHA-256 | Licence | Engine |
|---|---|---:|---|---|---|
| Qwen3-1.7B Q4_K_M | `unsloth/Qwen3-1.7B-GGUF` · `Qwen3-1.7B-Q4_K_M.gguf` | 1,107,409,472 | `b139949c5bd74937ad8ed8c8cf3d9ffb1e99c866c823204dc42c0d91fa181897` | Apache-2.0 | mainline llama.cpp |
| Ternary-Bonsai-2-9B PQ2_0 | `prism-ml/Ternary-Bonsai-2-9B-gguf` · `Ternary-Bonsai-2-9B-PQ2_0.gguf` | 2,416,851,840 | `7a89ab48f5038c704480f60781f9b8d4035351f5f6beb7d11fad80001fde23f9` | Apache-2.0 | PrismML fork |

Bonsai-2-9B is a ternary (≈2.13 bits/weight) version of Qwen3.5-9B. Mainline llama.cpp has no
Vulkan shaders for its PQ2_0 format, so build the PrismML fork pinned to `f70247610e58…`, the
version proven on gfx7.

## Memory budget: the real limit

The GPU and the OS share 5.7 GiB; the GTT cap is 5.0 GiB. Hermes Agent requires a **64K**
context, so the KV cache is the item to size. KV bytes per token for full-attention layers:
`layers × 2 (K,V) × kv_heads × head_dim × bytes`.

| Model | Full-attention layers | KV per token (f16) | 64K KV | Fits with weights? |
|---|---|---:|---|---|
| Qwen3-1.7B | 28 of 28 | 112 KiB | 7.0 GiB f16 · 4.0 GiB q8/q8 · **3.0 GiB q8 K + q4 V** · 2.1 GiB q4/q4 | only q8 K + q4 V or smaller (q8/q8 OOMed) |
| Qwen3.5-9B / Bonsai-2-9B | 8 of 32 (hybrid, 24 linear-attention) | 32 KiB | 2.0 GiB f16 · **1.06 GiB q8/q8** | yes, comfortably |

Measured on the live 64K servers:

| Server | GPU memory (GTT) used | System memory still available |
|---|---:|---:|
| Qwen3-1.7B, q8_0 K / q4_0 V, YaRN ×2 | 4.4 GiB | ~0.9 GiB |
| Bonsai-2-9B, q8_0 / q8_0, native context | **3.79 GiB** | **~1.5 GiB** |

Qwen3-1.7B's GGUF reports a trained context of 40,960 tokens, so its 64K server uses
`--rope-scaling yarn --rope-scale 2 --yarn-orig-ctx 32768`. Bonsai (Qwen3.5 base) has a native
262K context.

## Coding quality vs speed

| | Qwen3-1.7B | Bonsai-2-9B |
|---|---:|---:|
| Coding test (32 points) | 16 | **22** |
| Writing @ empty context | **40.9 tok/s** | 14.1 tok/s |
| Reading @ empty context | **346 tok/s** | 85.6 tok/s |
| Reading slowdown 0 → 16K | −77% | **−26%** |

Pick **Bonsai** for code, **Qwen3-1.7B** for fast chat. Hybrid models slow down much less as a
conversation grows, because only a few layers attend over the whole context.

## Considered but not run

- **NVIDIA Nemotron-Labs Dory 2.0-4B** (looped hybrid): small KV, 6 of 52 layers full attention,
  but mainline llama.cpp has no `dory2` architecture yet (PR #32766), and its rectangular
  gated-delta-net kernels (PR #32765) exist for CPU/CUDA/Metal only, not Vulkan. Only an 8.2 GB
  BF16 GGUF is published officially.
- **Qwen3.5-2B / 4B:** hybrids with mainline Vulkan support and a 0.75 / 2.0 GiB f16 64K KV.
  Promising; not benchmarked here.
- **Garlic LLM** (native PS4 OS homebrew, Qwen3.5-9B / Bonsai-27B): runs outside Linux and its
  max 32K context is below Hermes's 64K minimum.
- **Ollama / ONNX Runtime / NCNN:** no PS4 evidence; use llama.cpp.
