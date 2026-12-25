# 08 — Troubleshooting and lessons learned

| Symptom | Cause | Fix |
|---|---|---|
| `illegal instruction` from a prebuilt binary | Jaguar has no AVX2/FMA | build natively (`GGML_NATIVE=ON`) |
| GPU hang / `ring comp_1.0.x timeout` with Vulkan llama.cpp | stock or Multiboot Mesa lacks the compute fixes | use the patched Mesa from step 2; check PCI ID `0x9924` |
| Vulkan picks the wrong driver | rootfs exports `VK_DRIVER_FILES` globally | set both `VK_ICD_FILENAMES` and `VK_DRIVER_FILES` |
| Slow GPU generation | weights in snooped memory | `GGML_VK_PREFER_HOST_MEMORY=1` |
| Mesa configure: `libdrm >= 2.4.133` | Ubuntu 24.04 ships 2.4.125 | build libdrm 2.4.134 into the private prefix (step 2) |
| Mesa configure: meson too old | Ubuntu ships meson 1.3 | `pip install 'meson>=1.6'` in a venv |
| SSH stalls and llama-server is killed during a build | build plus loaded model exhaust RAM (no swap) | `systemctl stop llama-server` before compiling |
| llama-server SIGKILL at startup, global OOM | KV cache too big: GTT pages are system RAM | shrink the KV (q8 K + q4 V for Qwen3-1.7B at 64K) or use a hybrid model |
| "used" memory stays high with no process | freed GPU pages kept in the TTM pool | `sync; echo 3 > /proc/sys/vm/drop_caches` |
| `MemoryMax` doesn't stop GPU OOMs | GTT pages aren't charged to the cgroup | size the KV instead; add `StartLimitBurst` |
| Server can't open the GPU | `DynamicUser` lacks `/dev/dri` access | `SupplementaryGroups=render video` |
| Background build dies when SSH closes | `nohup … &` in a non-interactive session | `systemd-run --unit=… --collect` |
| Script piped over SSH arrives empty | stdin consumed by the SSH wrapper | send it as a base64 argument and check `wc -l` |
| A `set -e` script exits silently | `X=$(… \| grep -c pat)` returns 1 when the count is 0 | append `\|\| true` |
| `pkill -f name` kills your own SSH session | the pattern matches its own command line | `pkill -f '[n]ame'` |
| Hugging Face downloads fail, API works | a DNS filter sinkholes `*.cdn.hf.co` (answer `::`) | allowlist it or download elsewhere; verify SHA-256 |
| Hermes rejects the provider / compression error | context < 64K | serve `-c 65536` (YaRN ×2 for 40K-trained models) |
| First Hermes reply takes minutes | ~15K-token system prompt, attention cost grows with depth | GPU path; hybrid models; later turns reuse the cache |
| False GPU-error counts | `amdgpu.*hang` matches "changed" | grep `ring [a-z_0-9.]+ timeout\|gpu reset` |
| Fan too loud / too hot | fan target fixed | use the fan curve (doc 06) |

## Where the bottleneck is

1. **Attention over long context.** Reading speed falls 77% from 0 to 16K tokens on Qwen3-1.7B,
   whose 28 layers all attend over the whole context. Bonsai, with 8 full-attention layers out
   of 32, falls only 26%.
2. **Memory capacity.** 5.7 GiB is shared by the OS, the weights and the KV cache. Bits per
   weight and the number of full-attention layers decide what fits.
3. **Compute.** No fp16, int-dot or matrix cores, so everything runs in fp32 at about a third
   of peak.
4. **Bandwidth (writing).** ~55 GiB/s of effective weight streaming for Qwen3-1.7B *(calc:
   1.03 GiB × 53 tok/s)*, well below the GDDR5 peak.
