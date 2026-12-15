# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar; h/t Hans Scharler — CheerLights Live / Dial-Up Dusk.
"""Check saved original/corrected monitor weights; never fit or clip pixels."""
import numpy as np
from room_animation_assets import _digest,_fields,_read,_sha

PROJECTION_BYTES=48*74*4*4


def projection_bytes(root,record,name):
    _fields(record,'file bytes sha256')
    if (record['file']!=name or type(record['bytes']) is not int
            or record['bytes']!=PROJECTION_BYTES or not _digest(record['sha256'])):
        raise ValueError('exact bounded projection asset record required')
    raw=_read(root/name,PROJECTION_BYTES)
    if len(raw)!=PROJECTION_BYTES or _sha(raw)!=record['sha256']:
        raise ValueError('projection asset bytes or digest changed')
    return raw


def verify_projection_derivation(root,original_record,corrected_record,method):
    original=projection_bytes(root,original_record,'projection-original.weights32')
    corrected=projection_bytes(root,corrected_record,'projection.weights32')
    weights=np.frombuffer(original,'<f4').reshape(48,74,4)
    if not np.isfinite(weights).all() or np.any(weights<0) or np.any(weights>1):
        raise ValueError('finite bounded original projection required')
    derived=weights.copy()
    opaque=bool(np.all(weights[:,:,3]==1))
    expected='bilinear-partition-of-unity-fourth-weight' if opaque else 'four-measured-channels'
    if opaque:
        total=(weights[:,:,0]+weights[:,:,1])+weights[:,:,2]
        if np.any(total>1):raise ValueError('invalid original projection RGB partition')
        derived[:,:,3]=np.float32(1)-total
    if (method!=expected or derived.tobytes()!=corrected
            or np.any(abs(derived.astype(np.float64).sum(axis=2)-1)>4*np.finfo(np.float32).eps)):
        raise ValueError('projection partition derivation does not match original bytes and method')
    return corrected


def sampling_projection(root,plan):
    _fields(plan,'file sha256 x y width height face derivation')
    fields=('x','y','width','height','face')
    if (plan['file']!='projection.weights32' or any(type(plan[name]) is not int for name in fields)
            or tuple(plan[name] for name in fields)!=(468,530,74,48,1)):
        raise ValueError('exact measured projection region required')
    derivation=plan['derivation']
    _fields(derivation,'method original_file original_sha256')
    return verify_projection_derivation(root,
        dict(file=derivation['original_file'],bytes=PROJECTION_BYTES,sha256=derivation['original_sha256']),
        dict(file=plan['file'],bytes=PROJECTION_BYTES,sha256=plan['sha256']),derivation['method'])
