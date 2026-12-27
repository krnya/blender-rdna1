# Cycle 2 Acceptance Record

**Status:** **ACCEPTED**  
**Date:** 2026-12-27  
**Delegate:** `codex` / `gpt-6.3-astra` (`reasoningEffort: medium`)  
**Target:** Blender 5.3.1 (`blender-v5.3-release`, `6dba84d904e6`) on AMD Radeon RX 5700 XT (`1002:731f`, `gfx1010`), Fedora 45, kernel `7.3.10-300.fc45.x86_64`, ROCm/HIP `7.2.2`, Mesa `26.3.2-2.fc45^rdnawait.1` (**untouched**).

## Scope & Review Fixes Applied
10 additional files modified/extended on top of Cycle 1 (21 tracked modified + 1 untracked `intern/cycles/test/device_hip_test.cpp`, all uncommitted):
- `source/blender/gpu/GPU_platform.hh`, `source/blender/gpu/intern/gpu_platform.cc`, `source/blender/gpu/intern/gpu_platform_private.hh` (platform PCI bus info getter/storage)
- `source/blender/gpu/vulkan/vk_device.hh`, `source/blender/gpu/vulkan/vk_device.cc`, `source/blender/gpu/vulkan/vk_backend.cc`, `source/blender/gpu/vulkan/vk_pixel_buffer.cc` (`VK_EXT_pci_bus_info` propagation and exportable pixel buffer allocation flag fix)
- `intern/cycles/session/display_driver.h`, `intern/cycles/blender/display_driver.cpp` (Cycles `GraphicsInteropDevice` PCI fields)
- `intern/cycles/device/hip/util.h`, `intern/cycles/device/hip/util.cpp`, `intern/cycles/device/hip/device_impl.cpp`, `intern/cycles/device/hip/graphics_interop.h`, `intern/cycles/device/hip/graphics_interop.cpp` (PCI-first HIP/Vulkan device matcher overcoming RADV vs ROCm UUID mismatch; `OPAQUE_FD` external memory import/mapping/interop)
- `intern/cycles/test/device_hip_test.cpp` (added `DeviceHIP.VulkanInteropDeviceMatching`)

Orchestrator review fixes applied directly before independent verification:
1. [vk_pixel_buffer.cc:36](file:///home/k/Projects/BlenderRX5700xt/blender/source/blender/gpu/vulkan/vk_pixel_buffer.cc#L36): gated `VMA_ALLOCATION_CREATE_HOST_ACCESS_SEQUENTIAL_WRITE_BIT` behind `memory_export ? 0 : VMA_ALLOCATION_CREATE_HOST_ACCESS_SEQUENTIAL_WRITE_BIT`, eliminating RADV `WARNING ../src/amd/vulkan/radv_device_memory.c:306: VK_ERROR_MEMORY_MAP_FAILED`.
2. [device_impl.cpp:1039](file:///home/k/Projects/BlenderRX5700xt/blender/intern/cycles/device/hip/device_impl.cpp#L1039): changed `props_ok && hipMatchesVulkanInteropDevice(...)` to `(hip_has_pci || props_ok) && hipMatchesVulkanInteropDevice(...)` and removed the stale `/* TODO: Implement Vulkan support. */` comment.

## Independent Verification Results (`/home/k/Projects/BlenderRX5700xt/evidence/cycle2/verify/`)
- **Configure & Build:** `cmake_rc=0`, `build_rc=0` ([cmake.log](file:///home/k/Projects/BlenderRX5700xt/evidence/cycle2/verify/cmake.log), [build.log](file:///home/k/Projects/BlenderRX5700xt/evidence/cycle2/verify/build.log)). Only 3 minor `-Wformat=` warnings remain on [device_impl.cpp:1060](file:///home/k/Projects/BlenderRX5700xt/blender/intern/cycles/device/hip/device_impl.cpp#L1060) (`int` vs `%x` — queued for Cycle 3).
- **`cycles_test --gtest_filter=*HIP*`:** **4 / 4 PASSED** (254 ms) — [cycles_test_hip.log](file:///home/k/Projects/BlenderRX5700xt/evidence/cycle2/verify/cycles_test_hip.log).
- **`cycles_test` (full):** **253 / 253 PASSED** (509 ms) — [cycles_test_full.log](file:///home/k/Projects/BlenderRX5700xt/evidence/cycle2/verify/cycles_test_full.log).
- **Live Wayland Vulkan Cycles HIP Viewport Interop** ([verify_viewport_hip.py](file:///home/k/Projects/BlenderRX5700xt/evidence/cycle2/verify/verify_viewport_hip.py), 32 spp, HIP-only):
  - Device match log: `Graphics interop: found matching Vulkan device for HIP HIP PCI=0000:12:00 Vulkan PCI=0000:12:00 HIP UUID=58580000000000000000000000000000 Vulkan UUID=00000000120000000000000000000000`
  - Interop active log: `Using graphics interop GPU display update.`
  - Active device log: `Path tracing on: AMD Radeon RX 5700 XT (HIP) [HIP_AMD Radeon RX 5700 XT_0000:12:00]`
  - **Display update time:** Vulkan zero-copy **`0.00220421 s` (2.20 ms)** vs OpenGL CPU-staged copy **`0.0554033 s` (55.40 ms)** = **25.1× faster**.
  - **Telemetry:**
    - Vulkan HIP viewport: `exit_code=0`, wall `9.3887s`, GPU busy `14.78%` mean / `99%` max, VRAM delta `+1493.73 MiB` (peak `2,250,452,992` bytes) — [vk_hip_vp.telemetry.json](file:///home/k/Projects/BlenderRX5700xt/evidence/cycle2/verify/vk_hip_vp.telemetry.json).
    - OpenGL HIP viewport (interop intentionally disabled): `exit_code=0`, wall `7.0729s`, GPU busy `20.82%` mean / `99%` max, VRAM delta `+1416.31 MiB` (peak `2,164,719,616` bytes) — [gl_hip_vp.telemetry.json](file:///home/k/Projects/BlenderRX5700xt/evidence/cycle2/verify/gl_hip_vp.telemetry.json).
  - **Error scan:** **0** `VK_ERROR` occurrences and **0** HIP/Vulkan runtime errors in [vk_hip_vp.log](file:///home/k/Projects/BlenderRX5700xt/evidence/cycle2/verify/vk_hip_vp.log) (only 2 Python `DeprecationWarning` lines for `use_nodes` in the verification script).
  - **Correctness:** Both [vk_hip_vp.png](file:///home/k/Projects/BlenderRX5700xt/evidence/cycle2/verify/vk_hip_vp.png) and [gl_hip_vp.png](file:///home/k/Projects/BlenderRX5700xt/evidence/cycle2/verify/gl_hip_vp.png) have `0.999999` nonzero fraction. Full-frame diff (`37.669 dB` in [cmp_vp_gl_vs_vk_hip.json](file:///home/k/Projects/BlenderRX5700xt/evidence/cycle2/verify/cmp_vp_gl_vs_vk_hip.json)) is dominated by UI chrome/tooltip differences; tooltip-free center sphere crop `(446, 787, 3)` matches at **MAE `0.0000/255`, RMSE `0.0024/255`, max `1.0/255`, PSNR `100.574 dB`**.
- **Headless RX 5700 XT Regression Checks:**
  - Scene 2 (64 spp): CPU `10.112s` vs HIP `2.4933s` (`63.44%` mean / `99%` max busy, `+1128.42 MiB` VRAM), MAE `0.0133/255`, PSNR `65.775 dB` ([cmp_s2.json](file:///home/k/Projects/BlenderRX5700xt/evidence/cycle2/verify/cmp_s2.json)).
  - Scene 5 (128 spp): CPU `3.3807s` vs HIP `1.6999s` (`41.94%` mean / `99%` max busy, `+1749.57 MiB` VRAM), MAE `0.0059/255`, PSNR `67.414 dB` ([cmp_s5.json](file:///home/k/Projects/BlenderRX5700xt/evidence/cycle2/verify/cmp_s5.json)).
- **Mesa & Kernel Health:** All Mesa packages (excluding `mesa-libGLU*`) remain `26.3.2-2.fc45^rdnawait.1`; zero `amdgpu`/`kfd` faults or resets in `journalctl -k -b`.

## Remaining Items Tracked for Cycle 3
- Fix 3 `-Wformat=` warnings in [device_impl.cpp:1060](file:///home/k/Projects/BlenderRX5700xt/blender/intern/cycles/device/hip/device_impl.cpp#L1060).
- Emit GPU->CPU OIDN fallback `LOG_WARNING` once per `Denoiser::create()` instead of 3x via `get_effective_denoise_params()`.
- Run interop `SOLID <-> RENDERED` + resize FD-leak stress test, high-VRAM (~3.5–4.5 GiB) Scene 6 stress test, and 1024x1024 scaling benchmarks via automated suite.
- Document final honest support matrix and reproducible build/test guide under `/home/k/Projects/BlenderRX5700xt/docs/`.
- Note: RNA property `scene.cycles.use_hiprt` still defaults to `True` in serialized metadata even when `_cycles.with_hiprt` is `False` (runtime explicitly logs HIP-RT disabled and never crashes); document clearly in support matrix.
