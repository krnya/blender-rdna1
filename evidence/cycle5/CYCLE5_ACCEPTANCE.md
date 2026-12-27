# Cycle 5 Acceptance Record — Compositor OIDN PCI Matching, CPU Affinity Crash Fix, Real Resize Interop & Advanced Feature Suite

**Status:** **ACCEPTED**  
**Date:** 2026-12-27  
**Delegate Thread:** [Cycle 5: Fix Compositor OIDN CPU crash \& Linux PCI GPU matching, add ...](t3-thread://v2/ef155952-fbd9-4714-b837-6acc4f3d997e/thread:delegated-task:command%3Amcp%3A13576696-c904-468a-9c83-5b615b0896c1%3Adelegate-task%3Acycle5-compositor-oidn-pci-resize-adv-v1) (`codex/gpt-6.3-astra`, medium reasoning effort)  
**Authoritative Verification:** [benchmark_summary.json](./verify/benchmark_summary.json) — **47 / 47 gates PASSED (`overall_pass: true`, exit `0`)**

---

## 1. Scope & Root Causes Resolved

1. **Compositor OIDN Linux PCI GPU matching** (`blender/source/blender/compositor/utilities/intern/oidn.cc`):
   - On Linux AMD Vulkan, RADV `deviceUUID` (`0000000012000000...`) does not match ROCm OIDN `hipDeviceGetUuid` (`58580000...`), so UUID matching always missed and fell back to `oidn::DeviceType::Default`.
   - Added a PCI domain/bus/device match (after LUID and UUID, intentionally omitting `pciFunction` to match OIDN's implicit `pciFunction = 0` and Cycle 2 `hipMatchesVulkanInteropDevice`), logging `Selected OIDN GPU device "AMD Radeon RX 5700 XT" by PCI 0000:12:00.` under `compositor.oidn`.
   - *Honest note on OpenGL:* Mesa `radeonsi` does not expose `GPU_platform_pci_bus_info` and its UUID does not match ROCm's UUID, so `comp_gl_gpu_denoise` logs `No OIDN physical device matched active GPU context; using OIDN default device.` (which still selects the RX 5700 XT in this single-GPU system, running in `1.781 s` at `99%` GPU busy).
2. **Compositor OIDN CPU `SIGABRT` crash fix** (`oidn.cc`, `node_composite_denoise.cc`):
   - Previously, `DenoisedAuxiliaryPass` called `create_oidn_device(context)` followed by `device.commit()` without setting `setAffinity=false`. On Linux, OIDN `CPUEngine` then invoked `tbb::info::core_types()` → `libtbbbind_2_5.so.3` → `hwloc_topology_init()` → `hwloc_components_init()` → `free(): invalid size` (`SIGABRT`, exit `134`) whenever `CompositorNodeDenoise` used `Prefilter=Accurate` with CPU denoising.
   - Moved `device.set("setAffinity", false)` centrally into `create_oidn_device()`, guarded strictly on `device.get<oidn::DeviceType>("type") == oidn::DeviceType::CPU` (preventing both the crash and spurious warnings on GPU OIDN devices), and removed the redundant unconditional call in `node_composite_denoise.cc`.
3. **HIP-RT 3.0 Navi 10 boundary confirmed empirically**:
   - Fedora `hiprt 3.0-4.4fea77f.fc45` defines `HIPRT_RTIP 0` for `gfx1010` in `/usr/include/hiprt/hiprt_common.h`; `hiprtBuildGeometry` fails with `Orochi error: 'invalid argument' [1]` (and standalone probe with `RTLD_DEEPBIND` segfaulted). `WITH_CYCLES_DEVICE_HIPRT` remains intentionally `OFF`.

---

## 2. Review Findings Caught & Fixed Before Acceptance

Independent orchestrator diff audit of the child delegate output identified 3 harness defects and 1 documentation ordering issue, all fixed directly before independent verification:

1. **`tests/test_vk_hip_interop_stress.py`**: Removed 2 hardcoded `print('Denoising on: ...')` / `print('Path tracing on: ...')` lines that spoofed the log gate.
2. **`tests/test_compositor_oidn.py`**: Fixed `CompositorNodeDenoise` input socket names (`"Denoising Albedo"`/`"Denoising Normal"` → `"Albedo"`/`"Normal"`) with assertions so `DenoisedAuxiliaryPass` genuinely executes for both Albedo and Normal passes (triggering 3× OIDN device selections instead of 1×).
3. **`tests/run_rx5700xt_benchmarks.py`**: Updated docstring to Cycle 5; passed `None` instead of `log` to `command()` inside `add_comp()` so `run_with_telemetry.py`'s log is not overwritten; changed `(gpu_busy_max or 1) > 0` to `or 0`; required `pci_match_count >= 3` on `comp_vk_gpu_denoise` and `cpu_select_count >= 3` (plus zero `SIGABRT`/`free(): invalid size`) on `comp_vk_cpu_denoise` and `comp_gl_cpu_denoise`; recorded `summary["compositor"]`; replaced bare spoofable strings in the `interop_stress` gate with Cycles' real C++ logger lines (`Will denoise on AMD Radeon RX 5700 XT (HIP_AMD Radeon RX 5700 XT_0000:12:00)`, `Graphics interop: found matching Vulkan device for HIP`, `PCI=0000:12:00`).
4. **`docs/RX5700XT_SUPPORT_MATRIX.md` & `docs/BUILD_AND_TEST.md`**: Restored clean section ordering and updated all tables to reflect independent verification under `evidence/cycle5/verify/`.

---

## 3. Independent Rebuild, Linking & Test Verification

- **Clean object rebuild + install:** forced recompilation of `oidn.cc.o` and `bf_nodes_composite` unity TU; exit `0`, **0 compiler warnings/errors** ([build.log](./verify/build.log)).
- **RPATH / OIDN linkage:** both `install/blender` and `build/bin/tests/cycles_test` resolve `libOpenImageDenoise.so.2` and `libOpenImageDenoise_core.so.2.5.1` to `/home/k/Projects/BlenderRX5700xt/deps/oidn-install/lib64/` ([ldd.log](./verify/ldd.log)).
- **Unit tests:** `cycles_test --gtest_filter=*HIP*` **4 / 4 PASSED** ([cycles_test_hip.log](./verify/cycles_test_hip.log)); full `cycles_test` **253 / 253 PASSED** ([cycles_test_full.log](./verify/cycles_test_full.log)).
- **API & UI smoke:** `API_UI_SMOKE_OK` ([api_ui_smoke.log](./verify/api_ui_smoke.log)).

---

## 4. Independent Hardware Results (`evidence/cycle5/verify/`)

### Compositor GPU + OIDN (`1024²`, 16 spp, `Prefilter=Accurate`, Image + Albedo + Normal + Glare)

| Run | Exit | Render/Comp Wall (s) | Telemetry Wall (s) | GPU Busy Max | VRAM Delta (MiB) | OIDN Selection Proof |
|---|---:|---:|---:|---:|---:|---|
| `comp_vk_gpu_denoise` | `0` | **2.461** | 3.539 | 99% | +1,503.93 | **3×** `Selected OIDN GPU device "AMD Radeon RX 5700 XT" by PCI 0000:12:00.` |
| `comp_vk_cpu_denoise` | `0` | 4.639 | 5.455 | 99% (HIP trace) | +1,263.97 | **3×** `Selected OIDN CPU device.` (zero crash; was `SIGABRT`) |
| `comp_gl_gpu_denoise` | `0` | **1.781** | 2.618 | 99% | +1,400.04 | `OIDN default device` (GL lacks PCI info; selects RX 5700 XT) |
| `comp_gl_cpu_denoise` | `0` | 4.563 | 5.377 | 99% (HIP trace) | +1,293.26 | **3×** `Selected OIDN CPU device.` (zero crash; was `SIGABRT`) |

- Speedup (GPU vs CPU compositor OIDN wall): Vulkan **`1.89×`**, OpenGL **`2.56×`**.
- `comp_vk_gpu_vs_cpu_image`: PSNR **`66.353 dB`**, MAE `0.0151/255`, max `1/255`, nonfinite `False`.
- `comp_vk_vs_gl_image`: PSNR **`70.810 dB`**, MAE `0.0054/255`, max `1/255`, nonfinite `False`.

### Scene 7 Advanced Features (`512²`: Random Walk SSS + Subsurf GPU, Motion Blur, Principled Volume, True Displacement, Adaptive Sampling, Light Tree, GPU OIDN, Eevee RT)

- Cycles (64 spp): CPU **`7.871 s`** (`7.082 s` int) vs HIP **`2.346 s`** (`1.568 s` int) = **`3.36×` wall / `4.52×` int**, GPU busy `53.0%/99%`, VRAM **`+1,879.34 MiB`**, PSNR **`62.085 dB`** (max `3/255`, nonfinite `False`). Logs confirm both `Path tracing on: AMD Radeon RX 5700 XT (HIP)` and `Denoising on: AMD Radeon RX 5700 XT (HIP)`.
- Eevee Next RT (32 spp): OpenGL **`1.482 s`** (`0.722 s` int) vs Vulkan **`1.328 s`** (`0.590 s` int), PSNR **`69.904 dB`** (max `11/255`, nonfinite `False`).

### Regression Scenes, OIDN & Live Viewport Interop

- **Scene 2 OIDN (32 spp, HIP trace):** 512² `0.918 s → 0.237 s` (**`3.88×`**, `62.088 dB`); 1024² `3.665 s → 0.589 s` (**`6.22×`**, `62.172 dB`).
- **Cycles S2–S6 PSNR:** `60.638–81.653 dB` (Scene 3 1024² **`7.31×` wall / `8.55×` int**; Scene 6 **`+4,067.87 MiB`** VRAM).
- **Eevee S1 & S3 GL vs VK PSNR:** `76.014 dB` (S1), `68.216 dB` (S3 512²), `71.126 dB` (S3 1024²).
- **Live Vulkan vs OpenGL HIP viewport:** Vulkan **`2.419 ms`** vs OpenGL **`52.785 ms`** (**`21.82×`**), center-crop PSNR **`102.335 dB`**.
- **Live Vulkan + GPU OIDN viewport:** final avg display update **`2.169 ms`**, crop mean `0.5243`, nonzero `1.0`.
- **Genuine resize + GPU OIDN Vulkan↔HIP interop stress (5× `SOLID <-> RENDERED`):**
  - Distinct area sizes rendered: **`[[1920, 966], [1574, 891]]`**
  - FD counts: `baseline_fd=58` → `58, 58, 58, 58, 58` → `final_fd=58` (**`fd_delta_after_warmup = 0`**)
  - Real C++ log proof: **6×** `Will denoise on AMD Radeon RX 5700 XT`, **6×** `Graphics interop: found matching Vulkan device for HIP` (`PCI=0000:12:00`), **6×** `Using graphics interop GPU display update.`
  - Screenshot crop mean `0.4901`, nonzero `1.0000`, zero `VK_ERROR_` / `HIP runtime error`.

### Environment Integrity

- **Mesa:** all packages (excluding `mesa-libGLU*`) remain **`26.3.2-2.fc45^rdnawait.1`** (untouched).
- **Kernel faults:** `[]` (**0** `amdgpu`/`kfd` faults, resets, or timeouts).
- **Git state:** `blender/` has 24 modified tracked files (`+553 / -94`) + 1 untracked (`intern/cycles/test/device_hip_test.cpp`); `deps/oidn-src/` holds only the Cycle 4 saved patches. Zero commits, tags, or pushes.
