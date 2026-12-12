// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
import test from 'node:test';
import assert from 'node:assert/strict';
import {playerIndicatorColor} from '../public/room-player-color.js';
import {drawRoomPlayer,playerSnapshot} from '../public/room-player-display.js';
test('only a fresh actual RGB value reaches the strict music-display renderer',()=>{
  assert.equal(playerIndicatorColor({fresh:true,value:'#aB12Cd'}),'#aB12Cd');
  for(const record of [null,undefined,{fresh:true,value:'unknown'},{fresh:true,value:'unavailable'},
    {fresh:false,value:'#aabbcc'},{fresh:true,value:'red'},{fresh:1,value:'#aabbcc'},{fresh:true,value:{}}]){
    assert.equal(playerIndicatorColor(record),null);
    const snapshot=playerSnapshot({playlist:[],positionSeconds:null,known:false});
    const context={fillRect(){},fillText(){}};
    assert.doesNotThrow(()=>drawRoomPlayer(context,snapshot,{cheerlightsColor:playerIndicatorColor(record)}));
  }
});
