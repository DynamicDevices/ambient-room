// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
import assert from 'node:assert/strict';
import test from 'node:test';
import {spawnSync} from 'node:child_process';
import {readFileSync} from 'node:fs';
import {privateSourcePeer,privateSourceScope} from './native-private-source-scope.mjs';
test('narrowed original subscriber subscribes/reconnects to exactly17 and ignores colour',()=>{
 const code=`import sys,types,textwrap
sys.path.insert(0,sys.argv[1])
from room_mqtt import RoomSubscriber
from room_state import RoomState,TOPICS
observer=object.__new__(RoomSubscriber)
observer.state=RoomState();observer.running=False
observer.topics=tuple(TOPICS.values())
def require(ok,message):
 if not ok: raise AssertionError(message)
exec(textwrap.dedent(sys.stdin.read()))
class Client:
 def subscribe(self,topics):
  assert set(t for t,q in topics)==set(TOPICS.values())-{TOPICS['cheerlights.color']}
  assert len(topics)==17 and all(q==1 for t,q in topics)
  return 0,7
client=Client()
for _ in range(2):
 observer._connect(client,None,None,0)
 observer._subscribed(client,None,7,[1]*17)
 assert observer.state.connected
observer._message(client,None,types.SimpleNamespace(topic=TOPICS['cheerlights.color'],payload=b'not JSON'))
assert not observer.state.current
assert not observer.state.watermarks
observer.running=True
try: exec(textwrap.dedent(sys.argv[2]))
except AssertionError: pass
else: raise AssertionError('live scope mutation allowed')
print('17 exact subscriptions, reconnect, colour exclusion and pre-connect gate PASS')
`;
 const r=spawnSync('/usr/bin/python3',['-B','-c',code,new URL('../../scripts/guest/',import.meta.url).pathname,privateSourceScope],{input:privateSourceScope,encoding:'utf8',timeout:5000,maxBuffer:4096});
 assert.equal(r.status,0,r.stderr);
});
test('only original subscriber construction is changed; generated peer compiles',()=>{
 const source=readFileSync(new URL('../../scripts/guest/browser-room-peer.py',import.meta.url),'utf8'),candidate=privateSourcePeer(source);
 assert.equal(candidate.replace(privateSourceScope,''),source);
 const r=spawnSync('/usr/bin/python3',['-B','-c',"import sys;compile(sys.stdin.read(),'private-peer.py','exec')"],{input:candidate,encoding:'utf8',timeout:5000,maxBuffer:4096});assert.equal(r.status,0,r.stderr);
 assert.throws(()=>privateSourcePeer(''),/subscriber construction/);
});
