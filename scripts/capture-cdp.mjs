// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 Alex J Lennon. Assisted-by: Briar.
// h/t Hans Scharler — inspired by https://cheerlights.com/live/
// Private parent/child pipe: no TCP debugger, user profile or sandbox bypass.
export function connectCapturePipe(child) {
  let sequence = 0, pending = new Map(), chunks = [], bufferedBytes = 0, closedError;
  const rejectAll = error => {
    closedError = error;
    for (const { reject } of pending.values()) reject(error);
    pending.clear();
    chunks=[];bufferedBytes=0;
  };
  child.stdio[4].on('data', input => {
    if(closedError)return;
    const data=Buffer.isBuffer(input)?input:Buffer.from(input);
    let offset=0;
    while(offset<data.length){
      const end=data.indexOf(0,offset),part=data.subarray(offset,end<0?data.length:end);
      bufferedBytes+=part.length;
      // Preserve the32MiB response bound, including its NUL terminator. Scan
      // each incoming byte once; repeatedly flattening/scanning a growing22MiB
      // base64 reply made fragmented frame transfer quadratic in its size.
      if(bufferedBytes+(end<0?0:1)>32*1024*1024){
        rejectAll(new Error('Capture protocol response too large'));
        child.kill('SIGTERM');return;
      }
      if(part.length)chunks.push(part);
      if(end<0)return;
      const raw=(chunks.length===1?chunks[0]:Buffer.concat(chunks,bufferedBytes)).toString('utf8');
      chunks=[];bufferedBytes=0;offset=end+1;
      let message;
      try { message = JSON.parse(raw); }
      catch { rejectAll(new Error('Invalid capture protocol response')); return; }
      if(!message||typeof message!=='object'||Array.isArray(message)){
        rejectAll(new Error('Invalid capture protocol response'));return;
      }
      const request = pending.get(message.id);
      if (!request) continue;
      pending.delete(message.id);
      if (message.error) request.reject(new Error(message.error.message));
      else request.resolve(message.result);
    }
  });
  child.once('exit', () => rejectAll(new Error('Capture browser exited')));
  child.once('error', rejectAll);
  child.stdio[4].on('error', rejectAll);
  child.stdio[3].on('error', rejectAll);
  return (method, params = {}, sessionId) => new Promise((resolve, reject) => {
    if (closedError) { reject(closedError); return; }
    const id = ++sequence;
    pending.set(id, { resolve, reject });
    child.stdio[3].write(JSON.stringify({ id, method, params, ...(sessionId ? { sessionId } : {}) }) + '\0');
  });
}
