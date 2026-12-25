# 01 — Hardware and system

All values below were read on the test console unless marked *(spec)* or *(calc)*.

## Console

| Item | Value | How it was read |
|---|---|---|
| Model | PS4 Pro | — |
| System software | 12.02 | console settings |
| Southbridge | Belize B0, ID `0x20200` | GoldHEN → System Information |
| Linux image | 100 GB, internal HDD (`/dev/mapper/distimg`, 98 GB usable) | `df -h /` |

The southbridge matters: PS4-Multiboot's compatibility and boot behaviour differ between
Belize, Belize 2 and Baikal boards. Read it from GoldHEN rather than inferring it from the CUH
model or a serial number.

## CPU

| Item | Value |
|---|---|
| Cores | 8 × AMD Jaguar (`model name: AMD GL-B1`) |
| Instruction sets | SSE4.2, **AVX**, **F16C**; **no AVX2, no FMA** (`grep -owE 'avx2\|avx\|f16c\|fma' /proc/cpuinfo`) |
| Compiler target | `-march=btver2` (what `GGML_NATIVE=ON` resolves to) |

Prebuilt AVX2 binaries (most distro/Ollama builds) crash with *illegal instruction*; build natively.

## GPU

| Item | Value |
|---|---|
| Chip | Gladius (PS4 Pro), PCI ID `0x9924` (`/sys/class/drm/card0/device/device`) |
| Architecture | GCN gen 2 / gfx7; Mesa names it `AMD GL-B1 (RADV KAVERI)` |
| Compute units | 36 *(spec)*; Multiboot kernel patch sets 911 MHz |
| Peak fp32 | ≈ 4.2 TFLOPS *(calc: 36 CU × 64 lanes × 2 FLOP × 911 MHz)* |
| llama.cpp sees | `uma: 1`, `fp16: 0`, `int dot: 0`, `matrix cores: none`, warp 64, 64 KiB shared memory |

No fp16, int8 dot products or matrix cores: all maths runs in fp32. Measured prompt reading
(387 tok/s on a 1.72 B model) is ≈ 1.3 TFLOPS, about a third of peak *(calc)*.

## Memory

| Item | Value |
|---|---|
| Physical | 8 GB GDDR5, shared by CPU and GPU *(spec)* |
| Visible to Linux | `MemTotal` 5,866 MiB (5.7 GiB) |
| GTT (GPU-mappable system memory) | 5,120 MiB (`mem_info_gtt_total`) |
| VRAM carve-out | 2,048 MiB (`mem_info_vram_total`) |
| Kernel arguments (Multiboot default) | `amdgpu.gttsize=5120 ttm.pages_limit=1310720 amdgpu.dpm=0 radeon.dpm=0` |
| Swap | none |

CPU and GPU share one pool: offloading layers to the GPU does **not** free system RAM, and GPU
allocations are kernel (TTM) pages, invisible in process RSS and not limited by cgroups.

## Software

| Component | Version |
|---|---|
| Boot chain | Vue-after-free 2.0 → GoldHEN → PS4-Multiboot **v1.5.0-beta.10** Linux payload |
| Kernel | `7.3.3-Strawberry-General-ThinLTO+` (Multiboot build) |
| Distribution | Ubuntu **24.04.5** LTS, headless, netplan + systemd-networkd |
| Desktop Mesa (untouched) | Multiboot `/opt/ps4-mesa` (Mesa 26.2.5, FLAT fix only) |
| Compute Mesa (ours) | Mesa **26.3.1** RADV-only + PS4 compute patch, libdrm **2.4.134**, in `/opt/mesa-ps4-compute` |
| Vulkan | API 1.3.363 |
| llama.cpp (mainline) | `v1.2.0` = `7b923e60af99239b876f33c192b736623ab573cf` |
| llama.cpp (PrismML) | `f70247610e588c7f843349f769c9a6fe7f683695` |
| Kernel config notes | KVM disabled, `CONFIG_HSA_AMD` unset (no ROCm/KFD), container features present |

## Thermals

The kernel's `ps4_fan` driver exposes `temp1_input` (APU temperature) and a writable `temp1_crit`
(the southbridge's fan target, 20–85 °C, default 75 °C). There is no PWM or RPM readout.
Idle APU: ~70 °C at the default target. With the fan held at full speed during benchmarking,
the APU stayed at 47–62 °C. See [06-server-fan-and-clients.md](06-server-fan-and-clients.md).
