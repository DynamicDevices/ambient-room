// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
// Three exact-scene diagnostic captures, never a production status catalogue.
import assert from 'node:assert/strict';
import {mkdir,mkdtemp,writeFile} from 'node:fs/promises';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {join} from 'node:path';
import {createHash} from 'node:crypto';
import {withOfflineRoomCapture} from './offline-room-capture.mjs';
import {FIXTURE_LIGHTS,lightInteractionCases} from './room-light-fixtures.mjs';

export function lampStatusCases({seconds=1.25,mask=0,color='unknown'}={}){
  assert.ok(Number.isInteger(mask)&&mask>=0&&mask<=14&&!(mask&1),'Tall lamp must be off; other lamp bits only');
  assert.ok(typeof color==='string'&&(color==='unknown'||/^#[0-9a-f]{6}$/.test(color)),'Exact RGB or unknown required');
  const design=lightInteractionCases('pets',seconds);
  const baseline=design.rows.find(row=>row.id==='unknown-base');
  return ['off','unknown','unavailable'].map(state=>({state,
    values:baseline.values.map(row=>{
      const index=FIXTURE_LIGHTS.indexOf(row.channel);
      const value=row.channel==='lights.tall'?state:index>=0?(mask&(1<<index)?'on':'off'):
        row.channel==='cheerlights.color'?color:row.value;
      return {...row,value};
    })}));
}

export async function exportLampStatusProof(expectedScene,{seconds=1.25,mask=0,color='unknown'}={}){
  assert.match(expectedScene,/^[0-9a-f]{64}$/,'Exact frozen scene required');
  const cases=lampStatusCases({seconds,mask,color});
  const parent=fileURLToPath(new URL('../artifacts/full-room-production/',import.meta.url));
  await mkdir(parent,{recursive:true});
  const directory=await mkdtemp(join(parent,'lamp-status-'));
  return withOfflineRoomCapture(async({capture,sceneSha256,graphics})=>{
    assert.equal(sceneSha256,expectedScene,'Frozen scene changed; do not capture another version');
    const records=[];
    for(const row of cases){
      const bytes=await capture(row.values,seconds);
      assert.equal(bytes.length,1920*1080*4*2);
      const file=`tall-${row.state}.rgba16`;
      await writeFile(join(directory,file),bytes,{flag:'wx',mode:0o600});
      records.push({state:row.state,values:row.values,file,bytes:bytes.length,
                    sha256:createHash('sha256').update(bytes).digest('hex')});
      console.log(JSON.stringify({phase:'lamp-status-captured',state:row.state}));
    }
    const manifest={schema:1,kind:'ambient-room-lamp-status-proof',synthetic_fixture:true,
      complete:true,scene_sha256:sceneSha256,graphics,width:1920,height:1080,
      seconds,exposure:1.05,mask,color,records,
      qualification:'One fixed context/phase/light setting, not a general status atlas',
      credit:'h/t Hans Scharler — CheerLights Live / Dial-Up Dusk'};
    await writeFile(join(directory,'status.json'),JSON.stringify(manifest),{flag:'wx',mode:0o600});
    return {directory,manifest:join(directory,'status.json'),synthetic_fixture:true,complete:true,
            frames:3,encoder_started:false,live_acceptance:false};
  });
}

if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href){
  assert.ok([3,6].includes(process.argv.length),'Usage: export-lamp-status-proof.mjs FROZEN_SCENE_SHA256 [SECONDS MASK COLOR]');
  const options=process.argv.length===6?{seconds:Number(process.argv[3]),mask:Number(process.argv[4]),color:process.argv[5]}:{};
  console.log(JSON.stringify(await exportLampStatusProof(process.argv[2],options)));
}
