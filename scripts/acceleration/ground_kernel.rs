// Exact batch of the existing perspective ground decal pixel projection.
// Output NaNs identify skipped pixels; order and integer truncation occur as previously.
#[no_mangle]
pub unsafe extern "C" fn project_pixels(coords:*const f64,n:usize,cam:*const f64,params:*const f64,out:*mut f64) {
 let b=std::slice::from_raw_parts(coords,n*2);
 let c=std::slice::from_raw_parts(cam,24);
 let p=std::slice::from_raw_parts(params,5);
 let o=std::slice::from_raw_parts_mut(out,n*2);
 for i in 0..n{
   let col=b[i*2];let row=b[i*2+1];
   o[i*2]=f64::NAN;o[i*2+1]=f64::NAN;
   if p[4]!=1.0 && (col%p[4]!=0.0 || row%p[4]!=0.0) {continue}
   let x=p[0]+(col+0.5)*p[2];let z=p[1]+(row+0.5)*p[3];
   let dx=x-c[1];let dy=0.0-c[2];let dz=z-c[3];
   let dep=dx*c[10]+dy*c[11]+dz*c[12];
   if dep<c[20]||dep>c[21]||!dep.is_finite(){continue}
   let r=dx*c[4]+dy*c[5]+dz*c[6];
   let u=dx*c[7]+dy*c[8]+dz*c[9];
   let px=c[14]+c[13]*r/dep;let py=c[15]-c[13]*u/dep;
   if px.is_finite()&&py.is_finite(){o[i*2]=px.trunc();o[i*2+1]=py.trunc();}
 }
}
#[no_mangle] pub extern "C" fn alloc_f64(n:usize)->*mut f64{Box::into_raw(vec![0.0_f64;n].into_boxed_slice()) as *mut f64}
#[no_mangle] pub unsafe extern "C" fn free_f64(p:*mut f64,n:usize){drop(Box::from_raw(std::ptr::slice_from_raw_parts_mut(p,n)))}
