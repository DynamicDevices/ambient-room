// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
import assert from 'node:assert/strict';
export function rendererBuildBinding(config){
 const b=config.build;
 assert(b?.complete&&b.cleanup_accepted,'Completed owned build required');
 assert(typeof config.binary==='string'&&config.binary.startsWith('/'));
 for(const hash of [b.candidate_sha256,b.tool_sha256])assert(/^[a-f0-9]{64}$/.test(hash??''),'Exact executable/tool SHA required');
 assert.equal(b.tool,'/usr/bin/c++');
 assert(Array.isArray(b.args)&&b.args.every(x=>typeof x==='string'));
 const output=b.args.indexOf('-o');assert(output>0&&b.args.filter(x=>x==='-o').length===1,'One exact compile output required');
 assert.equal(b.args[output+1],config.binary,'Build output must identify the rendered executable');
 return {binary:{path:config.binary,sha256:b.candidate_sha256},tool:{path:b.tool,sha256:b.tool_sha256},args:[...b.args]};
}
