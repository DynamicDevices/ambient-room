// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
#include "native-state.hpp"
#include "native-frustum.hpp"
#include "native-primitives.hpp"
#include "native-scene-profile.hpp"
#include <iostream>
#include <limits>
using namespace ambient_state;
template<class T>void put(std::string& out,T value){out.append(reinterpret_cast<const char*>(&value),sizeof value);}
std::string fixture(uint32_t sequence=0,bool duplicate=false,int fps=20){
 std::string body="ARF1";put(body,sequence);put(body,sequence/double(fps));put(body,uint32_t(duplicate?2:1));put(body,uint32_t(1));put(body,uint32_t(0));
 for(int i=0;i<(duplicate?2:1);i++){put(body,uint32_t(0));put(body,uint32_t(1));for(int j=0;j<32;j++)put(body,float(j%17==0?1:0));}
 put(body,uint32_t(0));put(body,uint32_t(1));for(int j=0;j<7;j++)put(body,float(1));std::string wire;put(wire,uint32_t(body.size()));return wire+body;
}
std::string litFixture(){
 auto body=fixture().substr(4);body.replace(0,4,"ARF2");put(body,1.05f);put(body,uint32_t(1));put(body,uint32_t(1));
 put(body,uint32_t(1));put(body,uint32_t(0));put(body,uint32_t(1));
 const std::array<float,25> values={1,1,1,12,1,2,3,0,0,0,0,0,0,5,2,.5,5,-5,5,5,-5,0,0,1,1};
 for(float x:values)put(body,x);put(body,uint32_t(512));put(body,uint32_t(512));std::string wire;put(wire,uint32_t(body.size()));return wire+body;
}
int main(){try{
 std::cerr<<"PORT_SCENE_GATE_READY\n"<<std::flush;std::string gate;std::getline(std::cin,gate);check(gate=="GONATIVE","Parser test gate");
 int passed=0;auto good=[&](const std::string& bytes,uint32_t sequence=0){std::istringstream wire(bytes,std::ios::in|std::ios::binary);auto f=read(wire,sequence,1,1,{});check(f.sequence==sequence,"Parser sequence");passed++;};
 auto bad=[&](std::string bytes,uint32_t expected=0){try{std::istringstream wire(bytes,std::ios::in|std::ios::binary);read(wire,expected,1,1,{});}catch(const std::exception&){passed++;return;}throw std::runtime_error("Invalid state accepted");};
 good(fixture());good(fixture(1),1);bad(fixture(1));bad(fixture(0,true));bad(fixture().substr(0,20));
 for(uint32_t sequence:{0u,1u}){std::istringstream wire(fixture(sequence,false,10),std::ios::in|std::ios::binary);check(read(wire,sequence,1,1,{},false,10).seconds==sequence/10.,"Native10 state timeline");}
 for(const auto sequence:{1u,6000u}){bool refused=false;try{std::istringstream wire(fixture(sequence,false,sequence==1?20:10),std::ios::in|std::ios::binary);read(wire,sequence,1,1,{},false,10);}catch(const std::exception&){refused=true;}check(refused,"Mixed/excessive native10 state accepted");}
 std::cout<<"NATIVE10_STATE_TESTS_PASS count=4\n";
 auto bytes=fixture();bytes[4]='X';bad(bytes);
 bytes=fixture();const uint32_t oversized=16777213;std::memcpy(bytes.data(),&oversized,4);bad(bytes);
 bytes=fixture();const double nan=std::numeric_limits<double>::quiet_NaN();std::memcpy(bytes.data()+12,&nan,8);bad(bytes);
 bytes=fixture();const float invalid=std::numeric_limits<float>::infinity();std::memcpy(bytes.data()+40,&invalid,4);bad(bytes);
 bytes=fixture();const uint32_t wrongId=1;std::memcpy(bytes.data()+32,&wrongId,4);bad(bytes);
 bytes=fixture();const uint32_t invalidBool=2;std::memcpy(bytes.data()+36,&invalidBool,4);bad(bytes);
 bytes=fixture();bytes.push_back('X');const uint32_t length=bytes.size()-4;std::memcpy(bytes.data(),&length,4);bad(bytes);
 auto lighting=[&](std::string bytes,bool shouldPass){bool accepted=false;try{std::istringstream wire(bytes,std::ios::in|std::ios::binary);auto f=read(wire,0,1,1,{},true);check(f.lights.size()==1&&f.exposure==1.05f,"Light values");accepted=true;}catch(const std::exception&){if(shouldPass)throw;}check(accepted==shouldPass,"Lighting refusal mismatch");passed++;};
 lighting(litFixture(),true);
 const size_t start=fixture().size();
 auto change=[&](size_t offset,auto value){auto b=litFixture();std::memcpy(b.data()+start+offset,&value,sizeof value);lighting(b,false);};
 change(0,nan); // corrupt exposure/header with nonfinite value
 change(4,uint32_t(0));change(8,uint32_t(17));change(12,uint32_t(0));change(16,uint32_t(1));change(20,uint32_t(2));
 change(24+15*4,0.f);change(24+16*4,.25f);change(24+25*4,uint32_t(256));
 lighting(litFixture().substr(0,litFixture().size()-1),false);
 check(passed==23,"Parser test count");std::cout<<"NATIVE_STATE_TESTS_PASS count="<<passed<<"\n";
 const std::array<float,16> identity={1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1};
 check(ambient_frustum::intersects({0,0,0},.01f,identity),"Center discarded");int frustum=1;
 for(int axis=0;axis<3;axis++)for(int sign:{-1,1}){std::array<float,3> center{};center[axis]=sign*1.05f;check(ambient_frustum::intersects(center,.01f,identity),"Intersecting sphere discarded");center[axis]=sign*1.2f;check(!ambient_frustum::intersects(center,.01f,identity),"Outside sphere accepted");frustum+=2;}
 auto affine=identity;affine[0]=-2;affine[4]=3;affine[12]=1.05f;check(ambient_frustum::intersects({0,0,0},.01f,affine),"Reflected/sheared touching sphere discarded");frustum++;
 affine[12]=3;check(!ambient_frustum::intersects({0,0,0},.01f,affine),"Translated outside sphere accepted");frustum++;
 std::cout<<"NATIVE_FRUSTUM_TESTS_PASS count="<<frustum<<"\n";
 using namespace ambient_primitives;
 check(valid(13,3)&&valid(segments,2)&&valid(strip,3)&&valid(loop,4)&&valid(sprite,6),"Valid native primitive refused");
 check(!valid(13,2)&&!valid(segments,3)&&!valid(strip,1)&&!valid(loop,0)&&!valid(sprite,4)&&!valid(strip|loop,4)&&!valid(32768,3),"Invalid native primitive accepted");
 std::cout<<"NATIVE_PRIMITIVE_TESTS_PASS count=12\n";
 for(const char* mode:{"--scene-live-diagnostic","--scene-live-qualification","--scene-live-native10-qualification","--scene-state-probe","--scene-state-headroom"})check(!ambient_profile::perspectivePreview(mode),"Live/dynamic output narrowed to perspective");
 check(ambient_profile::perspectivePreview("--scene-perspective-preview"),"Explicit perspective diagnostic unavailable");
 std::cout<<"NATIVE_PROJECTION_TESTS_PASS count=6\n";return 0;
}catch(const std::exception& e){std::cerr<<e.what()<<"\n";return 1;}}
