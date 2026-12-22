const test=require('node:test'),assert=require('node:assert/strict'),vm=require('node:vm'),fs=require('node:fs');
function setup({library=true,fail=false}={}){
 const classes=new Set(),events={},paints=[];let raster=0;
 const vector={once:(name,fn)=>events[name]=fn,on:(name,fn)=>events[name]=fn,getLayer:()=>true,setPaintProperty:(...args)=>paints.push(args),getStyle:()=>({layers:[]})};
 const layer={addTo:()=>{if(fail)throw Error('No WebGL');return layer;},getMaplibreMap:()=>vector};
 const c={window:{maplibregl:library?{}:null},maplibregl:{},setTimeout:()=>1,clearTimeout:()=>{},L:{tileLayer:()=>({addTo:()=>raster++}),maplibreGL:()=>layer}};
 vm.createContext(c);vm.runInContext(fs.readFileSync('web/quiet-basemap.js','utf8'),c);
 const container={dataset:{},classList:{add:x=>classes.add(x),remove:x=>classes.delete(x)}};
 const map={getContainer:()=>container,removeLayer:()=>{}};
 c.addQuietBasemap(map);return{events,paints,classes,container,raster:()=>raster};
}
test('missing vector library keeps a functional raster basemap',()=>{const x=setup({library:false});assert.equal(x.raster(),1);assert.equal(x.container.dataset.basemapRenderer,'raster');});
test('MapLibre without supported() initializes and applies quiet cartography',()=>{const x=setup();x.events.load();assert.equal(x.raster(),0);assert.equal(x.container.dataset.basemapRenderer,'vector');assert.ok(x.paints.some(p=>p[0]==='park'));});
test('WebGL initialization failure falls back and removes vector filter override',()=>{const x=setup({fail:true});assert.equal(x.raster(),1);assert.equal(x.classes.size,0);});
