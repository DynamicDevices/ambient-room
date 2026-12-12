// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
import test from 'node:test';
import assert from 'node:assert/strict';
import {lampStatusCases,exportLampStatusProof} from '../scripts/export-lamp-status-proof.mjs';

test('only the tall-lamp status changes in the three original scene fixtures',()=>{
  const rows=lampStatusCases();
  assert.deepEqual(rows.map(row=>row.state),['off','unknown','unavailable']);
  const normalize=values=>values.map(row=>row.channel==='lights.tall'?{...row,value:'off'}:row);
  for(const row of rows){
    assert.equal(row.values.find(value=>value.channel==='lights.tall').value,row.state);
    assert.deepEqual(normalize(row.values),rows[0].values);
    assert.equal(row.values.find(value=>value.channel==='cheerlights.color').value,'unknown');
    for(const value of row.values.filter(value=>value.channel.startsWith('lights.'))){
      if(value.channel!=='lights.tall')assert.equal(value.value,'off');
    }
  }
});

test('capture refuses a missing or unbound scene digest before starting',async()=>{
  await assert.rejects(exportLampStatusProof('not-a-frozen-scene'));
  await assert.rejects(exportLampStatusProof(undefined));
});

test('explicit lighting/pose cases preserve nonlighting context and tall status',()=>{
  const baseline=lampStatusCases();
  const rows=lampStatusCases({seconds:9.75,mask:14,color:'#83c5ff'});
  for(const [index,row] of rows.entries()){
    assert.equal(row.values.find(value=>value.channel==='lights.tall').value,row.state);
    assert.equal(row.values.find(value=>value.channel==='cheerlights.color').value,'#83c5ff');
    assert.ok(row.values.filter(value=>value.channel.startsWith('lights.')&&value.channel!=='lights.tall').every(value=>value.value==='on'));
    const nonlighting=values=>values.filter(value=>!value.channel.startsWith('lights.')&&value.channel!=='cheerlights.color');
    assert.deepEqual(nonlighting(row.values),nonlighting(baseline[index].values));
  }
});

test('invalid phase, lamp mask or colour cannot start a capture',async()=>{
  for(const options of [{seconds:NaN},{seconds:16},{mask:1},{mask:15},{mask:1.5},{color:'red'},{color:null}]){
    await assert.rejects(exportLampStatusProof('a'.repeat(64),options));
  }
});
