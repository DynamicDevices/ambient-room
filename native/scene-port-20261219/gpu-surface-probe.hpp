// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
// Small synthetic API/colour/order probe, NOT scene or sustained acceptance.
#include <GLES2/gl2ext.h>
#include <va/va_drmcommon.h>
#include <chrono>
#include <functional>
#include <thread>
#include <iomanip>
#include <cstring>
extern "C" {
#include <libavcodec/avcodec.h>
#include <libavutil/hwcontext.h>
#include <libavutil/hwcontext_vaapi.h>
#include <libavutil/error.h>
#include <libavutil/adler32.h>
}
static void avcheck(int status,const char* operation){if(status<0){char text[AV_ERROR_MAX_STRING_SIZE];av_strerror(status,text,sizeof text);throw std::runtime_error(std::string(operation)+": "+text);}}
struct ProbeCodec{
 AVBufferRef *device=nullptr,*frames=nullptr;AVCodecContext* codec=nullptr;AVFrame* frame=nullptr;AVPacket* packet=nullptr;
 ~ProbeCodec(){av_packet_free(&packet);av_frame_free(&frame);avcodec_free_context(&codec);av_buffer_unref(&frames);av_buffer_unref(&device);}
};
static void gpuSurfaceProbe(EGLDisplay display,GLuint roomTexture=0,int frameCount=8,const std::function<void()>& render={},bool dynamicState=false,bool livePackets=false,bool native10=false,bool liveStartup=false){
 require(!liveStartup||(native10&&livePackets),"Header startup is only the explicit native10 live mode");
 require(native10?(livePackets&&roomTexture&&frameCount==6000):livePackets?(frameCount==320||frameCount==12000):(frameCount==8||frameCount==1200),"Only exact finite native profiles supported");
 const int fps=native10?10:roomTexture?20:10; // Legacy profiles unchanged.
 const char* extensions=eglQueryString(display,EGL_EXTENSIONS);require(extensions&&std::string(extensions).find("EGL_EXT_image_dma_buf_import")!=std::string::npos,"EGL DMA-BUF import unavailable");
 auto createImage=reinterpret_cast<PFNEGLCREATEIMAGEKHRPROC>(eglGetProcAddress("eglCreateImageKHR"));
 auto destroyImage=reinterpret_cast<PFNEGLDESTROYIMAGEKHRPROC>(eglGetProcAddress("eglDestroyImageKHR"));
 auto targetImage=reinterpret_cast<PFNGLEGLIMAGETARGETTEXTURE2DOESPROC>(eglGetProcAddress("glEGLImageTargetTexture2DOES"));
 require(createImage&&destroyImage&&targetImage,"DMA-BUF texture APIs unavailable");
 ProbeCodec p;avcheck(av_hwdevice_ctx_create(&p.device,AV_HWDEVICE_TYPE_VAAPI,"/dev/dri/renderD128",nullptr,0),"VAAPI device");
 auto device=reinterpret_cast<AVHWDeviceContext*>(p.device->data);auto va=reinterpret_cast<AVVAAPIDeviceContext*>(device->hwctx);
 const char* vendor=vaQueryVendorString(va->display);require(vendor&&std::string(vendor).find("Intel")!=std::string::npos,"VAAPI vendor identity missing");std::cerr<<"PORT_SURFACE_VAAPI "<<vendor<<"\n";
 p.frames=av_hwframe_ctx_alloc(p.device);require(p.frames,"VAAPI frame pool allocation");auto frames=reinterpret_cast<AVHWFramesContext*>(p.frames->data);frames->format=AV_PIX_FMT_VAAPI;frames->sw_format=AV_PIX_FMT_NV12;frames->width=1920;frames->height=1080;frames->initial_pool_size=4;avcheck(av_hwframe_ctx_init(p.frames),"VAAPI frame pool init");
 const AVCodec* encoder=avcodec_find_encoder_by_name("h264_vaapi");require(encoder,"Exact h264_vaapi encoder unavailable");p.codec=avcodec_alloc_context3(encoder);require(p.codec,"Codec allocation");
 p.codec->width=1920;p.codec->height=1080;p.codec->pix_fmt=AV_PIX_FMT_VAAPI;p.codec->time_base={1,fps};p.codec->framerate={fps,1};p.codec->bit_rate=6000000;p.codec->gop_size=fps*2;p.codec->max_b_frames=0;p.codec->profile=AV_PROFILE_H264_CONSTRAINED_BASELINE;p.codec->level=40;p.codec->thread_count=1;p.codec->hw_frames_ctx=av_buffer_ref(p.frames);
 p.codec->color_range=AVCOL_RANGE_MPEG;p.codec->color_primaries=AVCOL_PRI_BT709;p.codec->colorspace=AVCOL_SPC_BT709;p.codec->color_trc=AVCOL_TRC_IEC61966_2_1;
 if(liveStartup)p.codec->flags|=AV_CODEC_FLAG_GLOBAL_HEADER;
 AVDictionary* options=nullptr;av_dict_set(&options,"async_depth","1",0);const int opened=avcodec_open2(p.codec,encoder,&options);const bool leftovers=av_dict_count(options)!=0;av_dict_free(&options);avcheck(opened,"VAAPI encoder open");require(!leftovers,"Unsupported encoder option");
 p.frame=av_frame_alloc();p.packet=av_packet_alloc();require(p.frame&&p.packet,"Frame/packet allocation");
 if(liveStartup){
  require(p.codec->extradata&&p.codec->extradata_size>0&&p.codec->extradata_size<=4096,"Bounded codec-only startup header required");
  std::cerr<<"PORT_SCENE_CODEC_HEADER ";
  for(int i=0;i<p.codec->extradata_size;i++)std::cerr<<std::hex<<std::setw(2)<<std::setfill('0')<<unsigned(p.codec->extradata[i]);
  std::cerr<<std::dec<<std::setfill(' ')<<"\n"<<std::flush;
 }
 GLuint fbo=0,vao=0;glGenFramebuffers(1,&fbo);glGenVertexArrays(1,&vao);glBindVertexArray(vao);glBindFramebuffer(GL_FRAMEBUFFER,fbo);glDisable(GL_BLEND);glDisable(GL_DEPTH_TEST);
 // Four coloured quadrants with frame-index luminance. Conversion uses the
 // source sRGB transfer, BT709 matrix and limited-range NV12, all on the GPU.
 const GLuint convert=program("#version 300 es\nvoid main(){vec2 p=vec2((gl_VertexID<<1)&2,gl_VertexID&2);gl_Position=vec4(p*2.-1.,0.,1.);}","#version 300 es\nprecision highp float;uniform int plane,frame;uniform bool useScene;uniform sampler2D roomTexture;out vec4 color;void main(){vec2 uv=gl_FragCoord.xy/(plane==0?vec2(1920.,1080.):vec2(960.,540.));float k=.15+.05*float(frame);vec3 c=useScene?texture(roomTexture,vec2(uv.x,1.-uv.y)).rgb:(uv.x<.5?(uv.y<.5?vec3(k,0.,0.):vec3(0.,k,0.)):(uv.y<.5?vec3(0.,0.,k):vec3(k)));float y=(16.+219.*dot(c,vec3(.2126,.7152,.0722)))/255.;float u=(128.+224.*dot(c,vec3(-.114572,-.385428,.5)))/255.;float v=(128.+224.*dot(c,vec3(.5,-.454153,-.045847)))/255.;color=plane==0?vec4(y,0.,0.,1.):vec4(u,v,0.,1.);}");
 glUseProgram(convert);const GLint planeLocation=glGetUniformLocation(convert,"plane"),frameLocation=glGetUniformLocation(convert,"frame");
 int packets=0;uint64_t output=0;
 auto drain=[&](){for(;;){const int status=avcodec_receive_packet(p.codec,p.packet);if(status==AVERROR(EAGAIN)||status==AVERROR_EOF)break;avcheck(status,"VAAPI packet");require(p.packet->size>0&&p.packet->size<=16777216,"Encoded message bound");require(p.packet->pts==packets&&p.packet->dts==packets,"Encoded frame order changed");if(packets==0)require(p.packet->flags&AV_PKT_FLAG_KEY,"Initial encoded frame is not keyframe");if(liveStartup&&packets==0){const int n=p.codec->extradata_size,old=p.packet->size;require(old<=16777216-n,"Initial header message bound");avcheck(av_grow_packet(p.packet,n),"Initial header packet");std::memmove(p.packet->data+n,p.packet->data,old);std::memcpy(p.packet->data,p.codec->extradata,n);}output+=p.packet->size;require(output<=(livePackets&&frameCount==320?16777216:450000000),"Encoded cumulative bound");std::cout.write(reinterpret_cast<char*>(p.packet->data),p.packet->size);if(livePackets){std::cout.flush();std::cerr<<"0, "<<packets<<", "<<packets<<", 1, "<<p.packet->size<<", 0x"<<std::hex<<av_adler32_update(0,p.packet->data,p.packet->size)<<std::dec<<"\n"<<std::flush;}require(bool(std::cout),"Encoded output failed");packets++;av_packet_unref(p.packet);}};
 using Clock=std::chrono::steady_clock;auto origin=Clock::now();
 if(livePackets){
  std::cerr<<"#tb 0: 1/"<<fps<<"\nPORT_SCENE_ENCODER_READY "<<std::chrono::duration_cast<std::chrono::microseconds>(origin.time_since_epoch()).count()<<"\n"<<std::flush;
  std::string begin;std::getline(std::cin,begin);require(begin.rfind("BEGIN ",0)==0,"Once-only native origin required");
  size_t used=0;const auto micros=std::stoull(begin.substr(6),&used);require(used==begin.size()-6,"Invalid native origin");
  origin=Clock::time_point(std::chrono::microseconds(micros));const auto lag=std::chrono::duration<double,std::milli>(Clock::now()-origin).count();require(lag>=0&&lag<=2000,"Unbounded or future native origin");
 }
 double maxWorkMs=0,maxLagMs=0,totalWorkMs=0;
 for(int index=0;index<frameCount;index++){
  if(roomTexture)std::this_thread::sleep_until(origin+std::chrono::microseconds(index*(1000000/fps)));
  const auto started=Clock::now();if(render)render();
  glBindFramebuffer(GL_FRAMEBUFFER,fbo);glBindVertexArray(vao);glUseProgram(convert);glDisable(GL_BLEND);glDisable(GL_DEPTH_TEST);
  glUniform1i(glGetUniformLocation(convert,"useScene"),roomTexture!=0);glUniform1i(glGetUniformLocation(convert,"roomTexture"),0);glActiveTexture(GL_TEXTURE0);glBindTexture(GL_TEXTURE_2D,roomTexture);
  avcheck(av_hwframe_get_buffer(p.frames,p.frame,0),"Get VAAPI surface");p.frame->pts=index;p.frame->color_range=p.codec->color_range;p.frame->color_primaries=p.codec->color_primaries;p.frame->colorspace=p.codec->colorspace;p.frame->color_trc=p.codec->color_trc;
  const VASurfaceID surface=VASurfaceID(reinterpret_cast<uintptr_t>(p.frame->data[3]));VADRMPRIMESurfaceDescriptor desc{};
  require(vaExportSurfaceHandle(va->display,surface,VA_SURFACE_ATTRIB_MEM_TYPE_DRM_PRIME_2,VA_EXPORT_SURFACE_READ_WRITE|VA_EXPORT_SURFACE_SEPARATE_LAYERS,&desc)==VA_STATUS_SUCCESS,"VAAPI surface export failed");
  require(desc.width>=1920&&desc.height>=1080&&desc.num_objects>0&&desc.num_objects<=4&&desc.num_layers==2,"Unexpected NV12 surface export");
  for(int plane=0;plane<2;plane++){
   const auto& layer=desc.layers[plane];require(layer.num_planes==1&&layer.object_index[0]<desc.num_objects,"Unsupported NV12 layer layout");const auto& object=desc.objects[layer.object_index[0]];
   const EGLint w=plane==0?1920:960,h=plane==0?1080:540;const uint64_t modifier=object.drm_format_modifier;
   const EGLint attributes[]={EGL_WIDTH,w,EGL_HEIGHT,h,EGL_LINUX_DRM_FOURCC_EXT,EGLint(layer.drm_format),EGL_DMA_BUF_PLANE0_FD_EXT,object.fd,EGL_DMA_BUF_PLANE0_OFFSET_EXT,EGLint(layer.offset[0]),EGL_DMA_BUF_PLANE0_PITCH_EXT,EGLint(layer.pitch[0]),EGL_DMA_BUF_PLANE0_MODIFIER_LO_EXT,EGLint(modifier&0xffffffff),EGL_DMA_BUF_PLANE0_MODIFIER_HI_EXT,EGLint(modifier>>32),EGL_NONE};
   EGLImageKHR image=createImage(display,EGL_NO_CONTEXT,EGL_LINUX_DMA_BUF_EXT,nullptr,attributes);require(image!=EGL_NO_IMAGE_KHR,"VAAPI/EGL plane import failed");GLuint texture=0;glGenTextures(1,&texture);glActiveTexture(GL_TEXTURE1);glBindTexture(GL_TEXTURE_2D,texture);targetImage(GL_TEXTURE_2D,image);glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MIN_FILTER,GL_NEAREST);glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MAG_FILTER,GL_NEAREST);glFramebufferTexture2D(GL_FRAMEBUFFER,GL_COLOR_ATTACHMENT0,GL_TEXTURE_2D,texture,0);require(glCheckFramebufferStatus(GL_FRAMEBUFFER)==GL_FRAMEBUFFER_COMPLETE,"Imported NV12 plane is not GPU-renderable");glViewport(0,0,w,h);glUniform1i(planeLocation,plane);glUniform1i(frameLocation,index);glDrawArrays(GL_TRIANGLES,0,3);glFinish();require(glGetError()==GL_NO_ERROR,"GPU NV12 plane write failed");glFramebufferTexture2D(GL_FRAMEBUFFER,GL_COLOR_ATTACHMENT0,GL_TEXTURE_2D,0,0);glDeleteTextures(1,&texture);require(destroyImage(display,image),"EGL image cleanup failed");
  }
  for(uint32_t object=0;object<desc.num_objects;object++)require(close(desc.objects[object].fd)==0,"Export fd cleanup failed");
  avcheck(avcodec_send_frame(p.codec,p.frame),"Send GPU surface to encoder");av_frame_unref(p.frame);drain();require(index+1-packets<=4,"Outstanding frame bound");
  const auto finished=Clock::now();const double work=std::chrono::duration<double,std::milli>(finished-started).count(),elapsed=std::chrono::duration<double,std::milli>(finished-origin).count(),lag=elapsed-index*(1000./fps);totalWorkMs+=work;maxWorkMs=std::max(maxWorkMs,work);maxLagMs=std::max(maxLagMs,lag);require(elapsed<=602000,"Native active deadline");if(roomTexture)require(lag<=2000,"Native room frame exceeded original 2s lag guard");
 }
 avcheck(avcodec_send_frame(p.codec,nullptr),"Encoder flush");drain();require(packets==frameCount,"Missing encoded frames");std::cout.flush();glDeleteProgram(convert);glDeleteFramebuffers(1,&fbo);glDeleteVertexArrays(1,&vao);
 std::cerr<<"PORT_SURFACE_PROBE_COMPLETE frames="<<packets<<" bytes="<<output<<" fps="<<fps<<" cpu_video_readback=false synthetic="<<(roomTexture&&!dynamicState?"false":"true")<<" static_scene="<<(roomTexture&&!dynamicState?"true":"false")<<" source_admitted=false sustained_acceptance=false mean_work_ms="<<totalWorkMs/frameCount<<" max_work_ms="<<maxWorkMs<<" max_lag_ms="<<maxLagMs<<"\n";
}
