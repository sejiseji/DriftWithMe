class MapCullKernel {
  static async init(url) {
    this.wasm = (await WebAssembly.instantiate(await (await fetch(url)).arrayBuffer())).instance.exports;
  }
  constructor(boxes) {
    this.e=MapCullKernel.wasm;
    this.n=boxes.length/5;
    if(!Number.isInteger(this.n)) throw Error("invalid geometry");
    this.b=this.e.alloc_f64(boxes.length);this.c=this.e.alloc_f64(24);this.f=this.e.alloc_u8(this.n);
    new Float64Array(this.e.memory.buffer,this.b,boxes.length).set(boxes);
  }
  flags(camera) {
    if(camera.length!==24) throw Error("invalid camera");
    new Float64Array(this.e.memory.buffer,this.c,24).set(camera);
    this.e.cull(this.b,this.n,this.c,this.f);
    return new Uint8Array(this.e.memory.buffer,this.f,this.n).slice();
  }
  close() {
    this.e.free_f64(this.b,this.n*5);this.e.free_f64(this.c,24);this.e.free_u8(this.f,this.n);
  }
}
globalThis.MapCullKernel=MapCullKernel;
