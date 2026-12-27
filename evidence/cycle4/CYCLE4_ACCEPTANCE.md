# Cycle 4 Acceptance Record

**Status:** **ACCEPTED**  
**Date:** 2026-12-27  
**Delegates:** `codex` / `gpt-6.3-astra` (`reasoningEffort: medium`) — Cycle 4 v1 & v2  
**Target:** Blender 5.3.1 (`blender-v5.3-release`, `6dba84d904e6`) on AMD Radeon RX 5700 XT (`1002:731f`, `gfx1010`), Fedora 45, kernel `7.3.10-300.fc45.x86_64`, ROCm/HIP `7.2.2`, project-local OIDN-HIP `2.5.1` (`deps/oidn-install/lib64`), Mesa `26.3.2-2.fc45^rdnawait.1` (**untouched**).

## Scope & Review Cleanup Applied
- Built project-local OpenImageDenoise `v2.5.1` + Composable Kernel (`3e6d21adeb33db1319899a3833113c9caf715358`) targeting `gfx1010` natively using locally extracted Fedora `ispc 1.31.0` (zero root, zero system package changes).
  - Saved patches: [oidn_v2.5.1_gfx1010.diff](file:///home/k/Projects/BlenderRX5700xt/evidence/cycle4/patches/oidn_v2.5.1_gfx1010.diff) and [ck_gfx1010.diff](file:///home/k/Projects/BlenderRX5700xt/evidence/cycle4/patches/ck_gfx1010.diff).
  - Key root-cause fix between v1 and v2: added `defined(__gfx101__)` (line 93) and `ck::is_gfx101_supported()` (lines 660–661) in `device_grouped_conv_fwd_dl_multiple_d_nhwc_kyxc_nhwk.hpp`, plus `-DOIDN_LIBRARY_VERSIONED:BOOL=${OIDN_LIBRARY_VERSIONED}` in `devices/CMakeLists.txt`.
- Blender edits (4 files touched in Cycle 4; total `blender/` state remains 22 modified tracked + 1 untracked `intern/cycles/test/device_hip_test.cpp`):
  - [util.cpp](file:///home/k/Projects/BlenderRX5700xt/blender/intern/cycles/device/hip/util.cpp): enabled `gfx1010`/`gfx1011`/`gfx1012` in `hipSupportsArchOIDN()` and gated `hipSupportsDeviceOIDN()` on runtime `oidnIsHIPDeviceSupported(hipDevId)` (remains truthful against stock OIDN too).
  - [device.cpp](file:///home/k/Projects/BlenderRX5700xt/blender/intern/cycles/device/hip/device.cpp): added `GPU OpenImageDenoise enabled on ...` log line.
  - [device_hip_test.cpp](file:///home/k/Projects/BlenderRX5700xt/blender/intern/cycles/test/device_hip_test.cpp): updated `CapabilityHelpers` and dynamic `DeviceHIPHardware.Enumerate` assertions.
  - [intern/cycles/test/CMakeLists.txt](file:///home/k/Projects/BlenderRX5700xt/blender/intern/cycles/test/CMakeLists.txt#L77-L85) *(orchestrator review cleanup)*: moved `target_link_options(cycles_test PRIVATE "LINKER:--exclude-libs,libextern_hipew.a")` directly into Blender's CMake so `cycles_test` is self-contained without external `-DCMAKE_PROJECT_INCLUDE`; removed unused `tests/cycles_hip_link.cmake` and cleared `CMAKE_PROJECT_INCLUDE`.
- Extended test harness: [common.py](file:///home/k/Projects/BlenderRX5700xt/tests/scenes/common.py) (`hip_oidn_cpu`), [test_vk_hip_viewport_oidn.py](file:///home/k/Projects/BlenderRX5700xt/tests/test_vk_hip_viewport_oidn.py), and [run_rx5700xt_benchmarks.py](file:///home/k/Projects/BlenderRX5700xt/tests/run_rx5700xt_benchmarks.py) (38 gates total).

## Independent Verification Results (`/home/k/Projects/BlenderRX5700xt/evidence/cycle4/verify/`)
- **Standalone `oidnTest --device hip`:** exit **`0`**, **20 / 20 test cases, 2,633 assertions PASSED** ([oidn_test_hip.log](file:///home/k/Projects/BlenderRX5700xt/evidence/cycle4/verify/oidn_test_hip.log)).
- **Blender Reconfigure & Build (no external hook):** `cmake_rc=0` ([cmake.log](file:///home/k/Projects/BlenderRX5700xt/evidence/cycle4/verify/cmake.log)), `build_rc=0` ([build.log](file:///home/k/Projects/BlenderRX5700xt/evidence/cycle4/verify/build.log)), zero warnings, zero exported `hip*` symbols on `cycles_test`; both `install/blender` and `cycles_test` resolve `libOpenImageDenoise.so.2` and `libOpenImageDenoise_core.so.2.5.1` to `deps/oidn-install/lib64/`.
- **Full Benchmark & Acceptance Suite:** exit **`0`**, **`overall_pass: true`**, **38 / 38 gates PASSED** ([benchmark_summary.json](file:///home/k/Projects/BlenderRX5700xt/evidence/cycle4/verify/benchmark_summary.json)).
- **`cycles_test`:** HIP **`4 / 4` PASSED** (766 ms, [cycles_test_hip.log](file:///home/k/Projects/BlenderRX5700xt/evidence/cycle4/verify/cycles_test_hip.log)); full **`253 / 253` PASSED** (516 ms, [cycles_test_full.log](file:///home/k/Projects/BlenderRX5700xt/evidence/cycle4/verify/cycles_test_full.log)).
- **API & UI Smoke:** `API_UI_SMOKE_OK` — `vp_labels: []`, `rp_labels: []`, `prefs_labels: ['HIP-RT unavailable: build lacks HIP-RT or active GPU requires RDNA2+']` ([api_ui_smoke.log](file:///home/k/Projects/BlenderRX5700xt/evidence/cycle4/verify/api_ui_smoke.log)).
- **Blender GPU OIDN vs CPU OIDN (Scene 2, 32 spp, HIP path tracing):**
  - **512²:** CPU `0.942204 s` vs GPU **`0.244299 s`** (**`3.86×` faster**), PSNR **`62.073 dB`**, max diff `1/255`.
  - **1024²:** CPU `3.54098 s` vs GPU **`0.618296 s`** (**`5.73×` faster**), PSNR **`62.161 dB`**, max diff `1/255` ([probe_s2_hip_oidn_gpu_1024.png](file:///home/k/Projects/BlenderRX5700xt/evidence/cycle4/verify/probe_s2_hip_oidn_gpu_1024.png)).
- **Live Wayland Vulkan Viewport + GPU OIDN (16 spp):** `Path tracing on: AMD Radeon RX 5700 XT (HIP)`, `Denoising on: AMD Radeon RX 5700 XT (HIP)`, display update **`3.135 ms`**, crop mean `0.5243`, nonzero `1.0` ([viewport_vulkan_oidn.png](file:///home/k/Projects/BlenderRX5700xt/evidence/cycle4/verify/viewport_vulkan_oidn.png)).
- **Regression Gates:** all 10 Cycles/Eevee comparisons `60.638–81.662 dB`, Scene 6 VRAM delta **`+4,231.07 MiB`**, Vulkan vs OpenGL viewport **`2.319 ms` vs `55.968 ms` (`24.14×`, `101.365 dB` crop PSNR)**, 5-cycle interop stress **`baseline_fd=58 → final_fd=58` (`fd_delta=0`, `interop_count=6`)**.
- **Mesa & Kernel Health:** patched Mesa `26.3.2-2.fc45^rdnawait.1` untouched; **0** `amdgpu`/`kfd` faults, resets, or timeouts during verification; `HEAD` remains `6dba84d9` (zero commits, tags, or pushes).
