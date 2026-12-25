# ps4-ai — local LLMs on a jailbroken PS4 Pro GPU

Running large language models on a **PlayStation 4 Pro** under Linux, on its **GPU**, via a
patched Mesa RADV Vulkan driver and llama.cpp. This repository contains everything needed to
reproduce the results: system specs, step-by-step installation, build scripts with pinned
versions and checksums, systemd units, the benchmark harness, raw results, HTML reports and graphs.

> **Bottom line:** the PS4 Pro GPU is a usable local inference engine once the driver is patched.
> Against all 8 CPU cores it reads prompts **11.4× faster** and writes **4.7× faster**
> (Qwen3-1.7B). The best coder that fits is **Ternary-Bonsai-2-9B**, a 9B model in 2.24 GiB
> that scores **22/32** on a coding test, against 16/32 for Qwen3-1.7B, with a 64K context.

## Headline results

| Model (PS4 Pro GPU, 64K-context server settings) | Prompt reading | Writing | Coding test | GPU memory @ 64K ctx |
|---|---:|---:|---:|---:|
| Qwen3-1.7B Q4_K_M — mainline llama.cpp | **346 tok/s** | **40.9 tok/s** | 16/32 | 4.4 GiB |
| Ternary-Bonsai-2-9B PQ2_0 — PrismML fork | 85.6 tok/s | 14.1 tok/s | **22/32** | **3.79 GiB** |
| Qwen3-1.7B, CPU only (8 Jaguar cores) | 32.9 tok/s | 10.5 tok/s | — | — |

| Context already filled | 0 | 2K | 4K | 8K | 16K |
|---|---:|---:|---:|---:|---:|
| Qwen3-1.7B GPU reading / writing (tok/s) | 346 / 40.9 | 233 / 33.4 | 183 / 30.3 | 129 / 25.5 | 81 / 19.5 |
| Bonsai-2-9B GPU reading / writing (tok/s) | 85.6 / 14.1 | 81.2 / 13.5 | 77.7 / 13.2 | 72.5 / 12.6 | 63.6 / 11.7 |
| Qwen3-1.7B CPU reading / writing (tok/s) | 32.9 / 10.5 | 24.2 / 7.3 | 19.2 / 5.3 | — | — |

End to end, an agent turn with a 14,947-token prompt (Hermes Agent) took **125 s** on the GPU
(Qwen3-1.7B). On the CPU the same turn had read only 8,192 tokens after 424 s.

<p>
<img src="reports/graphs/qwen3-01-qwen3-1-7b-q4-k-m-cpu-8-threads-vs-ps4-gpu.svg" width="49%" alt="CPU vs GPU">
<img src="reports/graphs/bonsai-02-prompt-reading-as-the-context-fills-pp512-at-depth.svg" width="49%" alt="Reading vs context depth">
<img src="reports/graphs/bonsai-03-generation-as-the-context-fills-tg128-at-depth.svg" width="49%" alt="Writing vs context depth">
<img src="reports/graphs/bonsai-05-coding-test-points-per-task-bonsai-vs-qwen3-1-7b.svg" width="49%" alt="Coding test">
</p>

Full reports (self-contained HTML, open locally in a browser):
[`reports/qwen3-1.7b-benchmark.html`](reports/qwen3-1.7b-benchmark.html) ·
[`reports/bonsai-2-9b-benchmark.html`](reports/bonsai-2-9b-benchmark.html) ·
all graphs as SVG in [`reports/graphs/`](reports/graphs/).

## Hardware and software tested

| Item | Value |
|---|---|
| Console | PS4 Pro, system software 12.02, southbridge **Belize B0** (ID 0x20200) |
| CPU | 8× AMD Jaguar (reported as `AMD GL-B1`): AVX + F16C, **no AVX2/FMA** |
| GPU | Gladius, PCI ID **0x9924**, GCN gen 2 (gfx7), no fp16 / int-dot / matrix cores |
| Memory | 8 GB GDDR5 shared; Linux sees **5.7 GiB**; GTT (GPU-mappable) 5,120 MiB; VRAM carve-out 2,048 MiB |
| Storage | internal HDD, 100 GB Linux image |
| Linux | PS4-Multiboot **v1.5.0-beta.10**, kernel `7.3.3-Strawberry-General-ThinLTO+`, Ubuntu **24.04.5** LTS (headless) |
| GPU driver | Mesa **26.3.1** RADV + PS4 compute patch, libdrm **2.4.134** (private prefix) |
| Inference | llama.cpp **v1.2.0** (`7b923e60af99`) and PrismML fork (`f70247610e58`) |

Details: [docs/01-hardware-and-system.md](docs/01-hardware-and-system.md).

## Reproduce it

| Step | Doc | Script |
|---|---|---|
| 0. Jailbreak and install Ubuntu via PS4-Multiboot | [docs/02-jailbreak-and-linux.md](docs/02-jailbreak-and-linux.md) | — |
| 1. Build llama.cpp for the CPU | [docs/03-llama-cpp-cpu.md](docs/03-llama-cpp-cpu.md) | [`scripts/01-build-llama-cpu.sh`](scripts/01-build-llama-cpu.sh) |
| 2. Build the patched GPU driver + Vulkan llama.cpp | [docs/04-gpu-driver.md](docs/04-gpu-driver.md) | [`scripts/02-build-mesa-and-llama-vulkan.sh`](scripts/02-build-mesa-and-llama-vulkan.sh) |
| 3. Build the PrismML fork (ternary models) | [docs/05-models.md](docs/05-models.md) | [`scripts/03-build-llama-prism.sh`](scripts/03-build-llama-prism.sh) |
| 4. Download and verify the models | [docs/05-models.md](docs/05-models.md) | [`scripts/04-download-models.sh`](scripts/04-download-models.sh) |
| 5. Install the server and fan curve | [docs/06-server-fan-and-clients.md](docs/06-server-fan-and-clients.md) | [`scripts/05-install-services.sh`](scripts/05-install-services.sh) |
| 6. Benchmark and build the reports | [docs/07-benchmarks.md](docs/07-benchmarks.md) | [`scripts/bench/`](scripts/bench/) |

Problems we hit and how we fixed them: [docs/08-troubleshooting.md](docs/08-troubleshooting.md).
Every source and link: [docs/09-references.md](docs/09-references.md).

```bash
# On the PS4 (Ubuntu, as root), after step 0:
git clone <this repo> ps4-ai && cd ps4-ai
bash scripts/01-build-llama-cpu.sh
bash scripts/02-build-mesa-and-llama-vulkan.sh
bash scripts/03-build-llama-prism.sh
bash scripts/04-download-models.sh
bash scripts/05-install-services.sh bonsai      # or: qwen3
```

## Repository layout

```
docs/        step-by-step documentation (01-09)
scripts/     numbered build/install scripts, bench/ harness, fan/ controller
systemd/     llama-server units (bonsai, qwen3, cpu), fan-curve unit, env example
patches/     PS4 RADV compute patch (vendored, MIT, from Scottcjn/ps4-rocm)
results/     raw llama-bench JSON, thermal log, coding-test outputs
reports/     HTML reports and standalone SVG graphs
third_party/ licences of vendored files
tools/       helper scripts (graph extraction)
```

## Safety and scope

- Homebrew and Linux only. Nothing here involves piracy, PSN access or firmware modification.
  Jailbreaking can void warranties and carries a risk of data loss; back up first.
- Sustained GPU load heats a decade-old console. Keep vents clear; the included fan curve
  ([`scripts/fan/`](scripts/fan/)) raises the fan as the APU warms.
- Treat model output as untrusted, especially generated code. Keep the API on a trusted LAN
  behind its API key.

## Credits

The GPU work builds directly on **Scottcjn/ps4-rocm** and **Scottcjn/ps4-ai-benchmarks**
(Elyan Labs, MIT), **blue0x1/PS4-Multiboot**, the **Strawberry PS4 kernel**, **fail0verflow**'s
PS4 Linux work, **ggml-org/llama.cpp**, **PrismML** (Bonsai models and fork), **Qwen**, and
**Mesa**. See [docs/09-references.md](docs/09-references.md).

## Licence

Original scripts and docs: MIT ([LICENSE](LICENSE)). Vendored files keep their own licences
([third_party/](third_party/)). Models are not redistributed; see each model card (Apache-2.0).
