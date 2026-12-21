// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
#pragma once
#include <cstdint>
namespace ambient_primitives {
constexpr uint32_t segments=2048,strip=4096,loop=8192,sprite=16384;
constexpr uint32_t mask=segments|strip|loop|sprite;
inline bool valid(uint32_t flags,uint32_t count){
 if(!count||flags>32767)return false;
 const auto kind=flags&mask;
 if(kind==segments)return count%2==0;
 if(kind==strip||kind==loop)return count>=2;
 if(kind==0||kind==sprite)return count%3==0;
 return false;
}
}
