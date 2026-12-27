# Cycle 6 Acceptance Record — OpenGL Linux PCI Matching, OIDN Compiled-Target Honesty, Truthful `use_hiprt`, Baking & BVH2 Curves Parity

**Status:** **ACCEPTED**  
**Date:** 2026-12-27  
**Delegate Thread:** [Cycle 6: OpenGL Linux PCI info, OIDN target honesty, RNA use\_hiprt de...](t3-thread://v2/ef155952-fbd9-4714-b837-6acc4f3d997e/thread:delegated-task:command%3Amcp%3A29d9cff4-b785-4945-8d04-126058944b78%3Adelegate-task%3Acycle6-rx5700xt-perfection-polish-v1) (`codex/gpt-6.3-astra`, medium reasoning effort)  
**Authoritative Verification:** [benchmark_summary.json](./verify/benchmark_summary.json) — **51 / 51 gates PASSED (`overall_pass: true`, exit `0`)**

---

## 1. Cycle 6 Source Changes

1. **OpenGL Linux PCI bus info propagation & unit tests** (`GPU_platform.hh`, `gpu_platform.cc`, `gl_backend.cc`, `gpu_platform_test.cc`, `source/blender/gpu/CMakeLists.txt`):
   - Implemented strict `GPU_platform_parse_pci_slot_name()` (`DDDD:BB:DD.F`, domain `0..0xffff`, bus `0..0xff`, device `0..0x1f`, function `0..0x7`, rejecting malformed strings/trailing junk/out-of-range values).
   - Added Linux EGL DRM device lookup (`EGL_EXT_device_query` → `EGL_EXT_device_drm` / `EGL_EXT_device_drm_render_node` → `/sys/class/drm/<node>/device/uevent` `PCI_SLOT_NAME=`) in `GLBackend::platform_init()` with `EGL_NO_X11` before `<epoxy/egl.h>`.
   - Registered `source/blender/gpu/tests/gpu_platform_test.cc` directly under `if(WITH_GTESTS)` in `blender_test`.
   - Result: OpenGL Compositor OIDN now matches RX 5700 XT by PCI `0000:12:00` (**3/3 times**, matching Vulkan **3/3**).
2. **Compositor OIDN fallback hardening** (`source/blender/compositor/utilities/intern/oidn.cc`):
   - Moved `if (!device) { device = oidn::newDevice(oidn::DeviceType::Default); }` before the `DeviceType::CPU` `setAffinity=false` guard so even a fallback-to-CPU device avoids the Linux `libtbbbind`/`hwloc` crash.
3. **Truthful RNA `use_hiprt` default** (`intern/cycles/blender/addon/properties.py`):
   - Defaulted `CyclesPreferences.use_hiprt` to `bool(getattr(_cycles, "with_hiprt", False))` so builds without HIP-RT truthfully report `use_hiprt == False` (verified by `api_ui_smoke`).
4. **OIDN compiled-target honesty** (`deps/oidn-src/devices/hip/CMakeLists.txt`, `hip_device.cpp`):
   - Defined `OIDN_HIP_COMPILED_TARGETS="${GPU_TARGETS}"` and checked exact comma/semicolon token membership in `HIPDevice::getArch()`, returning `HIPArch::Unknown` for any runtime GPU not actually compiled into `libOpenImageDenoise_device_hip.so`.
5. **Portable patch bundle & documentation**:
   - Exported clean reproducible diffs under [patches/](../../patches/): `blender_v5.3.1_rx5700xt.diff` (`28 files changed, 793 insertions(+), 95 deletions(-)`), `oidn_v2.5.1_gfx1010.diff`, and `ck_gfx1010.diff` (synced with `evidence/cycle4/patches/`).
   - Added top-level [README.md](../../README.md) and updated [RX5700XT_SUPPORT_MATRIX.md](../../docs/RX5700XT_SUPPORT_MATRIX.md) and [BUILD_AND_TEST.md](../../docs/BUILD_AND_TEST.md).

---

## 2. Review Findings Fixed Before Independent Verification

The child run reported `49 / 51` due to two test-harness bugs, both fixed directly without weakening any gate:

1. **`tests/test_cycles_bake.py`**: Left `use_denoising=True`, `use_adaptive_sampling=True`, `uv.smart_project()`, and `img.save_render()`, causing CPU vs HIP bake PSNR `38.037 dB`. Fixed to deterministic raw Cycles `COMBINED` bake (`use_denoising=False`, `use_adaptive_sampling=False`, `use_animated_seed=False`, `seed=42`, default UV map, `img.save()`, and `devices_seen` metadata) → **`97.197 dB` PSNR** and **`4.17×` speedup**.
2. **`tests/scenes/common.py` & `tests/run_rx5700xt_benchmarks.py`**: `s5_cycles_cpu_bvh2` previously ran at `512` spp without setting `debug_bvh_layout='BVH2'` (so Blender stayed on `Using EMBREE layout.`). Added `--bvh-layout BVH2` (enabling `show_developer_ui=True` + `use_cycles_debug=True`), set `128` spp to match `s5_cycles_hip`, passed `s5_cycles_cpu.regions.json`, and strengthened `cycles_bake_hip_gpu_active`, `cycles_bake_image`, and `s5_bvh2_curves_parity` (requiring `Using BVH2 layout.`, `overall > 70 dB`, and `curves_hair > 60 dB`).

---

## 3. Independent Rebuild & Verification (`evidence/cycle6/verify/`)

- **OIDN rebuild & tests:** recompiled `hip_device.cpp.o`, reinstalled `libOpenImageDenoise_device_hip.so.2.5.1` (`0` warnings, [oidn_build.log](./verify/oidn_build.log)); `oidnTest --device hip` **All tests passed (2,633 assertions in 20 test cases)** ([oidn_test_hip.log](./verify/oidn_test_hip.log)).
- **Blender rebuild & linkage:** cleanly recompiled `gpu_platform.cc.o`, `gl_backend.cc.o`, `oidn.cc.o`, linked `blender` and `blender_test`, installed to `install/blender` (`0` warnings, [build.log](./verify/build.log)); `ldd` confirms both `install/blender` and `cycles_test` resolve local `deps/oidn-install/lib64/libOpenImageDenoise*` ([ldd.log](./verify/ldd.log)).
- **Patch verification:** `git apply --stat patches/blender_v5.3.1_rx5700xt.diff` cleanly summarizes `28 files changed, 793 insertions(+), 95 deletions(-)`.
- **Unit tests:**
  - `blender_test --gtest_filter="GPUPlatform*:Vulkan*:VK*"`: **55 passed, 1 expected skip** (`VK_EXT_dynamic_rendering_local_read`) ([blender_test_gpu.log](./verify/blender_test_gpu.log)).
  - `cycles_test --gtest_filter=*HIP*`: **4 / 4 passed** ([cycles_test_hip.log](./verify/cycles_test_hip.log)).
  - `cycles_test` (full): **253 / 253 passed** ([cycles_test_full.log](./verify/cycles_test_full.log)).
- **API & UI smoke:** `API_UI_SMOKE_OK` with `cp.use_hiprt is False` ([api_ui_smoke.log](./verify/api_ui_smoke.log)).

---

## 4. Key Verified Hardware Results (51 / 51 Gates)

| Workload | Result | Notes |
|---|---|---|
| Compositor Vulkan (`1024²`, 16 spp, Accurate + Glare) | GPU **`2.359 s`** vs CPU **`4.657 s`** (**`1.97×`**), PSNR **`66.349 dB`** | **`3/3`** `Selected OIDN GPU device ... by PCI 0000:12:00.`, **`3/3`** CPU zero-crash |
| Compositor OpenGL (`1024²`, 16 spp, Accurate + Glare) | GPU **`1.770 s`** vs CPU **`4.699 s`** (**`2.66×`**), VK vs GL **`70.892 dB`** | **`3/3`** `Selected OIDN GPU device ... by PCI 0000:12:00.`, **`3/3`** CPU zero-crash |
| Cycles `COMBINED` Bake (`512²`, 32 spp) | CPU `1.296 s` vs HIP **`0.311 s`** (**`4.17×`**), PSNR **`97.197 dB`** | `99%` GPU busy, **`+1,123.94 MiB`** VRAM |
| Scene 5 CPU-BVH2 vs HIP-BVH2 (`512²`, 128 spp) | Overall **`77.326 dB`**, `curves_hair` **`67.592 dB`** (max `4/255`) | Proves `53.716 dB` diff vs CPU default was Embree vs BVH2, not a GPU bug |
| Scene 2 OIDN (`512²` / `1024²`, 32 spp, HIP trace) | `0.882 → 0.238 s` (**`3.70×`**, `62.071 dB`) / `3.390 → 0.586 s` (**`5.78×`**, `62.164 dB`) | Max diff `1/255` |
| Scene 3 Shader-heavy (`1024²`, 64 spp) | CPU `37.120 s` vs HIP **`5.038 s`** (**`7.37×` wall / `8.58×` int**), **`60.638 dB`** | `79.6%` mean / `99%` max GPU busy |
| Scene 6 VRAM stress (`512²`, 16 spp) | CPU `18.439 s` vs HIP **`17.450 s`**, **`77.204 dB`** | **`+4,067.84 MiB`** VRAM |
| Scene 7 Advanced (`512²`, 64 spp / 32 spp Eevee) | Cycles **`3.30×` wall / `4.54×` int** (`62.078 dB`); Eevee GL vs VK **`69.904 dB`** | SSS, GPU Subsurf, Motion Blur, Volume, True Disp, Adaptive, Light Tree, GPU OIDN |
| Live Vulkan vs OpenGL HIP viewport | VK **`0.821 ms`** vs GL **`58.402 ms`** (**`71.17×`**), crop PSNR **`100.574 dB`** | Live VK + GPU OIDN: **`2.105 ms`** |
| Resize + GPU OIDN interop stress (5× cycles) | `sizes=[[1920, 966], [1574, 891]]`, **`fd_delta=0`** (`58 → 58`) | **6×** `Will denoise` + `Graphics interop` (`PCI=0000:12:00`), nonzero `1.0000` |

- **Mesa:** all 14 non-GLU Mesa packages remain **`26.3.2-2.fc45^rdnawait.1`** (untouched).
- **Kernel faults:** `[]` (**0** `amdgpu`/`kfd` faults, resets, or timeouts).
- **Git state:** zero commits, tags, or pushes.
