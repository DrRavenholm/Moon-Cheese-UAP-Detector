"""Safe, optional geometric lens-profile import and image-only preview foundation.

This is deliberately NOT a complete star-derived lens calibration. Imported
profiles are never trusted or applied to evidence/overlays automatically.
"""
import io
import json
import math
import os
import re
import secrets
from pathlib import Path

from common import DATA
from plate_solving import _write, _read, photo_source

ROOT=DATA/'lens-profiles'
ACTIVE=ROOT/'selected.json'
ID=re.compile(r'^[0-9a-f]{32}$')


def validate_profile(payload):
    if not isinstance(payload,dict) or payload.get('schema')!='moon-cheese-lens-v1':
        raise ValueError('Use a Moon Cheese geometric profile (schema: moon-cheese-lens-v1).')
    if payload.get('model')!='opencv-brown-conrady':
        raise ValueError('Only the documented OpenCV Brown–Conrady geometry format is supported.')
    width,height=payload.get('width'),payload.get('height')
    if type(width)!=int or type(height)!=int or not 240<=width<=16000 or not 240<=height<=12000:
        raise ValueError('Provide valid image dimensions and the exact capture resolution.')
    sensor=str(payload.get('sensor','')).strip()[:80]
    lens=str(payload.get('lens','')).strip()[:120]
    if not sensor or not lens or len(sensor)>80 or len(lens)>120:
        raise ValueError('The sensor and lens identifiers are required.')
    scope=payload.get('scope','generic')
    if scope not in ('generic','individual'):raise ValueError('Choose generic or individual calibration scope.')
    matrix=payload.get('camera_matrix')
    coeff=payload.get('distortion')
    if not (isinstance(matrix,list) and len(matrix)==3 and all(isinstance(row,list) and len(row)==3 for row in matrix)
            and isinstance(coeff,list) and len(coeff) in (5,8)):
        raise ValueError('The OpenCV 3×3 camera matrix and 5/8 distortion coefficients are required.')
    try:
        k=[[float(v) for v in row] for row in matrix]
        d=[float(v) for v in coeff]
    except (ValueError,TypeError):raise ValueError('Lens coefficients must be real numbers.')
    if not all(math.isfinite(v) for row in k for v in row) or not all(math.isfinite(v) and abs(v)<=5 for v in d):
        raise ValueError('Lens coefficients are non-finite or outside safe limits.')
    fx,fy=k[0][0],k[1][1]
    if not (width*.1<fx<width*20 and height*.1<fy<height*20
            and 0<=k[0][2]<=width and 0<=k[1][2]<=height
            and abs(k[0][1])<.01 and abs(k[1][0])<.01 and abs(k[2][0])<.01
            and abs(k[2][1])<.01 and abs(k[2][2]-1)<.01):
        raise ValueError('The camera matrix is invalid or not compatible with the stated image size.')
    rotation=payload.get('rotation',0)
    if rotation not in (0,180):raise ValueError('State whether the calibration image was rotated 0° or 180°.')
    # No imported JSON may mark itself verified or override live camera settings.
    return {'schema':'moon-cheese-lens-v1','model':'opencv-brown-conrady',
            'sensor':sensor,'lens':lens,'scope':scope,'width':width,'height':height,
            'rotation':rotation,'camera_matrix':k,'distortion':d,
            'source':'user-imported','validation':'dimensions-and-coefficients-only',
            'verified':False}


def import_profile(data):
    if len(data)>65536:raise ValueError('The profile exceeds the 64 KB limit.')
    try:payload=json.loads(data.decode('utf-8'))
    except (UnicodeError,ValueError):raise ValueError('Choose a valid UTF-8 JSON geometric profile.')
    profile=validate_profile(payload)
    ROOT.mkdir(parents=True,exist_ok=True,mode=0o750)
    uid=secrets.token_hex(16)
    _write(ROOT/('profile-'+uid+'.json'),profile)
    _write(ACTIVE,{'id':uid,'enabled':False})
    return summary()


def summary():
    state=_read(ACTIVE)
    uid=state.get('id','')
    if not isinstance(uid,str) or not ID.fullmatch(uid):return {'available':False}
    profile=_read(ROOT/('profile-'+uid+'.json'))
    if not profile:return {'available':False}
    return {'available':True,'enabled':False,'sensor':profile['sensor'],'lens':profile['lens'],
            'scope':profile['scope'],'resolution':f"{profile['width']} × {profile['height']}",
            'rotation':profile['rotation'],'verified':False,
            'notice':'Imported profile stored for preview only. Not applied to detection, original media or celestial overlays.'}


def preview(token):
    """Produce a low-resolution derived JPEG with original/corrected side by side."""
    state=_read(ACTIVE)
    uid=state.get('id','')
    if not isinstance(uid,str) or not ID.fullmatch(uid):raise ValueError('Import a lens profile before previewing.')
    profile=_read(ROOT/('profile-'+uid+'.json'))
    if not profile:raise ValueError('The selected profile is unavailable.')
    import cv2
    import numpy as np
    source=photo_source(token)
    picture=cv2.imread(str(source),cv2.IMREAD_COLOR)
    if picture is None:raise ValueError('The selected photograph cannot be decoded.')
    h,w=picture.shape[:2]
    from plate_solving import photograph_details
    original_rotation=photograph_details(token,source)['rotation_at_capture']
    if original_rotation is not None and int(original_rotation)*180 != int(profile['rotation']):
        raise ValueError('Lens profile rotation differs from the original capture. No correction was applied.')
    if (w,h)!=(profile['width'],profile['height']):
        raise ValueError('The profile resolution does not match the original photograph. No correction was applied.')
    scale=min(1.,950./w,950./h)
    small=cv2.resize(picture,(max(1,round(w*scale)),max(1,round(h*scale))),interpolation=cv2.INTER_AREA)
    k=np.array(profile['camera_matrix'],dtype=np.float64)
    k[:2,:]*=scale
    d=np.array(profile['distortion'],dtype=np.float64)
    corrected=cv2.undistort(small,k,d)
    combined=np.concatenate([small,corrected],axis=1)
    cv2.putText(combined,'Original',(12,30),cv2.FONT_HERSHEY_SIMPLEX,.7,(255,255,255),2)
    cv2.putText(combined,'Derived geometric preview',(small.shape[1]+12,30),cv2.FONT_HERSHEY_SIMPLEX,.7,(255,255,255),2)
    ok,encoded=cv2.imencode('.jpg',combined,[cv2.IMWRITE_JPEG_QUALITY,83])
    if not ok:raise ValueError('The derived preview could not be created.')
    return io.BytesIO(bytes(encoded))
