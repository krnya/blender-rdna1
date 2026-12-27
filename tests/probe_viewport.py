"""Viewport & GPU backend probe for OpenGL and Vulkan on RX 5700 XT."""

import argparse
import json
import sys
import time
import bpy


def parse_args():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    else:
        argv = []
    p = argparse.ArgumentParser()
    p.add_argument("--mode", choices=["offscreen", "window"], required=True)
    p.add_argument("--expected-backend", choices=["OPENGL", "VULKAN"], required=True)
    p.add_argument("--output", default="")
    p.add_argument("--meta", required=True)
    return p.parse_args(argv)


def collect_gpu_info():
    import gpu
    info = {
        "blender_version": bpy.app.version_string,
        "blender_binary": bpy.app.binary_path,
        "background": bpy.app.background,
        "backend_type": gpu.platform.backend_type_get(),
        "vendor": gpu.platform.vendor_get(),
        "renderer": gpu.platform.renderer_get(),
        "version": gpu.platform.version_get(),
        "device_type": gpu.platform.device_type_get() if hasattr(gpu.platform, "device_type_get") else None,
        "capabilities": {},
    }
    for cap in (
        "max_texture_size_get",
        "max_texture_layers_get",
        "max_textures_get",
        "max_textures_frag_get",
        "max_work_group_count_get",
        "max_work_group_size_get",
        "max_images_get",
        "max_uniforms_frag_get",
        "compute_shader_support_get",
        "shader_image_load_store_support_get",
        "hdr_support_get",
        "mem_stats_support_get",
        "memory_usage_get",
    ):
        fn = getattr(gpu.capabilities, cap, None)
        if fn is None:
            continue
        try:
            if cap == "max_work_group_count_get":
                info["capabilities"][cap] = [fn(0), fn(1), fn(2)]
            elif cap == "max_work_group_size_get":
                info["capabilities"][cap] = [fn(0), fn(1), fn(2)]
            else:
                info["capabilities"][cap] = fn()
        except Exception as e:
            info["capabilities"][cap] = f"ERR: {e}"
    return info


def main():
    args = parse_args()
    if args.mode == "offscreen":
        import gpu
        if hasattr(gpu, "init") and bpy.app.background:
            gpu.init()
        info = collect_gpu_info()
        info["mode"] = "offscreen"
        # Try rendering a minimal offscreen draw call using GPUOffScreen + built-in shader
        try:
            import gpu
            from gpu_extras.batch import batch_for_shader
            t0 = time.monotonic()
            offscreen = gpu.types.GPUOffScreen(256, 256)
            with offscreen.bind():
                fb = gpu.state.active_framebuffer_get()
                fb.clear(color=(0.1, 0.2, 0.3, 1.0))
                shader = gpu.shader.from_builtin("UNIFORM_COLOR")
                batch = batch_for_shader(shader, "TRIS", {"pos": [(-0.5, -0.5), (0.5, -0.5), (0.0, 0.5)]})
                shader.bind()
                shader.uniform_float("color", (0.9, 0.3, 0.1, 1.0))
                batch.draw(shader)
                buf = fb.read_color(0, 0, 256, 256, 4, 0, "UBYTE")
            gpu.finish() if hasattr(gpu, "finish") else None
            offscreen.free()
            # Sample center pixel and corner pixel
            center = list(buf[128][128])
            corner = list(buf[0][0])
            info["offscreen_draw"] = {
                "ok": True,
                "elapsed_s": round(time.monotonic() - t0, 4),
                "center_rgba": center,
                "corner_rgba": corner,
            }
        except Exception as e:
            info["offscreen_draw"] = {"ok": False, "error": repr(e)}

        with open(args.meta, "w", encoding="utf-8") as f:
            json.dump(info, f, indent=2)
        print(f"[viewport-probe] {json.dumps(info)}")
        if info["backend_type"] != args.expected_backend:
            sys.exit(2)
        if not info["offscreen_draw"]["ok"]:
            sys.exit(3)
        return

    # Windowed mode: wait briefly for UI/swapchain initialization, render viewport via opengl(), save info, quit.
    def run_window_test():
        info = collect_gpu_info()
        info["mode"] = "window"
        try:
            scene = bpy.context.scene
            scene.render.resolution_x = 512
            scene.render.resolution_y = 512
            scene.render.resolution_percentage = 100
            scene.render.image_settings.file_format = "PNG"
            scene.render.image_settings.color_mode = "RGBA"
            scene.render.filepath = args.output
            t0 = time.monotonic()
            # Find a VIEW_3D area for context override
            win = bpy.context.window_manager.windows[0]
            screen = win.screen
            area = next((a for a in screen.areas if a.type == "VIEW_3D"), None)
            region = next((r for r in area.regions if r.type == "WINDOW"), None) if area else None
            if area and region:
                with bpy.context.temp_override(window=win, screen=screen, area=area, region=region):
                    bpy.ops.render.opengl(write_still=True, view_context=True)
            else:
                bpy.ops.render.opengl(write_still=True)
            info["viewport_render"] = {
                "ok": True,
                "elapsed_s": round(time.monotonic() - t0, 4),
                "output": args.output,
            }
        except Exception as e:
            info["viewport_render"] = {"ok": False, "error": repr(e)}

        with open(args.meta, "w", encoding="utf-8") as f:
            json.dump(info, f, indent=2)
        print(f"[viewport-probe] {json.dumps(info)}")
        ok = (info["backend_type"] == args.expected_backend) and info["viewport_render"]["ok"]
        bpy.ops.wm.quit_blender()
        if not ok:
            sys.exit(2)
        return None

    bpy.app.timers.register(run_window_test, first_interval=2.0)


if __name__ == "__main__":
    main()
