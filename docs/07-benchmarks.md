# 07 — Benchmarks: method, commands and results

Harness: [`scripts/bench/`](../scripts/bench/) · raw data: [`results/`](../results/) · reports:
[`reports/`](../reports/)

## Speed benchmark (`ps4-bench.sh`, Qwen3-1.7B incl. CPU)

[`scripts/bench/ps4-bench.sh`](../scripts/bench/ps4-bench.sh) runs as root on the console:

1. stops llama-server (frees the shared memory) and drops caches,
2. pins the fan at full speed and logs APU temperature, GTT and available memory every 5 s,
3. runs `llama-bench -o json`:

| Run | Command (abridged) | Output |
|---|---|---|
| CPU thread scaling | CPU build, `-t 2,4,6,8 -p 512 -n 128 -r 2` | `results/qwen3-1.7b/cpu_threads.json` |
| GPU peak | `-ngl 99 -t 4 -fa 0 -p 512 -n 128 -r 3` | `gpu_fa0.json` |
| GPU live config vs depth | `-fa 1 -ctk q8_0 -ctv q4_0 -p 512 -n 128 -d 0,2048,4096,8192,16384 -r 1` | `gpu_prod_depth.json` |
| GPU prompt length | `-fa 1 -ctk q8_0 -ctv q4_0 -p 64,128,256,512,1024 -n 0 -r 2` | `gpu_prod_pp.json` |
| CPU vs depth | CPU build, `-t 8 -fa 1 -ctk q8_0 -ctv q4_0 -d 0,2048,4096 -r 1` | `cpu_depth.json` |

4. restores the fan and restarts llama-server on exit (trap).

GPU runs use `VK_ICD_FILENAMES`/`VK_DRIVER_FILES` for the patched ICD and
`GGML_VK_PREFER_HOST_MEMORY=1`. Duration: ~30 minutes.

## Comparison (`compare.sh`, Bonsai vs Qwen)

[`scripts/bench/compare.sh`](../scripts/bench/compare.sh): coding test on Bonsai's live server →
the same GPU speed matrix for Bonsai (live config: `-ctk q8_0 -ctv q8_0`) → switch to the Qwen
unit → coding test on Qwen. Output: `results/bonsai-2-9b/`.

## Coding test (`codetest.py`)

Vendored from [Scottcjn/ps4-ai-benchmarks](https://github.com/Scottcjn/ps4-ai-benchmarks) (MIT),
with an API-key header added. Temperature 0, thinking off, max 1,500 tokens. Each model's first
```` ```python ```` block runs in a subprocess with hidden unit tests and a 20 s timeout:
`merge_intervals` (9 checks), `eval_expr` without eval/ast (14), `LRUCache` (9) = **32 points**.

```bash
LLAMA_API_KEY=... python3 scripts/bench/codetest.py 8080 <label> <outdir>
```

## Reports

```bash
python3 scripts/bench/make_report.py results/qwen3-1.7b reports/qwen3-1.7b-benchmark.html
python3 scripts/bench/make_report_bonsai.py results/qwen3-1.7b results/bonsai-2-9b reports/bonsai-2-9b-benchmark.html
python3 tools/extract_graphs.py reports/bonsai-2-9b-benchmark.html reports/graphs bonsai
```

The HTML is self-contained (inline SVG, no network). The standalone SVGs in `reports/graphs/`
are extracted from it.

## Results: Qwen3-1.7B Q4_K_M

| Config | Test | Depth | tok/s |
|---|---|---:|---:|
| CPU 2 / 4 / 6 / 8 threads | pp512 | 0 | 9.5 / 18.8 / 25.9 / 33.9 |
| CPU 2 / 4 / 6 / 8 threads | tg128 | 0 | 3.9 / 7.3 / 9.9 / 11.3 |
| GPU fa off f16 KV | pp512 · tg128 | 0 | **387.2 · 53.2** |
| GPU live (fa on, q8_0 K / q4_0 V) | pp512 | 0 / 2K / 4K / 8K / 16K | 346.4 / 232.7 / 183.4 / 128.9 / 80.8 |
| GPU live | tg128 | 0 / 2K / 4K / 8K / 16K | 40.9 / 33.4 / 30.3 / 25.5 / 19.5 |
| GPU live | pp64 / 128 / 256 / 512 / 1024 | 0 | 321.7 / 339.3 / 348.7 / 346.2 / 317.8 |
| CPU 8 threads (q8_0/q4_0) | pp512 | 0 / 2K / 4K | 32.9 / 24.2 / 19.2 |
| CPU 8 threads (q8_0/q4_0) | tg128 | 0 / 2K / 4K | 10.5 / 7.3 / 5.3 |

APU 47–62 °C with the fan at full speed. 0 GPU timeouts.

## Results: Ternary-Bonsai-2-9B PQ2_0

| Config | Test | Depth | tok/s |
|---|---|---:|---:|
| GPU fa off f16 KV (3 runs) | pp512 · tg128 | 0 | **88.25 ± 0.01 · 14.48 ± 0.02** |
| GPU live (fa on, q8_0 / q8_0) | pp512 | 0 / 2K / 4K / 8K / 16K | 85.6 / 81.2 / 77.7 / 72.5 / 63.6 |
| GPU live | tg128 | 0 / 2K / 4K / 8K / 16K | 14.1 / 13.5 / 13.2 / 12.6 / 11.7 |
| GPU live | pp64 / 128 / 256 / 512 / 1024 | 0 | 77.9 / 82.7 / 85.3 / 85.6 / 84.8 |

## Results: coding test

| Task | Bonsai-2-9B | Qwen3-1.7B |
|---|---|---|
| merge_intervals | 9/9 | 7/9 (modified its input, which is forbidden) |
| eval_expr | 4/14 (no top-level +/− loop: `1 + 2` → 1) | 0/14 (UnboundLocalError) |
| LRUCache | 9/9 | 9/9 |
| **Total** | **22/32** | **16/32** |

Bonsai's 22/32 matches the score published by ps4-ai-benchmarks on another PS4 Pro. The
generated code is in [`results/bonsai-2-9b/code/`](../results/bonsai-2-9b/code/).

## End to end (Hermes Agent, Qwen3-1.7B)

One agent turn: 14,947 prompt tokens read in 109.2 s (136.9 tok/s), 112 tokens written at
19.8 tok/s, **125 s** total on the GPU. On the CPU the same turn had read 8,192 tokens after
424 s (19.3 tok/s) when it was stopped.

## Caveats

Single console, single session. Depth sweeps are single runs. Treat ±5–10% as noise. Bonsai has
no CPU or thermal run (no CPU build of the fork; temperatures weren't logged in that run).
