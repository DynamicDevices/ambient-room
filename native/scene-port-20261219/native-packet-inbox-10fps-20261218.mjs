// GPL-3.0-or-later. Assisted-by: Briar. h/t Hans Scharler.
// Match tee's documented framecrc packet size/checksum to raw H264 bytes.
// Pipe chunks are never interpreted as media packet boundaries.
import assert from 'node:assert/strict';
export function adler0(bytes){let a=0,b=0;for(let i=0;i<bytes.length;i++){a+=bytes[i];b+=a;if(i%4096===4095){a%=65521;b%=65521;}}return (((b%65521)<<16)|(a%65521))>>>0;}
export class NativePacketInbox{
 constructor({onPacket,maxPackets=4,maxBytes=16777216,cumulativeBytes=450000000}={}){assert.equal(typeof onPacket,'function');Object.assign(this,{onPacket,maxPackets,maxBytes,cumulativeBytes});this.parts=[];this.size=0;this.records=[];this.line='';this.next=0;this.emitted=0;this.total=0;this.tb=false;this.closed=false;}
 video(data){assert(!this.closed);assert(Buffer.isBuffer(data));this.total+=data.length;assert(this.total<=this.cumulativeBytes,'Cumulative video limit');assert(this.size+data.length<=this.maxPackets*this.maxBytes,'Bounded packet FIFO');this.parts.push(Buffer.from(data));this.size+=data.length;this.drain();}
 metadata(data){assert(!this.closed);this.line+=data.toString('utf8');assert(Buffer.byteLength(this.line)<=1048576,'Bounded metadata chunk');let at;while((at=this.line.search(/[\r\n]/))!==-1){const line=this.line.slice(0,at);assert(Buffer.byteLength(line)<=16384,'Metadata line limit');this.line=this.line.slice(at+1);this.record(line.trim());}assert(Buffer.byteLength(this.line)<=16384,'Metadata line limit');}
 record(line){
  if(!line||line==='NATIVE_GATE_READY')return;
  if(/^#tb 0:/.test(line)){assert.equal(line,'#tb 0: 1/10','Exact timestamp base');this.tb=true;return;}
  if(line.startsWith('#'))return;
  const m=line.match(/^0,\s*(-?\d+),\s*(-?\d+),\s*(\d+),\s*(\d+),\s*0x([a-f0-9]+)(?:,.*)?$/i);
  if(!m)return; // Genuine error text is retained by the native unit owner.
  assert(this.tb,'Timestamp base absent');const [dts,pts,duration,size]=m.slice(1,5).map(Number);
  assert.equal(dts,this.next,'Ordered DTS');assert.equal(pts,this.next,'Ordered PTS');assert.equal(duration,1,'Exact frame duration');assert(Number.isSafeInteger(size)&&size>0&&size<=this.maxBytes,'Packet size limit');assert(this.records.length<this.maxPackets,'Four packet metadata bound');
  this.records.push({sequence:this.next++,size,checksum:parseInt(m[5],16)>>>0});this.drain();
 }
 take(size){const out=Buffer.allocUnsafe(size);let offset=0;while(offset<size){const part=this.parts[0],n=Math.min(part.length,size-offset);part.copy(out,offset,0,n);offset+=n;if(n===part.length)this.parts.shift();else this.parts[0]=part.subarray(n);}this.size-=size;return out;}
 drain(){while(this.records.length&&this.size>=this.records[0].size){const r=this.records.shift(),payload=this.take(r.size);assert.equal(adler0(payload),r.checksum,'Encoded packet checksum');this.emitted++;this.onPacket({...r,payload});}}
 finish(expected){assert(!this.closed);this.closed=true;assert.equal(this.line.trim(),'','Truncated metadata line');assert.equal(this.records.length,0,'Missing video bytes');assert.equal(this.size,0,'Unaccounted video bytes');assert.equal(this.emitted,expected,'Exact packet count');assert.equal(this.next,expected);return{frames:this.emitted,bytes:this.total};}
}
