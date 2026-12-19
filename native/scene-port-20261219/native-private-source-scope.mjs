// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
// Current signed source window admits private channels, not public colour.
import assert from 'node:assert/strict';
export const privateSourceScope=`
            # Narrow this finite qualification only; original TLS, timestamps,
            # replay, disconnect and freshness checks are unchanged.
            require(not observer.running, 'scope must be set before connecting')
            observer.topics=tuple(topic for channel,topic in TOPICS.items() if channel!='cheerlights.color')
            require(len(observer.topics)==17 and TOPICS['cheerlights.color'] not in observer.topics, 'exact private source scope required')
`;
export function privateSourcePeer(source){
 const marker='            observer=RoomSubscriber(**config,password=password);password=None';
 assert.equal(source.split(marker).length,2,'Exactly one original subscriber construction');
 return source.replace(marker,marker+privateSourceScope);
}
