const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');const vm=require('node:vm');
function fixture({mobile=false,failCreate=false,supported=true}={}){
 const listeners={},calls={raster:0,vector:0,removed:0};let options,tileOptions,timer;
 const container={classList:{add(){},remove(){}},dataset:{}};
 const map={attributionControl:{addAttribution(){}},getContainer:()=>container,removeLayer(){calls.removed++;}};
 const vector={once:(name,fn)=>listeners[name]=fn,on:(name,fn)=>listeners[name]=fn,getLayer:()=>false,getStyle:()=>({layers:[]})};
 const sandbox={window:{devicePixelRatio:3,matchMedia:()=>({matches:mobile}),maplibregl:{supported:()=>supported}},
 L:{tileLayer:(_url,opts)=>{tileOptions=opts;return{addTo:()=>{calls.raster++;return 'raster';}};},
 maplibreGL:opts=>{options=opts;calls.vector++;if(failCreate)throw Error('GPU unavailable');return{addTo(){return this;},getMaplibreMap:()=>vector};}},
 setTimeout:fn=>{timer=fn;return 1;},clearTimeout:()=>{timer=null;}};
 vm.runInNewContext(fs.readFileSync('web/quiet-basemap.js','utf8'),sandbox);
 sandbox.addQuietBasemap(map);
 return{calls,listeners,container,options,tileOptions,timeout:()=>timer?.()};
}
test('phones never allocate a WebGL map and bound retained raster tiles',()=>{
 const f=fixture({mobile:true});assert.equal(f.calls.vector,0);assert.equal(f.calls.raster,1);assert.equal(f.tileOptions.keepBuffer,1);assert.equal(f.tileOptions.detectRetina,false);assert.equal(f.container.dataset.basemapRenderer,'raster');
});
test('desktop pixel density and vector tile cache are bounded',()=>{
 const f=fixture();assert.equal(f.options.pixelRatio,1.5);assert.equal(f.options.maxTileCacheSize,64);assert.equal(f.options.maxTileCacheZoomLevels,2);
});
test('post-load graphics loss replaces vector once without reloading the page',()=>{
 const f=fixture();f.listeners.load();f.listeners.webglcontextlost();f.listeners.webglcontextlost();assert.equal(f.calls.removed,1);assert.equal(f.calls.raster,1);assert.equal(f.container.dataset.basemapRenderer,'raster');
});
test('ordinary tile errors do not repeatedly replace a loaded map',()=>{
 const f=fixture();f.listeners.load();f.listeners.error({error:Error('tile missing')});assert.equal(f.calls.raster,0);f.listeners.error({error:Error('WebGL context lost')});assert.equal(f.calls.raster,1);
});
test('startup failures and unsupported WebGL use the same raster fallback',()=>{
 assert.equal(fixture({failCreate:true}).calls.raster,1);assert.equal(fixture({supported:false}).calls.vector,0);const f=fixture();f.timeout();assert.equal(f.calls.raster,1);
});
