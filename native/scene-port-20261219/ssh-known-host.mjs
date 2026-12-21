// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
import assert from 'node:assert/strict';
export function knownHostName(host,port){
 assert(typeof host==='string'&&host.length>0&&!/[\s\[\]]/.test(host));
 assert(Number.isSafeInteger(port)&&port>=1&&port<=65535);
 return port===22?host:'['+host+']:'+port;
}
