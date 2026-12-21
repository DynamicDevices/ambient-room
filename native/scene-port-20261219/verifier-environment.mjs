// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
// Parent -E does not remove interpreter controls from a child's environment.
export function verifierEnvironment(source=process.env){
 return Object.fromEntries(Object.entries(source).filter(([key])=>
  !key.startsWith('PYTHON')&&!['NODE_OPTIONS','NODE_PATH'].includes(key)));
}
