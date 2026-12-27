# Cycle 3 Acceptance Record

**Status:** **ACCEPTED**  
**Date:** 2026-12-27  
**Delegates:** `codex` / `gpt-6.3-astra` (`reasoningEffort: medium`) for Cycle 3 v1 & v2 (note: v2 hit Codex usage quota right at its final check after completing code edits; small review fixes, rebuild, docs verification, and independent verification run completed directly by the orchestrator without switching providers).  
**Target:** Blender 5.3.1 (`blender-v5.3-release`, `6dba84d904e6`) on AMD Radeon RX 5700 XT (`1002:731f`, `gfx1010`), Fedora 45, kernel `7.3.10-300.fc45.x86_64`, ROCm/HIP `7.2.2`, Mesa `26.3.2-2.fc45^rdnawait.1` (**untouched**).

## Scope & Review Fixes Applied
Added on top of Cycle 1 & Cycle 2 (total `blender/` state: 22 modified tracked files + 1 untracked `intern/cycles/test/device_hip_test.cpp`, zero commits/tags):

- [device_impl.cpp:1060](file:///home/k/Projects/BlenderRX5700xt/blender/intern/cycles/device/hip/device_impl.cpp#L1060): cast `hip_domain`, `hip_bus`, `hip_device_id` to `static_cast<unsigned int>(...)`, eliminating all 3 `-Wformat=` warnings.
- [denoiser.cpp](file:///home/k/Projects/BlenderRX5700xt/blender/intern/cycles/integrator/denoiser.cpp) + [path_trace.cpp:625](file:///home/k/Projects/BlenderRX5700xt/blender/intern/cycles/integrator/path_trace.cpp#L625): moved GPU→CPU OIDN fallback warning out of `get_effective_denoise_params()` (which fired 3×) into `Denoiser::create()` (direct callers) and `PathTrace::set_denoiser_params()` (once per render recreation), verified `warn_count=1`.
- [graphics_interop.cpp:75](file:///home/k/Projects/BlenderRX5700xt/blender/intern/cycles/device/hip/graphics_interop.cpp#L75) *(critical review fix discovered by async stress test)*: standalone RX 5700 XT probe proved ROCm 7.2.2's `hipImportExternalMemory` imports Linux `OPAQUE_FD` **without closing the caller's FD** (unlike CUDA's `cuImportExternalMemory`), leaking 1 DMA-BUF FD per viewport buffer recreation (`59 → 64`, `+5` FDs across 5 cycles). Added `close(fd)` immediately after `hipImportExternalMemory` (and removed redundant error-branch close). Post-fix leak dropped to **`0` FDs** (`58 → 58 → 58 → 58 → 58 → 58`).
- New tests under `/home/k/Projects/BlenderRX5700xt/tests/`:
  - [test_vk_hip_interop_stress.py](file:///home/k/Projects/BlenderRX5700xt/tests/test_vk_hip_interop_stress.py) (rewritten as non-blocking `bpy.app.timers` state machine)
  - [scene6_vram_stress.py](file:///home/k/Projects/BlenderRX5700xt/tests/scenes/scene6_vram_stress.py) (10× float32 4K + 4× byte 4K + 1.31M tris, `+4,063.72 MiB` VRAM delta)
  - [run_rx5700xt_benchmarks.py](file:///home/k/Projects/BlenderRX5700xt/tests/run_rx5700xt_benchmarks.py) (fixed log clobbering, `_hip` gate match, Scene 3 64 spp, full 10-pair + region comparisons, center-crop PSNR, run-scoped word-bounded kernel fault scan, strengthened `api_ui_smoke` verifying actual UI warning labels & `CyclesPreferences.draw_impl(cp, layout, ctx)`, timeline stripping)
- New documentation under `/home/k/Projects/BlenderRX5700xt/docs/`:
  - [RX5700XT_SUPPORT_MATRIX.md](file:///home/k/Projects/BlenderRX5700xt/docs/RX5700XT_SUPPORT_MATRIX.md)
  - [BUILD_AND_TEST.md](file:///home/k/Projects/BlenderRX5700xt/docs/BUILD_AND_TEST.md)

## Independent Verification Results (`/home/k/Projects/BlenderRX5700xt/evidence/cycle3/verify/`)
- **Build (`install cycles_test`):** exit **`0`**, zero warnings across all compiled targets including `graphics_interop.cpp`, `device_impl.cpp`, `denoiser.cpp`, `path_trace.cpp` ([build.log](file:///home/k/Projects/BlenderRX5700xt/evidence/cycle3/verify/build.log)).
- **Benchmark & Acceptance Suite:** exit **`0`**, **`overall_pass: true`**, **29 / 29 gates PASSED** ([benchmark_summary.json](file:///home/k/Projects/BlenderRX5700xt/evidence/cycle3/verify/benchmark_summary.json)).
- **`cycles_test`:** HIP **`4 / 4` PASSED** (33 ms, [cycles_test_hip.log](file:///home/k/Projects/BlenderRX5700xt/evidence/cycle3/verify/cycles_test_hip.log)); full **`253 / 253` PASSED** (510 ms, [cycles_test_full.log](file:///home/k/Projects/BlenderRX5700xt/evidence/cycle3/verify/cycles_test_full.log)).
- **`api_ui_smoke`:** `API_UI_SMOKE_OK` — `_cycles.with_hiprt is False`, `system_info()` capabilities verified, mocked viewport/render denoise & preferences draws emitted exact honest labels ([api_ui_smoke.log](file:///home/k/Projects/BlenderRX5700xt/evidence/cycle3/verify/api_ui_smoke.log)).
- **`oidn_once`:** `warn_count=1`, path tracing on HIP (`31.48%/99%`, `+1,157.81 MiB`), denoising on CPU ([probe_s2_hip_oidn.log](file:///home/k/Projects/BlenderRX5700xt/evidence/cycle3/verify/probe_s2_hip_oidn.log)).
- **All 10 Image Comparisons > 60 dB (`has_nonfinite: false`, `all_zero_b: false`):**
  - `s1_gl_vs_vk`: `76.014 dB` | `s3_gl_vs_vk_512`: `68.216 dB` | `s3_gl_vs_vk_1024`: `71.126 dB`
  - `s2_512`: `65.794 dB` (`4.09×` wall / `5.43×` int) | `s2_1024`: `65.802 dB` (`5.26×` wall / `5.77×` int)
  - `s3_512`: `63.143 dB` (`4.63×` wall / `6.89×` int) | `s3_1024`: `60.638 dB` (`6.91×` wall / `7.95×` int)
  - `s4`: `81.681 dB` (`+2,548.77 MiB`) | `s5`: `67.414 dB` (`curves_hair` localized `53.716 dB`) | `s6`: `77.207 dB` (**`+4,063.72 MiB` VRAM**, peak `4,927,123,456` B)
- **Live Vulkan vs OpenGL HIP Viewport:** Vulkan **`2.466 ms`** vs OpenGL **`54.225 ms`** (**`21.99×` faster**), center-crop PSNR **`103.584 dB`**, PCI match `0000:12:00`, zero `VK_ERROR_` / HIP errors ([viewport_vulkan.log](file:///home/k/Projects/BlenderRX5700xt/evidence/cycle3/verify/viewport_vulkan.log)).
- **5-Cycle Interop FD-Leak Stress:** `baseline_fd=58` → `58, 58, 58, 58, 58` → `final_fd=58` (**`fd_delta_after_warmup=0`**), `interop_log_count=6`, crop mean `0.490`, nonzero `0.9986` ([interop_stress.png](file:///home/k/Projects/BlenderRX5700xt/evidence/cycle3/verify/interop_stress.png), [interop_stress.json](file:///home/k/Projects/BlenderRX5700xt/evidence/cycle3/verify/interop_stress.json)).
- **Mesa & Kernel Health:** all Mesa packages (excluding `mesa-libGLU*`) remain `26.3.2-2.fc45^rdnawait.1`; **0** `amdgpu`/`kfd` faults, resets, or timeouts during verification.
- **Git Discipline:** `HEAD` remains `6dba84d9` (`v5.3.1`), zero commits, tags, or pushes made.
