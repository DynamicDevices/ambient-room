# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar. h/t Hans Scharler — https://cheerlights.com/live/
"""Finite private qualification media. No production or transmission operations."""
import hashlib
import heapq
import json
import math
import os
from fractions import Fraction
from browser_room_transport import require, MAX_ENCODED_BYTES


def file_sha(path):
    digest=hashlib.sha256()
    with path.open('rb') as source:
        for raw in iter(lambda:source.read(65536),b''):digest.update(raw)
    return digest.hexdigest()


def packet_digest(digest, packet):
    raw=bytes(packet);digest.update(len(raw).to_bytes(4,'big'));digest.update(raw)


def padded_aac_packet(av, packet, position, stream):
    # Packet(bytes) has no container-trim duration or skip-samples side data.
    # AAC's frame_size and consecutive PTS determine the full sample duration.
    padded=av.Packet(bytes(packet))
    padded.pts=padded.dts=position;padded.time_base=Fraction(1,48000);padded.stream=stream
    return padded


def loop_plan(packets, rate, frame_size):
    """Account explicitly for AAC encoder preroll and final packet padding.

    Only negative-PTS encoder preroll is omitted. Each content packet remains
    byte-identical; its decoded AAC-LC frame occupies exactly1024samples. The
    measured padded cycle, not the source container's shorter trim duration,
    drives both repetition timestamps and the displayed soundtrack position.
    """
    require(rate==48000 and frame_size==1024,'existing accepted AAC-LC timing required')
    require(packets and sum(p.size for p in packets)<=4*1024*1024,'bounded accepted audio source required')
    require(all(type(p.pts) is int and type(p.dts) is int for p in packets),'source packet timestamps required')
    content=[p for p in packets if p.pts is not None and p.pts>=0]
    require(content and 1<=Fraction(len(content)*frame_size,rate)<=120,'bounded source cycle required')
    for index,p in enumerate(content):
        require(p.pts==p.dts and p.time_base==Fraction(1,rate) and p.pts==index*frame_size
                and type(p.duration) is int and 0<p.duration<=frame_size,
                'source AAC packet cadence changed')
    return content,Fraction(len(content)*frame_size,rate)


def prepare_long_audio(stage, save, copy_stream, measured_levels):
    import av
    source_path=stage/'accepted.m4a';target=stage/'results/audio-timeline.m4a'
    with av.open(str(source_path)) as source:
        require(len(source.streams.audio)==1,'one accepted audio stream required')
        stream=source.streams.audio[0];stream.codec_context.thread_count=1
        require(stream.codec_context.name=='aac' and stream.codec_context.channels==2,'accepted stereo AAC required')
        originals=[p for p in source.demux(stream) if p.size]
        content,cycle=loop_plan(originals,stream.codec_context.sample_rate,stream.codec_context.frame_size)
        source_hashes=[hashlib.sha256(bytes(p)).hexdigest() for p in content]
        planned_audio_bytes=math.ceil(600/cycle)*sum(p.size for p in content)
        disk=os.statvfs(stage/'results')
        # Two video copies, two audio copies, bounded MP4 sample tables and PNG.
        required_disk=2*450000000+2*planned_audio_bytes+2*1024*1024+8*1024*1024
        require(disk.f_bavail*disk.f_frsize>required_disk,'measured ten-minute media storage headroom required')
        # Reopen per cycle: never reuse mutated PyAV packet timing/side data.
        digest=hashlib.sha256();count=0
        with av.open(str(target),'w',format='ipod') as output:
            audio=copy_stream(output,stream)
            for repetition in range(600):
                with av.open(str(source_path)) as repeated:
                    packets=[p for p in repeated.demux(repeated.streams.audio[0]) if p.size]
                    current,span=loop_plan(packets,48000,1024)
                    require(span==cycle,'repeated source timeline changed')
                    for index,p in enumerate(current):
                        position=count*1024
                        if position>=600*48000:break
                        require(hashlib.sha256(bytes(p)).hexdigest()==source_hashes[index],'repeated AAC payload changed')
                        packet_digest(digest,p)
                        # Every decoded AAC-LC frame occupies1024samples,
                        # including the source's final container-trimmed frame.
                        # Reconstruct the unchanged AAC access unit without
                        # container trim/skip side data. PyAV11's duration is
                        # read-only: the AAC codec and consecutive timestamps
                        # supply the full1024-sample mux duration, including
                        # the final packet. Never copy the source's short trim.
                        output.mux(padded_aac_packet(av,p,position,audio))
                        count+=1
                if count*1024>=600*48000:break
        require(count==28125,'exact600second AAC coverage required')
    result={'accepted_audio_sha256':file_sha(source_path),'duration_seconds':float(cycle),
            'cycle_samples':len(content)*1024,'cycle_sample_rate':48000,
            'source_packet_hashes':source_hashes,'copied_packets':count,'packet_payload_digest':digest.hexdigest(),
            'omitted_negative_preroll_packets':len(originals)-len(content),
            'final_padding_samples_in_cycle':1024-content[-1].duration,
            'planned_audio_payload_bytes_max':planned_audio_bytes,'required_disk_headroom_bytes':required_disk,
            'levels':measured_levels(target,12000)}
    require(len(result['levels'])==12000,'full measured soundtrack required')
    save(stage/'results/audio.json',result)
    return result


def public_audio_metadata(metadata, sequence, mode='ten-minute-qualification'):
    # Keep every response inside the original metadata/message guard. The full
    # measured level table is private on disk, never one cumulative CDP packet.
    from browser_room_transport import qualification_limits, frame_duration_us
    limits=qualification_limits(mode)
    require(mode!='diagnostic','long-profile public metadata required')
    require(type(sequence) is int and 0<=sequence<=limits['frames'],'bounded player level sequence required')
    # Measurements remain20Hz; select at each admitted VIDEO-frame time.
    stride=20//(1000000//frame_duration_us(mode));index=sequence*stride
    result={k:metadata[k] for k in ['accepted_audio_sha256','duration_seconds','cycle_samples','cycle_sample_rate']}
    result['levels']=metadata['levels'][index:index+4*stride:stride]
    require(len(json.dumps(result).encode())<=16384,'bounded soundtrack metadata required')
    return result


def mux_long(stage, frames, copy_stream, video_packet_timing, mode='ten-minute-qualification'):
    import av
    from browser_room_transport import qualification_limits, frame_duration_us
    require(mode in ('ten-minute-qualification','native-ten-minute-10fps'),'exact long media profile required')
    require(frames==qualification_limits(mode)['frames'],'exact ten-minute frame count required')
    fps=1000000//frame_duration_us(mode)
    require((stage/'results/actual.h264').stat().st_size<=450000000,'cumulative video file overflow')
    expected=json.loads((stage/'results/audio.json').read_bytes())['packet_payload_digest']
    digest=hashlib.sha256();counts=[0,0]
    with av.open(str(stage/'results/actual.h264'),format='h264',options={'framerate':str(fps)}) as video_in, \
         av.open(str(stage/'results/audio-timeline.m4a')) as audio_in, \
         av.open(str(stage/'results/preview.mp4'),'w',format='mp4',options={'movflags':'+faststart'}) as output:
        require(len(video_in.streams.video)==1 and len(audio_in.streams.audio)==1,'one video/audio stream required')
        vi,ai=video_in.streams.video[0],audio_in.streams.audio[0]
        require(vi.codec_context.name=='h264' and vi.codec_context.width==1920 and vi.codec_context.height==1080,'actual1080p AVC required')
        require(ai.codec_context.name=='aac' and ai.codec_context.channels==2,'accepted stereo AAC required')
        vi.codec_context.thread_count=1;ai.codec_context.thread_count=1
        vo,ao=copy_stream(output,vi),copy_stream(output,ai);vo.time_base=Fraction(1,fps)
        def video_packets():
            for p in video_in.demux(vi):
                if not p.size:continue
                index=counts[0];require(index<frames and p.size<=MAX_ENCODED_BYTES,'bounded exact video required')
                ticks,base=video_packet_timing(index,p.duration,mode=mode)
                p.pts=p.dts=ticks;p.time_base=base;p.stream=vo;counts[0]+=1
                yield Fraction(index,fps),0,p
        def audio_packets():
            for p in audio_in.demux(ai):
                if not p.size:continue
                require(p.pts is not None and p.dts is not None and p.size<=MAX_ENCODED_BYTES,'bounded AAC timeline required')
                when=p.dts*p.time_base;packet_digest(digest,p);p.stream=ao;counts[1]+=1
                yield when,1,p
        # At most one packet from each stream is queued, never all450MB.
        for _,_,p in heapq.merge(video_packets(),audio_packets(),key=lambda row:(row[0],row[1])):output.mux(p)
    require(counts==[frames,28125] and digest.hexdigest()==expected,'complete original AAC/video copy required')
    copied=hashlib.sha256();count=0
    with av.open(str(stage/'results/preview.mp4')) as combined:
        for p in combined.demux(combined.streams.audio[0]):
            if p.size:packet_digest(copied,p);count+=1
    require(count==28125 and copied.hexdigest()==expected,'combined AAC packet payload changed')
