// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
// Offline TrueType outlines and the scene's explicit texture commands only.
// No DOM, browser, native addon, font engine, network or graphics context.
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {boundInput} from './scene-inputs.mjs';
const fontPath='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf';
const licensePath='/usr/share/doc/fonts-dejavu-core/copyright';
export async function loadTextureFont(expectedSources=null){
 const read=path=>expectedSources?boundInput(path,expectedSources):readFile(path);
 const bytes=await read(fontPath),license=await read(licensePath);
 return {font:new OutlineFont(bytes),sources:Object.fromEntries([[fontPath,bytes],[licensePath,license]].map(([p,b])=>[p,createHash('sha256').update(b).digest('hex')]))};
}
export async function loadTextureFonts(expectedSources=null){
 const primary=await loadTextureFont(expectedSources),monoPath='/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf',mono=expectedSources?await boundInput(monoPath,expectedSources):await readFile(monoPath);
 return {...primary,monospace:new OutlineFont(mono),sources:{...primary.sources,[monoPath]:createHash('sha256').update(mono).digest('hex')}};
}
export class OutlineFont{
 constructor(bytes){
  this.b=bytes;assert.equal(bytes.readUInt32BE(0),0x10000,'TrueType required');this.tables={};
  for(let i=0;i<bytes.readUInt16BE(4);i++){
   const at=12+i*16,name=bytes.toString('ascii',at,at+4),start=bytes.readUInt32BE(at+8),length=bytes.readUInt32BE(at+12);
   assert(start+length<=bytes.length);this.tables[name]=bytes.subarray(start,start+length);
  }
  const {head,hhea,maxp,cmap}=this.tables;
  this.units=head.readUInt16BE(18);this.longLoca=head.readInt16BE(50)===1;
  this.ascent=hhea.readInt16BE(4);this.descent=hhea.readInt16BE(6);this.metrics=hhea.readUInt16BE(34);this.glyphs=maxp.readUInt16BE(4);
  assert(this.units>0&&this.metrics>0&&this.metrics<=this.glyphs);
  for(let i=0;i<cmap.readUInt16BE(2);i++){
   const p=4+i*8,platform=cmap.readUInt16BE(p),encoding=cmap.readUInt16BE(p+2),offset=cmap.readUInt32BE(p+4);
   if((platform===0||(platform===3&&encoding===1))&&cmap.readUInt16BE(offset)===4){this.cmap=cmap.subarray(offset,offset+cmap.readUInt16BE(offset+2));break;}
  }
  assert(this.cmap,'Unicode BMP cmap required');this.cache=new Map();
 }
 glyphId(code){
  const b=this.cmap,n=b.readUInt16BE(6)/2;
  for(let i=0;i<n;i++)if(code<=b.readUInt16BE(14+2*i)){
   if(code<b.readUInt16BE(16+2*n+2*i))return 0;
   const delta=b.readInt16BE(16+4*n+2*i),rangeAt=16+6*n+2*i,range=b.readUInt16BE(rangeAt);
   const id=range?b.readUInt16BE(rangeAt+range+2*(code-b.readUInt16BE(16+2*n+2*i))):code;
   return id===0&&range?0:(id+delta)&65535;
  }
  return 0;
 }
 glyph(code){
  if(this.cache.has(code))return this.cache.get(code);
  const id=this.glyphId(code);assert(id>0&&id<this.glyphs,'Missing glyph '+code);
  const advance=this.tables.hmtx.readUInt16BE(Math.min(id,this.metrics-1)*4),loc=this.tables.loca;
  const offset=this.longLoca?loc.readUInt32BE(id*4):loc.readUInt16BE(id*2)*2,end=this.longLoca?loc.readUInt32BE(id*4+4):loc.readUInt16BE(id*2+2)*2;
  const contours=[];
  if(end>offset){
   const b=this.tables.glyf.subarray(offset,end),count=b.readInt16BE(0);assert(count>=0&&count<128,'Composite glyph needs an explicit port');
   if(count){
    const ends=Array.from({length:count},(_,i)=>b.readUInt16BE(10+i*2)),n=ends.at(-1)+1;assert(n<=4096);
    let at=12+count*2+b.readUInt16BE(10+count*2);const flags=[];
    while(flags.length<n){const flag=b[at++];assert(flag!==undefined);flags.push(flag);if(flag&8){const repeats=b[at++];assert(flags.length+repeats<=n);for(let i=0;i<repeats;i++)flags.push(flag);}}
    const points=flags.map(flag=>({on:!!(flag&1),x:0,y:0}));
    for(const [axis,short,same]of [['x',2,16],['y',4,32]]){
     let value=0;for(let i=0;i<n;i++){const f=flags[i];if(f&short){assert(at<b.length);value+=(f&same?1:-1)*b[at++];}else if(!(f&same)){value+=b.readInt16BE(at);at+=2;}points[i][axis]=value;}
    }
    let start=0;for(const last of ends){contours.push(points.slice(start,last+1));start=last+1;}
   }
  }
  const result={advance,contours};this.cache.set(code,result);return result;
 }
}
function outlines(points,transform){
 const mid=(a,b)=>({x:(a.x+b.x)/2,y:(a.y+b.y)/2,on:true});
 let start,rest;
 if(points[0].on){start=points[0];rest=points.slice(1);}
 else if(points.at(-1).on){start=points.at(-1);rest=points.slice(0,-1);}
 else {start=mid(points.at(-1),points[0]);rest=points;}
 rest=[...rest,start];const output=[transform(start)];let current=start;
 for(let i=0;i<rest.length;i++){
  const p=rest[i];if(p.on){output.push(transform(p));current=p;continue;}
  const next=rest[i+1];assert(next);const target=next.on?next:mid(p,next);
  for(let j=1;j<=12;j++){const t=j/12,u=1-t;output.push(transform({x:u*u*current.x+2*u*t*p.x+t*t*target.x,y:u*u*current.y+2*u*t*p.y+t*t*target.y}));}
  current=target;if(next.on)i++;
 }
 return output;
}
const rgba=value=>{assert(/^#[0-9a-f]{6}(?:[0-9a-f]{2})?$/i.test(value),'Explicit six/eight-digit texture colour required: '+JSON.stringify(value).slice(0,120));return [1,3,5].map(i=>parseInt(value.slice(i,i+2),16)).concat(value.length===9?parseInt(value.slice(7,9),16):255);};
export function rasterTexture(texture,font,{monospace=null}={}){
 const {width:w,height:h}=texture;assert(Number.isInteger(w)&&Number.isInteger(h)&&w>0&&h>0&&w<=1024&&h<=1024);
 const pixels=Buffer.alloc(w*h*4),state={fillStyle:'#000000',strokeStyle:'#000000',lineWidth:1,font:'10px sans-serif',textAlign:'start',textBaseline:'alphabetic'};
 function rect(x,y,width,height,color,replace=false){
  assert([x,y,width,height].every(Number.isFinite)&&width>=0&&height>=0);
  for(let py=Math.max(0,Math.floor(y));py<Math.min(h,Math.ceil(y+height));py++)for(let px=Math.max(0,Math.floor(x));px<Math.min(w,Math.ceil(x+width));px++){
   const at=(py*w+px)*4;
   if(replace||color[3]===255){for(let c=0;c<4;c++)pixels[at+c]=color[c];continue;}
   const a=color[3]/255,old=pixels[at+3]/255,out=a+old*(1-a);
   for(let c=0;c<3;c++)pixels[at+c]=out?Math.round((color[c]*a+pixels[at+c]*old*(1-a))/out):0;
   pixels[at+3]=Math.round(out*255);
  }
 }
 function text(value,x,y,maxWidth=Infinity){
  assert(typeof value==='string'&&value.length<=512&&[x,y].every(Number.isFinite)&&maxWidth>0);
  const match=/^(\d+(?:\.\d+)?)px (sans-serif|monospace)$/.exec(state.font);assert(match,'Font requires explicit native port: '+state.font);
  const selected=match[2]==='monospace'?monospace:font;assert(selected,'Installed monospace font required');
  const size=Number(match[1]);assert(size>0&&size<=256);const scale=size/selected.units;
  const glyphs=Array.from(value,c=>selected.glyph(c.codePointAt(0))),advance=glyphs.reduce((sum,g)=>sum+g.advance,0)*scale,sx=scale*Math.min(1,maxWidth/(advance||1));
  const align=state.textAlign;assert(['left','start','center','right','end'].includes(align));
  let pen=x-(align==='center'?advance*sx/scale/2:['right','end'].includes(align)?advance*sx/scale:0);
  assert(['middle','alphabetic'].includes(state.textBaseline));const baseline=y+(state.textBaseline==='middle'?(selected.ascent+selected.descent)*scale/2:0),color=rgba(state.fillStyle);
  for(const glyph of glyphs){
   const polygons=glyph.contours.map(points=>outlines(points,p=>({x:pen+p.x*sx,y:baseline-p.y*scale}))),edges=[];
   for(const poly of polygons)for(let i=1;i<poly.length;i++)if(poly[i].y!==poly[i-1].y)edges.push([poly[i-1],poly[i]]);
   if(edges.length){
    const low=Math.max(0,Math.floor(Math.min(...edges.flat().map(p=>p.y)))),high=Math.min(h,Math.ceil(Math.max(...edges.flat().map(p=>p.y))));
    for(let py=low;py<high;py++){
     const coverage=new Float64Array(w);
     for(let sample=0;sample<4;sample++){
      const scan=py+(sample+.5)/4,crossings=[];
      for(const [a,b]of edges)if(scan>=Math.min(a.y,b.y)&&scan<Math.max(a.y,b.y))crossings.push({x:a.x+(scan-a.y)*(b.x-a.x)/(b.y-a.y),delta:b.y>a.y?1:-1});
      crossings.sort((a,b)=>a.x-b.x);let winding=0,left=0;
      for(const cross of crossings){if(winding!==0){const right=cross.x;for(let px=Math.max(0,Math.floor(left));px<Math.min(w,Math.ceil(right));px++)coverage[px]+=Math.max(0,Math.min(right,px+1)-Math.max(left,px))/4;}winding+=cross.delta;left=cross.x;}
      assert.equal(winding,0,'Open font contour');
     }
     for(let px=0;px<w;px++)if(coverage[px]>0&&color[3]>0){const a=Math.min(1,coverage[px])*color[3]/255,at=(py*w+px)*4,old=pixels[at+3]/255,out=a+old*(1-a);for(let c=0;c<3;c++)pixels[at+c]=Math.round((color[c]*a+pixels[at+c]*old*(1-a))/out);pixels[at+3]=Math.round(out*255);}
    }
   }
   pen+=glyph.advance*sx;
  }
 }
 for(const command of texture.commands){
  if(command.set){assert(Object.hasOwn(state,command.set),'Unsupported texture state '+command.set);state[command.set]=command.value;continue;}
  if(command.op==='fillRect')rect(...command.args,rgba(state.fillStyle));
  else if(command.op==='strokeRect'){
   const [x,y,width,height]=command.args,l=state.lineWidth;assert(Number.isFinite(l)&&l>0&&l<=256&&width>=l&&height>=l);
   const color=rgba(state.strokeStyle);rect(x-l/2,y-l/2,width+l,l,color);rect(x-l/2,y+height-l/2,width+l,l,color);rect(x-l/2,y+l/2,l,height-l,color);rect(x+width-l/2,y+l/2,l,height-l,color);
  }
  else if(command.op==='clearRect')rect(...command.args,[0,0,0,0],true);
  else if(command.op==='fillText')text(...command.args);
  else throw Error('Unsupported texture operation '+command.op);
 }
 return pixels;
}
