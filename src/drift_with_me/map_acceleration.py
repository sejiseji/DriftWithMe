"""Optional exact map acceleration, with a deterministic Python fallback.
No engine/game-state change. Called once per static-map query or decal batch.
Native Rust is available only when explicitly supplied at development time;
the web build embeds the standalone WASM with no network dependency.
"""

from __future__ import annotations

import math
import os
import sys
from collections import OrderedDict
from contextlib import suppress
from pathlib import Path

from drift_with_me.math3d import AffineCameraState, CameraState


def camera_params(camera, margin):
    if type(camera) is CameraState:
        origin, forward, right, up = camera.basis
        scale = camera.viewport_width / (
            2.0 * math.tan(math.radians(camera.horizontal_fov_deg) / 2.0)
        )
        kind, ox, oy, ref = 0.0, 0.0, 0.0, 0.0
        xb = right.x, right.y, right.z
        yb = up.x, up.y, up.z
    elif type(camera) is AffineCameraState:
        origin, forward = camera.target, camera.profile.fixed_forward
        bx, by, bz = camera.profile.basis_x, camera.profile.basis_y, camera.profile.basis_z
        xb = bx.x, by.x, bz.x
        yb = bx.y, by.y, bz.y
        kind, scale, ox, oy, ref = (
            1.0,
            camera.effective_scale,
            camera.fx_offset_x,
            camera.fx_offset_y,
            camera.profile.reference_depth,
        )
    else:
        return None
    return (
        kind,
        origin.x,
        origin.y,
        origin.z,
        *xb,
        *yb,
        forward.x,
        forward.y,
        forward.z,
        scale,
        camera.anchor_x * camera.viewport_width,
        camera.anchor_y * camera.viewport_height,
        ox,
        oy,
        margin,
        ref,
        camera.near,
        camera.far,
        float(camera.viewport_width),
        float(camera.viewport_height),
    )


def make_boxes(world):
    ids = world.chunk_ids
    boxes = [
        (*world.chunk_world_bounds(*key), world._visual_chunk_heights.get(key, 8.0)) for key in ids
    ]
    return ids, boxes


def py_flags(boxes, c):
    (
        kind,
        ox,
        oy,
        oz,
        bxx,
        bxy,
        bxz,
        byx,
        byy,
        byz,
        fx,
        fy,
        fz,
        scale,
        ax,
        ay,
        offx,
        offy,
        margin,
        ref,
        near,
        far,
        w,
        h,
    ) = c
    out = []
    for a, b, d, e, height in boxes:
        left, top, right, bottom = math.inf, math.inf, -math.inf, -math.inf
        for x in (a, d):
            dx = x - ox
            for y in (0.0, height):
                dy = y - oy
                for z in (b, e):
                    dz = z - oz
                    dep = ref + (dx * fx + dy * fy + dz * fz)
                    if dep < near or dep > far or not math.isfinite(dep):
                        continue
                    qx = dx * bxx + dy * bxy + dz * bxz
                    qy = dx * byx + dy * byy + dz * byz
                    if kind == 0.0:
                        px = ax + scale * qx / dep
                        py = ay - scale * qy / dep
                    else:
                        px = ax + scale * qx + offx
                        py = ay + scale * qy + offy
                    if not (math.isfinite(px) and math.isfinite(py)):
                        continue
                    left = min(left, px)
                    right = max(right, px)
                    top = min(top, py)
                    bottom = max(bottom, py)
        out.append(left < w + margin and right > -margin and top < h + margin and bottom > -margin)
    return out


class PythonBatch:
    def __init__(self, boxes):
        self.boxes = boxes

    def flags(self, c):
        return py_flags(self.boxes, c)


class NativeBatch:
    def __init__(self, boxes, lib):
        import ctypes as C

        self.lib = lib
        self.n = len(boxes)
        self.b = (C.c_double * (self.n * 5))(*(v for box in boxes for v in box))
        self.c = (C.c_double * 24)()
        self.f = (C.c_uint8 * self.n)()
        lib.cull.argtypes = [
            C.POINTER(C.c_double),
            C.c_size_t,
            C.POINTER(C.c_double),
            C.POINTER(C.c_uint8),
        ]
        lib.cull.restype = C.c_size_t

    def flags(self, c):
        self.c[:] = c
        self.lib.cull(self.b, self.n, self.c, self.f)
        return self.f


class BrowserBatch:
    def __init__(self, boxes):
        import js
        from pyodide.ffi import to_js

        self.to_js = to_js
        self.kernel = js.MapCullKernel.new(to_js([v for b in boxes for v in b]))

    def flags(self, c):
        result = self.kernel.flags(self.to_js(list(c)))
        return result.to_py()


# Start-up option for isolated benchmark runs and a recoverable fallback.
# A missing WASM module or unsupported input never prevents game launch.
def _mode() -> str:
    if sys.platform == "emscripten":
        try:
            import js

            v = str(getattr(js, "__driftAccelMode", "auto"))
            if v in {"off", "python", "auto"}:
                return v
        except Exception:
            return "python"
    return os.environ.get("DRIFT_ACCEL_MODE", "auto")


def _factory(name):
    mode = _mode()
    if mode != "auto":
        return None
    try:
        if sys.platform == "emscripten":
            import js

            if name == "map" and hasattr(js, "MapCullKernel"):
                return BrowserBatch
            if name == "ground" and hasattr(js, "GroundProjectKernel"):
                return BrowserPixels
        elif path := os.environ.get("DRIFT_ACCEL_NATIVE_DIR"):
            import ctypes

            lib = ctypes.CDLL(
                str(Path(path) / ("libmap_cull.so" if name == "map" else "libground_project.so"))
            )
            return (
                (lambda boxes: NativeBatch(boxes, lib))
                if name == "map"
                else (lambda pixels: NativePixels(pixels, lib))
            )
    except Exception:
        return None
    return None


class VisibilityCache:
    def __init__(self, world):
        self.keys, self.boxes = make_boxes(world)
        factory = _factory("map")
        self.backend = None
        if factory is not None:
            with suppress(Exception):
                self.backend = factory(self.boxes)

    def flags(self, camera, margin):
        c = camera_params(camera, margin)
        if c is None:
            return None
        if self.backend is not None and _mode() == "auto":
            try:
                return tuple(bool(v) for v in self.backend.flags(c))
            except Exception:
                self.close()
        return py_flags(self.boxes, c)

    def close(self):
        if self.backend is not None:
            try:
                if isinstance(self.backend, BrowserBatch):
                    self.backend.kernel.close()
            except Exception:
                pass
            self.backend = None

    def __deepcopy__(self, memo):
        # WorldData is copied for the ending scene; handles must never be shared.
        return None

    def __del__(self):
        self.close()


def visible_chunk_flags(world, camera, margin):
    if _mode() == "off" or type(camera) not in (CameraState, AffineCameraState):
        return None
    cache = getattr(world, "_visibility_acceleration_cache", None)
    if cache is None:
        cache = world._visibility_acceleration_cache = VisibilityCache(world)
    flags = cache.flags(camera, margin)
    if flags is None or len(flags) != len(cache.keys):
        return None
    return tuple(key for key, flag in zip(cache.keys, flags, strict=True) if flag)


def prepared_ground(camera, pixels, origin_x, origin_z, step_x, step_z, sample_step):
    c = camera_params(camera, 0.0)
    if c is None or type(camera) is not CameraState:
        return
    _, ox, oy, oz, rx, ry, rz, ux, uy, uz, fx, fy, fz, f, ax, ay, _, _, _, _, near, far, _, _ = c
    dy = 0.0 - oy
    finite = math.isfinite
    for col, row, char in pixels:
        if col % sample_step != 0 or row % sample_step != 0:
            continue
        dx = (origin_x + (col + 0.5) * step_x) - ox
        dz = (origin_z + (row + 0.5) * step_z) - oz
        dep = dx * fx + dy * fy + dz * fz
        if dep < near or dep > far or not finite(dep):
            continue
        r = dx * rx + dy * ry + dz * rz
        u = dx * ux + dy * uy + dz * uz
        px = ax + f * r / dep
        py = ay - f * u / dep
        if finite(px) and finite(py):
            yield int(px), int(py), col, row, char


class NativePixels:
    def __init__(self, pixels, lib):
        import ctypes as C

        self.n = len(pixels)
        self.lib = lib
        self.pixels = pixels
        self.coords = (C.c_double * (2 * self.n))(
            *(v for col, row, _ in pixels for v in (col, row))
        )
        self.cam = (C.c_double * 24)()
        self.params = (C.c_double * 5)()
        self.out = (C.c_double * (2 * self.n))()
        lib.project_pixels.argtypes = [
            C.POINTER(C.c_double),
            C.c_size_t,
            C.POINTER(C.c_double),
            C.POINTER(C.c_double),
            C.POINTER(C.c_double),
        ]
        lib.project_pixels.restype = None

    def call(self, c, p):
        self.cam[:] = c
        self.params[:] = p
        self.lib.project_pixels(self.coords, self.n, self.cam, self.params, self.out)
        return self.out


class BrowserPixels:
    def __init__(self, pixels):
        import js
        from pyodide.ffi import to_js

        self.to_js = to_js
        self.pixels = pixels
        self.kernel = js.GroundProjectKernel.new(
            to_js([v for col, row, _ in pixels for v in (col, row)])
        )

    def call(self, c, p):
        return self.kernel.project(self.to_js(list(c)), self.to_js(list(p))).to_py()

    def close(self):
        self.kernel.close()


# Static source tuples are immutable. Keep a bounded cache across map rebuilds.
_ground_cache: OrderedDict = OrderedDict()
_ground_runtime_failed = False
GROUND_CACHE_LIMIT = 16


def _close_pixels(kernel):
    if hasattr(kernel, "close"):
        with suppress(Exception):
            kernel.close()


def ground_pixels(camera, pixels, origin_x, origin_z, step_x, step_z, sample_step):
    """Return exact projection tuple iterator or None for original fallback.
    The batch is fully validated/materialized before any output is drawn.
    """
    global _ground_runtime_failed
    if (
        _mode() == "off"
        or type(camera) is not CameraState
        or type(sample_step) is not int
        or sample_step <= 0
    ):
        return None
    key = (id(pixels), sample_step)
    item = _ground_cache.get(key)
    if _mode() == "auto" and item is None and not _ground_runtime_failed:
        factory = _factory("ground")
        if factory is not None:
            kernel = None
            try:
                retained = (
                    pixels
                    if sample_step == 1
                    else tuple(
                        p for p in pixels if p[0] % sample_step == 0 and p[1] % sample_step == 0
                    )
                )
                kernel = factory(retained)
                item = _ground_cache[key] = (pixels, kernel)
                if len(_ground_cache) > GROUND_CACHE_LIMIT:
                    _, (_, old) = _ground_cache.popitem(last=False)
                    _close_pixels(old)
            except Exception:
                _ground_runtime_failed = True
                if kernel is not None:
                    _close_pixels(kernel)
    if item is not None and _mode() == "auto":
        _ground_cache.move_to_end(key)
        _, kernel = item
        try:
            arr = kernel.call(camera_params(camera, 0.0), (origin_x, origin_z, step_x, step_z, 1))
            if len(arr) != 2 * len(kernel.pixels):
                raise ValueError("projection length mismatch")
            return tuple(
                (int(x), int(y), col, row, char)
                for i, (col, row, char) in enumerate(kernel.pixels)
                if math.isfinite(x := arr[2 * i]) and math.isfinite(y := arr[2 * i + 1])
            )
        except Exception:
            _ground_cache.pop(key, None)
            _ground_runtime_failed = True
            _close_pixels(kernel)
    return prepared_ground(camera, pixels, origin_x, origin_z, step_x, step_z, sample_step)
