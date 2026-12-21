// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
// Reuse the original tested exact packet-size/checksum FIFO, changing ONLY
// the explicit signed cadence. It performs no transport or native execution.
import assert from 'node:assert/strict';
import {NativePacketInbox} from './native-packet-inbox-10fps-20261218.mjs';
export class Native20PacketInbox extends NativePacketInbox {
 constructor({onPacket}={}){super({onPacket,maxPackets:4,maxBytes:16777216,cumulativeBytes:450000000});}
 record(line){
  if(/^#tb 0:/.test(line)){assert.equal(line,'#tb 0: 1/20','Exact20fps timestamp base');this.tb=true;return;}
  return super.record(line);
 }
}

// Original ten-fps decoder retains exact1/10 metadata, byte/checksum/FIFO gates.
export {NativePacketInbox as Native10PacketInbox};
