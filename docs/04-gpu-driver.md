# 04 — Patched GPU driver and Vulkan llama.cpp

Script: [`scripts/02-build-mesa-and-llama-vulkan.sh`](../scripts/02-build-mesa-and-llama-vulkan.sh)

## Why a patched driver

Stock Mesa RADV hangs or corrupts results on the PS4 GPUs. Three PS4-specific problems
([Scottcjn/ps4-rocm FINDINGS](https://github.com/Scottcjn/ps4-rocm/blob/main/docs/FINDINGS.md)):

1. **FLAT memory instructions hang the GPU.** ACO must use MUBUF addr64 (the GFX6 path) for global memory.
2. **`ds_*_b128` LDS accesses return wrong data.** Accesses wider than 64 bits must be split.
3. **Compute-queue jobs time out and reset the GPU** (`ring comp_1.0.1 timeout`). Everything
   must go through the GFX queue.

PS4-Multiboot's bundled Mesa (`/opt/ps4-mesa`, 26.2.5) carries only fix 1
(`patches/mesa/0003-aco-ps4-no-flat-global.patch`). That's fine for the desktop but **not safe for
compute**. The patch in [`patches/`](../patches/), vendored from ps4-rocm (MIT), carries all three,
gated on PCI IDs `0x9920` (Liverpool) and `0x9924` (Gladius).

## Build

```bash
sudo systemctl stop llama-server 2>/dev/null || true     # avoid OOM during the build
sudo bash scripts/02-build-mesa-and-llama-vulkan.sh
```

What it does, all pinned and checksum-verified:

| Component | Version | SHA-256 |
|---|---|---|
| PS4 compute patch | ps4-rocm `mesa/0001-…` | `4668b1299daab7d263751089168c6a4ba3737085e65e79f0e78a25dc5c111825` |
| libdrm | 2.4.134 (Ubuntu's 2.4.125 is too old) | `ac5e74d157830eb8bee44c6a6bf3ad49774ef0dd2a72bdad74a8f20308b52a95` |
| Mesa | 26.3.1, RADV only, `-Dllvm=disabled` | `4e4e438eac7b840a9383988cbb7c08dad8041da544b9319fc26d319fa7348961` |
| meson | ≥ 1.6 from pip in a venv (Ubuntu ships 1.3) | — |

Everything installs into `/opt/mesa-ps4-compute`, with an rpath to its own libdrm. The system
libdrm and Multiboot's desktop Mesa are untouched. The script then builds llama.cpp
`-DGGML_VULKAN=ON` into `build-vk/` next to the CPU build.

## Verify

```bash
ICD=/opt/mesa-ps4-compute/share/vulkan/icd.d/radeon_icd.x86_64.json
VK_ICD_FILENAMES=$ICD VK_DRIVER_FILES=$ICD vulkaninfo --summary | grep -E 'deviceName|driverInfo'
#   deviceName = AMD GL-B1 (RADV KAVERI)      driverInfo = Mesa 26.3.1
cat /sys/class/drm/card0/device/device       # 0x9924 on a Pro -> all three fixes active
```

"KAVERI" is only Mesa's label (upstream has no Gladius name); the fixes gate on the PCI ID.

## Run settings that matter

```bash
export VK_ICD_FILENAMES=/opt/mesa-ps4-compute/share/vulkan/icd.d/radeon_icd.x86_64.json
export VK_DRIVER_FILES=$VK_ICD_FILENAMES      # the rootfs sets VK_DRIVER_FILES globally; override it
export GGML_VK_PREFER_HOST_MEMORY=1           # weights in write-combined host memory: much faster
llama-bench -m model.gguf -ngl 99 -fa 0 -t 4 -p 512 -n 128
```

- `-ngl 99`: all layers on the GPU.
- `-fa 0` is fastest when the KV cache fits at f16. A **quantized V cache requires `-fa on`**
  (about 3–25% slower, depending on model and depth).
- 4 CPU threads are plenty when everything runs on the GPU.

## Measured: Qwen3-1.7B Q4_K_M

| Backend | pp512 | tg128 |
|---|---:|---:|
| CPU, 8 threads | 33.9 | 11.3 |
| **GPU, fa off, f16 KV** | **387.2** (11.4×) | **53.2** (4.7×) |
| GPU, fa on, q8_0 K / q4_0 V (64K server) | 346.4 | 40.9 |

No GPU ring timeouts or resets in any run (`dmesg | grep -ciE 'ring [a-z_0-9.]+ timeout|gpu reset'`).
