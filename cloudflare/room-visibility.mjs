// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. Explicit room visibility; unknown resources fail closed.
export const ROOM_VISIBILITY = Object.freeze({
  'ambient-room': 'public',
  'alsoldroom': 'public',
  'alsnewroom': 'public',
});
export function roomVisibility(resource, visibility = ROOM_VISIBILITY) {
  if (visibility === null || typeof visibility !== 'object' || !Object.hasOwn(ROOM_VISIBILITY, resource) || !Object.hasOwn(visibility, resource)) return null;
  const value = visibility[resource];
  return value === 'public' || value === 'private' ? value : null;
}
export function roomAccessLabel(resource, visibility = ROOM_VISIBILITY) {
  return roomVisibility(resource, visibility) === 'public'
    ? 'Public · no account needed.'
    : 'Private · verified account and permission required.';
}
