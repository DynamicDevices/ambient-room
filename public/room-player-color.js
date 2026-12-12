// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
// Fresh unknown/unavailable is still not a colour. Keep wire observation intact.
export function playerIndicatorColor(record){
  return record?.fresh===true&&typeof record.value==='string'&&/^#[0-9a-f]{6}$/i.test(record.value)?record.value:null;
}
