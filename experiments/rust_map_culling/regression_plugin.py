"""Only activated inside the isolated pytest process; no game file changes."""
from pathlib import Path
import ctypes
from drift_with_me.world import WorldData
from adapter import Adapter,NativeBatch,ORIGINAL
lib=ctypes.CDLL(str(Path(__file__).with_name('libmap_cull.so')))
count=0
def query(world,camera,margin):
    global count
    a=getattr(world,'_trial_rust_adapter',None)
    if a is None:
        a=world._trial_rust_adapter=Adapter(world, lambda boxes:NativeBatch(boxes,lib))
    actual=a.query(camera,margin)
    expected=ORIGINAL(world,camera,margin)
    assert actual==expected
    count+=1
    return actual
def pytest_configure(config):
    WorldData.query_visible_static_objects=query
def pytest_unconfigure(config):
    WorldData.query_visible_static_objects=ORIGINAL
    print(f'Rust vs original query calls: {count}')
