# 09 — References

## Projects used

| Project | Link | Used for |
|---|---|---|
| Vue-after-free | https://github.com/Vuemony/vue-after-free | entry exploit (FW 12.02) |
| GoldHEN | https://github.com/GoldHEN/GoldHEN | homebrew enabler, payload loader, FTP |
| PS4-Multiboot | https://github.com/blue0x1/PS4-Multiboot | Linux payload, installer, kernel 7.3.3, Ubuntu rootfs |
| PS4-Multiboot v1.5.0-beta.10 kernel config | https://github.com/blue0x1/PS4-Multiboot/releases/download/v1.5.0-beta.10/kernel.config | KVM/HSA/container options |
| Strawberry PS4 kernel | https://gitlab.com/rmuxnet/linux (branch `ps4/7.3.3`) | kernel tree, `drivers/ps4/ps4-fan.c` |
| Scottcjn/ps4-rocm | https://github.com/Scottcjn/ps4-rocm | PS4 RADV compute patch, GPU findings (MIT) |
| ps4-rocm FINDINGS | https://github.com/Scottcjn/ps4-rocm/blob/main/docs/FINDINGS.md | FLAT/LDS/compute-queue analysis, memory limits |
| Scottcjn/ps4-ai-benchmarks | https://github.com/Scottcjn/ps4-ai-benchmarks | coding test, published PS4 Pro results (MIT) |
| NewbsterCode/ps4-pro-llm-benchmarks | https://github.com/NewbsterCode/ps4-pro-llm-benchmarks | CPU-only PS4 Pro reference results |
| llama.cpp | https://github.com/ggml-org/llama.cpp | inference engine (`v1.2.0`) |
| llama.cpp build docs | https://github.com/ggml-org/llama.cpp/blob/master/docs/build.md | build flags |
| PrismML llama.cpp fork | https://github.com/PrismML-Eng/llama.cpp | ternary Vulkan shaders (`f70247610e58`) |
| Mesa | https://archive.mesa3d.org/ · https://docs.mesa3d.org/relnotes/26.3.1.html | RADV driver 26.3.1 + checksum |
| libdrm | https://dri.freedesktop.org/libdrm/ | libdrm 2.4.134 |

## Models

| Model | Link |
|---|---|
| Qwen3-1.7B GGUF (unsloth) | https://huggingface.co/unsloth/Qwen3-1.7B-GGUF |
| Ternary-Bonsai-2-9B GGUF | https://huggingface.co/prism-ml/Ternary-Bonsai-2-9B-gguf |
| Qwen3.5-9B (Bonsai base, config) | https://huggingface.co/Qwen/Qwen3.5-9B |
| Qwen3.5-2B / 4B (candidates) | https://huggingface.co/Qwen/Qwen3.5-2B · https://huggingface.co/Qwen/Qwen3.5-4B |
| NVIDIA Nemotron-Labs Dory 2.0-4B | https://huggingface.co/nvidia/NVIDIA-Nemotron-Labs-Dory2.0-4B-BF16 |

## llama.cpp issues and PRs referenced

- Dory 2.0 support (open at the time of writing): https://github.com/ggml-org/llama.cpp/pull/32766
- Rectangular gated-delta-net states, CPU/CUDA/Metal only: https://github.com/ggml-org/llama.cpp/pull/32765

## Other PS4 AI work

- Garlic LLM (native PS4 OS LLM app): https://github.com/leonardo-alegria/garlic-llm
- GarlicDiffusion (native PS4 OS Stable Diffusion): https://github.com/DJTOMATO/GarlicDiffusion
- Coverage of Garlic LLM: https://www.tomshardware.com/video-games/playstation/jailbroken-ps4-runs-9-billion-parameter-ai-model-at-up-to-43-tokens-per-second-open-source-garlic-llm-bypasses-drivers-to-talk-directly-to-the-2013-era-gpu

## Clients

- Hermes Agent: https://github.com/NousResearch/hermes-agent · docs: https://hermes-agent.nousresearch.com/docs/
