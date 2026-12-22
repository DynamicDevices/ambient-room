// SPDX-License-Identifier: GPL-3.0-or-later
// Assisted-by: Briar. h/t Hans Scharler — CheerLights Live.
// Native geometry bring-up ONLY. No accepted-material, source or stream claim.
#include <EGL/egl.h>
#include <EGL/eglext.h>
#include <GLES3/gl3.h>
#include <array>
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <fstream>
#include <iostream>
#include <memory>
#include <stdexcept>
#include <string>
#include <vector>
#include <unistd.h>
#include "native-state.hpp"
#include "native-frustum.hpp"
static void require(bool value,const char* why){if(!value)throw std::runtime_error(why);}
using V=std::array<float,3>;using M=std::array<float,16>;
static V sub(V a,V b){return {a[0]-b[0],a[1]-b[1],a[2]-b[2]};}
static V cross(V a,V b){return {a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]};}
static float dot(V a,V b){return a[0]*b[0]+a[1]*b[1]+a[2]*b[2];}
static V unit(V a){float length=std::sqrt(dot(a,a));require(length>0,"Zero view vector");for(auto& x:a)x/=length;return a;}
static M mul(M a,M b){M out{};for(int c=0;c<4;c++)for(int r=0;r<4;r++)for(int k=0;k<4;k++)out[c*4+r]+=a[k*4+r]*b[c*4+k];return out;}
static M view(V eye,V forward,V up){V f=unit(forward),s=unit(cross(f,up)),u=cross(s,f);return {s[0],u[0],-f[0],0,s[1],u[1],-f[1],0,s[2],u[2],-f[2],0,-dot(s,eye),-dot(u,eye),dot(f,eye),1};}
static GLuint shader(GLenum type,const char* source){GLuint s=glCreateShader(type);glShaderSource(s,1,&source,nullptr);glCompileShader(s);GLint ok=0;glGetShaderiv(s,GL_COMPILE_STATUS,&ok);if(!ok){char log[4096];glGetShaderInfoLog(s,sizeof log,nullptr,log);std::cerr<<log;throw std::runtime_error("Native shader compilation failed");}return s;}
static GLuint program(const char* vertex,const char* fragment){GLuint vs=shader(GL_VERTEX_SHADER,vertex),fs=shader(GL_FRAGMENT_SHADER,fragment),p=glCreateProgram();glAttachShader(p,vs);glAttachShader(p,fs);glLinkProgram(p);GLint ok=0;glGetProgramiv(p,GL_LINK_STATUS,&ok);glDeleteShader(vs);glDeleteShader(fs);require(ok,"Native shader link failed");return p;}
static void protection(){
 require(getuid()==1000&&geteuid()==1000,"Wrong native UID");std::ifstream status("/proc/self/status");std::string line;int checked=0;
 while(std::getline(status,line)){
  for(auto key:{"CapEff:","CapPrm:","CapInh:","CapAmb:"})if(line.rfind(key,0)==0){auto tail=line.substr(std::strlen(key));require(tail.find_first_not_of(" \t0")==std::string::npos,"Nonzero native capability");checked++;}
  if(line.rfind("NoNewPrivs:",0)==0){require(std::stoi(line.substr(11))==1,"Native NoNewPrivs missing");checked++;}
  if(line.rfind("Seccomp:",0)==0){require(std::stoi(line.substr(8))==2,"Native seccomp missing");checked++;}
  if(line.rfind("Seccomp_filters:",0)==0){require(std::stoi(line.substr(16))>=1,"Native filters missing");checked++;}
 }
 require(checked==7,"Incomplete native protection proof");
}
struct Draw{GLuint vao=0,vbo=0;uint32_t count=0,texture=0xffffffff,flags=13,node=0;bool visible=true;std::array<float,7> material{};float roughness=1,metalness=0;V center{};float radiusSquared=0;};
// Test a local bounding sphere against exact model-view-projection planes.
// The unnormalised comparison remains conservative under nonuniform scale
// and shear. It cannot discard an intersecting triangle or shadow caster.
static bool inFrustum(const Draw& d,const M& m){
 if(d.flags&1024)return true;
 return ambient_frustum::intersects(d.center,d.radiusSquared,m);
}
template<class T>static T read(std::ifstream& in){T value{};in.read(reinterpret_cast<char*>(&value),sizeof value);require(bool(in),"Truncated native asset");return value;}
#include "gpu-surface-probe.hpp"
#include "native-primitives.hpp"
#include "native-scene-profile.hpp"
#include "native-lighting.hpp"
int main(int argc,char** argv){
 try{
  const bool surfaceProbe=argc==2&&std::string(argv[1])=="--gpu-surface-probe";
  const bool liveStartup=argc==3&&std::string(argv[1])=="--scene-live-native10-startup";
  const bool native10=liveStartup||(argc==3&&std::string(argv[1])=="--scene-live-native10-qualification");
  const bool livePackets=native10||(argc==3&&(std::string(argv[1])=="--scene-live-diagnostic"||std::string(argv[1])=="--scene-live-qualification"));
  const bool dynamic=livePackets||(argc==3&&(std::string(argv[1])=="--scene-state-probe"||std::string(argv[1])=="--scene-state-headroom"));
  const bool perspectivePreview=argc==3&&ambient_profile::perspectivePreview(argv[1]);
  const bool sceneEncode=dynamic||perspectivePreview||(argc==3&&(std::string(argv[1])=="--scene-encode-probe"||std::string(argv[1])=="--scene-headroom"));
  require(surfaceProbe||sceneEncode||(argc==3&&std::string(argv[1])=="--geometry-diagnostic"),"Only explicit finite native diagnostics supported");
  protection();std::cerr<<"PORT_SCENE_GATE_READY\n"<<std::flush;std::string gate;std::getline(std::cin,gate);require(gate=="GONATIVE","Native render gate refused");protection();
  auto devicesFn=reinterpret_cast<PFNEGLQUERYDEVICESEXTPROC>(eglGetProcAddress("eglQueryDevicesEXT"));
  auto deviceString=reinterpret_cast<PFNEGLQUERYDEVICESTRINGEXTPROC>(eglGetProcAddress("eglQueryDeviceStringEXT"));
  auto displayFn=reinterpret_cast<PFNEGLGETPLATFORMDISPLAYEXTPROC>(eglGetProcAddress("eglGetPlatformDisplayEXT"));
  require(devicesFn&&deviceString&&displayFn,"Native EGL device API unavailable");
  EGLint count=0;require(devicesFn(0,nullptr,&count)&&count>0,"No EGL devices");std::vector<EGLDeviceEXT> devices(count);require(devicesFn(count,devices.data(),&count),"EGL device enumeration failed");EGLDisplay display=EGL_NO_DISPLAY;
  for(auto device:devices){const char* path=deviceString(device,EGL_DRM_RENDER_NODE_FILE_EXT);if(path&&std::string(path)=="/dev/dri/renderD128")display=displayFn(EGL_PLATFORM_DEVICE_EXT,device,nullptr);}
  require(display!=EGL_NO_DISPLAY,"Exact Intel render device unavailable");EGLint major=0,minor=0;require(eglInitialize(display,&major,&minor),"Native EGL initialization failed");require(eglBindAPI(EGL_OPENGL_ES_API),"GLES API unavailable");
  EGLint configAttrs[]={EGL_SURFACE_TYPE,EGL_PBUFFER_BIT,EGL_RENDERABLE_TYPE,EGL_OPENGL_ES3_BIT,EGL_RED_SIZE,8,EGL_GREEN_SIZE,8,EGL_BLUE_SIZE,8,EGL_DEPTH_SIZE,24,EGL_NONE};EGLConfig config{};EGLint configs=0;require(eglChooseConfig(display,configAttrs,&config,1,&configs)&&configs==1,"Native GLES config unavailable");
  EGLint contextAttrs[]={EGL_CONTEXT_CLIENT_VERSION,3,EGL_NONE};EGLContext context=eglCreateContext(display,config,EGL_NO_CONTEXT,contextAttrs);require(context!=EGL_NO_CONTEXT,"Native GLES context unavailable");
  EGLint surfaceAttrs[]={EGL_WIDTH,1,EGL_HEIGHT,1,EGL_NONE};EGLSurface surface=eglCreatePbufferSurface(display,config,surfaceAttrs);require(surface!=EGL_NO_SURFACE&&eglMakeCurrent(display,surface,surface,context),"Native GLES make-current failed");
  const char* renderer=reinterpret_cast<const char*>(glGetString(GL_RENDERER));require(renderer,"No native renderer identity");std::string rendererName(renderer);require(rendererName.find("Intel")!=std::string::npos&&rendererName.find("llvmpipe")==std::string::npos&&rendererName.find("softpipe")==std::string::npos,"Native hardware rendering not established");
  std::cerr<<"PORT_SCENE_GPU_READY "<<rendererName<<"\n"<<std::flush;
  if(surfaceProbe){gpuSurfaceProbe(display);eglMakeCurrent(display,EGL_NO_SURFACE,EGL_NO_SURFACE,EGL_NO_CONTEXT);eglDestroySurface(display,surface);eglDestroyContext(display,context);eglTerminate(display);return 0;}
  std::ifstream in(argv[2],std::ios::binary);char magic[4]{};in.read(magic,4);const bool lit=std::memcmp(magic,"ART5",4)==0;const bool animated=lit||std::memcmp(magic,"ART3",4)==0;const bool textured=std::memcmp(magic,"ART2",4)==0||animated;require(dynamic?animated:!animated&&(textured||std::memcmp(magic,"ARG1",4)==0),"Wrong native geometry format");uint32_t drawCount=read<uint32_t>(in);require(drawCount>0&&drawCount<=10000,"Native draw bound exceeded");std::vector<Draw> draws;draws.reserve(drawCount);uint64_t totalVertices=0;V background={.19f,.21f,.25f};
  std::vector<GLuint> textures;std::vector<std::pair<uint32_t,uint32_t>> textureSizes;
  std::vector<ambient_state::Node> nodes(1);const M identity={1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1};nodes[0].world=nodes[0].normal=identity;
  if(textured){
   const auto textureCount=read<uint32_t>(in);require(textureCount<=64,"Native texture count bound exceeded");uint64_t textureBytes=0;
   if(dynamic){const auto nodeCount=read<uint32_t>(in);require(nodeCount>0&&nodeCount<=10000,"Native state node bound");nodes.resize(nodeCount);}
   if(lit)for(auto& channel:background){channel=read<float>(in);require(std::isfinite(channel)&&channel>=0&&channel<=1,"Invalid linear scene background");}
   for(uint32_t i=0;i<textureCount;i++){
    auto width=read<uint32_t>(in),height=read<uint32_t>(in),wrapS=read<uint32_t>(in),wrapT=read<uint32_t>(in),srgb=read<uint32_t>(in);
    require(width>0&&height>0&&width<=1024&&height<=1024&&srgb<=1,"Invalid native texture dimensions/colour");
    auto wrap=[](uint32_t value)->GLint{require(value>=1000&&value<=1002,"Unknown texture wrap");return value==1000?GL_REPEAT:value==1001?GL_CLAMP_TO_EDGE:GL_MIRRORED_REPEAT;};
    const GLint s=wrap(wrapS),t=wrap(wrapT);textureSizes.push_back({width,height});textureBytes+=uint64_t(width)*height*4;require(textureBytes<=16777216,"Native texture byte bound exceeded");
    std::vector<unsigned char> pixels(size_t(width)*height*4);in.read(reinterpret_cast<char*>(pixels.data()),pixels.size());require(bool(in),"Truncated texture pixels");
    GLuint texture=0;glGenTextures(1,&texture);glBindTexture(GL_TEXTURE_2D,texture);glTexImage2D(GL_TEXTURE_2D,0,srgb?GL_SRGB8_ALPHA8:GL_RGBA8,width,height,0,GL_RGBA,GL_UNSIGNED_BYTE,pixels.data());glGenerateMipmap(GL_TEXTURE_2D);glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MIN_FILTER,GL_LINEAR_MIPMAP_LINEAR);glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MAG_FILTER,GL_LINEAR);glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_WRAP_S,s);glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_WRAP_T,t);textures.push_back(texture);
   }
  }
  for(uint32_t i=0;i<drawCount;i++){
   Draw d;d.count=read<uint32_t>(in);for(auto& value:d.material){value=read<float>(in);require(std::isfinite(value),"Invalid native material");}
   if(textured){d.texture=read<uint32_t>(in);d.flags=read<uint32_t>(in);require((d.texture==0xffffffff||d.texture<textures.size())&&d.flags<=(lit?32767u:63u)&&(!(d.flags&32)||d.texture!=0xffffffff),"Invalid native material flags/texture");}
   require(ambient_primitives::valid(d.flags,d.count),"Invalid native primitive/count");require(!(d.flags&ambient_primitives::mask)||!(d.flags&(64|128)),"Non-mesh shadows need an explicit native port");
   if(dynamic){d.node=read<uint32_t>(in);require(d.node<nodes.size(),"Invalid draw node");}
   if(lit){d.roughness=read<float>(in);d.metalness=read<float>(in);require(std::isfinite(d.roughness)&&std::isfinite(d.metalness)&&d.roughness>=0&&d.roughness<=1&&d.metalness>=0&&d.metalness<=1,"Invalid physical material");}
   const size_t components=textured?8:6,stride=components*4;require(totalVertices+d.count<=1000000,"Native vertex bound exceeded");
   auto position=in.tellg();in.seekg(0,std::ios::end);auto end=in.tellg();require(end>=position&&uint64_t(end-position)>=uint64_t(d.count)*stride,"Native geometry exceeds remaining asset");in.seekg(position);
   std::vector<float> vertices(size_t(d.count)*components);in.read(reinterpret_cast<char*>(vertices.data()),vertices.size()*sizeof(float));require(bool(in),"Truncated native vertices");for(auto value:vertices)require(std::isfinite(value),"Invalid native vertex");
   V minimum={vertices[0],vertices[1],vertices[2]},maximum=minimum;
   for(size_t j=0;j<vertices.size();j+=components)for(int k=0;k<3;k++){minimum[k]=std::min(minimum[k],vertices[j+k]);maximum[k]=std::max(maximum[k],vertices[j+k]);}
   for(int k=0;k<3;k++)d.center[k]=(minimum[k]+maximum[k])*.5f;
   for(size_t j=0;j<vertices.size();j+=components){V delta={vertices[j]-d.center[0],vertices[j+1]-d.center[1],vertices[j+2]-d.center[2]};d.radiusSquared=std::max(d.radiusSquared,dot(delta,delta));}
   d.radiusSquared=d.radiusSquared*1.00001f+1.e-10f; // outward float-rounding margin
   glGenVertexArrays(1,&d.vao);glBindVertexArray(d.vao);glGenBuffers(1,&d.vbo);glBindBuffer(GL_ARRAY_BUFFER,d.vbo);glBufferData(GL_ARRAY_BUFFER,vertices.size()*sizeof(float),vertices.data(),GL_STATIC_DRAW);glEnableVertexAttribArray(0);glVertexAttribPointer(0,3,GL_FLOAT,GL_FALSE,stride,nullptr);glEnableVertexAttribArray(1);glVertexAttribPointer(1,3,GL_FLOAT,GL_FALSE,stride,reinterpret_cast<void*>(12));if(textured){glEnableVertexAttribArray(2);glVertexAttribPointer(2,2,GL_FLOAT,GL_FALSE,stride,reinterpret_cast<void*>(24));}totalVertices+=d.count;draws.push_back(d);
  }
  require(in.peek()==std::char_traits<char>::eof(),"Unexpected native asset tail");
  const char* vs="#version 300 es\nlayout(location=0)in vec3 position;layout(location=1)in vec3 normal;layout(location=2)in vec2 uv;uniform mat4 vp,model,normalModel;out vec3 wn;out vec2 texuv;void main(){wn=mat3(normalModel)*normal;texuv=uv;gl_Position=vp*model*vec4(position,1.);}";
  const char* fs="#version 300 es\nprecision highp float;in vec3 wn;in vec2 texuv;uniform vec3 base,emissive;uniform sampler2D diffuseMap;uniform bool mapped,basic,toneMapped,emissiveMapped;uniform float opacity;out vec4 color;void main(){vec4 texel=mapped?texture(diffuseMap,texuv):vec4(1.);vec3 n=normalize(wn);float l=basic?1.:.35+.55*max(dot(n,normalize(vec3(.4,.8,.2))),0.)+.2*max(n.y,0.);vec3 c=base*texel.rgb*l+emissive*(emissiveMapped?texel.rgb:vec3(1.));if(toneMapped)c=clamp((c*(2.51*c+.03))/(c*(2.43*c+.59)+.14),0.,1.);c=mix(12.92*c,1.055*pow(max(c,vec3(0.)),vec3(1./2.4))-.055,step(vec3(.0031308),c));color=vec4(c,opacity*texel.a);}";
  GLuint meshProgram=program(lit?litVertex:vs,lit?litFragment:fs);GLint vpLocation=glGetUniformLocation(meshProgram,"vp"),base=glGetUniformLocation(meshProgram,"base"),emissive=glGetUniformLocation(meshProgram,"emissive");
  const GLint modelLocation=glGetUniformLocation(meshProgram,"model"),normalLocation=glGetUniformLocation(meshProgram,"normalModel"),opacityLocation=glGetUniformLocation(meshProgram,"opacity"),mappedLocation=glGetUniformLocation(meshProgram,"mapped"),basicLocation=glGetUniformLocation(meshProgram,"basic"),toneLocation=glGetUniformLocation(meshProgram,"toneMapped"),emMapLocation=glGetUniformLocation(meshProgram,"emissiveMapped"),diffuseLocation=glGetUniformLocation(meshProgram,"diffuseMap"),roughnessLocation=glGetUniformLocation(meshProgram,"roughness"),metalnessLocation=glGetUniformLocation(meshProgram,"metalness"),receiveLocation=glGetUniformLocation(meshProgram,"receiveShadow");
  // Programs are linked once and never relinked; locations stay valid for their lifetime.
  const GLint billboardLocation=glGetUniformLocation(meshProgram,"billboard"),cameraRightLocation=glGetUniformLocation(meshProgram,"cameraRight"),cameraUpLocation=glGetUniformLocation(meshProgram,"cameraUp");
  std::unique_ptr<NativeLighting> lighting;if(lit)lighting=std::make_unique<NativeLighting>();
  constexpr int face=1024,width=1920,height=1080;float outputExposure=1.05f;GLuint cube=0,fbo=0,depth=0;glGenTextures(1,&cube);glBindTexture(GL_TEXTURE_CUBE_MAP,cube);for(int i=0;i<6;i++)glTexImage2D(GL_TEXTURE_CUBE_MAP_POSITIVE_X+i,0,lit?GL_RGBA16F:GL_RGBA8,face,face,0,GL_RGBA,lit?GL_HALF_FLOAT:GL_UNSIGNED_BYTE,nullptr);glTexParameteri(GL_TEXTURE_CUBE_MAP,GL_TEXTURE_MIN_FILTER,GL_LINEAR);glTexParameteri(GL_TEXTURE_CUBE_MAP,GL_TEXTURE_MAG_FILTER,GL_LINEAR);glTexParameteri(GL_TEXTURE_CUBE_MAP,GL_TEXTURE_WRAP_S,GL_CLAMP_TO_EDGE);glTexParameteri(GL_TEXTURE_CUBE_MAP,GL_TEXTURE_WRAP_T,GL_CLAMP_TO_EDGE);
  glGenFramebuffers(1,&fbo);glBindFramebuffer(GL_FRAMEBUFFER,fbo);glGenRenderbuffers(1,&depth);glBindRenderbuffer(GL_RENDERBUFFER,depth);glRenderbufferStorage(GL_RENDERBUFFER,GL_DEPTH_COMPONENT24,face,face);glFramebufferRenderbuffer(GL_FRAMEBUFFER,GL_DEPTH_ATTACHMENT,GL_RENDERBUFFER,depth);
  const std::array<V,6> forward={V{1,0,0},V{-1,0,0},V{0,1,0},V{0,-1,0},V{0,0,1},V{0,0,-1}},up={V{0,-1,0},V{0,-1,0},V{0,0,1},V{0,0,-1},V{0,-1,0},V{0,-1,0}};const float near=.05f,far=100.f;M projection={1,0,0,0,0,1,0,0,0,0,-(far+near)/(far-near),-1,0,0,-2*far*near/(far-near),0};
  auto renderCube=[&](){glBindFramebuffer(GL_FRAMEBUFFER,fbo);const GLenum colorAttachment=GL_COLOR_ATTACHMENT0;glDrawBuffers(1,&colorAttachment);glReadBuffer(colorAttachment);GLint drawBuffer=0,readBuffer=0;glGetIntegerv(GL_DRAW_BUFFER0,&drawBuffer);glGetIntegerv(GL_READ_BUFFER,&readBuffer);require(drawBuffer==GL_COLOR_ATTACHMENT0&&readBuffer==GL_COLOR_ATTACHMENT0,"Native colour output disabled after shadow pass");glUseProgram(meshProgram);glEnable(GL_DEPTH_TEST);glDisable(GL_CULL_FACE);glViewport(0,0,face,face);
  for(int side=0;side<6;side++){
   glFramebufferTexture2D(GL_FRAMEBUFFER,GL_COLOR_ATTACHMENT0,GL_TEXTURE_CUBE_MAP_POSITIVE_X+side,cube,0);require(glCheckFramebufferStatus(GL_FRAMEBUFFER)==GL_FRAMEBUFFER_COMPLETE,"Native cube framebuffer incomplete");glDepthMask(GL_TRUE);glClearColor(background[0],background[1],background[2],1);glClear(GL_COLOR_BUFFER_BIT|GL_DEPTH_BUFFER_BIT);auto vp=mul(projection,view({.45,1.32,.45},forward[side],up[side]));glUniformMatrix4fv(vpLocation,1,GL_FALSE,vp.data());
   std::vector<M> clips;if(lit){clips.reserve(nodes.size());for(const auto& node:nodes)clips.push_back(mul(vp,node.world));}
   const V right=unit(cross(forward[side],up[side])),cameraUp=cross(right,forward[side]);glUniform3fv(cameraRightLocation,1,right.data());glUniform3fv(cameraUpLocation,1,cameraUp.data());
   std::vector<const Draw*> transparentDraws;for(const auto& d:draws)if(d.flags&2)transparentDraws.push_back(&d);
   auto viewDepth=[&](const Draw* d){const auto& m=nodes[d->node].world;const V center={m[0]*d->center[0]+m[4]*d->center[1]+m[8]*d->center[2]+m[12]-.45f,m[1]*d->center[0]+m[5]*d->center[1]+m[9]*d->center[2]+m[13]-1.32f,m[2]*d->center[0]+m[6]*d->center[1]+m[10]*d->center[2]+m[14]-.45f};return dot(center,forward[side]);};
   std::stable_sort(transparentDraws.begin(),transparentDraws.end(),[&](const Draw* a,const Draw* b){return viewDepth(a)>viewDepth(b);});
   for(int transparent=0;transparent<2;transparent++)for(size_t drawIndex=0;drawIndex<(transparent?transparentDraws.size():draws.size());drawIndex++){
    const auto& d=transparent?*transparentDraws[drawIndex]:draws[drawIndex];
    if(!d.visible||!nodes[d.node].visible)continue;
    if(bool(d.flags&2)!=bool(transparent))continue;
    if(lit&&!inFrustum(d,clips[d.node]))continue;
    if(lit){if(d.flags&256)glDisable(GL_CULL_FACE);else{glEnable(GL_CULL_FACE);glCullFace(d.flags&512?GL_FRONT:GL_BACK);}glUniform1f(roughnessLocation,d.roughness);glUniform1f(metalnessLocation,d.metalness);glUniform1i(receiveLocation,!!(d.flags&128));}
    glUniformMatrix4fv(modelLocation,1,GL_FALSE,nodes[d.node].world.data());glUniformMatrix4fv(normalLocation,1,GL_FALSE,nodes[d.node].normal.data());
    if(d.flags&8)glEnable(GL_DEPTH_TEST);else glDisable(GL_DEPTH_TEST);glDepthMask(d.flags&4?GL_TRUE:GL_FALSE);
    if(transparent){glEnable(GL_BLEND);glBlendFuncSeparate(GL_SRC_ALPHA,GL_ONE_MINUS_SRC_ALPHA,GL_ONE,GL_ONE_MINUS_SRC_ALPHA);}else glDisable(GL_BLEND);
    glUniform3fv(base,1,d.material.data());glUniform3fv(emissive,1,d.material.data()+3);
    glUniform1f(opacityLocation,d.material[6]);glUniform1i(mappedLocation,d.texture!=0xffffffff);glUniform1i(basicLocation,!!(d.flags&16));glUniform1i(toneLocation,!!(d.flags&1));glUniform1i(emMapLocation,!!(d.flags&32));
    glUniform1i(billboardLocation,!!(d.flags&ambient_primitives::sprite));
    const auto primitive=d.flags&ambient_primitives::mask;const GLenum mode=primitive==ambient_primitives::segments?GL_LINES:primitive==ambient_primitives::strip?GL_LINE_STRIP:primitive==ambient_primitives::loop?GL_LINE_LOOP:GL_TRIANGLES;
    glActiveTexture(GL_TEXTURE0);glBindTexture(GL_TEXTURE_2D,d.texture==0xffffffff?0:textures[d.texture]);glUniform1i(diffuseLocation,0);glBindVertexArray(d.vao);glDrawArrays(mode,0,d.count);
   }
  }};
  glDisable(GL_BLEND);glDepthMask(GL_TRUE);GLuint output=0;glGenTextures(1,&output);glBindTexture(GL_TEXTURE_2D,output);glTexImage2D(GL_TEXTURE_2D,0,GL_RGBA8,width,height,0,GL_RGBA,GL_UNSIGNED_BYTE,nullptr);glFramebufferTexture2D(GL_FRAMEBUFFER,GL_COLOR_ATTACHMENT0,GL_TEXTURE_2D,output,0);glFramebufferRenderbuffer(GL_FRAMEBUFFER,GL_DEPTH_ATTACHMENT,GL_RENDERBUFFER,0);require(glCheckFramebufferStatus(GL_FRAMEBUFFER)==GL_FRAMEBUFFER_COMPLETE,"Native output framebuffer incomplete");
  GLuint pano=program("#version 300 es\nout vec2 uv;void main(){vec2 p=vec2((gl_VertexID<<1)&2,gl_VertexID&2);uv=p;gl_Position=vec4(p*2.-1.,0.,1.);}",nativePanoramaFragment);
  const GLint displayTransformLocation=glGetUniformLocation(pano,"displayTransform"),exposureLocation=glGetUniformLocation(pano,"exposure"),roomLocation=glGetUniformLocation(pano,"room");
  glBindTexture(GL_TEXTURE_2D,output);glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MIN_FILTER,GL_LINEAR);glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MAG_FILTER,GL_LINEAR);glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_WRAP_S,GL_CLAMP_TO_EDGE);glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_WRAP_T,GL_CLAMP_TO_EDGE);
  GLuint empty=0;glGenVertexArrays(1,&empty);
  auto renderFrame=[&](){renderCube();glBindFramebuffer(GL_FRAMEBUFFER,fbo);glFramebufferTexture2D(GL_FRAMEBUFFER,GL_COLOR_ATTACHMENT0,GL_TEXTURE_2D,output,0);glFramebufferRenderbuffer(GL_FRAMEBUFFER,GL_DEPTH_ATTACHMENT,GL_RENDERBUFFER,0);require(glCheckFramebufferStatus(GL_FRAMEBUFFER)==GL_FRAMEBUFFER_COMPLETE,"Native panorama framebuffer incomplete");glDisable(GL_BLEND);glDisable(GL_CULL_FACE);glBindVertexArray(empty);glUseProgram(pano);glUniform1i(displayTransformLocation,lit);glUniform1f(exposureLocation,outputExposure);glActiveTexture(GL_TEXTURE0);glBindTexture(GL_TEXTURE_CUBE_MAP,cube);glUniform1i(roomLocation,0);glDisable(GL_DEPTH_TEST);glViewport(0,0,width,height);glDrawArrays(GL_TRIANGLES,0,3);glFinish();require(glGetError()==GL_NO_ERROR,"Native geometry rendering failed");};
  // Restore the cube depth attachment each time after the panorama pass.
  uint32_t stateSequence=0;uint64_t nodeUpdates=0,materialUpdates=0,textureUpdates=0;
  auto drawRoom=[&](){
   if(dynamic){
     const auto state=ambient_state::read(std::cin,stateSequence,uint32_t(nodes.size()),drawCount,textureSizes,lit,native10?10:20);
    for(const auto& n:state.nodes)nodes[n.id]=n;
    for(const auto& m:state.materials){draws[m.id].material=m.values;draws[m.id].visible=m.visible;}
    for(const auto& t:state.textures){glActiveTexture(GL_TEXTURE0);glBindTexture(GL_TEXTURE_2D,textures[t.id]);glTexSubImage2D(GL_TEXTURE_2D,0,0,0,t.width,t.height,GL_RGBA,GL_UNSIGNED_BYTE,t.rgba.data());glGenerateMipmap(GL_TEXTURE_2D);}
    nodeUpdates+=state.nodes.size();materialUpdates+=state.materials.size();textureUpdates+=state.textures.size();
    if(lighting){outputExposure=state.exposure;lighting->update(state,draws,nodes);lighting->bind(meshProgram,state);}
   }
   glBindFramebuffer(GL_FRAMEBUFFER,fbo);glFramebufferRenderbuffer(GL_FRAMEBUFFER,GL_DEPTH_ATTACHMENT,GL_RENDERBUFFER,depth);renderFrame();
   // The controller releases the next bounded message only after this draw.
   // Encoder async_depth remains1; including this frame at most2 are in flight.
   if(dynamic)std::cerr<<"PORT_STATE_DRAWN "<<stateSequence++<<"\n"<<std::flush;
  };
  glUseProgram(pano);glUniform1i(glGetUniformLocation(pano,"perspectivePreview"),perspectivePreview);
  if(sceneEncode){const int frames=native10?6000:livePackets?(std::string(argv[1])=="--scene-live-diagnostic"?320:12000):((std::string(argv[1])=="--scene-encode-probe"||std::string(argv[1])=="--scene-state-probe")?8:1200);gpuSurfaceProbe(display,output,frames,drawRoom,dynamic,livePackets,native10,liveStartup);if(dynamic)std::cerr<<"PORT_STATE_COMPLETE frames="<<stateSequence<<" nodes="<<nodeUpdates<<" materials="<<materialUpdates<<" textures="<<textureUpdates<<" source_admitted=false\n";std::cerr<<"PORT_SCENE_ENCODE_DRAINED\n"<<std::flush;std::string finish;std::getline(std::cin,finish);require(finish=="FINISH","Native completion resource gate refused");}
  else {drawRoom();
  std::vector<unsigned char> pixels(width*height*4);glReadPixels(0,0,width,height,GL_RGBA,GL_UNSIGNED_BYTE,pixels.data());require(glGetError()==GL_NO_ERROR,"Native diagnostic readback failed");bool colorWritten=false;for(size_t i=0;i<pixels.size();i+=4)colorWritten|=pixels[i]!=0||pixels[i+1]!=0||pixels[i+2]!=0;require(colorWritten,"Native diagnostic colour output is black after shadow rendering");std::cout<<"P6\n"<<width<<" "<<height<<"\n255\n";for(int y=height-1;y>=0;y--)for(int x=0;x<width;x++)std::cout.write(reinterpret_cast<char*>(pixels.data()+(y*width+x)*4),3);std::cout.flush();require(bool(std::cout),"Native diagnostic output failed");
  }
  std::cerr<<"PORT_SCENE_GEOMETRY_COMPLETE draws="<<draws.size()<<" vertices="<<totalVertices<<" textures="<<textures.size()<<" visual_acceptance=false\n";
  if(lighting)std::cerr<<"PORT_LIGHTING_COMPLETE shadow_updates="<<lighting->updates<<" shadow_passes="<<lighting->passes<<"\n";
  lighting.reset();for(auto texture:textures)glDeleteTextures(1,&texture);
  for(auto d:draws){glDeleteBuffers(1,&d.vbo);glDeleteVertexArrays(1,&d.vao);}glDeleteVertexArrays(1,&empty);glDeleteProgram(meshProgram);glDeleteProgram(pano);glDeleteTextures(1,&cube);glDeleteTextures(1,&output);glDeleteRenderbuffers(1,&depth);glDeleteFramebuffers(1,&fbo);eglMakeCurrent(display,EGL_NO_SURFACE,EGL_NO_SURFACE,EGL_NO_CONTEXT);eglDestroySurface(display,surface);eglDestroyContext(display,context);eglTerminate(display);return 0;
 }catch(const std::exception& error){std::cerr<<"PORT_SCENE_FAILURE "<<error.what()<<"\n";return 1;}
}
