// Rust batch of DriftWithMe WorldData.chunk_may_be_visible, using f64.
// Camera coefficients are computed once in Python using the existing camera.
// Each box: min_x,min_z,max_x,max_z,height. Output is one byte per chunk.
// Camera: kind(0 perspective,1 affine), origin xyz, x basis xyz, y basis xyz,
// forward xyz, scale/focal length, screen anchor x/y, offset x/y,
// reference depth, near, far, width, height, margin.
#[no_mangle]
pub unsafe extern "C" fn cull(boxes: *const f64, n: usize, cam: *const f64, flags: *mut u8) -> usize {
    let b = std::slice::from_raw_parts(boxes, n*5);
    let c = std::slice::from_raw_parts(cam, 24);
    let f = std::slice::from_raw_parts_mut(flags,n);
    let mut count=0;
    for (i,a) in b.chunks_exact(5).enumerate(){
        let (mut l,mut t,mut r,mut d)=(f64::INFINITY,f64::INFINITY,f64::NEG_INFINITY,f64::NEG_INFINITY);
        let mut valid=false;
        for x in [a[0],a[2]] {
            for y in [0.0,a[4]] {
                for z in [a[1],a[3]] {
                    let dx=x-c[1];let dy=y-c[2];let dz=z-c[3];
                    let depth=c[19]+(dx*c[10]+dy*c[11]+dz*c[12]);
                    if !depth.is_finite() || depth < c[20] || depth > c[21] {continue;}
                    let qx=dx*c[4]+dy*c[5]+dz*c[6];
                    let qy=dx*c[7]+dy*c[8]+dz*c[9];
                    let (px,py)=if c[0]==0.0 {
                        (c[14]+c[13]*qx/depth,c[15]-c[13]*qy/depth)
                    } else {
                        (c[14]+c[13]*qx+c[16],c[15]+c[13]*qy+c[17])
                    };
                    if !(px.is_finite()&&py.is_finite()) {continue;}
                    valid=true;l=l.min(px);t=t.min(py);r=r.max(px);d=d.max(py);
                }
            }
        }
        // c[18] is margin; c[22],c[23] viewport
        let visible=valid && l<c[22]+c[18] && r> -c[18] && t<c[23]+c[18] && d> -c[18];
        f[i]=visible as u8;
        count+=visible as usize;
    }
    count
}
#[no_mangle]
pub extern "C" fn alloc_f64(n: usize)->*mut f64 {
    let b=vec![0.0_f64;n].into_boxed_slice(); Box::into_raw(b) as *mut f64
}
#[no_mangle]
pub extern "C" fn alloc_u8(n: usize)->*mut u8 {
    let b=vec![0_u8;n].into_boxed_slice(); Box::into_raw(b) as *mut u8
}
#[no_mangle]
pub unsafe extern "C" fn free_f64(p:*mut f64,n:usize){drop(Box::from_raw(std::ptr::slice_from_raw_parts_mut(p,n)))}
#[no_mangle]
pub unsafe extern "C" fn free_u8(p:*mut u8,n:usize){drop(Box::from_raw(std::ptr::slice_from_raw_parts_mut(p,n)))}
