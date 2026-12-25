#!/bin/bash
# Step 2: build a compute-capable RADV (Vulkan) driver for the PS4 GPU and a
# Vulkan build of llama.cpp. Run as root on the PS4 (Ubuntu 24.04).
#
# - libdrm 2.4.134 and Mesa 26.3.1 are built into a private prefix
#   (default /opt/mesa-ps4-compute). The system libdrm and the Multiboot desktop
#   Mesa (/opt/ps4-mesa) are left untouched.
# - Mesa gets patches/0001-radv-ps4-no-flat-no-lds-b128-gfx-queue-only.patch
#   (from Scottcjn/ps4-rocm, MIT): no FLAT memory instructions (they hang the GPU),
#   LDS accesses >64 bit split (ds_*_b128 returns wrong data), and no separate
#   compute queue (compute-ring jobs time out and reset the GPU).
#   Multiboot's bundled Mesa only carries the first fix: do NOT use it for compute.
#
# STOP llama-server before running: a -j4 build next to a loaded model OOMs (no swap).
# Takes ~45-60 min. Run detached (see 01-build-llama-cpu.sh).
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
PATCH="${PATCH:-$HERE/../patches/0001-radv-ps4-no-flat-no-lds-b128-gfx-queue-only.patch}"
P="${MESA_PREFIX:-/opt/mesa-ps4-compute}"
WORK="${WORK:-/opt/mesa-build}"
LLAMA_DIR="${LLAMA_DIR:-/opt/llm/llama.cpp}"   # from step 1
JOBS="${JOBS:-4}"

MESA_VER=26.3.1
MESA_SHA=4e4e438eac7b840a9383988cbb7c08dad8041da544b9319fc26d319fa7348961   # docs.mesa3d.org relnotes
DRM_VER=2.4.134
DRM_SHA=ac5e74d157830eb8bee44c6a6bf3ad49774ef0dd2a72bdad74a8f20308b52a95    # pinned by PS4-Multiboot build-mesa.sh
PATCH_SHA=4668b1299daab7d263751089168c6a4ba3737085e65e79f0e78a25dc5c111825

echo "$PATCH_SHA  $PATCH" | sha256sum -c -

export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq python3-venv python3-mako python3-yaml python3-packaging bison flex glslang-tools \
  libdrm-dev libelf-dev zlib1g-dev libexpat1-dev libzstd-dev pkg-config ninja-build libvulkan-dev glslc \
  vulkan-tools spirv-headers libudev-dev patchelf

mkdir -p "$WORK" && cd "$WORK"
# Ubuntu 24.04's meson 1.3 is too old for Mesa 26.3.
[ -x venv/bin/meson ] || { python3 -m venv --system-site-packages venv && ./venv/bin/pip install -q 'meson>=1.6'; }

# libdrm (Ubuntu 24.04 has 2.4.125; Mesa 26.3 needs >= 2.4.133)
[ -f libdrm-$DRM_VER.tar.xz ] || curl -fsSLO https://dri.freedesktop.org/libdrm/libdrm-$DRM_VER.tar.xz
echo "$DRM_SHA  libdrm-$DRM_VER.tar.xz" | sha256sum -c -
rm -rf libdrm-$DRM_VER b-drm && tar xf libdrm-$DRM_VER.tar.xz
./venv/bin/meson setup b-drm libdrm-$DRM_VER --prefix="$P" --libdir=lib --buildtype=release \
  -Damdgpu=enabled -Dradeon=disabled -Dintel=disabled -Dnouveau=disabled -Dvmwgfx=disabled -Dfreedreno=disabled \
  -Dvc4=disabled -Detnaviv=disabled -Dexynos=disabled -Domap=disabled -Dtegra=disabled -Dtests=false \
  -Dman-pages=disabled -Dvalgrind=disabled -Dcairo-tests=disabled
ninja -C b-drm install

# Mesa: RADV only, no LLVM (ACO compiler), rpath to the private libdrm
[ -f mesa-$MESA_VER.tar.xz ] || curl -fsSLO https://archive.mesa3d.org/mesa-$MESA_VER.tar.xz
echo "$MESA_SHA  mesa-$MESA_VER.tar.xz" | sha256sum -c -
rm -rf mesa-$MESA_VER && tar xf mesa-$MESA_VER.tar.xz && cd mesa-$MESA_VER
patch -p1 < "$PATCH"
PKG_CONFIG_PATH="$P/lib/pkgconfig" ../venv/bin/meson setup build -Dvulkan-drivers=amd -Dgallium-drivers= -Dplatforms= \
  -Dglx=disabled -Degl=disabled -Dgles1=disabled -Dgles2=disabled -Dllvm=disabled -Dvideo-codecs= \
  -Dbuildtype=release --prefix="$P" --libdir=lib -Dc_link_args=-Wl,-rpath,"$P/lib" -Dcpp_link_args=-Wl,-rpath,"$P/lib"
ninja -C build -j "$JOBS" install

ICD="$P/share/vulkan/icd.d/radeon_icd.x86_64.json"
echo "ICD: $ICD"
ldd "$P/lib/libvulkan_radeon.so" | grep drm
# The rootfs exports VK_DRIVER_FILES globally (Multiboot Mesa); override BOTH variables.
VK_ICD_FILENAMES="$ICD" VK_DRIVER_FILES="$ICD" timeout 60 vulkaninfo --summary | grep -E 'deviceName|driverName|driverInfo|apiVersion'
echo "PCI ID: $(cat /sys/class/drm/card0/device/device)   (0x9924 = Gladius/PS4 Pro, 0x9920 = Liverpool/PS4; the patch gates on these)"

# llama.cpp with Vulkan, next to the CPU build
cd "$LLAMA_DIR"
cmake -B build-vk -DCMAKE_BUILD_TYPE=Release -DGGML_NATIVE=ON -DGGML_VULKAN=ON -DLLAMA_CURL=ON -DLLAMA_BUILD_TESTS=OFF
cmake --build build-vk -j "$JOBS" --target llama-server llama-bench llama-cli
echo "GPU build done: $LLAMA_DIR/build-vk/bin"
