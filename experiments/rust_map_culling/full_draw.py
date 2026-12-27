import json, hashlib, math
from dataclasses import replace
from benchmark import lib, factories, summary, timed
from adapter import Adapter, ORIGINAL
import pyxel
from drift_with_me.app import DriftWithMeApp
from drift_with_me.math3d import CameraState, Vec3, affine_camera_from_perspective
from drift_with_me.render import Renderer

def run():
    pyxel.run=lambda *_:None
    app=DriftWithMeApp(headless=True)
    world=app.model.world
    margin=float(app.model.config['culling']['screen_margin_ref_px'])
    adapters={k:Adapter(world,f) for k,f in factories.items()}
    queries={'original':lambda c,m:ORIGINAL(world,c,m),**{k:lambda c,m,a=a:a.query(c,m) for k,a in adapters.items()}}
    renderers={k:Renderer(pyxel,app.sprite_assets) for k in queries}
    for r in renderers.values():r.wide_grass_lod=True
    base=app.camera()
    # Real scene coordinates along paths and varied zoom/direction. No movement mutation.
    route=[(160,160),(300,180),(470,280),(210,400),(94,636),(848,888),(920,170),(936,274)]
    results={}
    for mode in ('affine','perspective'):
        times={k:[] for k in queries}
        hashes=[]
        for i in range(100):
            x,z=route[i%len(route)]
            c=replace(base,target=Vec3(x,0,z),distance=base.distance/(0.8+(i%3)*0.2))
            if mode=='affine':
                c=affine_camera_from_perspective(c,app.affine_projection_profile,base_distance=base.distance)
            signatures={}
            names=list(queries); order=names[i%3:]+names[:i%3]
            for k in order:
                world.query_visible_static_objects=queries[k]
                out,ms=timed(lambda:renderers[k].draw_scene(app.model,c,i/60.,False,app.effects))
                signatures[k]=hashlib.sha256(bytes(pyxel.screen.data_ptr())).hexdigest()
                if i>=10: times[k].append(ms)
            assert len(set(signatures.values()))==1,(mode,i,signatures)
            hashes.append(signatures['original'])
        results[mode]={'timings':{k:summary(v) for k,v in times.items()},'identical_frames':len(hashes),'unique_frames':len(set(hashes))}
    del world.query_visible_static_objects
    out={'render_size':[pyxel.width,pyxel.height],'results':results,'scope':'headless real Pyxel framebuffer, draw_scene only; no display, audio or frame pacing'}
    open(str(__import__('pathlib').Path(__file__).resolve().parent/'draw_results.json'),'w').write(json.dumps(out,indent=2)); print(json.dumps(out,indent=2))
if __name__=='__main__':run()
