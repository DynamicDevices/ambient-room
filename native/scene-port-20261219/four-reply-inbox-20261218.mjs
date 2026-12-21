// GPL-3.0-or-later. Assisted-by: Briar.
// Split stream chunks without relaxing the original per-packet decoder.
import assert from 'node:assert/strict';
export class FourReplyInbox {
 constructor(parser){this.parser=parser;this.waiters=[];this.queued=[];this.prefix=Buffer.alloc(8);this.used=0;this.remaining=0;this.fatal=null;}
 next(){
  if(this.fatal)return Promise.reject(this.fatal);
  if(this.queued.length)return Promise.resolve(this.queued.shift());
  assert(this.waiters.length<4,'Four pending replies maximum');
  return new Promise((resolve,reject)=>this.waiters.push({resolve,reject}));
 }
 fail(error){this.fatal??=error;for(const waiter of this.waiters.splice(0))waiter.reject(this.fatal);this.queued.length=0;}
 push(data){
  if(this.fatal)return;
  try{
   let offset=0;
   while(offset<data.length){
    if(this.used<8){
     const n=Math.min(8-this.used,data.length-offset);data.copy(this.prefix,this.used,offset,offset+n);this.used+=n;offset+=n;
     if(this.used<8)continue;
     this.remaining=this.prefix.readUInt32BE(0)+this.prefix.readUInt32BE(4);
     assert.equal(this.parser.push(this.prefix),null);
    }
    const n=Math.min(this.remaining,data.length-offset);
    const packet=this.parser.push(data.subarray(offset,offset+n));offset+=n;this.remaining-=n;
    if(this.remaining===0){
     assert(packet);this.used=0;
     if(this.waiters.length)this.waiters.shift().resolve(packet);
     else{assert(this.queued.length<4,'Four queued replies maximum');this.queued.push(packet);}
    }else assert.equal(packet,null);
   }
  }catch(error){this.fail(error);}
 }
 end(){assert(!this.fatal&&this.used===0&&this.waiters.length===0&&this.queued.length===0,'Failed, partial or unconsumed reply');this.parser.end();}
}
