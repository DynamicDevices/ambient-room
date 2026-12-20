// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
// Alex accepted the smooth native carpet after rejecting the original messy
// pile. Preserve that explicit presentation override, not the old bump shading.
// Keep the complete original scene asset unchanged for attribution/provenance.
import assert from 'node:assert/strict';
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
export function requireNativeBumpPolicy(object,material){
 if(!material.bumpMap)return 'none';
 assert.equal(cleanRugPart(object),'smooth-texture-average','Unsupported native bump map');
 assert.equal(material.bumpMap,material.map,'Only the accepted rug texture may be smoothed');
 assert.equal(material.bumpScale,.002,'Accepted rug bump scale changed');
 return 'accepted-clean-rug-override';
}
