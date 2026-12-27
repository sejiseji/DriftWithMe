"""Isolated prototype: existing WorldData and camera policies remain authoritative."""
import math
from drift_with_me.math3d import CameraState, AffineCameraState
from drift_with_me.world import StaticVisibilityQuery, WorldData

ORIGINAL = WorldData.query_visible_static_objects

def camera_params(camera, margin):
    if type(camera) is CameraState:
        origin, forward, right, up = camera.basis
        scale = camera.viewport_width / (2.0 * math.tan(math.radians(camera.horizontal_fov_deg) / 2.0))
        kind, ox, oy, ref = 0., 0., 0., 0.
        xb = right.x, right.y, right.z
        yb = up.x, up.y, up.z
    elif type(camera) is AffineCameraState:
        origin, forward = camera.target, camera.profile.fixed_forward
        bx,by,bz = camera.profile.basis_x,camera.profile.basis_y,camera.profile.basis_z
        xb = bx.x,by.x,bz.x
        yb = bx.y,by.y,bz.y
        kind, scale, ox, oy, ref = 1., camera.effective_scale, camera.fx_offset_x, camera.fx_offset_y, camera.profile.reference_depth
    else:
        return None
    return (kind,origin.x,origin.y,origin.z,*xb,*yb,forward.x,forward.y,forward.z,scale,
            camera.anchor_x*camera.viewport_width,camera.anchor_y*camera.viewport_height,
            ox,oy,margin,ref,camera.near,camera.far,float(camera.viewport_width),float(camera.viewport_height))

def make_boxes(world):
    ids=world.chunk_ids
    boxes=[(*world.chunk_world_bounds(*key),world._visual_chunk_heights.get(key,8.0)) for key in ids]
    return ids,boxes

def py_flags(boxes,c):
    kind,ox,oy,oz,bxx,bxy,bxz,byx,byy,byz,fx,fy,fz,scale,ax,ay,offx,offy,margin,ref,near,far,w,h=c
    out=[]
    for a,b,d,e,height in boxes:
        l,t,r,s=math.inf,math.inf,-math.inf,-math.inf
        for x in (a,d):
            dx=x-ox
            for y in (0.,height):
                dy=y-oy
                for z in (b,e):
                    dz=z-oz
                    dep=ref+(dx*fx+dy*fy+dz*fz)
                    if dep<near or dep>far or not math.isfinite(dep): continue
                    qx=dx*bxx+dy*bxy+dz*bxz
                    qy=dx*byx+dy*byy+dz*byz
                    if kind==0.:
                        px=ax+scale*qx/dep
                        py=ay-scale*qy/dep
                    else:
                        px=ax+scale*qx+offx
                        py=ay+scale*qy+offy
                    if not (math.isfinite(px) and math.isfinite(py)):continue
                    l=min(l,px);r=max(r,px);t=min(t,py);s=max(s,py)
        out.append(l<w+margin and r>-margin and t<h+margin and s>-margin)
    return out

class PythonBatch:
    def __init__(self, boxes): self.boxes=boxes
    def flags(self, c): return py_flags(self.boxes,c)

class NativeBatch:
    def __init__(self, boxes, lib):
        import ctypes as C
        self.lib=lib
        self.n=len(boxes)
        self.b=(C.c_double*(self.n*5))(*(v for box in boxes for v in box))
        self.c=(C.c_double*24)()
        self.f=(C.c_uint8*self.n)()
        lib.cull.argtypes=[C.POINTER(C.c_double),C.c_size_t,C.POINTER(C.c_double),C.POINTER(C.c_uint8)]
        lib.cull.restype=C.c_size_t
    def flags(self,c):
        self.c[:]=c
        self.lib.cull(self.b,self.n,self.c,self.f)
        return self.f

class BrowserBatch:
    def __init__(self,boxes):
        import js
        from pyodide.ffi import to_js
        self.to_js=to_js
        self.kernel=js.MapCullKernel.new(to_js([v for b in boxes for v in b]))
    def flags(self,c):
        result=self.kernel.flags(self.to_js(list(c)))
        return result.to_py()

class Adapter:
    def __init__(self, world, factory):
        self.world=world
        self.keys, boxes=make_boxes(world)
        self.kernel=factory(boxes)
    def query(self,camera,margin):
        c=camera_params(camera,margin)
        if c is None:return ORIGINAL(self.world,camera,margin)
        visible=tuple(k for k,flag in zip(self.keys,self.kernel.flags(c),strict=True) if flag)
        ids=set()
        for k in visible: ids.update(obj.id for obj in self.world._visual_index.get(k,()))
        return StaticVisibilityQuery(chunk_ids=visible,objects=tuple(o for o in self.world.objects if o.id in ids))
