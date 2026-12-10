// Node bridge tests the real browser-worker module without a user audio device.
import {parentPort} from 'node:worker_threads';
globalThis.self={postMessage:(message,transfer)=>parentPort.postMessage(message,transfer)};
await import('../../public/room-christmas-pcm-worker.js');
parentPort.on('message',data=>self.onmessage({data}));
