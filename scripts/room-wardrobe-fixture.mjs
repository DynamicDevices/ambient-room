// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
// One explicit synthetic capture-context change, never a device command.
import assert from 'node:assert/strict';

export function withWardrobeFixture(values,pose=null){
  assert.ok(pose===null||pose==='open'||pose==='closed','Known wardrobe fixture required');
  assert.ok(Array.isArray(values),'Synthetic room records required');
  if(pose===null)return values;
  let matches=0;
  const result=values.map(row=>{
    assert.ok(row!==null&&typeof row==='object'&&!Array.isArray(row),'Synthetic room record required');
    if(row.channel!=='wardrobe.door')return row;
    matches++;return {...row,value:pose};
  });
  assert.equal(matches,1,'One exact wardrobe fixture record required');
  return result;
}

export function consumeWardrobeFixtureOption(args){
  assert.ok(Array.isArray(args));
  const matches=args.flatMap((value,index)=>value==='--wardrobe'?[index]:[]);
  assert.ok(matches.length<=1,'Only one wardrobe option is allowed');
  if(matches.length===0)return null;
  const index=matches[0];
  assert.ok(index>=2&&index+1<args.length,'Place --wardrobe POSE after the first two positional arguments');
  const pose=args[index+1];
  assert.ok(pose==='open'||pose==='closed','Known wardrobe fixture required');
  args.splice(index,2);
  return pose;
}
