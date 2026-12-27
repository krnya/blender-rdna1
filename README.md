# Blender 5.3.1 — AMD Radeon RX 5700 XT (RDNA1 / `gfx1010`) on Linux

Source-level support, reproducible builds, portable patch bundles, and hardware-verified benchmarks restoring and extending **AMD Radeon RX 5700 XT (Navi 10, `gfx1010`)** support in **Blender 5.3.1** on Linux — with zero `HSA_OVERRIDE_GFX_VERSION`, zero fake whitelists, zero silent CPU fallbacks, and zero modifications to system Mesa packages.

- **Latest verification:** [benchmark_summary.json](evidence/cycle6/verify/benchmark_summary.json) — **51 / 51 gates PASSED (`overall_pass: true`, exit `0`)**
- **Target workstation:** RX 5700 XT (`1002:731f`, rev `c1`, PCI `0000:12:00.0`, 8 GiB VRAM), Ryzen 5 5500, 15 GiB RAM, Fedora 45 (Wayland), kernel `7.3.10-300.fc45.x86_64`, ROCm/HIP `7.2.2`, patched Mesa `26.3.2-2.fc45^rdnawait.1` (**untouched**).

## Quickstart

Launch the locally built, RX 5700 XT–verified Blender binary with zero-copy Vulkan↔HIP interop (or pick **Blender 5.3.1 (RX 5700 XT / Vulkan)** from your application menu via `~/.local/share/applications/blender-rdna1.desktop`, which also includes a right-click **Launch with OpenGL** action):

```bash
/home/k/Projects/BlenderRX5700xt/install/blender --gpu-backend vulkan
```

## Repository Contents

This repository ships the portable patches, documentation, test harness, and verified benchmark summaries rather than vendored upstream source trees or build artifacts (`blender/` at `v5.3.1`, `deps/oidn-src/` at `v2.5.1`, `build/`, and `install/` are excluded via `.gitignore`). To reproduce the full build from upstream checkouts, follow [Build & Test Guide](docs/BUILD_AND_TEST.md) with the diffs in [patches/](patches/).

Run the full 51-gate automated hardware validation and benchmark suite:

```bash
WAYLAND_DISPLAY=wayland-1 XDG_RUNTIME_DIR=/run/user/1000 \
  python3 /home/k/Projects/BlenderRX5700xt/tests/run_rx5700xt_benchmarks.py \
  --out-dir /home/k/Projects/BlenderRX5700xt/evidence/cycle6/verify
```

## Verified Highlights (Cycle 6)

| Workload | Result |
|---|---|
| Cycles HIP `gfx1010` (Scene 3, 1024² / 64 spp) | **`7.37×` wall / `8.58×` internal** speedup vs CPU (`60.638 dB` PSNR) |
| Cycles GPU OIDN 2.5.1 (Scene 2, 1024² / 32 spp) | **`5.78×`** denoising speedup vs CPU OIDN (`62.164 dB`, max `1/255`) |
| Standalone `oidnTest --device hip` | **20 / 20 test cases, 2,633 assertions PASSED** |
| Compositor GPU + OIDN (`1024²`, Accurate + Glare) | Vulkan **`1.97×`** / OpenGL **`2.66×`**, **`3/3` PCI `0000:12:00` match on BOTH**, zero CPU `SIGABRT` |
| Cycles `COMBINED` Bake (`512²`, 32 spp) | **`4.17×`** speedup vs CPU (`97.197 dB` PSNR) |
| Scene 5 CPU-BVH2 vs HIP-BVH2 (`512²`, 128 spp) | Overall **`77.326 dB`**, `curves_hair` **`67.592 dB`** (max `4/255`) |
| Zero-copy Vulkan↔HIP viewport interop | **`0.821 ms`** vs OpenGL `58.402 ms` (**`71.17×`**), crop PSNR **`100.574 dB`**, live GPU OIDN **`2.105 ms`** |
| Resize + GPU OIDN interop stress (5× cycles) | `1920×966 ↔ 1574×891`, **`fd_delta = 0`** (`58 → 58`), **0** `VK_ERROR_*` / kernel faults |
| Unit tests | `cycles_test` **253/253** (`4/4` HIP) · `blender_test` GPU/VK **55 passed, 1 expected skip** |

## Documentation & Deliverables

- [Support Matrix](docs/RX5700XT_SUPPORT_MATRIX.md) — complete feature matrix, exact timings, and honest limitations (HIP-RT disabled on RDNA1, no Cycles Vulkan/OpenCL compute backend, project-local OIDN required).
- [Build & Test Guide](docs/BUILD_AND_TEST.md) — reproducible OIDN + Blender build, CMake flags, `ldd` checks, and test commands.
- [Portable Patches](patches/):
  - [blender_v5.3.1_rx5700xt.diff](patches/blender_v5.3.1_rx5700xt.diff) (`28 files changed, 793 insertions(+), 95 deletions(-)`)
  - [oidn_v2.5.1_gfx1010.diff](patches/oidn_v2.5.1_gfx1010.diff)
  - [ck_gfx1010.diff](patches/ck_gfx1010.diff)
- Acceptance records: [Baseline Audit](evidence/audit/BASELINE_AUDIT.md) · [Cycle 1](evidence/cycle1/CYCLE1_ACCEPTANCE.md) · [Cycle 2](evidence/cycle2/CYCLE2_ACCEPTANCE.md) · [Cycle 3](evidence/cycle3/CYCLE3_ACCEPTANCE.md) · [Cycle 4](evidence/cycle4/CYCLE4_ACCEPTANCE.md) · [Cycle 5](evidence/cycle5/CYCLE5_ACCEPTANCE.md) · [Cycle 6](evidence/cycle6/CYCLE6_ACCEPTANCE.md)
