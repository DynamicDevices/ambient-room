// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
// Approximate metres, NOT measured dimensions. Bay is -Z; door end is +Z.
const anchor = (position, rotationY = 0) => Object.freeze({ position: Object.freeze(position), rotationY });
export const ROOM_LAYOUT = Object.freeze({
  workingCouch: anchor([1.65, 0, .33], Math.PI / 2),
  workingDesk: anchor([.72, 0, .1], Math.PI / 2),
  guestCouch: anchor([-.1, 0, 1.91]),
  guestDesk: anchor([-.25, 0, 1.04]),
  solderingDesk: anchor([-1.8, 0, .25], Math.PI / 2),
  printerReturn: anchor([-1.64, 0, -.92], Math.PI / 2),
  gamingChair: anchor([-.95, 0, .25], -Math.PI / 2),
  toolRacks: anchor([-2.17, 0, .99], Math.PI / 2),
  printerWardrobe: anchor([-1.79, 0, 1.69], Math.PI / 2),
});
export function placeRoomObject(object, name) {
  if (!Object.hasOwn(ROOM_LAYOUT, name)) throw new TypeError('Unknown room object');
  const { position, rotationY } = ROOM_LAYOUT[name];
  object.name = name;
  object.position.set(...position);
  object.rotation.y = rotationY;
  return object;
}
