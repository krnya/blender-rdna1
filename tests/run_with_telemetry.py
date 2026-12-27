#!/usr/bin/env python3
"""Run a command while collecting RX 5700 XT sysfs/rocm-smi telemetry, or compare two images."""

import argparse
import json
import math
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

GPU_BUSY_PATH = Path("/sys/class/drm/card1/device/gpu_busy_percent")
VRAM_USED_PATH = Path("/sys/class/drm/card1/device/mem_info_vram_used")
VRAM_TOTAL_PATH = Path("/sys/class/drm/card1/device/mem_info_vram_total")


def read_int(path: Path):
    try:
        return int(path.read_text().strip())
    except Exception:
        return None


def run_with_telemetry(args):
    cmd = args.cmd
    if cmd and cmd[0] == "--":
        cmd = cmd[1:]
    if not cmd:
        print("ERROR: no command supplied", file=sys.stderr)
        return 2

    env = os.environ.copy()
    env_overrides = {}
    for item in args.env or []:
        k, v = item.split("=", 1)
        env[k] = v
        env_overrides[k] = v

    log_path = Path(args.log)
    json_path = Path(args.json)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.parent.mkdir(parents=True, exist_ok=True)

    vram_total = read_int(VRAM_TOTAL_PATH)
    vram_baseline = read_int(VRAM_USED_PATH)
    busy_samples = []
    vram_samples = []
    rocm_smi_samples = []
    stop_event = threading.Event()

    def sysfs_sampler():
        while not stop_event.is_set():
            t = time.monotonic()
            b = read_int(GPU_BUSY_PATH)
            v = read_int(VRAM_USED_PATH)
            if b is not None:
                busy_samples.append((t, b))
            if v is not None:
                vram_samples.append((t, v))
            stop_event.wait(args.interval)

    def smi_sampler():
        while not stop_event.is_set():
            try:
                p = subprocess.run(
                    ["rocm-smi", "--showuse", "--showmemuse", "--showtemp", "--showpower", "--json"],
                    capture_output=True,
                    text=True,
                    timeout=2.0,
                )
                if p.returncode == 0 and p.stdout.strip():
                    rocm_smi_samples.append({"ts": time.monotonic(), "data": json.loads(p.stdout)})
            except Exception:
                pass
            stop_event.wait(0.5)

    t_sysfs = threading.Thread(target=sysfs_sampler, daemon=True)
    t_smi = threading.Thread(target=smi_sampler, daemon=True)

    t0 = time.monotonic()
    t_sysfs.start()
    t_smi.start()

    with open(log_path, "w", encoding="utf-8", errors="replace") as lf:
        lf.write(f"=== CMD: {' '.join(cmd)} ===\n")
        lf.write(f"=== ENV OVERRIDES: {json.dumps(env_overrides)} ===\n")
        lf.flush()
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            env=env,
            text=True,
            errors="replace",
            bufsize=1,
        )
        assert proc.stdout is not None
        for line in proc.stdout:
            lf.write(line)
            if args.echo:
                sys.stdout.write(line)
        exit_code = proc.wait()

    t1 = time.monotonic()
    stop_event.set()
    t_sysfs.join(timeout=2.0)
    t_smi.join(timeout=2.0)

    busy_vals = [b for _, b in busy_samples]
    vram_vals = [v for _, v in vram_samples]
    vram_peak = max(vram_vals) if vram_vals else None
    vram_delta = (vram_peak - vram_baseline) if (vram_peak is not None and vram_baseline is not None) else None

    summary = {
        "cmd": cmd,
        "env_overrides": env_overrides,
        "exit_code": exit_code,
        "wall_time_s": round(t1 - t0, 4),
        "samples_count": len(busy_vals),
        "gpu_busy_percent": {
            "min": min(busy_vals) if busy_vals else None,
            "mean": round(sum(busy_vals) / len(busy_vals), 2) if busy_vals else None,
            "max": max(busy_vals) if busy_vals else None,
            "samples_gt_0": sum(1 for x in busy_vals if x > 0),
            "samples_ge_20": sum(1 for x in busy_vals if x >= 20),
            "timeline": [[round(t - t0, 3), b] for t, b in busy_samples],
        },
        "vram_bytes": {
            "total": vram_total,
            "baseline": vram_baseline,
            "peak": vram_peak,
            "delta_peak_minus_baseline": vram_delta,
            "delta_mib": round(vram_delta / (1024.0 * 1024.0), 2) if vram_delta is not None else None,
        },
        "rocm_smi_sample_count": len(rocm_smi_samples),
        "log_path": str(log_path),
    }
    json_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(
        f"[telemetry] exit={exit_code} wall={summary['wall_time_s']:.2f}s "
        f"gpu_busy(mean/max)={summary['gpu_busy_percent']['mean']}/{summary['gpu_busy_percent']['max']}% "
        f"vram_delta={summary['vram_bytes']['delta_mib']} MiB -> {json_path}"
    )
    return exit_code


def compute_metrics(arr_a, arr_b):
    import numpy as np

    diff = arr_a - arr_b
    abs_diff = np.abs(diff)
    has_nonfinite = bool((~np.isfinite(arr_a)).any() or (~np.isfinite(arr_b)).any())
    mae = float(np.mean(abs_diff))
    mse = float(np.mean(diff * diff))
    rmse = math.sqrt(mse)
    max_abs = float(np.max(abs_diff))
    psnr = float("inf") if mse == 0.0 else float(20.0 * math.log10(1.0 / rmse))
    frac_gt_2 = float(np.mean(np.max(abs_diff, axis=-1) > (2.0 / 255.0)))
    frac_gt_8 = float(np.mean(np.max(abs_diff, axis=-1) > (8.0 / 255.0)))
    return {
        "has_nonfinite": has_nonfinite,
        "mean_rgb_a": [round(float(x), 5) for x in arr_a[..., :3].mean(axis=(0, 1))],
        "mean_rgb_b": [round(float(x), 5) for x in arr_b[..., :3].mean(axis=(0, 1))],
        "all_zero_b": bool(np.all(arr_b[..., :3] == 0.0)),
        "mae_0_1": round(mae, 6),
        "rmse_0_1": round(rmse, 6),
        "mae_0_255": round(mae * 255.0, 4),
        "rmse_0_255": round(rmse * 255.0, 4),
        "max_abs_0_255": round(max_abs * 255.0, 4),
        "psnr_db": round(psnr, 3) if math.isfinite(psnr) else "inf",
        "frac_pixels_diff_gt_2_255": round(frac_gt_2, 6),
        "frac_pixels_diff_gt_8_255": round(frac_gt_8, 6),
    }


def compare_images(args):
    import numpy as np
    from PIL import Image

    img_a = Image.open(args.compare[0]).convert("RGBA")
    img_b = Image.open(args.compare[1]).convert("RGBA")
    if img_a.size != img_b.size:
        raise ValueError(f"Image size mismatch: {img_a.size} vs {img_b.size}")
    arr_a = np.asarray(img_a, dtype=np.float32) / 255.0
    arr_b = np.asarray(img_b, dtype=np.float32) / 255.0

    result = {
        "ref": args.compare[0],
        "test": args.compare[1],
        "size": list(img_a.size),
        "overall": compute_metrics(arr_a, arr_b),
    }

    if args.regions:
        regions = json.loads(Path(args.regions).read_text(encoding="utf-8"))
        w, h = img_a.size
        reg_out = {}
        for name, box in regions.items():
            x0, y0, x1, y1 = int(box[0] * w), int(box[1] * h), int(box[2] * w), int(box[3] * h)
            reg_out[name] = compute_metrics(arr_a[y0:y1, x0:x1], arr_b[y0:y1, x0:x1])
        result["regions"] = reg_out

    if args.diff_img:
        diff_vis = np.clip(np.abs(arr_a[..., :3] - arr_b[..., :3]) * 8.0 * 255.0, 0, 255).astype(np.uint8)
        Image.fromarray(diff_vis, mode="RGB").save(args.diff_img)

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    ov = result["overall"]
    print(
        f"[compare] {Path(args.compare[0]).name} vs {Path(args.compare[1]).name}: "
        f"MAE={ov['mae_0_255']}/255 RMSE={ov['rmse_0_255']}/255 "
        f"PSNR={ov['psnr_db']}dB max={ov['max_abs_0_255']}/255 zero_b={ov['all_zero_b']}"
    )
    return 0


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="mode", required=True)

    pr = sub.add_parser("run")
    pr.add_argument("--log", required=True)
    pr.add_argument("--json", required=True)
    pr.add_argument("--interval", type=float, default=0.1)
    pr.add_argument("--env", action="append", default=[])
    pr.add_argument("--echo", action="store_true")
    pr.add_argument("cmd", nargs=argparse.REMAINDER)

    pc = sub.add_parser("compare")
    pc.add_argument("--compare", nargs=2, required=True)
    pc.add_argument("--out", required=True)
    pc.add_argument("--regions")
    pc.add_argument("--diff-img")

    args = p.parse_args()
    if args.mode == "run":
        sys.exit(run_with_telemetry(args))
    elif args.mode == "compare":
        sys.exit(compare_images(args))


if __name__ == "__main__":
    main()
