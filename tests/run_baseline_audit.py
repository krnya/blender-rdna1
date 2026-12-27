#!/usr/bin/env python3
"""Master runner for the unmodified Blender 5.3.1 RX 5700 XT baseline audit."""

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path("/home/k/Projects/BlenderRX5700xt")
BLENDER = ROOT / "install" / "blender"
TELEMETRY = ROOT / "tests" / "run_with_telemetry.py"
SCENES_DIR = ROOT / "tests" / "scenes"
LOGS = ROOT / "evidence" / "audit" / "logs"
RENDERS = ROOT / "evidence" / "audit" / "renders"


def run_scene(label, scene_file, backend, samples, gpu_backend=None, res=512, extra_blender=None, env_list=None, timeout=600):
    out_png = RENDERS / f"{label}.png"
    meta_json = LOGS / f"{label}.meta.json"
    log_file = LOGS / f"{label}.log"
    telem_json = LOGS / f"{label}.telemetry.json"

    cmd = [
        sys.executable, str(TELEMETRY), "run",
        "--log", str(log_file),
        "--json", str(telem_json),
        "--interval", "0.1",
    ]
    for e in (env_list or []):
        cmd.extend(["--env", e])
    cmd.append("--")
    cmd.append(str(BLENDER))
    cmd.extend(["--background", "--factory-startup"])
    if gpu_backend:
        cmd.extend(["--gpu-backend", gpu_backend])
    if extra_blender:
        cmd.extend(extra_blender)
    cmd.extend([
        "--python-exit-code", "1",
        "--python", str(SCENES_DIR / scene_file),
        "--",
        "--backend", backend,
        "--output", str(out_png),
        "--res", str(res),
        "--samples", str(samples),
        "--meta", str(meta_json),
    ])

    print(f"\n=== Running {label} ===")
    try:
        p = subprocess.run(cmd, timeout=timeout)
        rc = p.returncode
    except subprocess.TimeoutExpired:
        print(f"TIMEOUT running {label} after {timeout}s")
        rc = -9

    entry = {
        "label": label,
        "scene": scene_file,
        "backend": backend,
        "gpu_backend": gpu_backend,
        "samples": samples,
        "res": res,
        "exit_code": rc,
        "output_png": str(out_png),
        "log": str(log_file),
        "telemetry": str(telem_json),
        "meta": str(meta_json),
    }
    if telem_json.exists():
        entry["telemetry_data"] = json.loads(telem_json.read_text(encoding="utf-8"))
        # Strip bulky timeline from consolidated summary
        if "gpu_busy_percent" in entry["telemetry_data"]:
            entry["telemetry_data"]["gpu_busy_percent"].pop("timeline", None)
    if meta_json.exists():
        entry["meta_data"] = json.loads(meta_json.read_text(encoding="utf-8"))
    return entry


def compare_pair(label, ref_label, test_label, regions=None, diff_img=None):
    ref_png = RENDERS / f"{ref_label}.png"
    test_png = RENDERS / f"{test_label}.png"
    if not (ref_png.exists() and test_png.exists()):
        print(f"[skip compare {label}] missing PNG(s)")
        return None
    out_json = LOGS / f"cmp_{label}.json"
    cmd = [
        sys.executable, str(TELEMETRY), "compare",
        "--compare", str(ref_png), str(test_png),
        "--out", str(out_json),
    ]
    if regions and Path(regions).exists():
        cmd.extend(["--regions", str(regions)])
    if diff_img:
        cmd.extend(["--diff-img", str(diff_img)])
    p = subprocess.run(cmd)
    if p.returncode == 0 and out_json.exists():
        return json.loads(out_json.read_text(encoding="utf-8"))
    return None


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--display-env", action="append", default=["WAYLAND_DISPLAY=wayland-1", "XDG_RUNTIME_DIR=/run/user/1000"])
    args = p.parse_args()

    LOGS.mkdir(parents=True, exist_ok=True)
    RENDERS.mkdir(parents=True, exist_ok=True)

    runs = []
    # Scene 1: Minimal Eevee (GL, VK) + Cycles CPU sanity
    runs.append(run_scene("s1_eevee_gl", "scene1_minimal_eevee.py", "eevee_gl", 32, gpu_backend="opengl", extra_blender=["--debug-gpu"], env_list=args.display_env))
    runs.append(run_scene("s1_eevee_vk", "scene1_minimal_eevee.py", "eevee_vk", 32, gpu_backend="vulkan", extra_blender=["--debug-gpu"], env_list=args.display_env))
    runs.append(run_scene("s1_cycles_cpu", "scene1_minimal_eevee.py", "cpu", 32, extra_blender=["--debug-cycles", "--log-level", "3"]))

    # Scene 2: Minimal Cycles (CPU vs HIP)
    runs.append(run_scene("s2_cycles_cpu", "scene2_minimal_cycles.py", "cpu", 64, extra_blender=["--debug-cycles", "--log-level", "3"]))
    runs.append(run_scene("s2_cycles_hip", "scene2_minimal_cycles.py", "hip", 64, extra_blender=["--debug-cycles", "--log-level", "3"]))

    # Scene 3: Shader-heavy (Cycles CPU vs HIP + Eevee GL vs VK)
    runs.append(run_scene("s3_cycles_cpu", "scene3_shader_heavy.py", "cpu", 64, extra_blender=["--debug-cycles", "--log-level", "3"]))
    runs.append(run_scene("s3_cycles_hip", "scene3_shader_heavy.py", "hip", 64, extra_blender=["--debug-cycles", "--log-level", "3"]))
    runs.append(run_scene("s3_eevee_gl", "scene3_shader_heavy.py", "eevee_gl", 32, gpu_backend="opengl", extra_blender=["--debug-gpu"], env_list=args.display_env))
    runs.append(run_scene("s3_eevee_vk", "scene3_shader_heavy.py", "eevee_vk", 32, gpu_backend="vulkan", extra_blender=["--debug-gpu"], env_list=args.display_env))

    # Scene 4: Texture & geometry memory-pressure (Cycles CPU vs HIP)
    runs.append(run_scene("s4_cycles_cpu", "scene4_memory_pressure.py", "cpu", 32, extra_blender=["--debug-cycles", "--log-level", "3"], timeout=900))
    runs.append(run_scene("s4_cycles_hip", "scene4_memory_pressure.py", "hip", 32, extra_blender=["--debug-cycles", "--log-level", "3"], timeout=900))

    # Scene 5: Deterministic correctness suite (Cycles CPU vs HIP)
    runs.append(run_scene("s5_cycles_cpu", "scene5_correctness_suite.py", "cpu", 128, extra_blender=["--debug-cycles", "--log-level", "3"], timeout=900))
    runs.append(run_scene("s5_cycles_hip", "scene5_correctness_suite.py", "hip", 128, extra_blender=["--debug-cycles", "--log-level", "3"], timeout=900))

    # Unsupported feature probe: Cycles HIP + OIDN GPU denoising
    runs.append(run_scene("probe_s2_hip_oidn", "scene2_minimal_cycles.py", "hip_oidn", 16, extra_blender=["--debug-cycles", "--log-level", "3"]))

    comparisons = {}
    comparisons["s1_gl_vs_vk"] = compare_pair("s1_gl_vs_vk", "s1_eevee_gl", "s1_eevee_vk", diff_img=RENDERS / "diff_s1_gl_vs_vk_8x.png")
    comparisons["s1_cpu_vs_gl"] = compare_pair("s1_cpu_vs_gl", "s1_cycles_cpu", "s1_eevee_gl")
    comparisons["s1_cpu_vs_vk"] = compare_pair("s1_cpu_vs_vk", "s1_cycles_cpu", "s1_eevee_vk")
    comparisons["s2_cpu_vs_hip"] = compare_pair("s2_cpu_vs_hip", "s2_cycles_cpu", "s2_cycles_hip", diff_img=RENDERS / "diff_s2_cpu_vs_hip_8x.png")
    comparisons["s3_cpu_vs_hip"] = compare_pair("s3_cpu_vs_hip", "s3_cycles_cpu", "s3_cycles_hip", diff_img=RENDERS / "diff_s3_cpu_vs_hip_8x.png")
    comparisons["s3_gl_vs_vk"] = compare_pair("s3_gl_vs_vk", "s3_eevee_gl", "s3_eevee_vk", diff_img=RENDERS / "diff_s3_gl_vs_vk_8x.png")
    comparisons["s4_cpu_vs_hip"] = compare_pair("s4_cpu_vs_hip", "s4_cycles_cpu", "s4_cycles_hip", diff_img=RENDERS / "diff_s4_cpu_vs_hip_8x.png")
    comparisons["s5_cpu_vs_hip"] = compare_pair(
        "s5_cpu_vs_hip", "s5_cycles_cpu", "s5_cycles_hip",
        regions=RENDERS / "s5_cycles_cpu.regions.json",
        diff_img=RENDERS / "diff_s5_cpu_vs_hip_8x.png",
    )

    summary = {"runs": runs, "comparisons": comparisons}
    summary_path = ROOT / "evidence" / "audit" / "results_summary.json"
    summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"\n=== AUDIT SUITE COMPLETE -> {summary_path} ===")


if __name__ == "__main__":
    main()
