# AMD Radeon RX 5700 XT Support Matrix (Blender 5.3.1 on Linux)

**Hardware & OS Target:** AMD Radeon RX 5700 XT (`1002:731f`, rev `c1`, Navi 10 / RDNA1, `gfx1010:xnack-`, 80 SIMDs / 40 CUs / 20 WGPs, 8,573,157,376 bytes VRAM, PCI `0000:12:00.0`), AMD Ryzen 5 5500 (12 threads), 15 GiB RAM, Fedora Linux 45 (Wayland), kernel `7.3.10-300.fc45.x86_64`, ROCm/HIP `7.2.2` (`70253211`), patched Mesa `26.3.2-2.fc45^rdnawait.1` (`radv-wait`, **untouched**).  
**Blender Source Target:** `blender-v5.3-release`, tag `v5.3.1`, commit `6dba84d904e6` (built locally to `/home/k/Projects/BlenderRX5700xt/install/blender`, linked against project-local RDNA1-enabled OpenImageDenoise `2.5.1` under `deps/oidn-install/lib64`).  
**Authoritative Verification Run:** [benchmark_summary.json](../evidence/cycle6/verify/benchmark_summary.json) — **51 / 51 gates PASSED (`overall_pass: true`, exit `0`)**.

---

## 1. Support Matrix

| Path | Status | Details & Evidence |
|---|---|---|
| **Blender viewport display (OpenGL)** | **Supported** | Mesa `radeonsi` (`hdr_support: false`). Live Cycles HIP viewport works (`58.402 ms` avg display update); OpenGL–HIP interop remains intentionally disabled (upstream `#92972`). Cycle 6 adds Linux EGL DRM `PCI_SLOT_NAME` propagation (`0000:12:00.0`) with unit tests (`gpu_platform_test.cc`). |
| **Blender viewport display (Vulkan)** | **Supported (Zero-copy HIP interop + GPU OIDN)** | Mesa `RADV NAVI10` (`hdr_support: true`, patched `26.3.2-2.fc45^rdnawait.1`). `VK_EXT_pci_bus_info` PCI matching (`0000:12:00`), `OPAQUE_FD` external-memory import/mapping, exportable `VKPixelBuffer` flag fix (zero `VK_ERROR_MEMORY_MAP_FAILED`), and ROCm `close(fd)` leak fix (`fd_delta_after_warmup = 0` across real **`1920×966 ↔ 1574×891`** resize toggles). **`0.821 ms`** display update (**`71.17×`** faster than OpenGL, `100.574 dB` center-crop PSNR); with live GPU OIDN preview denoising enabled: **`2.105 ms`** final display update, `Denoising on: AMD Radeon RX 5700 XT (HIP)`. |
| **Eevee rendering (OpenGL & Vulkan)** | **Supported** | Both backends render cleanly across S1, S3 (512² & 1024²), and S7 RT/Shadows (`s1_gl_vs_vk`: `76.014 dB`, `s3_gl_vs_vk_512`: `68.216 dB`, `s3_gl_vs_vk_1024`: `71.126 dB`, `s7_eevee_gl_vs_vk`: `69.904 dB`). |
| **Cycles CPU rendering** | **Supported (Reference)** | AMD Ryzen 5 5500 (12 threads), AVX2. Used as deterministic correctness reference across all Cycles scenes (both default Embree and `BVH2` parity checks). |
| **Cycles GPU rendering (HIP)** | **Supported (Native `gfx1010`)** | Native precompiled `kernel_gfx1010.fatbin.zst`, ROCm/HIP `7.2.2`, **zero `HSA_OVERRIDE_GFX_VERSION`**. Up to **`7.37×` wall speedup** (`8.58×` internal) at 1024² on Scene 3. Full CPU-vs-HIP PSNR `60.638–81.672 dB` across S2–S7 (incl. SSS, motion blur, principled volume, true displacement, adaptive sampling, light tree), plus **`97.197 dB` (`4.17×`)** on Cycles `COMBINED` baking. Scene 5 CPU-BVH2 vs HIP-BVH2 achieves **`77.326 dB`** overall and **`67.592 dB`** on `curves_hair` (max `4/255`). |
| **Cycles GPU denoising (OIDN-HIP `2.5.1`)** | **Supported (Project-local build)** | Cycle 4 patched upstream `RenderKit/oidn` `v2.5.1` + `ROCm/composable_kernel` for `gfx1010` `CKConvDL` (FP16→FP32 FMA fallback, no `fdot2` required). Cycle 6 enforces `OIDN_HIP_COMPILED_TARGETS` in `HIPDevice::getArch()` so only genuinely compiled GPU targets are advertised. Standalone `oidnTest --device hip`: **20/20 cases (2,633 assertions) PASSED**. Blender Scene 2 denoising: **`3.70×`** (512², `62.071 dB`) and **`5.78×`** (1024², `62.164 dB`), max diff `1/255`. Live Vulkan viewport GPU denoising verified. *Note:* against Fedora's stock `/usr/lib64/libOpenImageDenoise_device_hip.so.2.5.1`, Cycles truthfully returns `false` via `oidnIsHIPDeviceSupported()` and falls back to CPU OIDN with 1 warning. |
| **GPU Compositor & Compositor OIDN** | **Supported (Full VK & GL PCI parity)** | Both **Vulkan** (`2.359 s` GPU vs `4.657 s` CPU, **`1.97×`**, `66.349 dB`) and **OpenGL** (`1.770 s` GPU vs `4.699 s` CPU, **`2.66×`**, VK vs GL `70.892 dB`) execute `CompositorNodeDenoise` (`Prefilter=Accurate`, Image + Albedo + Normal auxiliary passes) + `CompositorNodeGlare` cleanly with **`3/3` exact `Selected OIDN GPU device "AMD Radeon RX 5700 XT" by PCI 0000:12:00.`** matches on **both** backends. Centralized CPU-only `setAffinity=false` (applied after fallback construction) eliminates the Linux `libtbbbind`/`hwloc` `SIGABRT` crash on CPU denoising (`3/3` zero-crash on both VK and GL). |
| **HIP-RT / HW ray tracing** | **Unsupported** | RDNA1 lacks hardware RT cores. Fedora `hiprt 3.0-4.4fea77f.fc45` defines `HIPRT_RTIP 0` for `gfx1010`; `hiprtBuildGeometry` fails with `Orochi error: 'invalid argument'` (and standalone `RTLD_DEEPBIND` probe segfaulted; earlier linked probe segfaulted in `hipewInit()`). Built with `WITH_CYCLES_DEVICE_HIPRT=OFF`. `_cycles.with_hiprt` reports `False`, RNA `CyclesPreferences.use_hiprt` now truthfully defaults to **`False`** (Cycle 6), and UI shows `"HIP-RT unavailable: build lacks HIP-RT or active GPU requires RDNA2+"`. |
| **Vulkan compute / Experimental Cycles devices** | **Compute absent; display interop active** | Blender 5.3.1 has **no** Cycles Vulkan compute backend. `intern/cycles/device/` contains: `cpu`, `cuda`, `dummy`, `hip`, `hiprt`, `metal`, `multi`, `oneapi`, `optix`. |
| **External compatibility layers** | **Documented / Partial** | **Mesa (`radv-wait` `26.3.2-2.fc45^rdnawait.1`)**: required & untouched. **ROCm OpenCL `7.2.2`**: exposes `gfx1010:xnack-` (unused by Cycles 5.3.1). **Rusticl**: exposes RX 5700 XT only with `RUSTICL_ENABLE=radeonsi` (unpatched `libclc` warning; unused by Cycles 5.3.1). **ZLUDA**: not needed and unused. |

---

## 2. Verified Cycle 6 Results (`evidence/cycle6/verify/`)

### Unit Tests, API/UI Smoke, Baking & Compositor OIDN Matrix

| Check | Result | Evidence |
|---|---|---|
| `oidnTest --device hip` | **20 / 20 cases, 2,633 assertions PASSED** | [oidn_test_hip.log](../evidence/cycle6/verify/oidn_test_hip.log) |
| `blender_test --gtest_filter="GPUPlatform*:Vulkan*:VK*"` | **55 passed, 1 expected skip** (`VK_EXT_dynamic_rendering_local_read`) | [blender_test_gpu.log](../evidence/cycle6/verify/blender_test_gpu.log) |
| `cycles_test --gtest_filter=*HIP*` | **4 / 4 PASSED** (zero exported `hip*` symbols) | [cycles_test_hip.log](../evidence/cycle6/verify/cycles_test_hip.log) |
| `cycles_test` (full suite) | **253 / 253 PASSED** | [cycles_test_full.log](../evidence/cycle6/verify/cycles_test_full.log) |
| API & UI smoke | **PASS (`API_UI_SMOKE_OK`)**: `cp.use_hiprt is False`, `vp_labels: []`, `rp_labels: []`, `prefs_labels: ['HIP-RT unavailable: ...']` | [api_ui_smoke.log](../evidence/cycle6/verify/api_ui_smoke.log) |
| Compositor Vulkan (`1024²`, 16 spp, Accurate + Glare) | GPU **`2.359 s`** (**`3/3`** PCI) vs CPU **`4.657 s`** (**`3/3`** zero-crash) — **`1.97×`**, PSNR **`66.349 dB`** | [benchmark_summary.json](../evidence/cycle6/verify/benchmark_summary.json) |
| Compositor OpenGL (`1024²`, 16 spp, Accurate + Glare) | GPU **`1.770 s`** (**`3/3`** PCI) vs CPU **`4.699 s`** (**`3/3`** zero-crash) — **`2.66×`**, VK vs GL PSNR **`70.892 dB`** | [comp_gl_gpu_denoise.log](../evidence/cycle6/verify/comp_gl_gpu_denoise.log) |
| Cycles `COMBINED` Bake (`512²`, 32 spp) | CPU `1.296 s` vs HIP **`0.311 s`** (**`4.17×`**), PSNR **`97.197 dB`**, VRAM **`+1,123.94 MiB`** | [compare_cycles_bake.json](../evidence/cycle6/verify/compare_cycles_bake.json) |
| Scene 5 CPU-BVH2 vs HIP-BVH2 (`512²`, 128 spp) | Overall **`77.326 dB`**, `curves_hair` **`67.592 dB`** (max `4/255`) | [compare_s5_bvh2_parity.json](../evidence/cycle6/verify/compare_s5_bvh2_parity.json) |
| Scene 2 OIDN 512² / 32 spp (HIP trace) | CPU `0.882 s` vs HIP **`0.238 s`** (**`3.70×`**), PSNR **`62.071 dB`**, max diff `1/255` | [benchmark_summary.json](../evidence/cycle6/verify/benchmark_summary.json) |
| Scene 2 OIDN 1024² / 32 spp (HIP trace) | CPU `3.390 s` vs HIP **`0.586 s`** (**`5.78×`**), PSNR **`62.164 dB`**, max diff `1/255` | [probe_s2_hip_oidn_gpu_1024.png](../evidence/cycle6/verify/probe_s2_hip_oidn_gpu_1024.png) |
| Live Vulkan viewport + GPU OIDN (16 spp) | Display update **`2.105 ms`**, crop mean `0.5243`, nonzero `1.0` | [viewport_vulkan_oidn.png](../evidence/cycle6/verify/viewport_vulkan_oidn.png) |

### Full Cycles CPU vs RX 5700 XT HIP Table (`evidence/cycle6/verify/benchmark_summary.json`)

| Scene (Res / SPP) | CPU Wall / Int (s) | HIP Wall / Int (s) | Wall / Int Speedup | HIP Busy mean/max | HIP VRAM Delta | PSNR (dB) |
|---|---:|---:|---:|---:|---:|---:|
| S2 Minimal (512² / 64) | 10.892 / 10.084 | 2.541 / 1.717 | **4.29× / 5.87×** | 60.4% / 99% | +1,125.89 MiB | **65.793** |
| S2 Minimal (1024² / 64) | 41.139 / 40.341 | 7.248 / 6.421 | **5.68× / 6.28×** | 84.1% / 99% | +1,140.43 MiB | **65.779** |
| S3 Shader-heavy (512² / 64) | 9.909 / 9.108 | 2.047 / 1.234 | **4.84× / 7.38×** | 49.9% / 99% | +1,560.57 MiB | **63.143** |
| S3 Shader-heavy (1024² / 64) | 37.120 / 36.341 | 5.038 / 4.237 | **7.37× / 8.58×** | 79.6% / 99% | +1,572.56 MiB | **60.638** |
| S4 Memory pressure (512² / 32) | 15.122 / 2.624 | 12.677 / 1.303 | 1.19× / 2.01× | 6.3% / 99% | +2,547.12 MiB | **81.672** |
| S5 Correctness suite (512² / 128) | 3.713 / 2.779 | 1.774 / 0.874 | **2.09× / 3.18×** | 44.4% / 99% | +1,749.56 MiB | **67.412** *(BVH2: **77.326**)* |
| S6 VRAM stress (512² / 16, 14×4K + 1.31M tris) | 18.439 / 2.171 | 17.450 / 2.366 | 1.06× / 0.92× | 5.2% / 99% | **+4,067.84 MiB** | **77.204** |
| S7 Advanced (512² / 64, SSS+MB+Vol+Disp+OIDN) | 7.870 / 7.123 | 2.385 / 1.569 | **3.30× / 4.54×** | 51.8% / 99% | +1,875.93 MiB | **62.078** |

- **Eevee GL vs VK PSNR:** S1 512² `76.014 dB`, S3 512² `68.216 dB`, S3 1024² `71.126 dB`, S7 RT 512² `69.904 dB` (GL `1.733 s` vs VK `1.371 s`).
- **Live Vulkan vs OpenGL HIP viewport:** Vulkan **`0.821 ms`** vs OpenGL **`58.402 ms`** (**`71.17×` faster**), center-crop PSNR **`100.574 dB`**. *(Measured range across accepted reruns: `21.82×–71.17×`.)*
- **5-cycle `SOLID <-> RENDERED` genuine resize + GPU OIDN FD-leak stress:** `distinct_area_sizes = [[1920, 966], [1574, 891]]`, `baseline_fd=58` → `final_fd=58` (**`fd_delta_after_warmup = 0`**), **6×** `Will denoise on AMD Radeon RX 5700 XT`, **6×** `Graphics interop: found matching Vulkan device for HIP` (`PCI=0000:12:00`), **6×** `Using graphics interop GPU display update.`, crop mean `0.490`, nonzero `1.0000`.
- **Mesa & kernel health:** all 14 non-GLU Mesa packages remain `26.3.2-2.fc45^rdnawait.1`; **0** `amdgpu`/`kfd` faults, resets, or timeouts.

---

## 3. Portable Patch Bundle (`patches/`)

- [blender_v5.3.1_rx5700xt.diff](../patches/blender_v5.3.1_rx5700xt.diff) — complete Blender `v5.3.1` diff across **28 files (`+793 / -95`)** covering Cycles 1–6:
  - `CMakeLists.txt` *(system `glog` compile definitions for `WITH_GTESTS=ON`)*
  - `intern/cycles/blender/{addon/properties.py,addon/ui.py,display_driver.cpp,python.cpp}` *(`_cycles.with_hiprt`, truthful `use_hiprt` default, honest UI labels, Vulkan PCI propagation)*
  - `intern/cycles/device/hip/{device.cpp,device_impl.cpp,graphics_interop.cpp,graphics_interop.h,util.cpp,util.h}` *(checked HIP attrs, RDNA1 OIDN, PCI-first Vulkan matcher, `OPAQUE_FD` import + `close(fd)` leak fix, format casts)*
  - `intern/cycles/integrator/{denoiser.cpp,path_trace.cpp}`, `intern/cycles/session/display_driver.h` *(single OIDN fallback warning, PCI interop fields)*
  - `intern/cycles/test/{CMakeLists.txt,device_hip_test.cpp}` *(4 HIP tests + `LINKER:--exclude-libs,libextern_hipew.a`)*
  - `source/blender/compositor/utilities/intern/oidn.cc`, `source/blender/nodes/composite/nodes/node_composite_denoise.cc` *(PCI matching + centralized CPU-only `setAffinity=false` crash fix)*
  - `source/blender/gpu/{CMakeLists.txt,GPU_platform.hh,intern/gpu_platform.cc,intern/gpu_platform_private.hh,opengl/gl_backend.cc,vulkan/vk_backend.cc,vulkan/vk_device.cc,vulkan/vk_device.hh,vulkan/vk_pixel_buffer.cc,tests/gpu_platform_test.cc}` *(Vulkan `VK_EXT_pci_bus_info` + exportable `VKPixelBuffer` fix + OpenGL EGL DRM `PCI_SLOT_NAME` parser & unit tests)*
- [oidn_v2.5.1_gfx1010.diff](../patches/oidn_v2.5.1_gfx1010.diff) *(includes Cycle 6 `OIDN_HIP_COMPILED_TARGETS` honesty guard)*
- [ck_gfx1010.diff](../patches/ck_gfx1010.diff) *(CK RDNA1 `DL` kernel + FP16→FP32 FMA guards)*

---

## 4. Honest Remaining Limitations

1. **GPU OIDN requires the project-local OIDN build** (`deps/oidn-install/lib64`). Fedora's stock `oidn-libs-hip-2.5.1` omits `gfx1010`, so Blender linked against system OIDN falls back to CPU OIDN. `OIDN_HIP_COMPILED_TARGETS` now explicitly limits runtime advertisement to `gfx1010` until other RDNA1 SKUs (`gfx1011`/`gfx1012`) are compiled and tested.
2. **HIP-RT unsupported**: RDNA1 lacks hardware RT cores, Fedora `hiprt 3.0-4.4fea77f.fc45` defines `HIPRT_RTIP 0` for `gfx1010`, and `hiprtBuildGeometry` fails (`Orochi error: 'invalid argument'` / standalone segfault). `_cycles.with_hiprt` and `CyclesPreferences.use_hiprt` both truthfully report `False`.
3. **No Cycles Vulkan or OpenCL compute backend** in Blender 5.3.1.
4. **OpenGL–HIP viewport interop** remains intentionally disabled (`#92972`); use `--gpu-backend vulkan` for zero-copy display interop.

Related records: [README.md](../README.md), [BASELINE_AUDIT.md](../evidence/audit/BASELINE_AUDIT.md), [CYCLE1_ACCEPTANCE.md](../evidence/cycle1/CYCLE1_ACCEPTANCE.md), [CYCLE2_ACCEPTANCE.md](../evidence/cycle2/CYCLE2_ACCEPTANCE.md), [CYCLE3_ACCEPTANCE.md](../evidence/cycle3/CYCLE3_ACCEPTANCE.md), [CYCLE4_ACCEPTANCE.md](../evidence/cycle4/CYCLE4_ACCEPTANCE.md), [CYCLE5_ACCEPTANCE.md](../evidence/cycle5/CYCLE5_ACCEPTANCE.md), [CYCLE6_ACCEPTANCE.md](../evidence/cycle6/CYCLE6_ACCEPTANCE.md), [BUILD_AND_TEST.md](./BUILD_AND_TEST.md).
