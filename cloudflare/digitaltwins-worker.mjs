// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
import {makeHandler as ambientHandler} from './worker.mjs';
import {ORIGIN, makeAuth, requireResource} from './digitaltwins-auth.mjs';
export {TallLamp} from './lamp-live.mjs';

export function makeHandler({authenticate=makeAuth(),now=Date.now,feed}={}) {
  return async (request,env) => {
    // The deployment approval must supply its real stop boundary; absence never
    // extends the legacy trial. The publisher keeps its independent HMAC check.
    const stopAt=Date.parse(env.DIGITALTWINS_STOP_AT || '');
    return ambientHandler({host:new URL(ORIGIN).hostname,publishHost:new URL(ORIGIN).hostname,
      stopAt,now,feed,viewerSession:async request=>{
        const auth=await authenticate(request,env);
        const response=requireResource(request,auth,'ambient-room');
        return response?{response}:{expiresAt:auth.expiresAt};
      }})(request,env);
  };
}
export default {fetch:makeHandler()};
