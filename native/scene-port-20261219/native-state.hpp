// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
// Strict bounded state-message decoder; no graphics, source or network access.
#pragma once
#include <array>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <istream>
#include <sstream>
#include <stdexcept>
#include <utility>
#include <vector>
namespace ambient_state {
inline void check(bool ok,const char* why){if(!ok)throw std::runtime_error(why);}
template<class T>T scalar(std::istream& in){T value{};in.read(reinterpret_cast<char*>(&value),sizeof value);check(bool(in),"Truncated state message");return value;}
struct Node {uint32_t id=0;bool visible=true;std::array<float,16> world{},normal{};};
struct Material {uint32_t id=0;bool visible=true;std::array<float,7> values{};};
struct Texture {uint32_t id=0,width=0,height=0;std::vector<unsigned char> rgba;};
// values: RGB/intensity/position/target/groundRGB/distance/decay/near/far/
// left/right/top/bottom/normalBias/bias/radius/shadowIntensity.
struct Light {uint32_t type=0,node=0;bool cast=false;std::array<float,25> v{};uint32_t width=0,height=0;};
struct Frame {uint32_t sequence=0;double seconds=0;std::vector<Node> nodes;std::vector<Material> materials;std::vector<Texture> textures;std::vector<Light> lights;float exposure=1;bool shadowDirty=false;};
inline Frame read(std::istream& wire,uint32_t expected,uint32_t nodeCount,uint32_t drawCount,const std::vector<std::pair<uint32_t,uint32_t>>& sizes,bool lit=false,int fps=20){
 check(fps==10||fps==20,"Explicit native state cadence required");
 check(nodeCount>0&&nodeCount<=10000&&drawCount>0&&drawCount<=10000&&sizes.size()<=64,"State asset bounds");
 const uint32_t length=scalar<uint32_t>(wire);check(length>=28&&length<=16777212,"State message byte bound");
 std::string bytes(length,'\0');wire.read(bytes.data(),length);check(bool(wire),"Truncated state body");std::istringstream in(bytes,std::ios::in|std::ios::binary);
 char magic[4]{};in.read(magic,4);check(std::memcmp(magic,lit?"ARF2":"ARF1",4)==0,"Wrong state message magic");
 Frame f;f.sequence=scalar<uint32_t>(in);f.seconds=scalar<double>(in);
 check(f.sequence==expected&&expected<uint32_t(fps*600)&&std::isfinite(f.seconds)&&f.seconds==expected/double(fps),"State sequence or profile timestamp mismatch");
 const auto nc=scalar<uint32_t>(in),dc=scalar<uint32_t>(in),tc=scalar<uint32_t>(in);
 check(nc<=nodeCount&&dc<=drawCount&&tc<=sizes.size(),"State update count bound");
 if(expected==0)check(nc==nodeCount&&dc==drawCount,"Initial state must cover every node/material");
 std::vector<bool> ns(nodeCount),ds(drawCount),ts(sizes.size());
 for(uint32_t i=0;i<nc;i++){
  Node n;n.id=scalar<uint32_t>(in);const auto visible=scalar<uint32_t>(in);check(n.id<nodeCount&&!ns[n.id]&&visible<=1,"Invalid or duplicate node update");ns[n.id]=true;n.visible=visible;
  for(auto& v:n.world){v=scalar<float>(in);check(std::isfinite(v),"Nonfinite world matrix");}
  for(auto& v:n.normal){v=scalar<float>(in);check(std::isfinite(v),"Nonfinite normal matrix");}f.nodes.push_back(n);
 }
 for(uint32_t i=0;i<dc;i++){
  Material m;m.id=scalar<uint32_t>(in);const auto visible=scalar<uint32_t>(in);check(m.id<drawCount&&!ds[m.id]&&visible<=1,"Invalid or duplicate material update");ds[m.id]=true;m.visible=visible;
  for(auto& v:m.values){v=scalar<float>(in);check(std::isfinite(v)&&v>=0,"Invalid material update");}check(m.values[6]<=1,"Invalid material opacity");f.materials.push_back(m);
 }
 for(uint32_t i=0;i<tc;i++){
  Texture t;t.id=scalar<uint32_t>(in);t.width=scalar<uint32_t>(in);t.height=scalar<uint32_t>(in);
  check(t.id<sizes.size()&&!ts[t.id]&&std::make_pair(t.width,t.height)==sizes[t.id],"Invalid or duplicate texture update");ts[t.id]=true;
  check(t.width>0&&t.height>0&&t.width<=1024&&t.height<=1024,"State texture dimensions");
  t.rgba.resize(size_t(t.width)*t.height*4);in.read(reinterpret_cast<char*>(t.rgba.data()),t.rgba.size());check(bool(in),"Truncated texture update");f.textures.push_back(std::move(t));
 }
 if(lit){
  f.exposure=scalar<float>(in);const auto dirty=scalar<uint32_t>(in),count=scalar<uint32_t>(in);
  check(std::isfinite(f.exposure)&&f.exposure>0&&f.exposure<=10&&dirty<=1&&count>0&&count<=16,"Invalid light header");
  f.shadowDirty=dirty;check(expected!=0||f.shadowDirty,"Initial shadows required");
  std::vector<bool> used(nodeCount);uint32_t pointShadows=0,sunShadows=0;
  for(uint32_t i=0;i<count;i++){
   Light l;l.type=scalar<uint32_t>(in);l.node=scalar<uint32_t>(in);const auto cast=scalar<uint32_t>(in);
   check(l.type>=1&&l.type<=3&&l.node<nodeCount&&!used[l.node]&&cast<=1,"Invalid or duplicate light");used[l.node]=true;l.cast=cast;
   for(auto& v:l.v){v=scalar<float>(in);check(std::isfinite(v),"Nonfinite light");}
   for(int j:{0,1,2,3,10,11,12,13,14,23,24})check(l.v[j]>=0,"Negative light property");
   check(l.v[24]<=1,"Invalid shadow intensity");
   if(l.cast)check(l.v[15]>0&&l.v[16]>l.v[15]&&l.v[18]>l.v[17]&&l.v[19]>l.v[20],"Invalid light volume");
   if(l.type==2)check(l.v[4]!=l.v[7]||l.v[5]!=l.v[8]||l.v[6]!=l.v[9],"Zero sun direction");
   if(l.type==3)check(l.v[4]!=0||l.v[5]!=0||l.v[6]!=0,"Zero hemisphere direction");
   l.width=scalar<uint32_t>(in);l.height=scalar<uint32_t>(in);
   if(l.cast){check(l.type!=3,"Hemisphere shadow unsupported");if(l.type==1){check(++pointShadows==1&&l.width==512&&l.height==512,"Point shadow layout changed");}else check(++sunShadows==1&&l.width==1024&&l.height==1024,"Sun shadow layout changed");}
   f.lights.push_back(l);
  }
 }
 check(in.peek()==std::char_traits<char>::eof(),"Unexpected state message tail");return f;
}
} // namespace ambient_state
