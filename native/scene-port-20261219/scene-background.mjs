// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
import assert from 'node:assert/strict';
// Three.js Color.toArray() is already in its linear working colour space.
export function linearSceneBackground(scene){
 const values=scene.background?.toArray();
 assert(Array.isArray(values)&&values.length===3&&values.every(x=>Number.isFinite(x)&&x>=0&&x<=1),'Explicit bounded linear scene background required');
 return values;
}
