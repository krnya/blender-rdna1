# Build and Test Guide

This guide reproduces the verified Blender 5.3.1 (`blender-v5.3-release`, commit `6dba84d904e6`) build, install, unit tests, and RX 5700 XT hardware validation suite under `/home/k/Projects/BlenderRX5700xt` on Fedora 45 (Linux kernel `7.3.10-300.fc45.x86_64`, Wayland, ROCm/HIP `7.2.2`).

> **Critical — Do Not Modify Patched Mesa:** This workstation uses patched Mesa `26.3.2-2.fc45^rdnawait.1` packages from the enabled `radv-wait` repository (`mesa-dri-drivers`, `mesa-filesystem`, `mesa-libEGL`, `mesa-libgbm`, `mesa-libGL`, `mesa-libGL-devel`, `mesa-libOpenCL`, `mesa-vulkan-drivers`). Do not replace, upgrade, downgrade, or remove Mesa when installing dependencies.

## Dependencies

All packages installed during environment setup (449 packages, install-only, zero Mesa modifications) are recorded in [02_installed_packages_diff.txt](../evidence/audit/logs/02_installed_packages_diff.txt). Key runtime/build components include:

- ROCm/HIP `7.2.2` (`HIP version: 7.2.53211-9999`, `hipcc`, `libamdhip64.so.7.2.53211`)
- `rocm-opencl 7.2.2`, `oidn-libs-hip 2.5.1`, `hiprt-devel 3.0` (note: HIP-RT is kept `OFF` for RDNA1)
- `radeontop 1.4`, `mold 2.41.0`, `ccache`, `git-lfs`, `gtest-devel`, `gmock-devel`, `OpenImageIO-utils`, `python3-pillow`
- Git LFS assets inside `blender/` (`startup.blend`, etc.)

## Cycle 4 project-local OIDN 2.5.1

Use the existing patched sources for incremental builds. For a fresh checkout only, initialize the weights and CK submodules and apply both saved diffs once. The parent diff records CK as dirty. The nested patch carries its actual edits.

```bash
cd /home/k/Projects/BlenderRX5700xt
git clone --branch v2.5.1 https://github.com/RenderKit/oidn.git deps/oidn-src
git -C deps/oidn-src submodule update --init weights external/composable_kernel
git -C deps/oidn-src/weights lfs pull
git -C deps/oidn-src apply --exclude=external/composable_kernel "$PWD/evidence/cycle4/patches/oidn_v2.5.1_gfx1010.diff"
git -C deps/oidn-src/external/composable_kernel apply "$PWD/evidence/cycle4/patches/ck_gfx1010.diff"
```

The [OIDN patch](../evidence/cycle4/patches/oidn_v2.5.1_gfx1010.diff) builds gfx1010 DL kernels, disables WMMA and CPU AMX, and propagates library versioning to the HIP subproject. The [CK patch](../evidence/cycle4/patches/ck_gfx1010.diff) enables RDNA1 instructions, the DL kernel body and host argument validation. The local ISPC 1.31.0 executable needs its matching 64-bit LLVM 22 libraries. Scope that path to the build.

```bash
cd /home/k/Projects/BlenderRX5700xt
set -e
P="$PWD/deps/oidn-install"
D="$PWD/evidence/cycle4/child"
mkdir -p "$D"
(
  export LD_LIBRARY_PATH="$PWD/deps/tools/usr/lib64/llvm22/lib64${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
  cmake -S deps/oidn-src -B deps/oidn-build -G Ninja \
    -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX="$P" -DCMAKE_INSTALL_LIBDIR=lib64 \
    -DISPC_EXECUTABLE="$PWD/deps/tools/usr/bin/ispc" -DROCM_PATH=/usr \
    -DOIDN_DEVICE_HIP_COMPILER=/usr/lib64/rocm/llvm/bin/clang++ \
    -DOIDN_DEVICE_CPU=ON -DOIDN_DEVICE_HIP=ON -DOIDN_DEVICE_CUDA=OFF -DOIDN_DEVICE_SYCL=OFF \
    -DOIDN_APPS=ON -DOIDN_APPS_OPENIMAGEIO=OFF -DOIDN_LIBRARY_VERSIONED=ON \
    -DOIDN_INSTALL_DEPENDENCIES=OFF
  ninja -C deps/oidn-build -j 6 install
)
test -f "$P/lib64/libOpenImageDenoise_device_hip.so.2.5.1"
OIDN_VERBOSE=1 "$P/bin/oidnTest" --device hip > "$D/oidn_test_hip.log" 2>&1
grep 'All tests passed.*20 test cases' "$D/oidn_test_hip.log"
for device in cpu hip; do
  "$P/bin/oidnBenchmark" -d "$device" -r 'RT\.hdr_alb_nrm\.(1280x720|1920x1080)' -n 3
  for size in 512 1024; do
    "$P/bin/oidnBenchmark" -d "$device" -s "$size" "$size" -n 3
  done
done
g++ -O2 "$D/oidn_standalone_probe.cpp" -I"$P/include" -L"$P/lib64" \
  -Wl,-rpath,"$P/lib64" -lOpenImageDenoise -o "$D/oidn_standalone_probe"
python3 tests/run_with_telemetry.py run --interval 0.01 --log "$D/oidn_standalone_probe.log" \
  --json "$D/oidn_standalone_probe_telemetry.json" -- "$D/oidn_standalone_probe"
```

Require 20/20 cases, HIP support, positive GPU activity, finite nonzero output, PSNR above 40 dB and no GPU faults before Blender. The [test log](../evidence/cycle4/child/oidn_test_hip.log) records 2,477 passing assertions. For RT.hdr_alb_nrm, CPU/HIP milliseconds per image were 117.72/32.5171 at 512², 463.999/125.545 at 1024², 417.206/113.115 at 720p and 941.411/253.803 at 1080p.

## Verified CMake Configuration & Build

Reuse the existing out-of-tree `/home/k/Projects/BlenderRX5700xt/build` directory; do not wipe it. The exact verified cache settings from `build/CMakeCache.txt` are:

```bash
cd /home/k/Projects/BlenderRX5700xt
P="$PWD/deps/oidn-install"
cmake -S blender -B build -G Ninja \
  -DOPENIMAGEDENOISE_ROOT_DIR="$P" -DOPENIMAGEDENOISE_INCLUDE_DIR="$P/include" \
  -DOPENIMAGEDENOISE_LIBRARY="$P/lib64/libOpenImageDenoise.so" \
  -DOPENIMAGEDENOISE_OPENIMAGEDENOISE_LIBRARY="$P/lib64/libOpenImageDenoise.so" \
  -DCMAKE_BUILD_RPATH="$P/lib64" -DCMAKE_INSTALL_RPATH="$P/lib64" \
  -DCMAKE_EXE_LINKER_FLAGS="-Wl,-rpath,$P/lib64" \
  -DCMAKE_BUILD_TYPE=RelWithDebInfo \
  -DCMAKE_INSTALL_PREFIX=/home/k/Projects/BlenderRX5700xt/install \
  -DWITH_OPENGL_BACKEND=ON \
  -DWITH_VULKAN_BACKEND=ON \
  -DWITH_OPENIMAGEDENOISE=ON \
  -DWITH_CYCLES_DEVICE_HIP=ON \
  -DWITH_CYCLES_DEVICE_HIPRT=OFF \
  -DWITH_CYCLES_HIP_BINARIES=ON \
  -DCYCLES_HIP_BINARIES_ARCH=gfx1010 \
  -DWITH_SYSTEM_GLOG=ON \
  -DWITH_GTESTS=ON \
  -DWITH_LINKER_MOLD=ON \
  -DCMAKE_C_COMPILER_LAUNCHER=/usr/bin/ccache \
  -DCMAKE_CXX_COMPILER_LAUNCHER=/usr/bin/ccache
```

Build and install incrementally using `-j 6` (safe for 15 GiB host RAM):

```bash
HIP_PATH=$(hipconfig -p) HIP_CLANG_PATH=$(hipconfig -l) \
  ninja -C /home/k/Projects/BlenderRX5700xt/build -j 6 install cycles_test
ldd install/blender | grep -i OpenImageDenoise
ldd build/bin/tests/cycles_test | grep -i OpenImageDenoise
```

Both binaries must resolve OIDN and its core under `deps/oidn-install/lib64`. The explicit executable linker flag supplies the test `RUNPATH`, and `blender/intern/cycles/test/CMakeLists.txt` directly applies `LINKER:--exclude-libs,libextern_hipew.a` to `cycles_test` so HIPEW data symbols do not interpose on `libamdhip64.so` symbols inside dynamically loaded modules such as `libOpenImageDenoise_device_hip.so` (no external `-DCMAKE_PROJECT_INCLUDE` hook is required).

Always validate `/home/k/Projects/BlenderRX5700xt/install/blender` (never a system Blender binary). No `HSA_OVERRIDE_GFX_VERSION` override is used or needed.

## Unit & Hardware Validation Tests

Run HIP-filtered and full Cycles GoogleTest suites (`WITH_SYSTEM_GLOG=ON` + `WITH_GTESTS=ON`, fixed in Cycle 1 by propagating `glog::glog` compile definitions in `blender/CMakeLists.txt`):

```bash
/home/k/Projects/BlenderRX5700xt/build/bin/tests/cycles_test --gtest_filter='*HIP*'
/home/k/Projects/BlenderRX5700xt/build/bin/tests/cycles_test
```

Run the full automated RX 5700 XT benchmark and acceptance-gate suite (includes `cycles_test`, API/UI smoke, Scene 2 HIP versus CPU denoising and live GPU OIDN viewport checks, Scenes 1–6 incl. 1024×1024 scaling and ~4 GiB VRAM stress, live Wayland Vulkan vs OpenGL HIP viewport interop comparison, 5-cycle `SOLID <-> RENDERED` interop FD-leak stress test, Mesa package version check, and run-scoped `journalctl -k` GPU fault scan):

```bash
WAYLAND_DISPLAY=wayland-1 XDG_RUNTIME_DIR=/run/user/1000 \
  python3 /home/k/Projects/BlenderRX5700xt/tests/run_rx5700xt_benchmarks.py \
  --out-dir /home/k/Projects/BlenderRX5700xt/evidence/cycle4/verify
```

All outputs, logs, PNG renders, per-run `.telemetry.json` timelines, comparisons, and `benchmark_summary.json` are written to the chosen `--out-dir`. Exit code `0` means every gate passed (`"overall_pass": true`); non-zero indicates at least one failed gate.

## Individual Live Probes

- Live Vulkan/OpenGL HIP viewport interop comparison: `evidence/cycle2/verify/verify_viewport_hip.py`
- Asynchronous 5-cycle Vulkan/HIP `SOLID <-> RENDERED` FD-leak stress test: `tests/test_vk_hip_interop_stress.py`
- High-VRAM (~4 GiB) Cycles stress scene: `tests/scenes/scene6_vram_stress.py`
- Low-level standalone probes: `evidence/audit/logs/04_hip_probe_run.log`, `evidence/audit/logs/04_oidn_probe.log`, `evidence/cycle2/probes/vk_hip_interop_probe.log`

## Cycle 4 verified results

Independent verification ([CYCLE4_ACCEPTANCE.md](../evidence/cycle4/CYCLE4_ACCEPTANCE.md)):
- Standalone `oidnTest --device hip` ([oidn_test_hip.log](../evidence/cycle4/verify/oidn_test_hip.log)): **20/20 test cases, 2,633 assertions PASSED** (`exit 0`).
- Standalone `oidn_standalone_probe` ([oidn_standalone_probe.log](../evidence/cycle4/child/oidn_standalone_probe.log)): `oidnIsHIPDeviceSupported(0): true`, `54.311 dB` PSNR, zero nonfinite values, `99%` peak GPU busy.
- Full Blender suite ([benchmark_summary.json](../evidence/cycle4/verify/benchmark_summary.json)): **38 / 38 gates PASSED (`overall_pass: true`, exit `0`)**.
- Scene 2 denoising (32 spp, HIP path tracing): `0.942204 s` CPU vs `0.244299 s` GPU (**3.86×**, `62.073 dB`) at 512²; `3.54098 s` CPU vs `0.618296 s` GPU (**5.73×**, `62.161 dB`) at 1024².
- Live Wayland Vulkan viewport GPU-OIDN: `Denoising on: AMD Radeon RX 5700 XT (HIP)`, display update `3.135 ms`, crop mean `0.5243`, `100%` nonzero pixels.
- See [RX5700XT_SUPPORT_MATRIX.md](RX5700XT_SUPPORT_MATRIX.md) for full tables and variance notes (first child run saw `1.30×` display-update ratio on a transient OpenGL spike before unchanged reruns returned `24.14×–25.22×`).

## Cycle 5 compositor and advanced-feature validation

Cycle 5 adds Linux PCI matching (after LUID and UUID) and centralized CPU-only `setAffinity=false` in `source/blender/compositor/utilities/intern/oidn.cc`, eliminating the `libtbbbind`/`hwloc` `SIGABRT` crash in `DenoisedAuxiliaryPass` and the RADV↔ROCm UUID mismatch on Navi 10. The redundant unconditional `device.set("setAffinity", false)` was removed from `source/blender/nodes/composite/nodes/node_composite_denoise.cc`.

The [compositor harness](../tests/test_compositor_oidn.py) links `Image`, `Denoising Albedo -> Albedo`, and `Denoising Normal -> Normal` with assertions (`Prefilter=Accurate`, plus `CompositorNodeGlare`). [Scene 7](../tests/scenes/scene7_advanced_features.py) covers Random Walk SSS with GPU subdivision and motion blur, a principled volume, true displacement, adaptive sampling, light tree, GPU OIDN, and Eevee Next ray tracing. [test_vk_hip_interop_stress.py](../tests/test_vk_hip_interop_stress.py) enables GPU viewport OIDN and toggles `VIEW_3D` between normal (`1574×891`) and maximized (`1920×966`) once per cycle while verifying zero spoofed log lines and zero FD growth after warmup.

Run the full 47-gate Cycle 5 suite with:

```bash
WAYLAND_DISPLAY=wayland-1 XDG_RUNTIME_DIR=/run/user/1000 \
  python3 /home/k/Projects/BlenderRX5700xt/tests/run_rx5700xt_benchmarks.py \
  --out-dir /home/k/Projects/BlenderRX5700xt/evidence/cycle5/verify
```

Independent verification ([CYCLE5_ACCEPTANCE.md](../evidence/cycle5/CYCLE5_ACCEPTANCE.md), [benchmark_summary.json](../evidence/cycle5/verify/benchmark_summary.json)) passed **47 / 47 gates (`overall_pass: true`, exit `0`)**:
- Compositor Vulkan (`1024²`, 16 spp, Accurate + Glare): GPU **`2.461 s`** (`pci_match_count = 3`) vs CPU **`4.639 s`** (`cpu_select_count = 3`, zero crash) — **`1.89×`**, PSNR **`66.353 dB`**.
- Compositor OpenGL: GPU **`1.781 s`** (default device) vs CPU **`4.563 s`** (`cpu_select_count = 3`, zero crash) — **`2.56×`**, VK vs GL PSNR **`70.810 dB`**.
- Scene 7 Advanced (`512²`): Cycles CPU `7.871 s` vs HIP **`2.346 s`** (**`3.36×` wall / `4.52×` int**, `62.085 dB`); Eevee Next RT GL `1.482 s` vs VK `1.328 s` (`69.904 dB`).
- Resize + GPU OIDN interop stress: `distinct_area_sizes = [[1920, 966], [1574, 891]]`, `fd_delta_after_warmup = 0` (`58 → 58`), **6×** real Cycles `Will denoise` + `Graphics interop` (`PCI=0000:12:00`).
- Live Vulkan vs OpenGL viewport: `2.419 ms` vs `52.785 ms` (**`21.82×`**, `102.335 dB` crop PSNR); live Vulkan + GPU OIDN: `2.169 ms`.
- HIP-RT remains intentionally `OFF`: Fedora `hiprt 3.0-4.4fea77f.fc45` defines `HIPRT_RTIP 0` for `gfx1010` and `hiprtBuildGeometry` fails (`Orochi error: 'invalid argument'` / standalone segfault).

## Cycle 6 perfection polish & 51-gate suite

Cycle 6 adds Linux EGL DRM `PCI_SLOT_NAME` propagation for OpenGL (`GPU_platform.hh`, `gpu_platform.cc`, `gl_backend.cc`, `gpu_platform_test.cc`), defensive OIDN CPU fallback ordering (`oidn.cc`), truthful RNA `use_hiprt` default (`properties.py`), `OIDN_HIP_COMPILED_TARGETS` enforcement in local OIDN (`devices/hip/{CMakeLists.txt,hip_device.cpp}`), Cycles `COMBINED` baking (`tests/test_cycles_bake.py`), Scene 5 CPU-BVH2 vs HIP-BVH2 parity (`--bvh-layout BVH2` in `tests/scenes/common.py`), portable diffs in [patches/](../patches/), and top-level [README.md](../README.md).

Run the complete build and 51-gate verification:

```bash
# 1. Local OIDN rebuild & standalone suite
LD_LIBRARY_PATH="$PWD/deps/tools/usr/lib64/llvm22/lib64${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}" \
  ninja -C deps/oidn-build -j 6 install
OIDN_VERBOSE=1 deps/oidn-install/bin/oidnTest --device hip

# 2. Blender rebuild & unit tests
HIP_PATH=$(hipconfig -p) HIP_CLANG_PATH=$(hipconfig -l) \
  ninja -C build -j 6 install cycles_test blender_test
build/bin/tests/blender_test --gtest_filter='GPUPlatform*:Vulkan*:VK*'
build/bin/tests/cycles_test --gtest_filter='*HIP*'
build/bin/tests/cycles_test

# 3. Full 51-gate hardware suite
WAYLAND_DISPLAY=wayland-1 XDG_RUNTIME_DIR=/run/user/1000 \
  python3 tests/run_rx5700xt_benchmarks.py --out-dir evidence/cycle6/verify
```

Independent verification ([CYCLE6_ACCEPTANCE.md](../evidence/cycle6/CYCLE6_ACCEPTANCE.md), [benchmark_summary.json](../evidence/cycle6/verify/benchmark_summary.json)) passed **51 / 51 gates (`overall_pass: true`, exit `0`)**:
- `oidnTest --device hip`: **20 / 20 test cases, 2,633 assertions PASSED**.
- `blender_test_gpu`: **55 passed, 1 expected skip** (`VK_EXT_dynamic_rendering_local_read`).
- Compositor OIDN (`1024²`, 16 spp, Accurate + Glare): **3/3 PCI `0000:12:00` match on BOTH Vulkan (`1.97×`, `66.349 dB`) and OpenGL (`2.66×`, VK vs GL `70.892 dB`)**, **3/3** CPU zero-crash on both.
- Cycles `COMBINED` Bake (`512²`, 32 spp): CPU `1.296 s` vs HIP **`0.311 s`** (**`4.17×`**, **`97.197 dB`** PSNR).
- Scene 5 CPU-BVH2 vs HIP-BVH2 (`512²`, 128 spp): overall **`77.326 dB`**, `curves_hair` **`67.592 dB`** (max `4/255`).
- Live Vulkan vs OpenGL viewport: **`0.821 ms`** vs **`58.402 ms`** (**`71.17×`**, `100.574 dB` crop PSNR); live Vulkan + GPU OIDN: **`2.105 ms`**; resize stress `fd_delta = 0` (`58 → 58`).

## Cycle 6 validation

Build with `ninja -C build -j 6 install cycles_test blender_test` and run the benchmark command in the top-level README. The suite checks OpenGL and Vulkan PCI matches, OIDN HIP tests, CPU/HIP bake parity, and the GPU platform unit tests.
