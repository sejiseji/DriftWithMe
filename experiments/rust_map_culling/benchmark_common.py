import math, random, statistics, time
from dataclasses import replace
from drift_with_me.math3d import CameraState, AffineProjectionProfile, affine_camera_from_perspective, Vec3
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
