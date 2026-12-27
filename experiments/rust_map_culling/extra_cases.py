from types import SimpleNamespace
from dataclasses import replace
import json, ctypes
from pathlib import Path
from drift_with_me.world import load_world_data, WorldData
from drift_with_me.config import load_runtime_config
from drift_with_me.model import GameModel
from drift_with_me.math3d import CameraState, AffineCameraState, Vec3, AffineProjectionProfile, affine_camera_from_perspective
from drift_with_me.week_cycle import WorkWeek
from drift_with_me import week3,week4,july_week1,july_week2,july_week3,july_week4
from adapter import Adapter,NativeBatch,PythonBatch,ORIGINAL
from benchmark_common import cams
lib=ctypes.CDLL(str(Path(__file__).with_name('libmap_cull.so')))
rt=load_runtime_config()
margin=float(rt.raw['culling']['screen_margin_ref_px'])
out=[]
def check(name,w):
    native=Adapter(w,lambda boxes:NativeBatch(boxes,lib))
    pure=Adapter(w,PythonBatch)
    all_cams=list(cams(rt,w,60))
    # Tight depth clipping, zoom/offset extremes and viewport sizes (still valid cameras).
    for i,c in enumerate(all_cams[:24]):
        all_cams.append(replace(c,near=200.,far=500.,viewport_width=320,viewport_height=180))
    # Verify boundary strictness at all four screen edges, varying margin.
    comparisons=0
    for i,c in enumerate(all_cams):
        for m in (0.,margin,100.):
            o=ORIGINAL(w,c,m)
            assert native.query(c,m)==o,(name,i,m)
            assert pure.query(c,m)==o,(name,i,m)
            comparisons+=1
    out.append({'map':name,'objects':len(w.objects),'chunks':len(w.chunk_ids),'comparisons':comparisons})
for name,func,month,num,office in [
    ('june-week3',week3.install_week3_world,6,3,SimpleNamespace()),
    ('june-week4',week4.install_week4_world,6,4,SimpleNamespace()),
    ('july-week1',july_week1.install_july_world,7,1,SimpleNamespace(july_progress=None)),
    ('july-week2',july_week2.install_week2_world,7,2,SimpleNamespace(week2_progress=True)),
    ('july-week3',july_week3.install_week3_world,7,3,SimpleNamespace(week3_progress=SimpleNamespace(recovered=set(),parent_recovered=False))),
    ('july-week4',july_week4.install_week4_world,7,4,SimpleNamespace()),
]:
    w=load_world_data();app=SimpleNamespace(world=w,model=GameModel(rt.raw,w),work_week=WorkWeek(month,num),office=office)
    func(app)
    check(name,app.world)
# Synthetic stress: actual map with same static data, more details and smaller chunks.
w=load_world_data();check('dense-chunks',WorldData(w.raw,chunk_size=64,visual_detail_per_chunk=4))
print(json.dumps(out,indent=2));Path(__file__).with_name('extra_results.json').write_text(json.dumps(out,indent=2))
