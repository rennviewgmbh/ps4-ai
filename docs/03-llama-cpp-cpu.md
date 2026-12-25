# 03 — llama.cpp on the CPU (baseline)

Script: [`scripts/01-build-llama-cpu.sh`](../scripts/01-build-llama-cpu.sh)

```bash
sudo LLAMA_TAG=v1.2.0 bash scripts/01-build-llama-cpu.sh
```

- Native build: `-DGGML_NATIVE=ON` targets btver2 (AVX + F16C). Never use AVX2 prebuilt binaries.
- `-j 4` is RAM-safe on ~6 GiB. **Stop any running llama-server first**: there is no swap.
- ~30 minutes on 8 Jaguar cores. Run it detached with `systemd-run`. A `nohup … &` inside a
  non-interactive SSH session dies when the session closes.

## Measured (Qwen3-1.7B Q4_K_M, CPU)

| Threads | pp512 (tok/s) | tg128 (tok/s) |
|---:|---:|---:|
| 2 | 9.5 | 3.9 |
| 4 | 18.8 | 7.3 |
| 6 | 25.9 | 9.9 |
| 8 | **33.9** | **11.3** |

Scaling is close to linear; use all 8 threads for CPU inference.

With the context filling (8 threads, q8_0/q4_0 KV, flash attention):
pp512 32.9 → 24.2 → 19.2 tok/s and tg128 10.5 → 7.3 → 5.3 tok/s at depth 0 / 2K / 4K.

An agent prompt of ~15K tokens takes **over 12 minutes** to read on the CPU. That's why the
GPU path matters.
