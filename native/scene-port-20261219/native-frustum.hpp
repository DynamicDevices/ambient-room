// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
#pragma once
#include <array>
namespace ambient_frustum {
inline bool intersects(const std::array<float,3>& center,float radiusSquared,const std::array<float,16>& m){
 for(int axis=0;axis<3;axis++)for(int sign:{-1,1}){
  const std::array<float,3> n={m[3]+sign*m[axis],m[7]+sign*m[4+axis],m[11]+sign*m[8+axis]};
  const float distance=n[0]*center[0]+n[1]*center[1]+n[2]*center[2]+m[15]+sign*m[12+axis];
  if(distance<0&&distance*distance>radiusSquared*(n[0]*n[0]+n[1]*n[1]+n[2]*n[2]))return false;
 }return true;
}
}
