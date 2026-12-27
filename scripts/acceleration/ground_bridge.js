class GroundProjectKernel {
 static async init(url) { this.e=(await WebAssembly.instantiate(await (await fetch(url)).arrayBuffer())).instance.exports }
 constructor(coords) {
  this.e=GroundProjectKernel.e;this.n=coords.length/2;
  this.b=this.e.alloc_f64(coords.length);this.c=this.e.alloc_f64(24);
  this.p=this.e.alloc_f64(5);this.o=this.e.alloc_f64(coords.length);
  new Float64Array(this.e.memory.buffer,this.b,coords.length).set(coords);
 }
 project(camera,params) {
  new Float64Array(this.e.memory.buffer,this.c,24).set(camera);
  new Float64Array(this.e.memory.buffer,this.p,5).set(params);
  this.e.project_pixels(this.b,this.n,this.c,this.p,this.o);
  return new Float64Array(this.e.memory.buffer,this.o,this.n*2).slice();
 }
 close(){this.e.free_f64(this.b,this.n*2);this.e.free_f64(this.c,24);this.e.free_f64(this.p,5);this.e.free_f64(this.o,this.n*2)}
}
globalThis.GroundProjectKernel=GroundProjectKernel;
