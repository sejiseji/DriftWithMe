import json, math, statistics, time
from dataclasses import replace
from drift_with_me.config import load_runtime_config
from drift_with_me.math3d import CameraState, AffineProjectionProfile, affine_camera_from_perspective, Vec3
from drift_with_me.world import load_world_data
from drift_with_me.model import GameModel
from drift_with_me.render import Renderer
from adapter import Adapter, ORIGINAL, BrowserBatch, PythonBatch
from pathlib import Path
from benchmark_common import cams, summary, commands_sig
class DummyPyxel: pass

def run_browser():
    runtime=load_runtime_config()
    world=load_world_data()
    model=GameModel(runtime.raw,world)
    margin=float(runtime.raw['culling']['screen_margin_ref_px'])
    cams_all=list(cams(runtime,world))
    a=Adapter(world,BrowserBatch)
    p=Adapter(world,PythonBatch)
    queries={'original':lambda c,m:ORIGINAL(world,c,m),'python_batch':p.query,'wasm':a.query}
    results={}
    for mode in ['affine','perspective']:
        selected=[c for c in cams_all if (type(c) is CameraState)==(mode=='perspective')]
        for phase in ['query','commands']:
            times={k:[] for k in queries}
            renderers={k:Renderer(DummyPyxel()) for k in queries}
            for i,c in enumerate(selected):
                signatures={}
                names=list(queries); order=names[i%3:]+names[:i%3]
                for k in order:
                    t=time.perf_counter_ns()
                    if phase=='query':out=queries[k](c,margin)
                    else:
                        world.query_visible_static_objects=queries[k]
                        out=renderers[k].world_commands(model,c,presentation_time=i/60.)
                    ms=(time.perf_counter_ns()-t)/1e6
                    signatures[k]=out if phase=='query' else (commands_sig(out),renderers[k].last_stats)
                    if i>=30:times[k].append(ms)
                assert signatures['original']==signatures['wasm']==signatures['python_batch'],(mode,phase,i)
            results[mode+'_'+phase]={k:summary(v) for k,v in times.items()}
            if phase=='commands':del world.query_visible_static_objects
    a.kernel.kernel.close()
    return {'cases':len(cams_all),'results':results,'scope':'real Python renderer world_commands, through Pyodide-to-JS-to-WASM boundary; not actual draw/frame pacing'}
