# Cycle 1 Acceptance Record

**Status:** **ACCEPTED**  
**Date:** 2026-12-27  
**Delegate:** `codex` / `gpt-6.3-astra` (`reasoningEffort: medium`)  
**Target:** Blender 5.3.1 (`blender-v5.3-release`, `6dba84d904e6`) on AMD Radeon RX 5700 XT (`1002:731f`, `gfx1010`), Fedora 45, kernel `7.3.10-300.fc45.x86_64`, ROCm/HIP `7.2.2`, Mesa `26.3.2-2.fc45^rdnawait.1` (**untouched**).

## Scope & Review Fixes Applied
11 scoped files in `/home/k/Projects/BlenderRX5700xt/blender` (all uncommitted):
- `CMakeLists.txt` (propagate `glog::glog` `INTERFACE_COMPILE_DEFINITIONS` into `GLOG_DEFINES` for `WITH_SYSTEM_GLOG=ON` + `WITH_GTESTS=ON`)
- `intern/cycles/device/hip/util.h`, `intern/cycles/device/hip/util.cpp` (pure unit-testable helpers, thread-safe `hipParseDeviceArch`, checked HIP return codes)
- `intern/cycles/device/hip/device.cpp`, `intern/cycles/device/hip/device_impl.cpp` (explicit VRAM/arch/disabled-feature logging, enriched `device_hip_capabilities()`, checked `hipMemGetInfo` & `hipDeviceGetAttribute`, cross-platform unsupported-arch error)
- `intern/cycles/integrator/denoiser.cpp` (explicit `LOG_WARNING` when GPU OIDN falls back to CPU OIDN)
- `intern/cycles/blender/python.cpp`, `intern/cycles/blender/addon/properties.py`, `intern/cycles/blender/addon/ui.py` (`_cycles.with_hiprt`, honest HIP-RT and GPU OIDN UI labels)
- `intern/cycles/test/device_hip_test.cpp` (new), `intern/cycles/test/CMakeLists.txt`

Orchestrator review fixes applied directly before independent verification:
1. `ui.py`: defined `has_oidn_gpu` in both viewport and render denoise panels (fixing `NameError` in viewport panel).
2. `properties.py`: guarded HIP-RT unavailable label with `has_disabled_hardware_rt` instead of `not has_hardware_rt`.
3. `device_impl.cpp`: moved `hipDeviceGetAttribute(major/minor)` before `hipCtxCreate` to prevent leaking a pushed context on failure; preserved Windows missing-fatbin `else` branch.
4. `device_hip_test.cpp`: added assertions for `gfx1030:sramecc-:xnack-`, `gfx1012`, empty arch, and `(10, 2)`.

## Independent Verification Results (`/home/k/Projects/BlenderRX5700xt/evidence/cycle1/verify/`)
- **Configure & Build (`WITH_SYSTEM_GLOG=ON -DWITH_GTESTS=ON`):** `cmake_rc=0`, `build_rc=0`, `kernel_gfx1010.fatbin.zst` intact ([cmake.log](file:///home/k/Projects/BlenderRX5700xt/evidence/cycle1/verify/cmake.log), [build.log](file:///home/k/Projects/BlenderRX5700xt/evidence/cycle1/verify/build.log)).
- **`cycles_test --gtest_filter=*HIP*`:** **3 / 3 PASSED** (including live `DeviceHIPHardware.Enumerate` on RX 5700 XT, 336 ms) — [cycles_test_hip.log](file:///home/k/Projects/BlenderRX5700xt/evidence/cycle1/verify/cycles_test_hip.log).
- **`cycles_test` (full):** **252 / 252 PASSED** (507 ms) — [cycles_test_full.log](file:///home/k/Projects/BlenderRX5700xt/evidence/cycle1/verify/cycles_test_full.log).
- **Startup & API/UI Smoke:** `blender --version` exit `0` (zero `glog` duplicate-flag collision), `_cycles.with_hiprt is False`, full `_cycles.system_info()` fields verified, mocked `ui.py` & `properties.py` draw calls passed (`API_AND_UI_SMOKE_OK`) — [api_and_ui_smoke.log](file:///home/k/Projects/BlenderRX5700xt/evidence/cycle1/verify/api_and_ui_smoke.log).
- **`probe_s2_hip_oidn`:** Emitted explicit `WARNING GPU OpenImageDenoise is unsupported on device "AMD Radeon RX 5700 XT". Falling back to CPU OpenImageDenoise while keeping path tracing on the GPU.` Path tracing stayed on HIP (peak 99% GPU busy, `+1153.84 MiB` VRAM) — [probe_s2_hip_oidn.log](file:///home/k/Projects/BlenderRX5700xt/evidence/cycle1/verify/probe_s2_hip_oidn.log).
- **RX 5700 XT Render Regression Checks:**
  - Scene 2 (64 spp): CPU `10.93s` vs HIP `2.47s` (63.4%/99% GPU busy, `+1128.43 MiB` VRAM), MAE `0.0133/255`, PSNR `65.775 dB` ([cmp_s2.json](file:///home/k/Projects/BlenderRX5700xt/evidence/cycle1/verify/cmp_s2.json)).
  - Scene 4 (32 spp): CPU `12.83s` vs HIP `11.82s` (5.13%/99% GPU busy, `+2548.75 MiB` VRAM), MAE `0.0003/255`, PSNR `81.681 dB` ([cmp_s4.json](file:///home/k/Projects/BlenderRX5700xt/evidence/cycle1/verify/cmp_s4.json)).
  - Scene 5 (128 spp): CPU `3.36s` vs HIP `1.70s` (42.0%/99% GPU busy, `+1749.58 MiB` VRAM), MAE `0.0059/255`, PSNR `67.412 dB` ([cmp_s5.json](file:///home/k/Projects/BlenderRX5700xt/evidence/cycle1/verify/cmp_s5.json)).
- **Mesa & Kernel Health:** All Mesa packages remain `26.3.2-2.fc45^rdnawait.1`; zero kernel `amdgpu`/`kfd` faults or resets.

## Remaining Limitations (Accepted / Tracked for Later Cycles)
- HIP OIDN GPU denoising remains unsupported on RDNA1 (`gfx1010`) in both Blender and Fedora's `oidn-libs-hip-2.5.1`.
- HIP-RT remains unsupported on RDNA1 hardware (and unbuilt against Fedora HIP-RT 3.0).
- Zero-copy Cycles HIP <-> Vulkan viewport interop is the target of Cycle 2 (proven feasible by [vk_hip_interop_probe.log](file:///home/k/Projects/BlenderRX5700xt/evidence/cycle2/probes/vk_hip_interop_probe.log)).
