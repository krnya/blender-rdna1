"""Shared helpers for deterministic RX 5700 XT Blender test scenes."""

import argparse
import json
import sys
import time
import bpy


def parse_scene_args():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    else:
        argv = []
    p = argparse.ArgumentParser()
    p.add_argument("--backend", required=True, choices=["cpu", "hip", "eevee_gl", "eevee_vk", "hip_oidn", "hip_oidn_cpu"])
    p.add_argument("--output", required=True)
    p.add_argument("--res", type=int, default=512)
    p.add_argument("--samples", type=int, default=64)
    p.add_argument("--meta", default="")
    p.add_argument("--bvh-layout", choices=["BVH2", "EMBREE"], default=None)
    return p.parse_args(argv)


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    return bpy.context.scene


def set_bsdf_input(bsdf, names, value):
    for name in names:
        if name in bsdf.inputs:
            bsdf.inputs[name].default_value = value
            return name
    return None


def get_eevee_engine_id(scene):
    ids = [item.identifier for item in scene.render.bl_rna.properties["engine"].enum_items]
    for candidate in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
        if candidate in ids:
            return candidate
    raise RuntimeError(f"No Eevee engine found in {ids}")


def configure_backend(scene, backend, samples, res):
    scene.render.resolution_x = res
    scene.render.resolution_y = res
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.color_depth = "8"
    scene.render.use_persistent_data = False
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.0
    scene.view_settings.gamma = 1.0

    info = {
        "requested_backend": backend,
        "blender_version": bpy.app.version_string,
        "blender_binary": bpy.app.binary_path,
        "gpu_backend_cli": None,
        "devices_seen": [],
        "devices_enabled": [],
    }

    if backend in ("cpu", "hip", "hip_oidn", "hip_oidn_cpu"):
        scene.render.engine = "CYCLES"
        scene.cycles.samples = samples
        scene.cycles.use_adaptive_sampling = False
        scene.cycles.seed = 42
        scene.cycles.use_animated_seed = False
        scene.cycles.use_denoising = backend in ("hip_oidn", "hip_oidn_cpu")
        if scene.cycles.use_denoising:
            scene.cycles.denoiser = "OPENIMAGEDENOISE"
            scene.cycles.denoising_use_gpu = backend == "hip_oidn"

        prefs = bpy.context.preferences.addons["cycles"].preferences
        if backend == "cpu":
            prefs.compute_device_type = "NONE"
            if hasattr(prefs, "refresh_devices"):
                prefs.refresh_devices()
            else:
                prefs.get_devices()
            for d in prefs.devices:
                d.use = (d.type == "CPU")
                info["devices_seen"].append({"name": d.name, "type": d.type, "id": d.id, "use": d.use})
                if d.use:
                    info["devices_enabled"].append({"name": d.name, "type": d.type, "id": d.id})
            scene.cycles.device = "CPU"
        else:
            prefs.compute_device_type = "HIP"
            if hasattr(prefs, "refresh_devices"):
                prefs.refresh_devices()
            else:
                prefs.get_devices()
            print(f"[audit] Cycles compute_device_type={prefs.compute_device_type}")
            print(f"[audit] Cycles has_active_device={prefs.has_active_device()}")
            if hasattr(prefs, "use_hiprt"):
                info["use_hiprt"] = bool(prefs.use_hiprt)
                print(f"[audit] Cycles use_hiprt={prefs.use_hiprt}")
            hip_enabled = 0
            non_hip_enabled = 0
            for d in prefs.devices:
                is_hip = (d.type == "HIP")
                d.use = is_hip
                info["devices_seen"].append({"name": d.name, "type": d.type, "id": d.id, "use": d.use})
                if d.use:
                    info["devices_enabled"].append({"name": d.name, "type": d.type, "id": d.id})
                    if is_hip:
                        hip_enabled += 1
                    else:
                        non_hip_enabled += 1
                print(f"[audit] device name={d.name!r} type={d.type!r} id={d.id!r} use={d.use}")
            if hip_enabled < 1:
                raise RuntimeError("STRICT CHECK FAILED: zero HIP devices enumerated/enabled; refusing silent CPU fallback.")
            if non_hip_enabled != 0:
                raise RuntimeError(f"STRICT CHECK FAILED: non-HIP device enabled ({non_hip_enabled}); refusing CPU fallback.")
            scene.cycles.device = "GPU"
        info["cycles_device_mode"] = scene.cycles.device
        info["compute_device_type"] = prefs.compute_device_type
    elif backend in ("eevee_gl", "eevee_vk"):
        engine_id = get_eevee_engine_id(scene)
        scene.render.engine = engine_id
        info["engine_id"] = engine_id
        if hasattr(scene, "eevee"):
            if hasattr(scene.eevee, "taa_render_samples"):
                scene.eevee.taa_render_samples = samples
        try:
            import gpu
            info["gpu_platform_backend"] = gpu.platform.backend_type_get()
            info["gpu_platform_vendor"] = gpu.platform.vendor_get()
            info["gpu_platform_renderer"] = gpu.platform.renderer_get()
            info["gpu_platform_version"] = gpu.platform.version_get()
            print(f"[audit] GPU backend={info['gpu_platform_backend']} vendor={info['gpu_platform_vendor']} renderer={info['gpu_platform_renderer']} version={info['gpu_platform_version']}")
        except Exception as e:
            info["gpu_platform_error"] = str(e)
            print(f"[audit] GPU platform query error: {e}")

    print(f"[audit] config: {json.dumps(info)}")
    return info


def render_and_record(scene, args, info, extra=None):
    if getattr(args, "bvh_layout", None) and scene.render.engine == "CYCLES":
        bpy.context.preferences.view.show_developer_ui = True
        bpy.context.preferences.experimental.use_cycles_debug = True
        scene.cycles.debug_bvh_layout = args.bvh_layout
        info["bvh_layout_requested"] = args.bvh_layout
    scene.render.filepath = args.output
    t0 = time.monotonic()
    bpy.ops.render.render(write_still=True)
    elapsed = time.monotonic() - t0
    info["internal_render_time_s"] = round(elapsed, 4)
    info["output_path"] = args.output
    if extra:
        info.update(extra)
    print(f"[audit] render_done elapsed={elapsed:.4f}s output={args.output}")
    if args.meta:
        with open(args.meta, "w", encoding="utf-8") as f:
            json.dump(info, f, indent=2)
