// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
function localBounds(mesh) {
  mesh.geometry.computeBoundingBox();
  mesh.updateMatrix();
  return mesh.geometry.boundingBox.clone().applyMatrix4(mesh.matrix);
}

// Work in the couch's own coordinates, before its room rotation or guest scale.
// Geometry bounds include the extrusion bevel, and rotation changes the lowest
// corner. Positioning from nominal width/height embeds that corner in the seat.
export function settleCouchPillow(pillow, { backrest, supports, gap = .002 }) {
  if (!Number.isFinite(gap) || gap < 0 || !supports.length)
    throw new TypeError('Couch supports and a nonnegative clearance are required');
  const back = localBounds(backrest);
  let bounds = localBounds(pillow);
  pillow.position.z += back.min.z - gap - bounds.max.z;
  bounds = localBounds(pillow);
  const tops = supports.map(localBounds).filter(support =>
    support.max.x > bounds.min.x && support.min.x < bounds.max.x &&
    support.max.z > bounds.min.z && support.min.z < bounds.max.z);
  if (!tops.length) throw new RangeError('Pillow must remain over a couch support');
  pillow.position.y += Math.max(...tops.map(support => support.max.y)) + gap - bounds.min.y;
  pillow.updateMatrix();
  return pillow;
}
