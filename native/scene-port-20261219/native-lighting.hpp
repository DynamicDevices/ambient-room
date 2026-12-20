// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
// Native light/shadow port. h/t Hans Scharler — CheerLights Live.
// ACES matrices/fit follow the accepted Three.js implementation (MIT;
// copyright Three.js authors; see the retained node_modules/three/LICENSE).
#pragma once
static const char* litVertex=R"GLSL(#version 300 es
layout(location=0)in vec3 position;layout(location=1)in vec3 normal;layout(location=2)in vec2 uv;
uniform mat4 vp,model,normalModel;uniform bool billboard;uniform vec3 cameraRight,cameraUp;out vec3 wn,world;out vec2 texuv;
void main(){vec4 w=model*vec4(position,1.);if(billboard)w=vec4(model[3].xyz+cameraRight*position.x*length(model[0].xyz)+cameraUp*position.y*length(model[1].xyz),1.);world=w.xyz;wn=mat3(normalModel)*normal;texuv=uv;gl_Position=vp*w;}
)GLSL";
static const char* litFragment=R"GLSL(#version 300 es
precision highp float;precision highp sampler2DShadow;precision highp samplerCube;
in vec3 wn,world;in vec2 texuv;out vec4 color;
uniform vec3 base,emissive;uniform sampler2D diffuseMap;
uniform bool mapped,basic,toneMapped,emissiveMapped,receiveShadow;uniform float opacity,roughness,metalness,exposure;
uniform int lightCount,sunIndex,pointIndex;
uniform vec4 lightColor[16],lightPosition[16],lightDirection[16],lightGround[16];
uniform vec4 sunSettings,pointSettings;uniform vec2 pointNearFar;uniform mat4 sunVP;
uniform sampler2DShadow sunDepth;uniform samplerCube pointDepth;
const float PI=3.14159265359;
float sunShadow(vec3 p,vec3 n){
 vec4 h=sunVP*vec4(p+n*sunSettings.x,1.);vec3 q=h.xyz/h.w*.5+.5;q.z+=sunSettings.y;
 if(any(lessThan(q,vec3(0.)))||any(greaterThan(q,vec3(1.))))return 1.;
 float sum=0.;for(int y=-1;y<=1;y++)for(int x=-1;x<=1;x++)sum+=texture(sunDepth,vec3(q.xy+vec2(x,y)/1024.,q.z));
 return mix(1.,sum/9.,sunSettings.w);
}
float pointShadow(vec3 p,vec3 n){
 vec3 d=p+n*pointSettings.x-lightPosition[pointIndex].xyz;float len=length(d);
 if(len<pointNearFar.x||len>pointNearFar.y)return 1.;
 float z=(len-pointNearFar.x)/(pointNearFar.y-pointNearFar.x)+pointSettings.y;
 vec3 a=normalize(d),u=normalize(cross(a,abs(a.y)>.9?vec3(1,0,0):vec3(0,1,0))),v=cross(a,u);
 float sum=0.;for(int y=-1;y<=1;y++)for(int x=-1;x<=1;x++)sum+=step(z,texture(pointDepth,a+(u*float(x)+v*float(y))*(pointSettings.z/512.)).r);
 return mix(1.,sum/9.,pointSettings.w);
}
void main(){
 vec4 texel=mapped?texture(diffuseMap,texuv):vec4(1.);vec3 albedo=base*texel.rgb;
 vec3 n=normalize(wn)*(gl_FrontFacing?1.:-1.),v=normalize(vec3(.45,1.32,.45)-world);
 float nv=max(dot(n,v),1.e-5),r=max(roughness,.0525),alpha=r*r,a2=alpha*alpha;
 vec3 f0=mix(vec3(.04),albedo,metalness),diffuse=albedo*(1.-metalness)/PI,c=basic?albedo:vec3(0.);
 if(!basic)for(int i=0;i<16;i++){
  if(i>=lightCount)break;vec3 radiance=lightColor[i].rgb;int kind=int(lightColor[i].w);
  if(kind==3){c+=diffuse*mix(lightGround[i].rgb,radiance,dot(n,lightDirection[i].xyz)*.5+.5);continue;}
  vec3 l=lightDirection[i].xyz;
  if(kind==1){vec3 delta=lightPosition[i].xyz-world;float d=length(delta);l=delta/max(d,1.e-5);
   float attenuation=1./max(pow(d,lightDirection[i].w),.01);float cutoff=lightPosition[i].w;
   if(cutoff>0.){float t=clamp(1.-pow(d/cutoff,4.),0.,1.);attenuation*=t*t;}radiance*=attenuation;
  }
  float nl=max(dot(n,l),0.);if(nl<=0.||max(max(radiance.x,radiance.y),radiance.z)<=0.)continue;
  float shadow=1.;if(receiveShadow){if(i==sunIndex)shadow=sunShadow(world,n);if(i==pointIndex)shadow=pointShadow(world,n);}
  vec3 h=normalize(l+v);float nh=max(dot(n,h),0.),vh=max(dot(v,h),0.);
  float denom=nh*nh*(a2-1.)+1.,D=a2/(PI*denom*denom);
  float gv=nl*sqrt(a2+(1.-a2)*nv*nv),gl=nv*sqrt(a2+(1.-a2)*nl*nl);
  float visibility=.5/max(gv+gl,1.e-5);vec3 F=f0+(vec3(1.)-f0)*pow(1.-vh,5.);
  c+=(diffuse+D*visibility*F)*radiance*nl*shadow;
 }
 // Match the accepted scene's linear cube target. Tone mapping and output
 // transfer happen ONCE, after filtering/compositing, in the panorama pass.
 c+=emissive*(emissiveMapped?texel.rgb:vec3(1.));color=vec4(c,opacity*texel.a);
}
)GLSL";

static const char* nativePanoramaFragment=R"GLSL(#version 300 es
precision highp float;in vec2 uv;uniform samplerCube room;uniform bool perspectivePreview,displayTransform;uniform float exposure;out vec4 color;
vec3 aces(vec3 c){
 c=mat3(.59719,.076,.02840,.35458,.90834,.13383,.04823,.01566,.83777)*(c*exposure/.6);
 c=(c*(c+.0245786)-.000090537)/(c*(.983729*c+.432951)+.238081);
 return clamp(mat3(1.60475,-.10208,-.00327,-.53108,1.10813,-.07276,-.07367,-.00605,1.07602)*c,0.,1.);
}
void main(){
 float lon=(uv.x-.5)*6.28318530718,lat=(uv.y-.5)*3.14159265359;
 vec3 ray=vec3(sin(lon)*cos(lat),sin(lat),-cos(lon)*cos(lat));
 if(perspectivePreview){
  ray=normalize(vec3((uv.x*2.-1.)*tan(radians(50.)),(uv.y*2.-1.)*tan(radians(33.5)),-1.));
  float p=radians(-12.),y=radians(-20.);ray=vec3(ray.x,cos(p)*ray.y-sin(p)*ray.z,sin(p)*ray.y+cos(p)*ray.z);
  ray=vec3(cos(y)*ray.x-sin(y)*ray.z,ray.y,sin(y)*ray.x+cos(y)*ray.z);
 }
 color=texture(room,ray);
 if(displayTransform){vec3 c=aces(color.rgb);color.rgb=mix(12.92*c,1.055*pow(max(c,vec3(0.)),vec3(1./2.4))-.055,step(vec3(.0031308),c));}
}
)GLSL";

// Exactly the accepted scene's one1024² sun map and one512² point cube.
// Shadow updates occur once per original state key, never once per room face.
struct NativeLighting {
 GLuint depthProgram=0,fbo=0,sun=0,point=0;M sunMatrix{};int sunIndex=-1,pointIndex=-1;uint64_t updates=0,passes=0;
 GLint depthModel=-1,depthVP=-1,radial=-1,origin=-1,range=-1;
 NativeLighting(){
  depthProgram=program(R"GLSL(#version 300 es
layout(location=0)in vec3 position;uniform mat4 model,vp;out vec3 world;
void main(){vec4 p=model*vec4(position,1.);world=p.xyz;gl_Position=vp*p;}
)GLSL",R"GLSL(#version 300 es
precision highp float;in vec3 world;uniform bool radial;uniform vec3 origin;uniform vec2 range;
void main(){gl_FragDepth=radial?(length(world-origin)-range.x)/(range.y-range.x):gl_FragCoord.z;}
)GLSL");
  depthModel=glGetUniformLocation(depthProgram,"model");depthVP=glGetUniformLocation(depthProgram,"vp");radial=glGetUniformLocation(depthProgram,"radial");origin=glGetUniformLocation(depthProgram,"origin");range=glGetUniformLocation(depthProgram,"range");
  glGenFramebuffers(1,&fbo);glGenTextures(1,&sun);glBindTexture(GL_TEXTURE_2D,sun);
  glTexImage2D(GL_TEXTURE_2D,0,GL_DEPTH_COMPONENT24,1024,1024,0,GL_DEPTH_COMPONENT,GL_UNSIGNED_INT,nullptr);
  glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MIN_FILTER,GL_LINEAR);glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MAG_FILTER,GL_LINEAR);
  glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_WRAP_S,GL_CLAMP_TO_EDGE);glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_WRAP_T,GL_CLAMP_TO_EDGE);
  glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_COMPARE_MODE,GL_COMPARE_REF_TO_TEXTURE);glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_COMPARE_FUNC,GL_LEQUAL);
  glGenTextures(1,&point);glBindTexture(GL_TEXTURE_CUBE_MAP,point);
  for(int face=0;face<6;face++)glTexImage2D(GL_TEXTURE_CUBE_MAP_POSITIVE_X+face,0,GL_DEPTH_COMPONENT24,512,512,0,GL_DEPTH_COMPONENT,GL_UNSIGNED_INT,nullptr);
  glTexParameteri(GL_TEXTURE_CUBE_MAP,GL_TEXTURE_MIN_FILTER,GL_NEAREST);glTexParameteri(GL_TEXTURE_CUBE_MAP,GL_TEXTURE_MAG_FILTER,GL_NEAREST);
  for(auto p:{GL_TEXTURE_WRAP_S,GL_TEXTURE_WRAP_T,GL_TEXTURE_WRAP_R})glTexParameteri(GL_TEXTURE_CUBE_MAP,p,GL_CLAMP_TO_EDGE);
 }
 void update(const ambient_state::Frame& frame,const std::vector<Draw>& draws,const std::vector<ambient_state::Node>& nodes){
  sunIndex=pointIndex=-1;for(size_t i=0;i<frame.lights.size();i++)if(frame.lights[i].cast){if(frame.lights[i].type==1)pointIndex=int(i);else sunIndex=int(i);}
  if(!frame.shadowDirty)return;
  glUseProgram(depthProgram);glBindFramebuffer(GL_FRAMEBUFFER,fbo);glDrawBuffers(0,nullptr);glReadBuffer(GL_NONE);
  glEnable(GL_DEPTH_TEST);glDepthFunc(GL_LESS);glDepthMask(GL_TRUE);glDisable(GL_BLEND);glColorMask(GL_FALSE,GL_FALSE,GL_FALSE,GL_FALSE);
  auto draw=[&](const M& vp){glUniformMatrix4fv(depthVP,1,GL_FALSE,vp.data());glClearDepthf(1);glClear(GL_DEPTH_BUFFER_BIT);
   std::vector<M> clips;clips.reserve(nodes.size());for(const auto& node:nodes)clips.push_back(mul(vp,node.world));
   for(const auto& d:draws){if(!(d.flags&64)||!d.visible||!nodes[d.node].visible)continue;
    if(!inFrustum(d,clips[d.node]))continue;
    // Three.js default shadowSide reverses a single-sided surface.
    if(d.flags&256)glDisable(GL_CULL_FACE);else{glEnable(GL_CULL_FACE);glCullFace(d.flags&512?GL_BACK:GL_FRONT);}
    glUniformMatrix4fv(depthModel,1,GL_FALSE,nodes[d.node].world.data());glBindVertexArray(d.vao);glDrawArrays(GL_TRIANGLES,0,d.count);
   }passes++;
  };
  if(sunIndex>=0){const auto& l=frame.lights[sunIndex];const auto& a=l.v;V eye={a[4],a[5],a[6]},target={a[7],a[8],a[9]};
   M ortho={2/(a[18]-a[17]),0,0,0,0,2/(a[19]-a[20]),0,0,0,0,-2/(a[16]-a[15]),0,-(a[18]+a[17])/(a[18]-a[17]),-(a[19]+a[20])/(a[19]-a[20]),-(a[16]+a[15])/(a[16]-a[15]),1};
   sunMatrix=mul(ortho,view(eye,sub(target,eye),{0,1,0}));glViewport(0,0,1024,1024);glUniform1i(radial,0);
   glFramebufferTexture2D(GL_FRAMEBUFFER,GL_DEPTH_ATTACHMENT,GL_TEXTURE_2D,sun,0);require(glCheckFramebufferStatus(GL_FRAMEBUFFER)==GL_FRAMEBUFFER_COMPLETE,"Sun shadow framebuffer incomplete");draw(sunMatrix);
  }
  if(pointIndex>=0){const auto& a=frame.lights[pointIndex].v;V eye={a[4],a[5],a[6]};const float near=a[15],far=a[16];
   M projection={1,0,0,0,0,1,0,0,0,0,-(far+near)/(far-near),-1,0,0,-2*far*near/(far-near),0};
   const std::array<V,6> f={V{1,0,0},V{-1,0,0},V{0,1,0},V{0,-1,0},V{0,0,1},V{0,0,-1}},u={V{0,-1,0},V{0,-1,0},V{0,0,1},V{0,0,-1},V{0,-1,0},V{0,-1,0}};
   glViewport(0,0,512,512);glUniform1i(radial,1);glUniform3fv(origin,1,eye.data());glUniform2f(range,near,far);
   for(int side=0;side<6;side++){glFramebufferTexture2D(GL_FRAMEBUFFER,GL_DEPTH_ATTACHMENT,GL_TEXTURE_CUBE_MAP_POSITIVE_X+side,point,0);require(glCheckFramebufferStatus(GL_FRAMEBUFFER)==GL_FRAMEBUFFER_COMPLETE,"Point shadow framebuffer incomplete");draw(mul(projection,view(eye,f[side],u[side])));}
  }
  // Draw/read buffer selection belongs to this shared framebuffer, not the
  // shader. Restore it before the next colour pass or diagnostic readback.
  const GLenum colorAttachment=GL_COLOR_ATTACHMENT0;glDrawBuffers(1,&colorAttachment);glReadBuffer(colorAttachment);
  glColorMask(GL_TRUE,GL_TRUE,GL_TRUE,GL_TRUE);glDisable(GL_CULL_FACE);require(glGetError()==GL_NO_ERROR,"Native shadow rendering failed");updates++;
 }
 void bind(GLuint p,const ambient_state::Frame& frame){
  glUseProgram(p);std::array<float,64> colors{},positions{},directions{},grounds{};
  for(size_t i=0;i<frame.lights.size();i++){const auto& l=frame.lights[i];const auto& a=l.v;
   for(int j=0;j<3;j++){colors[i*4+j]=a[j]*a[3];positions[i*4+j]=a[4+j];grounds[i*4+j]=a[10+j]*a[3];}
   colors[i*4+3]=float(l.type);positions[i*4+3]=a[13];directions[i*4+3]=a[14];
   if(l.type!=1){V direction=l.type==3?V{a[4],a[5],a[6]}:V{a[4]-a[7],a[5]-a[8],a[6]-a[9]};direction=unit(direction);for(int j=0;j<3;j++)directions[i*4+j]=direction[j];}
  }
  glUniform1i(glGetUniformLocation(p,"lightCount"),frame.lights.size());glUniform1f(glGetUniformLocation(p,"exposure"),frame.exposure);
  glUniform4fv(glGetUniformLocation(p,"lightColor"),16,colors.data());glUniform4fv(glGetUniformLocation(p,"lightPosition"),16,positions.data());glUniform4fv(glGetUniformLocation(p,"lightDirection"),16,directions.data());glUniform4fv(glGetUniformLocation(p,"lightGround"),16,grounds.data());
  glUniform1i(glGetUniformLocation(p,"sunIndex"),sunIndex);glUniform1i(glGetUniformLocation(p,"pointIndex"),pointIndex);glUniformMatrix4fv(glGetUniformLocation(p,"sunVP"),1,GL_FALSE,sunMatrix.data());
  if(sunIndex>=0)glUniform4fv(glGetUniformLocation(p,"sunSettings"),1,frame.lights[sunIndex].v.data()+21);
  if(pointIndex>=0){glUniform4fv(glGetUniformLocation(p,"pointSettings"),1,frame.lights[pointIndex].v.data()+21);glUniform2fv(glGetUniformLocation(p,"pointNearFar"),1,frame.lights[pointIndex].v.data()+15);}
  glActiveTexture(GL_TEXTURE1);glBindTexture(GL_TEXTURE_2D,sun);glUniform1i(glGetUniformLocation(p,"sunDepth"),1);
  glActiveTexture(GL_TEXTURE2);glBindTexture(GL_TEXTURE_CUBE_MAP,point);glUniform1i(glGetUniformLocation(p,"pointDepth"),2);glActiveTexture(GL_TEXTURE0);
 }
 ~NativeLighting(){glDeleteTextures(1,&sun);glDeleteTextures(1,&point);glDeleteFramebuffers(1,&fbo);glDeleteProgram(depthProgram);}
};
