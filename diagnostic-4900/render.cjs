// SPDX-License-Identifier: BSD-2-Clause
const fs=require('node:fs');
const mbgl=require(process.env.MBGL_MODULE || '@maplibre/maplibre-gl-native');
async function render(spriteRatio,mapRatio,mode){
 const map=new mbgl.Map({ratio:mapRatio,request:(req,cb)=>fs.readFile(new URL(req.url).pathname.slice(1),(err,data)=>cb(err,{data}))});
 const style=JSON.parse(fs.readFileSync(`style${spriteRatio}.json`));
 if(mode==='expression') style.layers[1].paint['fill-pattern']=['get','pattern'];
 if(mode==='solid') style.layers[1].paint={'fill-color':'#00ff00','fill-antialias':false};
 map.load(style);
 const raw=await new Promise((resolve,reject)=>map.render({width:512,height:512,zoom:0,center:[0,0]},(err,buffer)=>err?reject(err):resolve(buffer)));
 map.release();
 const side=512*mapRatio;
 if(raw.length!==side*side*4) throw Error(`unexpected raw size ${raw.length}`);
 fs.writeFileSync(`s${spriteRatio}-m${mapRatio}-${mode}.rgba`,raw);
 function period(y,x0,x1){const colors=[]; for(let x=x0;x<x1;x++) colors.push(raw[(y*side+x)*4]>raw[(y*side+x)*4+2]); const edges=[]; for(let x=1;x<colors.length;x++) if(colors[x-1]!==colors[x])edges.push(x);return edges.slice(2).map((v,i)=>v-edges[i]);}
 console.log({spriteRatio,mapRatio,mode,centerRGBA:[...raw.subarray((256*mapRatio*side+256*mapRatio)*4,(256*mapRatio*side+256*mapRatio)*4+4)],background:period(32*mapRatio,0,side),fill:period(256*mapRatio,140*mapRatio,372*mapRatio),expectedPhysicalPeriod:64/spriteRatio*mapRatio});
}
(async()=>{for(const r of [1,2])for(const s of [1,2])for(const e of ['constant','expression','solid'])await render(s,r,e)})().catch(e=>{console.error(e);process.exitCode=1});
