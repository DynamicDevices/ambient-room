// SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
import assert from 'node:assert/strict';
import {qualificationLimits,frameDurationUs,NATIVE10_MODE} from '../../scripts/browser-room-transport.mjs';

export const SIGNED_NATIVE10_PROFILE=Object.freeze({
 fps:10,
 timestamp_step_microseconds:100000,
 packet_time_base:'1/10',
 long_mode_frames:6000,
 long_mode_media_seconds:600,
 width:1920,
 height:1080,
 video_bitrate_bits_per_second:6000000,
 live_frame_limit:'derive exactly from separately signed shorter live duration; never enlarge duration',
 audio:'Unchanged accepted original stereo media/sample clock/duration; scene audio envelopes indexed by media time',
 no_drop_duplicate_or_retime:true,
 legacy_profiles_unchanged:true,
});

// This validates coverage, not authority: the caller must freshly verify the grant.
export function requireSignedNative10Profile(profile){
 assert.deepEqual(profile,SIGNED_NATIVE10_PROFILE,'Complete exact signed native10 development profile required');
 assert.equal(frameDurationUs(NATIVE10_MODE),profile.timestamp_step_microseconds);
 assert.equal(qualificationLimits(NATIVE10_MODE).frames,profile.long_mode_frames);
 assert.equal(profile.long_mode_frames/profile.fps,profile.long_mode_media_seconds);
 return {mode:NATIVE10_MODE,profile:SIGNED_NATIVE10_PROFILE};
}
