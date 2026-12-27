# Blender 5.3.1 RX 5700 XT (`gfx1010`) Baseline Hardware & Software Audit

**Date:** 2026-12-26 / 2026-12-27  
**Workspace:** `/home/k/Projects/BlenderRX5700xt`  
**Blender Source:** Unmodified upstream `blender-v5.3-release` (`v5.3.1`, commit `6dba84d904e6`, clean `git status`)  
**Locally Built Binary:** `/home/k/Projects/BlenderRX5700xt/install/blender`  
**Environment Overrides Used for GPU Rendering:** **NONE** (`HSA_OVERRIDE_GFX_VERSION` unset)

---

## 1. Hardware & Software Inventory

### Primary GPU
- **PCI Identity:** `12:00.0 VGA compatible controller [0300]: Advanced Micro Devices, Inc. [AMD/ATI] Navi 10 [Radeon RX 5600 OEM/5600 XT / 5700/5700 XT] [1002:731f] (rev c1)`
- **Subsystem:** ASUSTeK Computer Inc. `[1043:05ad]`
- **VBIOS:** `115-D199PI0-101`
- **Kernel Driver:** `amdgpu` (DRM 3.64), `/dev/dri/renderD128` (`crw-rw-rw-`) and `/dev/kfd` (`crw-rw-rw-`)
- **KFD Topology Node 1:** `node_name: navi10`, `gfx_target_version: 100100` (`gfx1010:xnack-`), `simd_count: 80` (40 CUs / 20 WGPs), `max_waves_per_simd: 20`
- **VRAM:** `8,573,157,376` bytes (8,176 MiB / 8 GiB)
- **CPU / RAM:** AMD Ryzen 5 5500 (12 logical threads), 15 GiB RAM (8 GiB swap)

### Host Software Stack
- **OS:** Fedora Linux 45 (KDE Plasma Desktop Edition)
- **Kernel:** `7.3.10-300.fc45.x86_64`
- **Mesa (PRESERVED UNTOUCHED):** `26.3.2-2.fc45^rdnawait.1` (`mesa-dri-drivers`, `mesa-vulkan-drivers`, `mesa-libGL`, `mesa-libEGL`, `mesa-libgbm`, `mesa-libGL-devel`, `mesa-libOpenCL` from enabled `radv-wait` repo)
- **Vulkan:** Instance/Loader `1.4.363`, `radv` Mesa `26.3.2` (`AMD Radeon RX 5700 XT (RADV NAVI10)`). Note: RX 5700 XT exposes no `VK_KHR_ray_tracing_*` / `VK_KHR_acceleration_structure` extensions (only `llvmpipe` does).
- **OpenGL:** 4.6 Core/Compat (`AMD Radeon RX 5700 XT (radeonsi, navi10, ACO, DRM 3.64, 7.3.10-300.fc45.x86_64)`), Mesa `26.3.2`.
- **ROCm / HIP:** `7.2.2` / `HIP version: 7.2.53211-9999` (`hipcc` clang `22.0.0.rocm`, `libamdhip64.so.7.2.53211`, `rocm-runtime 7.2.1`, `rocm-comgr`, `rocm-device-libs`, `rocminfo 7.2.0`).
- **System LLVM / Compilers:** `llvm-devel 23.1.8`, `clang 23.1.8`, `gcc 16.2.1`, `cmake 4.3.0`, `ninja 1.13.2`, `mold 2.41.0`, `ccache 4.13.6`, `python 3.15.3`.
- **OIDN:** `oidn-libs 2.5.1-6.fc45`, `oidn-libs-hip 2.5.1-6.fc45`, `oidn-devel 2.5.1-6.fc45`.
- **HIP-RT (available, NOT enabled in baseline build):** `hiprt 3.0-4.4fea77f.fc45`, `hiprt-devel 3.0-4.4fea77f.fc45`.
- **OpenCL:**
  - ROCm OpenCL (`rocm-opencl 7.2.2`): detects `gfx1010:xnack-` (`AMD Radeon RX 5700 XT`).
  - Mesa Rusticl (`mesa-libOpenCL 26.3.2-2.fc45^rdnawait.1`): detects RX 5700 XT **only when `RUSTICL_ENABLE=radeonsi`**, printing an unpatched-libclc warning.
- **Monitoring:** `rocm-smi 7.2.1`, `radeontop 1.4` (works unprivileged), sysfs `gpu_busy_percent` & `mem_info_vram_used`.
- **Dependency Logs:**
  - Pre-install snapshot: [01_preinstall_env.txt](file:///home/k/Projects/BlenderRX5700xt/evidence/audit/logs/01_preinstall_env.txt), [01_rpm_before.txt](file:///home/k/Projects/BlenderRX5700xt/evidence/audit/logs/01_rpm_before.txt)
  - `dnf` install log (449 packages, install-only, zero Mesa modifications): [02_dnf_install.log](file:///home/k/Projects/BlenderRX5700xt/evidence/audit/logs/02_dnf_install.log), [02_installed_packages_diff.txt](file:///home/k/Projects/BlenderRX5700xt/evidence/audit/logs/02_installed_packages_diff.txt)
  - Post-install verification: [03_postinstall_env.txt](file:///home/k/Projects/BlenderRX5700xt/evidence/audit/logs/03_postinstall_env.txt)

---

## 2. Standalone Low-Level Probes (Before Blender)

| Probe | Result | Key Evidence | Log |
|---|---|---|---|
| Native HIP (`gfx1010`, no overrides) | **PASS** | `hipInit=0`, `dev_count=1`, `gfx1010:xnack-`, `10.1`, 8176 MiB, 20 WGPs, `kernelExecTimeoutEnabled=0`. Direct kernel: `7.548 ms`, peak `85%` GPU busy, `0.000e+00` err. Fatbin (`--genco` + `hipModuleLoad` + `hipModuleLaunchKernel`): `7.829 ms`, peak `92%` GPU busy, `0.000e+00` err. (Note: Fedora `hipcc` required explicit `-lamdhip64` to link host code.) | [04_hip_probe_run.log](file:///home/k/Projects/BlenderRX5700xt/evidence/audit/logs/04_hip_probe_run.log) |
| OIDN-HIP `2.5.1` | **FAIL (unsupported arch)** | Loads `libOpenImageDenoise_device_hip.so.2.5.1` (linked to `libamdhip64.so.7`), **but** embedded arch strings start at `gfx1030` (omits `gfx1010`/`gfx1011`/`gfx1012`). `oidnIsHIPDeviceSupported(0)` returns `false`; `oidnNewDevice(OIDN_DEVICE_TYPE_HIP)` returns error 5 (`unsupported device type: HIP`). | [04_oidn_probe.log](file:///home/k/Projects/BlenderRX5700xt/evidence/audit/logs/04_oidn_probe.log) |
| OpenCL / Rusticl | **Detected** | ROCm OpenCL exposes `gfx1010:xnack-`. Rusticl exposes RX 5700 XT only with `RUSTICL_ENABLE=radeonsi` (unpatched `libclc` warning). | [04_opencl_probe.log](file:///home/k/Projects/BlenderRX5700xt/evidence/audit/logs/04_opencl_probe.log) |

---

## 3. Blender 5.3.1 Source Build & Unit Tests

- **Repo Inspection:** [05_repo_inspection.txt](file:///home/k/Projects/BlenderRX5700xt/evidence/audit/logs/05_repo_inspection.txt)
- **Target Branch / Commit:** `blender-v5.3-release` (`v5.3.1`, `6dba84d904e6`) — matches Fedora 45's system libraries (Python 3.15, GCC 16, OpenImageIO 3.1, OpenColorIO 2.5, Embree 4.5, OIDN 2.5.1, OpenVDB 13.1, ROCm 7.2.2).
- **CMake Configure Command (final):**
  ```bash
  HIP_PATH=$(hipconfig -p) HIP_CLANG_PATH=$(hipconfig -l) \
  cmake -S /home/k/Projects/BlenderRX5700xt/blender \
    -B /home/k/Projects/BlenderRX5700xt/build -G Ninja \
    -DCMAKE_BUILD_TYPE=RelWithDebInfo \
    -DCMAKE_INSTALL_PREFIX=/home/k/Projects/BlenderRX5700xt/install \
    -DWITH_INSTALL_PORTABLE=ON -DWITH_PYTHON_INSTALL=OFF -DWITH_LIBS_PRECOMPILED=OFF \
    -DPYTHON_VERSION=3.15 -DWITH_COMPILER_CCACHE=ON -DWITH_LINKER_MOLD=ON \
    -DWITH_VULKAN_BACKEND=ON -DWITH_CYCLES=ON \
    -DWITH_CYCLES_DEVICE_HIP=ON -DWITH_CYCLES_HIP_BINARIES=ON \
    -DCYCLES_HIP_BINARIES_ARCH="gfx1010" -DWITH_CYCLES_DEVICE_HIPRT=OFF \
    -DWITH_CYCLES_DEVICE_CUDA=OFF -DWITH_CYCLES_DEVICE_OPTIX=OFF -DWITH_CYCLES_DEVICE_ONEAPI=OFF \
    -DWITH_EMBREE=ON -DWITH_OPENIMAGEDENOISE=ON -DWITH_CYCLES_OSL=ON \
    -DWITH_CYCLES_PATH_GUIDING=ON -DWITH_OPENVDB=ON -DWITH_NANOVDB=ON \
    -DWITH_SYSTEM_GFLAGS=OFF -DWITH_SYSTEM_GLOG=ON -DWITH_GTESTS=OFF \
    -DWITH_SYSTEM_AUDASPACE=OFF -DWITH_SYSTEM_BULLET=OFF \
    -DWITH_CPU_CHECK=OFF -DWITH_USD=OFF -DWITH_HYDRA=OFF \
    -DWITH_OPENTIMELINEIO=OFF -DWITH_JOLT=OFF -DWITH_KTX=OFF -DWITH_DOC_MANPAGE=OFF \
    -DHIP_HIPCC_EXECUTABLE=/usr/bin/hipcc -DOSL_COMPILER=/usr/bin/oslc \
    -DEMBREE_INCLUDE_DIR=/usr/include \
    -D_ffmpeg_INCLUDE_DIR="$(pkg-config --variable=includedir libavformat)"
  ```
- **Installed HIP Kernel:** `/home/k/Projects/BlenderRX5700xt/install/5.3/scripts/addons_core/cycles/lib/kernel_gfx1010.fatbin.zst` (1,081,073 bytes; uncompressed `kernel_gfx1010.fatbin` is 6.2 MiB, compiled natively with `hipcc --offload-arch=gfx1010 --genco`).
- **Build Logs:** [06_cmake_configure.log](file:///home/k/Projects/BlenderRX5700xt/evidence/audit/logs/06_cmake_configure.log), [07_build_attempt1_glog_err.log](file:///home/k/Projects/BlenderRX5700xt/evidence/audit/logs/07_build_attempt1_glog_err.log), [07_build.log](file:///home/k/Projects/BlenderRX5700xt/evidence/audit/logs/07_build.log), [07_build_resumed.log](file:///home/k/Projects/BlenderRX5700xt/evidence/audit/logs/07_build_resumed.log), [07_build_sysglog.log](file:///home/k/Projects/BlenderRX5700xt/evidence/audit/logs/07_build_sysglog.log).
- **Build Finding (Fedora 45 `glog 0.7` / CMake):**
  - Attempt 1 (`WITH_SYSTEM_GLOG=ON` + `WITH_GTESTS=ON`) failed on `tests/gtests/testing/testing_main.cc` because `blender/CMakeLists.txt:1710` sets `GLOG_DEFINES ""` instead of propagating `glog::glog`'s `GLOG_USE_GLOG_EXPORT`.
  - Attempt 2 (`WITH_SYSTEM_GLOG=OFF` + `WITH_GTESTS=ON`) built and installed, but aborted at startup with `ERROR: flag 'logtostderr' was defined more than once` because `libceres.so.4` dynamically loads system `libglog.so.2` while `bf_testing_main`/`libmv` linked static `extern_glog`.
  - Attempt 3 (`WITH_SYSTEM_GLOG=ON` + `WITH_GTESTS=OFF`, matching Fedora 45 `blender.spec`) built, linked, and runs cleanly. (Note: `cycles_test` and `shader_tool_test` built in Attempt 2 were run directly before reconfiguration and passed!)
- **Unit Tests (built prior to `WITH_GTESTS=OFF`):**
  - `cycles_test`: **249 / 249 PASSED** (473 ms) — [08_cycles_test.log](file:///home/k/Projects/BlenderRX5700xt/evidence/audit/logs/08_cycles_test.log)
  - `shader_tool_test`: **59 / 59 PASSED, 1 SKIPPED (Metal)** (654 ms)

---

## 4. Separate Analysis of All 8 Required Paths

1. **Viewport Display (OpenGL & Vulkan on Wayland)**
   - **OpenGL (`radeonsi`, Mesa 26.3.2):** Works in both offscreen (`gpu.init()`, `0.018s`) and live Wayland window (`0.093s`, [viewport_opengl.png](file:///home/k/Projects/BlenderRX5700xt/evidence/audit/renders/viewport_opengl.png)). Reports `hdr_support_get: false`. Emits benign empty-body shader compile `WARNING` lines with `--debug-gpu`.
   - **Vulkan (`RADV NAVI10`, Mesa 26.3.2):** Works in both offscreen (`gpu.init()`, `0.004s`) and live Wayland window (`0.281s`, [viewport_vulkan.png](file:///home/k/Projects/BlenderRX5700xt/evidence/audit/renders/viewport_vulkan.png)). Reports `hdr_support_get: true` in windowed mode, zero shader warnings.
   - **GL vs VK Viewport Comparison:** MAE `0.029/255`, RMSE `0.3501/255`, PSNR `57.247 dB`, max `63/255` ([cmp_viewport_gl_vs_vk.json](file:///home/k/Projects/BlenderRX5700xt/evidence/audit/logs/cmp_viewport_gl_vs_vk.json)).
   - Logs: [09_viewport_probe.log](file:///home/k/Projects/BlenderRX5700xt/evidence/audit/logs/09_viewport_probe.log), [vp_offscreen_gl.meta.json](file:///home/k/Projects/BlenderRX5700xt/evidence/audit/logs/vp_offscreen_gl.meta.json), [vp_offscreen_vk.meta.json](file:///home/k/Projects/BlenderRX5700xt/evidence/audit/logs/vp_offscreen_vk.meta.json).
2. **Eevee Rendering (`BLENDER_EEVEE`)**
   - Works reliably on both OpenGL (`radeonsi`) and Vulkan (`RADV NAVI10`) with high agreement (Scene 1: PSNR `76.014 dB`; Scene 3: PSNR `68.216 dB`).
   - Cold Vulkan Scene 3 shader compile took `6.52s` internal (`7.30s` wall) because large shaders (`137–201 KB`) logged `Disabling shader optimization steps`; warm second run dropped to **`0.407s` internal (`1.13s` wall)**, matching OpenGL warm **`0.366s` internal (`1.13s` wall)**.
3. **Cycles CPU Rendering**
   - Works cleanly on Ryzen 5 5500 (AVX2, 12 threads) and serves as the deterministic reference across all 5 scenes.
4. **Cycles GPU Rendering through HIP (RX 5700 XT, `gfx1010`)**
   - **Works natively with ZERO overrides** on Blender 5.3.1 + ROCm 7.2.2 + Linux 7.3.10.
   - Enumeration log ([09_device_enum.log](file:///home/k/Projects/BlenderRX5700xt/evidence/audit/logs/09_device_enum.log)): `HIPEW initialization succeeded`, `Detected HIP driver version: 70253211`, `HIP: Found precompiled kernels`, `Added device "AMD Radeon RX 5700 XT" with id "HIP_AMD Radeon RX 5700 XT_0000:12:00"`.
   - Every Cycles HIP test scene explicitly disabled CPU device, loaded `kernel_gfx1010.fatbin.zst`, logged `Path tracing on: AMD Radeon RX 5700 XT (HIP)`, hit `99%` peak `gpu_busy_percent`, allocated `+1.13 to +2.55 GiB` VRAM, and ran **3.5×–8.0× faster in pure path tracing** than the 12-thread CPU with **PSNR 63.1–81.7 dB**.
   - **Confirmed Honest Limitation / Silent Fallback Gap:**
     - **OIDN GPU Denoising:** When `use_denoising=True` and `denoising_use_gpu=True` are set with only the HIP GPU enabled, Cycles **silently falls back to CPU OIDN** (`Will denoise on AMD Ryzen 5 5500 (CPU)`, `Denoiser: 0.927s` vs `Path Tracing: 0.412s` = **69% of render time on CPU** — zero warning/error emitted to the user!). Root cause is both `hipSupportsDeviceOIDN()` in `intern/cycles/device/hip/util.h` omitting `gfx101x` **and** Fedora's `oidn-libs-hip-2.5.1` omitting `gfx1010` kernels.
     - **HIP Graphics Interop:** `intern/cycles/device/hip/device_impl.cpp:942-985` unconditionally returns `false` for both OpenGL (`#92972`) and Vulkan (`/* TODO: Implement Vulkan support. */`), so viewport Cycles HIP renders use CPU-staged pixel copies instead of zero-copy interop.
5. **HIP-RT / Hardware Ray-Tracing Acceleration**
   - **Not viable on RX 5700 XT** (RDNA1 lacks hardware ray-tracing units).
   - Compile-time blocker against Fedora 45: `hiprt-devel 3.0` changed `hiprtSetLogLevel` to a 2-arg `(context, level)` API, breaking Blender 5.3.1's 1-arg call in `intern/cycles/device/hiprt/device_impl.cpp`.
   - Runtime gate in Blender 5.3.1: `intern/cycles/device/hip/device.cpp` gates `use_hardware_raytracing` on `hipIsRDNA2OrNewer(num)` (`>= 10.3`).
   - **UI/API Honesty Bug Observed:** `cycles.preferences.use_hiprt` still reports **`True`** in [09_device_enum.log](file:///home/k/Projects/BlenderRX5700xt/evidence/audit/logs/09_device_enum.log) and in every render config even when `WITH_CYCLES_DEVICE_HIPRT=OFF` and the only GPU is RDNA1 (`gfx1010`). (Runtime log correctly prints `Hardware Ray-Tracing: Off`.)
6. **Vulkan-based Compute / Cycles Rendering Paths**
   - No Cycles Vulkan compute backend exists in `intern/cycles/device/` (only `cpu`, `cuda`, `dummy`, `hip`, `hiprt`, `metal`, `multi`, `oneapi`, `optix`). Vulkan is used strictly for the Blender GPU/viewport/Eevee graphics backend.
7. **Experimental Backends in `blender-v5.3-release`**
   - No experimental OpenCL, Rusticl, or Vulkan compute backend exists in Cycles 5.3.1.
8. **External Compatibility Layers**
   - **Mesa (`radeonsi`, `radv` `26.3.2-2.fc45^rdnawait.1`):** Active, native, working well for OpenGL/Vulkan viewport and Eevee.
   - **ROCm OpenCL (`rocm-opencl 7.2.2`) & Mesa Rusticl:** Both detect RX 5700 XT (Rusticl requires `RUSTICL_ENABLE=radeonsi` and warns about unpatched `libclc`). Neither is used by Cycles 5.3.1 (OpenCL was removed in Cycles X).
   - **ZLUDA:** Unnecessary and undesirable because native Cycles HIP executes directly on `gfx1010` under ROCm 7.2.2.

---

## 5. Five-Scene RX 5700 XT Benchmark & Correctness Results

All metrics come from [results_summary.json](file:///home/k/Projects/BlenderRX5700xt/evidence/audit/results_summary.json) and individual logs under `evidence/audit/logs/`. Resolution is `512×512` across all scenes; denoising is OFF except in `probe_s2_hip_oidn`.

| Run | Exit | Wall (s) | Internal Render (s) | Cycles Path Trace (s) | GPU Busy Mean / Max | VRAM Delta (MiB) | Output |
|---|---:|---:|---:|---:|---:|---:|---|
| `s1_eevee_gl` (32 spp) | 0 | 1.50 | 0.77 | — | 7.3% / 97% | +1,146.79 | [s1_eevee_gl.png](file:///home/k/Projects/BlenderRX5700xt/evidence/audit/renders/s1_eevee_gl.png) |
| `s1_eevee_vk` (32 spp) | 0 | 1.99 | 1.29 | — | 9.6% / 95% | +1,114.97 | [s1_eevee_vk.png](file:///home/k/Projects/BlenderRX5700xt/evidence/audit/renders/s1_eevee_vk.png) |
| `s1_cycles_cpu` (32 spp) | 0 | 2.48 | 1.77 | — | 0.6% / 5% | +0.06 | [s1_cycles_cpu.png](file:///home/k/Projects/BlenderRX5700xt/evidence/audit/renders/s1_cycles_cpu.png) |
| `s2_cycles_cpu` (64 spp) | 0 | 10.17 | 9.41 | **9.323** | 0.4% / 7% | +0.06 | [s2_cycles_cpu.png](file:///home/k/Projects/BlenderRX5700xt/evidence/audit/renders/s2_cycles_cpu.png) |
| `s2_cycles_hip` (64 spp) | 0 | 2.49 | 1.73 | **1.559 (5.98×)** | **63.6% / 99%** | +1,128.42 | [s2_cycles_hip.png](file:///home/k/Projects/BlenderRX5700xt/evidence/audit/renders/s2_cycles_hip.png) |
| `s3_cycles_cpu` (64 spp) | 0 | 9.32 | 8.59 | **8.497** | 0.9% / 9% | +20.32 | [s3_cycles_cpu.png](file:///home/k/Projects/BlenderRX5700xt/evidence/audit/renders/s3_cycles_cpu.png) |
| `s3_cycles_hip` (64 spp) | 0 | 1.97 | 1.23 | **1.058 (8.03×)** | **54.4% / 99%** | +1,558.55 | [s3_cycles_hip.png](file:///home/k/Projects/BlenderRX5700xt/evidence/audit/renders/s3_cycles_hip.png) |
| `s3_eevee_gl` (cold, 32 spp) | 0 | 3.27 | 2.42 | — | 3.3% / 66% | +1,148.01 | [s3_eevee_gl.png](file:///home/k/Projects/BlenderRX5700xt/evidence/audit/renders/s3_eevee_gl.png) |
| `s3_eevee_gl_warm` (32 spp) | 0 | 1.13 | 0.37 | — | 8.3% / 85% | +1,157.82 | [s3_eevee_gl_warm.png](file:///home/k/Projects/BlenderRX5700xt/evidence/audit/renders/s3_eevee_gl_warm.png) |
| `s3_eevee_vk` (cold, 32 spp) | 0 | 7.30 | 6.52 | — | 1.5% / 82% | +1,186.32 | [s3_eevee_vk.png](file:///home/k/Projects/BlenderRX5700xt/evidence/audit/renders/s3_eevee_vk.png) |
| `s3_eevee_vk_warm` (32 spp) | 0 | 1.13 | 0.41 | — | 5.7% / 57% | +1,178.96 | [s3_eevee_vk_warm.png](file:///home/k/Projects/BlenderRX5700xt/evidence/audit/renders/s3_eevee_vk_warm.png) |
| `s4_cycles_cpu` (32 spp) | 0 | 13.03 | 2.44 | **1.881** | 0.3% / 3% | +0.00 | [s4_cycles_cpu.png](file:///home/k/Projects/BlenderRX5700xt/evidence/audit/renders/s4_cycles_cpu.png) |
| `s4_cycles_hip` (32 spp) | 0 | 12.21 | 1.25 | **0.428 (4.39×)** | **5.3% / 99%** | **+2,548.74** | [s4_cycles_hip.png](file:///home/k/Projects/BlenderRX5700xt/evidence/audit/renders/s4_cycles_hip.png) |
| `s5_cycles_cpu` (128 spp) | 0 | 3.46 | 2.63 | **2.518** | 0.3% / 2% | +0.05 | [s5_cycles_cpu.png](file:///home/k/Projects/BlenderRX5700xt/evidence/audit/renders/s5_cycles_cpu.png) |
| `s5_cycles_hip` (128 spp) | 0 | 1.70 | 0.86 | **0.722 (3.49×)** | **42.6% / 99%** | +1,749.57 | [s5_cycles_hip.png](file:///home/k/Projects/BlenderRX5700xt/evidence/audit/renders/s5_cycles_hip.png) |
| `probe_s2_hip_oidn` (16 spp) | 0 | 2.30 | 1.53 | 0.412 (+0.927 CPU denoise) | 18.4% / 99% | +1,157.81 | [probe_s2_hip_oidn.png](file:///home/k/Projects/BlenderRX5700xt/evidence/audit/renders/probe_s2_hip_oidn.png) |

*(In `s4_cycles_hip`, Cycles explicitly allocated 6×64 MiB `byte4` + 4×256 MiB `float4` = `1,408 MiB` of device texture memory, plus BVH/integrator/staging buffers; ~10s of the 12s wall time was Python/NumPy texture generation on CPU.)*

### Numerical Image Comparisons

| Comparison | MAE (/255) | RMSE (/255) | PSNR (dB) | Max Diff (/255) | Pixels > 2/255 | Non-finite / All-zero |
|---|---:|---:|---:|---:|---:|---|
| `viewport_opengl` vs `viewport_vulkan` | 0.0290 | 0.3501 | 57.247 | 63.0 | — | False / False |
| `s1_eevee_gl` vs `s1_eevee_vk` | 0.0013 | 0.0403 | 76.014 | 6.0 | 0.0069% | False / False |
| `s2_cycles_cpu` vs `s2_cycles_hip` | 0.0133 | 0.1312 | 65.775 | 25.0 | 0.0298% | False / False |
| `s3_cycles_cpu` vs `s3_cycles_hip` | 0.0036 | 0.1776 | 63.143 | 59.0 | 0.0603% | False / False |
| `s3_eevee_gl` vs `s3_eevee_vk` | 0.0068 | 0.0990 | 68.216 | 18.0 | 0.0126% | False / False |
| `s4_cycles_cpu` vs `s4_cycles_hip` | 0.0003 | 0.0210 | 81.672 | 6.0 | 0.0019% | False / False |
| `s5_cycles_cpu` vs `s5_cycles_hip` | 0.0059 | 0.1086 | 67.411 | 18.0 | 0.1003% | False / False |

### Scene 5 Per-Region Breakdown (`s5_cycles_cpu` vs `s5_cycles_hip`)
From [cmp_s5_cpu_vs_hip.json](file:///home/k/Projects/BlenderRX5700xt/evidence/audit/logs/cmp_s5_cpu_vs_hip.json) (all 9 pixels differing by `>8/255` across the entire 512×512 image are inside `x:[426,474], y:[180,225]`, i.e. the `curves_hair` region):

| Region | MAE (/255) | RMSE (/255) | PSNR (dB) | Max Diff (/255) | Pixels > 2/255 |
|---|---:|---:|---:|---:|---:|
| `emissive` | 0.0000 | 0.0000 | `inf` | 0.0 | 0.00% |
| `diffuse_rgb` | 0.0001 | 0.0072 | 91.009 | 1.0 | 0.00% |
| `bump_sphere` | 0.0004 | 0.0200 | 82.109 | 1.0 | 0.00% |
| `alpha_cutout` | 0.0025 | 0.0589 | 72.725 | 3.0 | 0.03% |
| `glass_sphere` | 0.0039 | 0.0664 | 71.684 | 3.0 | 0.01% |
| `glossy_metal` | 0.0035 | 0.0737 | 70.779 | 4.0 | 0.04% |
| `volume_cube` | 0.0068 | 0.0896 | 69.086 | 2.0 | 0.00% |
| **`curves_hair`** | **0.1260** | **0.5257** | **53.716** | **18.0** | **2.44%** |

*(Also checked `journalctl -k --since "1 hour ago"` for `amdgpu`/`kfd`/`drm`/`ring`/`reset`/`fault`/`hung`/`oom`: **zero kernel GPU errors or resets occurred.**)*

---

## 6. Explicit Answers to the 7 Initial Audit Questions

1. **Which Blender branch and backend should be targeted?**  
   Target `blender-v5.3-release` (`v5.3.1`) with:
   - Graphics/Viewport/Eevee: both OpenGL (`radeonsi`) and Vulkan (`RADV NAVI10`).
   - Cycles GPU compute: native **HIP** (`gfx1010`, ROCm `7.2.2`). No other Cycles GPU backend exists on 5.3.1.
2. **Does viewport rendering already work?**  
   **Yes.** Both OpenGL (`radeonsi`) and Vulkan (`RADV NAVI10`) work cleanly in live Wayland windows and offscreen (`gpu.init()`), matching within `PSNR 57.25 dB` (viewport) and `68.22–76.01 dB` (Eevee).
3. **Does Cycles detect the RX 5700 XT?**  
   **Yes.** Cycles enumerates `AMD Radeon RX 5700 XT` (`HIP_AMD Radeon RX 5700 XT_0000:12:00`, HIP driver `70253211`) natively without any environment-variable overrides.
4. **Does Cycles execute kernels on the GPU?**  
   **Yes.** It loads `kernel_gfx1010.fatbin.zst`, executes the full wavefront path-tracing kernel suite on the RX 5700 XT (99% peak GPU busy, +1.1–2.5 GiB VRAM, 3.5×–8.0× faster than CPU in pure path tracing), and matches CPU references at `63.1–81.7 dB` PSNR across all 5 scenes.
5. **If not (or if partially failing), what exact layer rejects or breaks the device?**  
   Core Cycles HIP path tracing is **not** rejected. Three specific subsystems reject, misreport, or silently degrade RX 5700 XT:
   - **OIDN GPU Denoising:** Rejected by both Blender (`intern/cycles/device/hip/util.h`: `hipSupportsDeviceOIDN()` omits `gfx101x`) **and** Fedora's `oidn-libs-hip-2.5.1` binary (compiled without `gfx1010` kernels). Cycles then **silently falls back to CPU OIDN** (`Will denoise on AMD Ryzen 5 5500 (CPU)` with no warning in UI/stderr even when `denoising_use_gpu=True` on a HIP-only device selection!).
   - **HIP-RT Hardware Ray Tracing:** Blocked by RDNA1 hardware (no RT cores), Blender runtime gate (`hipIsRDNA2OrNewer`), and Fedora `hiprt-devel 3.0` 2-arg `hiprtSetLogLevel` API incompatibility — yet `cycles.preferences.use_hiprt` still defaults/reports `True`!
   - **HIP Graphics Interop:** Unconditionally disabled in `intern/cycles/device/hip/device_impl.cpp:942-985` for both OpenGL (`#92972`) and Vulkan (`TODO`).
   - **Fedora 45 Build (`glog 0.7`):** `blender/CMakeLists.txt:1710` fails to propagate `GLOG_USE_GLOG_EXPORT` under `WITH_SYSTEM_GLOG=ON`, breaking `WITH_GTESTS=ON`.
   - **Hair/Curves Numerical Divergence (`curves_hair`):** Minor but localized `PSNR 53.72 dB` (`max=18/255`, 9 pixels `>8/255`) — worth checking whether `-ffast-math` or curve intersection precision differs vs `s5` other regions (`70–91 dB`).
6. **Is the blocker in Blender source, HIP, ROCm, LLVM, Mesa, Vulkan, or the kernel driver?**  
   - **Kernel driver (`amdgpu`), ROCm `7.2.2`, HIP runtime, `hipcc`/LLVM `22.0.0.rocm`, Mesa `26.3.2-2.fc45^rdnawait.1` (`radeonsi` + `RADV NAVI10`):** **Working natively** (note: Fedora's `hipcc` host link needed `-lamdhip64` in standalone builds, though Blender loads HIP via `hipew` `dlopen`).
   - **OIDN-HIP `2.5.1` + Blender:** Both omit `gfx1010` (system OIDN binary lacks `gfx1010` kernels; Blender silently falls back to CPU denoising without warning/explicit feature reporting).
   - **Blender source:** `use_hiprt` preference honesty/capability reporting, explicit unsupported-feature reporting / no silent CPU fallback for OIDN GPU denoising, `CMakeLists.txt` `GLOG_DEFINES` under `WITH_SYSTEM_GLOG=ON` (`WITH_GTESTS=ON`), HIP-Vulkan graphics interop (`TODO`), and investigating `curves_hair` precision / `-ffast-math` & HIP-RT 3.0 header compat (`hiprtSetLogLevel` — though RDNA1 still stays non-RT).
7. **What is the smallest bounded implementation task that can produce real progress?**  
   Recommended top candidates for the planner to prioritize:
   - **Task A (High-confidence honesty & anti-silent-fallback fix in Cycles HIP + UI/logging):** Fix Cycles HIP feature reporting and explicit unsupported-feature behavior on `gfx1010`: (1) stop silently falling back to CPU OIDN when GPU denoising is explicitly requested on a device without `DENOISER_OPENIMAGEDENOISE` (emit clear structured warning/error and report accurate denoiser capability), (2) ensure `use_hiprt` / HIP-RT preference & capability reporting honestly reflects `WITH_CYCLES_DEVICE_HIPRT` and `hipIsRDNA2OrNewer()` (not `True` when unbuilt/unsupported on RDNA1), and (3) add a focused Cycles/HIP capability & device regression test suite (plus verify `CMakeLists.txt` `GLOG_USE_GLOG_EXPORT` if needed so GTests build cleanly against Fedora 45 system `glog`).
   - **Task B (Real RX 5700 XT HIP graphics interop / Vulkan interop investigation or `curves_hair` precision investigation):** Larger architectural/numerical scope after Task A.
   - **Task C (Local OIDN-HIP `gfx1010` feasibility / build check, or Cycles HIP regression suite + stress benchmark across 1080p/4K/OOM-safe scenes & memory reporting verification):** Can follow Task A.
