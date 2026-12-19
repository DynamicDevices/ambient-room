// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
// Native diagnostic policy only: preserve the complete original scene asset.
export function cleanRugPart(object){
 if(object.parent?.name!=='bayWindowRug')return null;
 if(object.name==='rugShagPile')return 'omit-raised-pile';
 if(object.name==='rugFlatBacking')return 'smooth-texture-average';
 return null;
}
export function averageRugColour(image){
 if(!(image?.data instanceof Uint8Array)||image.data.length!==image.width*image.height*4||!image.data.length)throw Error('Explicit RGBA rug texture required');
 const rgb=[0,0,0];
 for(let i=0;i<image.data.length;i+=4){
  if(image.data[i+3]!==255)throw Error('Opaque rug texture required');
  for(let c=0;c<3;c++)rgb[c]+=image.data[i+c];
 }
 return rgb.map(sum=>sum/(image.width*image.height*255));
}
