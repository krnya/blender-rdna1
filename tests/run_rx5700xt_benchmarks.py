#!/usr/bin/env python3
"""Reproducible Cycle 6 RX 5700 XT benchmark and acceptance-gate runner."""
import argparse, json, os, re, subprocess, sys, math
from pathlib import Path
ROOT=Path('/home/k/Projects/BlenderRX5700xt'); BLENDER=ROOT/'install/blender'; TESTS=ROOT/'tests'; SCENES=TESTS/'scenes'; TELEMETRY=TESTS/'run_with_telemetry.py'

def command(cmd, log=None, timeout=1800, env=None):
    p=subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=timeout, env=env)
    if log: Path(log).write_text(p.stdout, encoding='utf-8', errors='replace')
    return p.returncode, p.stdout

def telem(label, script, backend, res, samples, out, meta, root, gpu_backend=None, live=False, timeout=1800, extra_args=None):
    log=root/f'{label}.log'; tj=root/f'{label}.telemetry.json'; png=root/out
    cmd=[sys.executable,str(TELEMETRY),'run','--log',str(log),'--json',str(tj),'--interval','0.1','--env','WAYLAND_DISPLAY=wayland-1','--env','XDG_RUNTIME_DIR=/run/user/1000','--']
    cmd += [str(BLENDER)]
    cmd += ['--factory-startup']
    if not live: cmd += ['--background']
    if gpu_backend: cmd += ['--gpu-backend',gpu_backend]
    if live or 'cycles' in label or label.startswith('probe_s2_hip_oidn'): cmd += ['--debug-cycles','--log-level','3']
    if live or 'eevee' in label: cmd += ['--debug-gpu']
    cmd += ['--python-exit-code','1','--python',str(script),'--']
    if not live: cmd += ['--backend',backend]
    cmd += ['--output',str(png)]
    if not live: cmd += ['--res',str(res),'--samples',str(samples),'--meta',str(root/meta)]
    elif script.name == 'test_vk_hip_interop_stress.py': cmd += ['--json',str(root/'interop_stress.json'),'--cycles-count','5']
    if extra_args: cmd += list(extra_args)
    rc,_=command(cmd,None,timeout)
    e={'label':label,'exit_code':rc,'output':str(png),'log':str(log),'telemetry':str(tj)}
    if tj.exists(): e['telemetry_data']=json.loads(tj.read_text())
    if (root/meta).exists(): e['meta_data']=json.loads((root/meta).read_text())
    return e

def compare(a,b,out,root,regions=None):
    cmd=[sys.executable,str(TELEMETRY),'compare','--compare',str(a),str(b),'--out',str(root/out)]
    if regions: cmd += ['--regions',str(regions)]
    rc,_=command(cmd)
    return json.loads((root/out).read_text()) if rc==0 and (root/out).exists() else {'overall':{'psnr_db':0,'has_nonfinite':True,'all_zero_b':True}}

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--out-dir',required=True); args=ap.parse_args(); root=Path(args.out_dir); root.mkdir(parents=True,exist_ok=True)
    run_start = __import__('datetime').datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    summary={'runs':[],'comparisons':{},'gates':{},'environment':{},'viewport':{}}
    def gate(name, ok, detail=''): summary['gates'][name]={'pass':bool(ok),'detail':detail}; return bool(ok)
    hiplog=root/'cycles_test_hip.log'; fullog=root/'cycles_test_full.log'
    rc,out=command([str(ROOT/'build/bin/tests/blender_test'),'--gtest_filter=GPUPlatform*:Vulkan*:VK*'],root/'blender_test_gpu.log')
    gate('blender_test_gpu',rc==0 and 'GPUPlatform' in out and 'ParsePCISlotName' in out and 'FAILED' not in out,str(root/'blender_test_gpu.log'))
    rc,out=command([str(ROOT/'build/bin/tests/cycles_test'),'--gtest_filter=*HIP*'],hiplog); summary['cycles_test_hip']={'exit_code':rc,'output':out[-1000:]}; gate('cycles_test_hip',rc==0 and '[  PASSED  ] 4 tests.' in out,str(hiplog))
    rc,out=command([str(ROOT/'build/bin/tests/cycles_test')],fullog); summary['cycles_test_full']={'exit_code':rc,'output':out[-1000:]}; gate('cycles_test_full',rc==0 and '[  PASSED  ] 253 tests.' in out,str(fullog))
    smoke=(
        "import _cycles, bpy\n"
        "from cycles import ui, properties\n"
        "assert _cycles.with_hiprt is False\n"
        "si = _cycles.system_info()\n"
        "assert all(x in si for x in ('gfx1010','0000:12:00','hipSupportsDevice: true','hipIsRDNA2OrNewer: false','hipSupportsDeviceOIDN: ')), si\n"
        "cp = bpy.context.preferences.addons['cycles'].preferences\n"
        "cp.compute_device_type = 'HIP'\n"
        "assert cp.use_hiprt is False\n"
        "cp.refresh_devices()\n"
        "for d in cp.devices:\n"
        "    d.use = (d.type == 'HIP')\n"
        "ctx = bpy.context\n"
        "cs = ctx.scene.cycles\n"
        "ctx.scene.render.engine = 'CYCLES'\n"
        "cs.device = 'GPU'\n"
        "cs.use_denoising = True\n"
        "cs.denoiser = 'OPENIMAGEDENOISE'\n"
        "cs.denoising_use_gpu = True\n"
        "cs.use_preview_denoising = True\n"
        "cs.preview_denoiser = 'OPENIMAGEDENOISE'\n"
        "cs.preview_denoising_use_gpu = True\n"
        "labels = []\n"
        "class L:\n"
        "    def label(self, text='', **k):\n"
        "        labels.append(text)\n"
        "        return self\n"
        "    def __getattr__(self, n):\n"
        "        return lambda *a, **k: self\n"
        "panel = type('P', (), {'layout': L()})()\n"
        "ui.CYCLES_RENDER_PT_sampling_viewport_denoise.draw(panel, ctx)\n"
        "vp_labels = list(labels)\n"
        "labels.clear()\n"
        "ui.CYCLES_RENDER_PT_sampling_render_denoise.draw(panel, ctx)\n"
        "rp_labels = list(labels)\n"
        "labels.clear()\n"
        "properties.CyclesPreferences.draw_impl(cp, L(), ctx)\n"
        "prefs_labels = list(labels)\n"
        "oidn_msg = 'GPU denoising unsupported on active device; using CPU'\n"
        "hiprt_msg = 'HIP-RT unavailable: build lacks HIP-RT or active GPU requires RDNA2+'\n"
        "gpu_oidn = 'hipSupportsDeviceOIDN: true' in si\n"
        "assert (oidn_msg in vp_labels) == (not gpu_oidn), vp_labels\n"
        "assert (oidn_msg in rp_labels) == (not gpu_oidn), rp_labels\n"
        "assert hiprt_msg in prefs_labels, prefs_labels\n"
        "print('vp_labels:', vp_labels)\n"
        "print('rp_labels:', rp_labels)\n"
        "print('prefs_labels:', prefs_labels)\n"
        "print('API_UI_SMOKE_OK')\n"
    )
    rc,out=command([str(BLENDER),'--background','--factory-startup','--python-exit-code','1','--python-expr',smoke],root/'api_ui_smoke.log'); gate('api_ui_smoke',rc==0 and 'API_UI_SMOKE_OK' in out,str(root/'api_ui_smoke.log'))
    runs=[]
    def add(label,scene,backend,samples,res=512,gpu=None,timeout=1800): runs.append(telem(label,SCENES/scene,backend,res,samples,f'{label}.png',f'{label}.meta.json',root,gpu,timeout=timeout))
    for res in (512, 1024):
        for device, backend in [('gpu', 'hip_oidn'), ('cpu', 'hip_oidn_cpu')]:
            add(f'probe_s2_hip_oidn_{device}_{res}', 'scene2_minimal_cycles.py', backend, 32, res)
    add('s1_eevee_gl','scene1_minimal_eevee.py','eevee_gl',32,512,'opengl'); add('s1_eevee_vk','scene1_minimal_eevee.py','eevee_vk',32,512,'vulkan'); add('s1_cycles_cpu','scene1_minimal_eevee.py','cpu',32)
    for res in (512,1024): add(f's2_cycles_cpu_{res}','scene2_minimal_cycles.py','cpu',64,res); add(f's2_cycles_hip_{res}','scene2_minimal_cycles.py','hip',64,res)
    for res in (512,1024): add(f's3_cycles_cpu_{res}','scene3_shader_heavy.py','cpu',64,res); add(f's3_cycles_hip_{res}','scene3_shader_heavy.py','hip',64,res); add(f's3_eevee_gl_{res}','scene3_shader_heavy.py','eevee_gl',32,res,'opengl'); add(f's3_eevee_vk_{res}','scene3_shader_heavy.py','eevee_vk',32,res,'vulkan')
    add('s4_cycles_cpu','scene4_memory_pressure.py','cpu',32,512,timeout=2400); add('s4_cycles_hip','scene4_memory_pressure.py','hip',32,512,timeout=2400)
    add('s5_cycles_cpu','scene5_correctness_suite.py','cpu',128); add('s5_cycles_hip','scene5_correctness_suite.py','hip',128)
    runs.append(telem('s5_cycles_cpu_bvh2',SCENES/'scene5_correctness_suite.py','cpu',512,128,'s5_cycles_cpu_bvh2.png','s5_cycles_cpu_bvh2.meta.json',root,extra_args=['--bvh-layout','BVH2']))
    bake_cpu=telem('cycles_bake_cpu',TESTS/'test_cycles_bake.py','cpu',512,32,'cycles_bake_cpu.png','cycles_bake_cpu.meta.json',root)
    bake_hip=telem('cycles_bake_hip',TESTS/'test_cycles_bake.py','hip',512,32,'cycles_bake_hip.png','cycles_bake_hip.meta.json',root)
    runs.extend([bake_cpu,bake_hip])
    add('s6_cycles_cpu','scene6_vram_stress.py','cpu',16,512,timeout=3600); add('s6_cycles_hip','scene6_vram_stress.py','hip',16,512,timeout=3600)
    # Cycle 5 compositor OIDN matrix uses the compositor-specific harness.
    def add_comp(label, gpu_backend, comp_device, denoise_device):
        log=root/f'{label}.log'; meta=root/f'{label}.meta.json'; png=root/f'{label}.png'; tj=root/f'{label}.telemetry.json'
        cmd=[sys.executable,str(TELEMETRY),'run','--log',str(log),'--json',str(tj),'--interval','0.1',
             '--env','WAYLAND_DISPLAY=wayland-1','--env','XDG_RUNTIME_DIR=/run/user/1000','--',
             str(BLENDER),'--factory-startup','--background','--gpu-backend',gpu_backend,
             '--debug-cycles','--log','compositor.oidn,cycles.*','--log-level','info',
             '--python-exit-code','1','--python',str(TESTS/'test_compositor_oidn.py'),'--',
             '--comp-device',comp_device,'--denoise-device',denoise_device,'--res','1024','--samples','16','--output',str(png),'--meta',str(meta)]
        rc,_=command(cmd,None,timeout=1800)
        e={'label':label,'exit_code':rc,'output':str(png),'log':str(log),'telemetry':str(tj),
           'telemetry_data':json.loads(tj.read_text()) if tj.exists() else {},
           'meta_data':json.loads(meta.read_text()) if meta.exists() else {}}
        runs.append(e)
    add_comp('comp_vk_gpu_denoise','vulkan','GPU','GPU'); add_comp('comp_vk_cpu_denoise','vulkan','GPU','CPU')
    add_comp('comp_gl_gpu_denoise','opengl','GPU','GPU'); add_comp('comp_gl_cpu_denoise','opengl','GPU','CPU')
    for label, backend, gpu in [('s7_cycles_cpu','cpu',None),('s7_cycles_hip','hip',None),('s7_eevee_gl','eevee_gl','opengl'),('s7_eevee_vk','eevee_vk','vulkan')]:
        add(label,'scene7_advanced_features.py',backend,64 if 'cycles' in label else 32,512,gpu,timeout=2400)
    
    for run in runs:
        gpu=run.get('telemetry_data',{}).get('gpu_busy_percent')
        if isinstance(gpu,dict): gpu.pop('timeline',None)
    summary['runs']=runs
    # Compositor and Scene 7 acceptance gates.
    pci_msg = 'Selected OIDN GPU device "AMD Radeon RX 5700 XT" by PCI 0000:12:00.'
    cpu_msg = 'Selected OIDN CPU device.'
    comp_times = {}
    for label in ('comp_vk_gpu_denoise','comp_vk_cpu_denoise','comp_gl_gpu_denoise','comp_gl_cpu_denoise'):
        r=next(x for x in runs if x['label']==label); log=Path(r['log']).read_text(errors='replace')
        gpu_max = r.get('telemetry_data',{}).get('gpu_busy_percent',{}).get('max') or 0
        comp_times[label] = r.get('meta_data',{}).get('wall_time_s') or r.get('telemetry_data',{}).get('wall_time_s') or 0.0
        if label == 'comp_vk_gpu_denoise':
            pci_count = log.count(pci_msg)
            ok = r['exit_code']==0 and gpu_max>0 and pci_count>=3 and 'OIDN error' not in log and 'VK_ERROR_' not in log
            detail = f'gpu_max={gpu_max} pci_match_count={pci_count} wall_s={comp_times[label]:.3f}'
        elif label == 'comp_gl_gpu_denoise':
            oidn_lines = [ln.strip() for ln in log.splitlines() if 'compositor.oidn' in ln]
            pci_count = log.count(pci_msg)
            ok = r['exit_code']==0 and gpu_max>0 and pci_count>=3 and 'OIDN error' not in log and 'VK_ERROR_' not in log
            detail = f'gpu_max={gpu_max} pci_match_count={pci_count} wall_s={comp_times[label]:.3f} oidn={"; ".join(oidn_lines[:3])}'
        else:
            cpu_count = log.count(cpu_msg)
            ok = r['exit_code']==0 and cpu_count>=3 and 'SIGABRT' not in log and 'free(): invalid size' not in log
            detail = f'cpu_select_count={cpu_count} wall_s={comp_times[label]:.3f}'
        gate(label,ok,detail)
    vk_gpu=next(x for x in runs if x['label']=='comp_vk_gpu_denoise'); vk_cpu=next(x for x in runs if x['label']=='comp_vk_cpu_denoise')
    vk_log = Path(vk_gpu['log']).read_text(errors='replace')
    summary['compositor'] = {
        'comp_vk_gpu_s': round(comp_times['comp_vk_gpu_denoise'], 4),
        'comp_vk_cpu_s': round(comp_times['comp_vk_cpu_denoise'], 4),
        'comp_gl_gpu_s': round(comp_times['comp_gl_gpu_denoise'], 4),
        'comp_gl_cpu_s': round(comp_times['comp_gl_cpu_denoise'], 4),
        'vk_gpu_vs_cpu_speedup': round(comp_times['comp_vk_cpu_denoise'] / comp_times['comp_vk_gpu_denoise'], 3) if comp_times['comp_vk_gpu_denoise'] else None,
        'gl_gpu_vs_cpu_speedup': round(comp_times['comp_gl_cpu_denoise'] / comp_times['comp_gl_gpu_denoise'], 3) if comp_times['comp_gl_gpu_denoise'] else None,
        'pci_match_count': vk_log.count(pci_msg),
        'gl_pci_match_count': Path(next(x for x in runs if x['label']=='comp_gl_gpu_denoise')['log']).read_text(errors='replace').count(pci_msg),
    }
    if Path(vk_gpu['output']).exists() and Path(vk_cpu['output']).exists():
        c=compare(vk_gpu['output'],vk_cpu['output'],'compare_comp_vk_gpu_vs_cpu.json',root); summary['comparisons']['comp_vk_gpu_vs_cpu']=c
        o=c.get('overall',{}); gate('comp_vk_gpu_vs_cpu_image',not o.get('has_nonfinite',True) and not o.get('all_zero_b',True) and float(o.get('psnr_db',0) if o.get('psnr_db')!='inf' else 999)>40,o.get('psnr_db'))
    gl=next(x for x in runs if x['label']=='comp_gl_gpu_denoise')
    if Path(vk_gpu['output']).exists() and Path(gl['output']).exists():
        c=compare(vk_gpu['output'],gl['output'],'compare_comp_vk_vs_gl.json',root); summary['comparisons']['comp_vk_vs_gl']=c
        o=c.get('overall',{}); gate('comp_vk_vs_gl_image',not o.get('has_nonfinite',True) and not o.get('all_zero_b',True) and float(o.get('psnr_db',0) if o.get('psnr_db')!='inf' else 999)>60,o.get('psnr_db'))
    s7hip=next(x for x in runs if x['label']=='s7_cycles_hip'); s7log=Path(s7hip['log']).read_text(errors='replace')
    gate('s7_cycles_hip_gpu_active',s7hip['exit_code']==0 and (s7hip.get('telemetry_data',{}).get('gpu_busy_percent',{}).get('max') or 0)>0 and (s7hip.get('telemetry_data',{}).get('vram_bytes',{}).get('delta_mib') or 0)>0 and 'Path tracing on: AMD Radeon RX 5700 XT (HIP)' in s7log and 'Denoising on: AMD Radeon RX 5700 XT (HIP)' in s7log,'scene7 HIP log')
    s7cpu=next(x for x in runs if x['label']=='s7_cycles_cpu')
    if Path(s7cpu['output']).exists() and Path(s7hip['output']).exists():
        c=compare(s7cpu['output'],s7hip['output'],'compare_s7_cycles.json',root); summary['comparisons']['s7_cycles']=c; o=c.get('overall',{}); gate('s7_cycles_image',not o.get('has_nonfinite',True) and not o.get('all_zero_b',True) and float(o.get('psnr_db',0) if o.get('psnr_db')!='inf' else 999)>60,o.get('psnr_db'))
    s7gl=next(x for x in runs if x['label']=='s7_eevee_gl'); s7vk=next(x for x in runs if x['label']=='s7_eevee_vk')
    if Path(s7gl['output']).exists() and Path(s7vk['output']).exists():
        c=compare(s7gl['output'],s7vk['output'],'compare_s7_eevee.json',root); summary['comparisons']['s7_eevee']=c; o=c.get('overall',{}); gate('s7_eevee_gl_vs_vk_image',not o.get('has_nonfinite',True) and not o.get('all_zero_b',True) and float(o.get('psnr_db',0) if o.get('psnr_db')!='inf' else 999)>60,o.get('psnr_db'))
    for r in runs:
        t=r.get('telemetry_data',{}); m=r.get('meta_data',{}); hip='_hip' in r['label']
        if hip: gate(r['label']+'_gpu_active',r['exit_code']==0 and (t.get('gpu_busy_percent',{}).get('max') or 0)>0 and (t.get('vram_bytes',{}).get('delta_mib') or 0)>0 and sum(d.get('type')!='HIP' and d.get('use',False) for d in m.get('devices_seen',[]))==0)
    summary['oidn_gpu'] = {}
    hip_name = 'AMD Radeon RX 5700 XT (HIP)'
    for res in (512, 1024):
        times = {}
        images = {}
        for device in ('gpu', 'cpu'):
            label = f'probe_s2_hip_oidn_{device}_{res}'
            images[device] = root / f'{label}.png'
            log = (root / f'{label}.log').read_text(errors='replace')
            seconds = re.findall(r'Average denoising time:\s*([\d.eE+-]+) seconds\.', log)
            times[device] = float(seconds[-1]) if seconds else 0
            denoiser = ('Denoising on: ' + hip_name in log if device == 'gpu'
                        else re.search(r'Denoising on: .*CPU', log))
            gate(label + '_device', denoiser and 'Path tracing on: ' + hip_name in log
                 and 'GPU OpenImageDenoise is unsupported' not in log and times[device] > 0,
                 f'{times[device]} seconds')
        result = compare(images['cpu'], images['gpu'], f'compare_oidn_{res}.json', root)['overall']
        gate(f'oidn_{res}_image', not result['has_nonfinite'] and not result['all_zero_b']
             and float(result['psnr_db']) > 40, result['psnr_db'])
        summary['oidn_gpu'][str(res)] = {
            'oidn_gpu_s': times['gpu'], 'oidn_cpu_s': times['cpu'],
            'oidn_speedup': times['cpu'] / times['gpu'] if times['gpu'] else None,
            'comparison': result,
        }
    for pair in [('s1_gl_vs_vk','s1_eevee_gl','s1_eevee_vk'),('s2_512','s2_cycles_cpu_512','s2_cycles_hip_512'),('s2_1024','s2_cycles_cpu_1024','s2_cycles_hip_1024'),('s3_512','s3_cycles_cpu_512','s3_cycles_hip_512'),('s3_1024','s3_cycles_cpu_1024','s3_cycles_hip_1024'),('s3_gl_vs_vk_512','s3_eevee_gl_512','s3_eevee_vk_512'),('s3_gl_vs_vk_1024','s3_eevee_gl_1024','s3_eevee_vk_1024'),('s4','s4_cycles_cpu','s4_cycles_hip'),('s5','s5_cycles_cpu','s5_cycles_hip'),('s6','s6_cycles_cpu','s6_cycles_hip')]:
        regions = root/'s5_cycles_cpu.regions.json' if pair[0] == 's5' else None
        c=compare(root/f'{pair[1]}.png',root/f'{pair[2]}.png',f'compare_{pair[0]}.json',root,regions)
        summary['comparisons'][pair[0]]=c; o=c.get('overall',{}); gate(pair[0]+'_image',not o.get('has_nonfinite',True) and not o.get('all_zero_b',True) and float(o.get('psnr_db',0) if o.get('psnr_db')!='inf' else 999)>60,o.get('psnr_db'))
    bake_cmp=compare(root/'cycles_bake_cpu.png',root/'cycles_bake_hip.png','compare_cycles_bake.json',root)
    bake_o=bake_cmp.get('overall',{})
    bake_psnr_raw=bake_o.get('psnr_db',0)
    bake_psnr=999.0 if bake_psnr_raw=='inf' else float(bake_psnr_raw)
    bake_cpu_w=bake_cpu.get('meta_data',{}).get('wall_time_s',0)
    bake_hip_w=bake_hip.get('meta_data',{}).get('wall_time_s',0)
    bake_speedup=(bake_cpu_w/bake_hip_w) if bake_hip_w else 0.0
    summary['bake']={'cpu_wall_s':bake_cpu_w,'hip_wall_s':bake_hip_w,'speedup':bake_speedup,'psnr':bake_psnr_raw}
    bake_t=bake_hip.get('telemetry_data',{}); bake_m=bake_hip.get('meta_data',{})
    bake_log=(root/'cycles_bake_hip.log').read_text(errors='replace') if (root/'cycles_bake_hip.log').exists() else ''
    gate('cycles_bake_hip_gpu_active',bake_hip['exit_code']==0 and (bake_t.get('gpu_busy_percent',{}).get('max') or 0)>0 and (bake_t.get('vram_bytes',{}).get('delta_mib') or 0)>0 and 'Path tracing on: AMD Radeon RX 5700 XT (HIP)' in bake_log and sum(d.get('type')!='HIP' and d.get('use',False) for d in bake_m.get('devices_seen',[]))==0,f'gpu_max={bake_t.get("gpu_busy_percent",{}).get("max")} vram_mib={bake_t.get("vram_bytes",{}).get("delta_mib")}')
    gate('cycles_bake_image',not bake_o.get('has_nonfinite',True) and not bake_o.get('all_zero_b',True) and bake_psnr>60,f'psnr={bake_psnr_raw} speedup={bake_speedup:.2f}x')
    s5_bvh2_regions=root/'s5_cycles_cpu.regions.json'
    s5bvh=compare(root/'s5_cycles_cpu_bvh2.png',root/'s5_cycles_hip.png','compare_s5_bvh2_parity.json',root,s5_bvh2_regions)
    summary['s5_bvh2_parity']=s5bvh
    s5_bvh2_log=(root/'s5_cycles_cpu_bvh2.log').read_text(errors='replace') if (root/'s5_cycles_cpu_bvh2.log').exists() else ''
    s5b_o=s5bvh.get('overall',{})
    s5b_overall_raw=s5b_o.get('psnr_db',0)
    s5b_overall=999.0 if s5b_overall_raw=='inf' else float(s5b_overall_raw)
    s5b_hair_raw=s5bvh.get('regions',{}).get('curves_hair',{}).get('psnr_db',0)
    s5b_hair=999.0 if s5b_hair_raw=='inf' else float(s5b_hair_raw)
    gate('s5_bvh2_curves_parity','Using BVH2 layout.' in s5_bvh2_log and not s5b_o.get('has_nonfinite',True) and not s5b_o.get('all_zero_b',True) and s5b_overall>70 and s5b_hair>60,f'bvh2_log={"Using BVH2 layout." in s5_bvh2_log} overall_psnr={s5b_overall_raw} curves_hair_psnr={s5b_hair_raw}')
    s6=next((x for x in runs if x['label']=='s6_cycles_hip'),{}).get('telemetry_data',{}); gate('scene6_vram', (s6.get('vram_bytes',{}).get('delta_mib') or 0)>=2500,str(s6.get('vram_bytes')))
    # Live viewport interop, followed by the FD stress script.
    for backend in ('vulkan','opengl'):
        label='viewport_'+backend; r=telem(label,ROOT/'evidence/cycle2/verify/verify_viewport_hip.py','hip',0,0,f'{label}.png','unused.json',root,backend,True,900); summary['runs'].append(r)
    def crop_metrics(path):
        try:
            from PIL import Image
            import numpy as np
            a=np.asarray(Image.open(path).convert('RGB'),dtype=np.float32)/255.0
            h,w=a.shape[:2]; c=a[h//4:3*h//4,w//4:3*w//4]
            return {'mean':float(c.mean()),'nonzero_frac':float((c.max(axis=2)>0.01).mean()),'shape':[int(c.shape[1]),int(c.shape[0])]}
        except Exception as exc:
            return {'error':str(exc),'mean':0.0,'nonzero_frac':0.0}
    def display_time(path):
        text=Path(path).read_text(errors='replace') if Path(path).exists() else ''
        vals=re.findall(r'Average display update time:\s*([0-9.eE+-]+)\s*seconds',text)
        return float(vals[-1]) if vals else 0.0
    vklog=(root/'viewport_vulkan.log').read_text(errors='replace') if (root/'viewport_vulkan.log').exists() else ''
    glog=(root/'viewport_opengl.log').read_text(errors='replace') if (root/'viewport_opengl.log').exists() else ''
    vkcrop=crop_metrics(root/'viewport_vulkan.png'); glcrop=crop_metrics(root/'viewport_opengl.png')
    vc=compare(root/'viewport_opengl.png',root/'viewport_vulkan.png','compare_viewport.json',root)
    try:
        from PIL import Image
        import numpy as np
        aa=np.asarray(Image.open(root/'viewport_opengl.png').convert('RGB'),dtype=np.float32)/255.0
        bb=np.asarray(Image.open(root/'viewport_vulkan.png').convert('RGB'),dtype=np.float32)/255.0
        hh,ww=aa.shape[:2]; ca=aa[hh//4:3*hh//4,ww//4:3*ww//4]; cb=bb[hh//4:3*hh//4,ww//4:3*ww//4]
        mse=float(np.mean((ca-cb)**2)); crop_psnr=float('inf') if mse == 0 else 10*math.log10(1.0/mse)
    except Exception:
        crop_psnr=0.0
    crop_psnr_json = 'inf' if math.isinf(crop_psnr) else round(crop_psnr, 3)
    summary['viewport']={'vk_display_update_s':display_time(root/'viewport_vulkan.log'),'gl_display_update_s':display_time(root/'viewport_opengl.log'),'crop':{'vk':vkcrop,'gl':glcrop},'crop_psnr_db':crop_psnr_json,'comparison':vc}
    vk_t=summary['viewport']['vk_display_update_s']; gl_t=summary['viewport']['gl_display_update_s']; speed=(gl_t/vk_t if vk_t else 0.0); summary['viewport']['display_update_speedup']=round(speed, 3)
    gate('viewport_vk_log','Using graphics interop GPU display update.' in vklog and 'PCI=0000:12:00' in vklog and 'Path tracing on: AMD Radeon RX 5700 XT (HIP)' in vklog and not re.search(r'VK_ERROR_|HIP runtime error',vklog),f'vk_interop_lines={vklog.count("Using graphics interop GPU display update.")}')
    vo=vc.get('overall',{}); gate('viewport_crop_psnr',not vo.get('has_nonfinite',True) and not vo.get('all_zero_b',True) and crop_psnr>60 and vkcrop['mean']>0.05 and glcrop['mean']>0.05 and vkcrop['nonzero_frac']>0.90 and glcrop['nonzero_frac']>0.90,f'crop_psnr={crop_psnr_json} vk_mean={vkcrop["mean"]:.3f} gl_mean={glcrop["mean"]:.3f}')
    gate('viewport_interop_speedup',speed>5.0,f'vk_ms={vk_t*1000:.3f} gl_ms={gl_t*1000:.3f} speedup={speed:.2f}x')
    label = 'viewport_vulkan_oidn'
    vp = telem(label, TESTS/'test_vk_hip_viewport_oidn.py', 'hip', 0, 0,
               f'{label}.png', 'unused.json', root, 'vulkan', True, 900)
    summary['runs'].append(vp)
    log = Path(vp['log']).read_text(errors='replace')
    crop = crop_metrics(vp['output'])
    summary[label] = crop
    gate(label, vp['exit_code'] == 0 and 'Using graphics interop GPU display update.' in log
         and 'Path tracing on: ' + hip_name in log and 'Denoising on: ' + hip_name in log
         and not re.search(r'VK_ERROR_|HIP runtime error|OIDN error|GPU OpenImageDenoise is unsupported', log)
         and crop['mean'] > 0.05 and crop['nonzero_frac'] > 0.90, crop)
    stress=telem('interop_stress',TESTS/'test_vk_hip_interop_stress.py','hip',0,0,'interop_stress.png','interop_stress.json',root,'vulkan',True,900); summary['runs'].append(stress)
    for run in summary['runs']:
        gpu=run.get('telemetry_data',{}).get('gpu_busy_percent')
        if isinstance(gpu,dict): gpu.pop('timeline',None)
    sj=root/'interop_stress.json'; sd=json.loads(sj.read_text()) if sj.exists() else {}; sl=(root/'interop_stress.log').read_text(errors='replace') if (root/'interop_stress.log').exists() else ''; sm=crop_metrics(root/'interop_stress.png'); stress_interop_count=sl.count('Using graphics interop GPU display update.')
    summary['interop_stress']=sd; summary['interop_stress']['crop']=sm; summary['interop_stress']['interop_log_count']=stress_interop_count
    gate('interop_stress',stress['exit_code']==0 and sd.get('fd_delta_after_warmup',999)<=2 and sd.get('final_fd_count',0)>0 and len(sd.get('iterations',[]))==5 and len(sd.get('distinct_area_sizes',[]))>=2 and stress_interop_count>=2 and 'Will denoise on AMD Radeon RX 5700 XT (HIP_AMD Radeon RX 5700 XT_0000:12:00)' in sl and 'Graphics interop: found matching Vulkan device for HIP' in sl and 'PCI=0000:12:00' in sl and not re.search(r'VK_ERROR_|HIP runtime error',sl) and sm['mean']>0.05 and sm['nonzero_frac']>0.90,f'baseline_fd={sd.get("baseline_fd_count")} final_fd={sd.get("final_fd_count")} fd_delta={sd.get("fd_delta_after_warmup")} interop_count={stress_interop_count} sizes={sd.get("distinct_area_sizes")} crop_mean={sm["mean"]:.3f} nonzero={sm["nonzero_frac"]:.4f}')
    mesa=subprocess.run(['rpm','-qa'],capture_output=True,text=True).stdout.splitlines(); mesa=sorted(x for x in mesa if x.lower().startswith('mesa')); bad=[x for x in mesa if not x.startswith('mesa-libGLU') and '26.3.2-2.fc45^rdnawait.1' not in x]; summary['environment']['mesa_packages']=mesa; gate('mesa_untouched',not bad,'; '.join(bad))
    j=subprocess.run(['journalctl','-k','--no-pager','--since',run_start],capture_output=True,text=True).stdout; faults=[x for x in j.splitlines() if re.search(r'amdgpu|kfd',x,re.I) and re.search(r'\b(fault|reset|timeout|hang|gpu reset|ring.*timeout)\b',x,re.I)]; summary['environment']['kernel_faults']=faults; gate('kernel_gpu_fault_scan',not faults)
    summary['overall_pass']=all(x['pass'] for x in summary['gates'].values()); (root/'benchmark_summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8'); print(json.dumps({'overall_pass':summary['overall_pass'],'out_dir':str(root)},indent=2)); return 0 if summary['overall_pass'] else 1
if __name__=='__main__': sys.exit(main())
