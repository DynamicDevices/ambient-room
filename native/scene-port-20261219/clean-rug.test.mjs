// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
import test from 'node:test';
import assert from 'node:assert/strict';
import {cleanRugPart,averageRugColour} from './clean-rug.mjs';
test('only named rug pile is omitted; backing is retained and smoothed',()=>{
 const parent={name:'bayWindowRug'};
 assert.equal(cleanRugPart({name:'rugShagPile',parent}),'omit-raised-pile');
 assert.equal(cleanRugPart({name:'rugFlatBacking',parent}),'smooth-texture-average');
 for(const name of ['panda','riley','floor','rugShagPileOther'])assert.equal(cleanRugPart({name,parent}),null);
 assert.equal(cleanRugPart({name:'rugShagPile',parent:{name:'unrelated'}}),null);
});
test('smooth colour comes from original opaque texture, not white backing material',()=>{
 assert.deepEqual(averageRugColour({width:2,height:1,data:new Uint8Array([196,185,161,255,194,183,159,255])}),[195/255,184/255,160/255]);
 assert.throws(()=>averageRugColour({width:2,height:1,data:new Uint8Array(4)}));
 assert.throws(()=>averageRugColour({width:1,height:1,data:new Uint8Array(4)}));
});
