import ctypes, json, math, os, random, statistics, time
from dataclasses import replace
from pathlib import Path
from drift_with_me.config import load_runtime_config
from drift_with_me.math3d import CameraState, AffineProjectionProfile, affine_camera_from_perspective, Vec3
from drift_with_me.world import load_world_data, WorldData
from drift_with_me.model import GameModel
from drift_with_me.render import Renderer
from adapter import Adapter, ORIGINAL, NativeBatch, PythonBatch, camera_params, make_boxes

ROOT=Path(__file__).resolve().parent
lib=ctypes.CDLL(str(ROOT/'libmap_cull.so'))
factories={'python_batch':PythonBatch,'rust':lambda b:NativeBatch(b,lib)}
def cams(runtime,world,n=360):
    base=CameraState.from_config(runtime.raw,Vec3(world.spawn_x,0,world.spawn_z),runtime.screen_width,runtime.screen_height)
    profile=AffineProjectionProfile.from_config(runtime.raw)
    d=world.camera_target_rect
    rng=random.Random(446)
    for i in range(n):
        x=d.min_x+(d.max_x-d.min_x)*rng.random()
        z=d.min_z+(d.max_z-d.min_z)*rng.random()
        c=replace(base,target=Vec3(x,0,z),distance=base.distance*[0.5,0.75,1,1.5,2,3][i%6],
                  yaw_deg=[-180,-75,0,20,45,90,180][i%7],pitch_deg=[8,25,45,65,85][i%5])
        yield c
        yield affine_camera_from_perspective(c,profile,base_distance=base.distance,fx_offset_x=(i%5-2)*3.5,fx_offset_y=(i%7-3)*2.5)
def summary(times):
    return {'median_ms':round(statistics.median(times),5),'p95_ms':round(sorted(times)[round((len(times)-1)*.95)],5),'n':len(times)}
def timed(fn):
    t=time.perf_counter_ns();out=fn();return out,(time.perf_counter_ns()-t)/1e6
def commands_sig(cmds):
    return [(c.stable_id,c.depth,c.layer_bias,c.atmosphere_strength) for c in cmds]
class DummyPyxel: pass
def run():
    runtime=load_runtime_config()
    world=load_world_data()
    margin=float(runtime.raw['culling']['screen_margin_ref_px'])
    model=GameModel(runtime.raw,world)
    adapters={k:Adapter(world,f) for k,f in factories.items()}
    queries={'original':lambda c:ORIGINAL(world,c,margin),**{k:lambda c,a=a:a.query(c,margin) for k,a in adapters.items()}}
    cameras=list(cams(runtime,world))
    expected=[]
    compare=0
    for idx,c in enumerate(cameras):
        o=queries['original'](c)
        expected.append([list(k) for k in o.chunk_ids])
        for k in adapters:
            a=queries[k](c)
            assert a==o,(idx,k,a,o)
        compare+=1
    # Rotate order to reduce thermal/cache bias; measure whole query and real command preparation.
    results={}
    for mode in ['affine','perspective']:
        selected=[c for c in cameras if (type(c) is CameraState)==(mode=='perspective')]
        for phase in ['query','commands']:
            times={k:[] for k in queries}
            renderers={k:Renderer(DummyPyxel()) for k in queries}
            for i,c in enumerate(selected):
                signatures={}
                names=list(queries); order=names[i%3:]+names[:i%3]
                for k in order:
                    if phase=='query':
                        out,ms=timed(lambda:queries[k](c))
                        signatures[k]=out
                    else:
                        world.query_visible_static_objects=lambda cam,m,k=k:queries[k](cam)
                        out,ms=timed(lambda:renderers[k].world_commands(model,c,presentation_time=i/60.))
                        signatures[k]=(commands_sig(out),renderers[k].last_stats)
                    if i>=30:times[k].append(ms)
                assert signatures['original']==signatures['rust']==signatures['python_batch'],(mode,phase,i)
            results[mode+'_'+phase]={k:summary(v) for k,v in times.items()}
            if phase=='commands': del world.query_visible_static_objects
    ids,boxes=make_boxes(world)
    browser={'boxes':boxes,'camera_params':[camera_params(c,margin) for c in cameras],
             'expected_flags':[[int(list(k) in exp) for k in ids] for exp in expected]}
    (ROOT/'browser_fixtures.json').write_text(json.dumps(browser,separators=(',',':')))
    result={'map_id':world.raw.get('map_id'),'chunks':len(ids),'objects':len(world.objects),'ground_details':len(world.ground_details),'camera_cases':compare,'command_cases':len(cameras),'results':results}
    (ROOT/'native_results.json').write_text(json.dumps(result,indent=2))
    print(json.dumps(result,indent=2))
if __name__=='__main__':run()
