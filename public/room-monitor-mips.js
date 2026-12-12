// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
// Explicit sRGB byte mip storage, independent of GPU mipmap generation.
const decode=Float64Array.from({length:256},(_,byte)=>{
  const value=byte/255;return value<=.04045?value/12.92:((value+.055)/1.055)**2.4;
});
const roundEven=value=>{
  const lower=Math.floor(value),fraction=value-lower;
  return fraction===.5?lower+(lower%2):Math.round(value);
};
const encode=value=>roundEven(255*(value<=.0031308?value*12.92:1.055*value**(1/2.4)-.055));

export function monitorMipBytes(data,width,height){
  if(!(data instanceof Uint8Array||data instanceof Uint8ClampedArray)||!Number.isInteger(width)||!Number.isInteger(height)
    ||width<1||height<1||width>640||height>360||data.length!==width*height*4)throw new TypeError('Bounded RGBA monitor pixels required');
  for(let i=3;i<data.length;i+=4)if(data[i]!==255)throw new TypeError('Opaque monitor artwork required');
  const levels=[{width,height,data:new Uint8ClampedArray(data)}];
  while(width>1||height>1){
    const previous=levels.at(-1),nextWidth=Math.max(1,Math.floor(width/2)),nextHeight=Math.max(1,Math.floor(height/2));
    const next=new Uint8ClampedArray(nextWidth*nextHeight*4);
    for(let y=0;y<nextHeight;y++)for(let x=0;x<nextWidth;x++){
      // Centre-aligned bilinear box: exact2x2 mean for even dimensions, and
      // explicitly defined sampling for the smaller odd mip levels too.
      const sx=(x+.5)*width/nextWidth-.5,sy=(y+.5)*height/nextHeight-.5;
      const x0=Math.floor(sx),y0=Math.floor(sy),x1=Math.min(x0+1,width-1),y1=Math.min(y0+1,height-1),ax=sx-x0,ay=sy-y0;
      const offset=(y*nextWidth+x)*4;
      for(let c=0;c<3;c++){
        const a=decode[previous.data[(y0*width+x0)*4+c]],b=decode[previous.data[(y0*width+x1)*4+c]];
        const d=decode[previous.data[(y1*width+x0)*4+c]],e=decode[previous.data[(y1*width+x1)*4+c]];
        next[offset+c]=encode((a*(1-ax)+b*ax)*(1-ay)+(d*(1-ax)+e*ax)*ay);
      }
      next[offset+3]=255;
    }
    levels.push({width:nextWidth,height:nextHeight,data:next});width=nextWidth;height=nextHeight;
  }
  return levels;
}

export function monitorMipCanvases(canvas,canvasFactory){
  const levels=monitorMipBytes(canvas.getContext('2d').getImageData(0,0,canvas.width,canvas.height).data,canvas.width,canvas.height);
  return [canvas,...levels.slice(1).map(level=>{
    const mip=canvasFactory();mip.width=level.width;mip.height=level.height;
    const context=mip.getContext('2d'),image=context.createImageData(level.width,level.height);
    image.data.set(level.data);context.putImageData(image,0,0);return mip;
  })];
}
