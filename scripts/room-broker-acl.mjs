// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
// Render only the fixed room topics. Deployment still needs exact signed scope
// and actual broker positive/negative tests; this function grants no access.
import {LIVE_ROOM_CHANNELS,roomTopic} from '../public/room-contract.js';

export function roomBrokerAcl({publisher,subscriber}={}) {
  for(const name of [publisher,subscriber]) {
    if(typeof name!=='string'||!/^[A-Za-z0-9_-]+$/.test(name))throw new TypeError('Single literal broker username required');
  }
  if(publisher===subscriber)throw new TypeError('Publisher and read-only subscriber must remain separate');
  const topics=Object.keys(LIVE_ROOM_CHANNELS).map(roomTopic);
  if(new Set(topics).size!==topics.length||topics.some(topic=>/[+#\s]/.test(topic)))throw new TypeError('Distinct exact room topics required');
  return `user ${publisher}\n${topics.map(topic=>`topic write ${topic}\n`).join('')}`
    +`user ${subscriber}\n${topics.map(topic=>`topic read ${topic}\n`).join('')}`;
}
