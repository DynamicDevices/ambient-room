// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
// Application cancellation only; signals do not grant or renew authority.
export function captureStopControl(source=process){
  const controller=new AbortController();let reason=null;
  const handlers=new Map(['SIGINT','SIGTERM'].map(name=>[name,()=>{
    if(controller.signal.aborted)return;
    reason=name;controller.abort();
  }]));
  for(const [name,handler]of handlers)source.once(name,handler);
  return {signal:controller.signal,get reason(){return reason;},
    dispose(){for(const [name,handler]of handlers)source.removeListener(name,handler);}};
}
