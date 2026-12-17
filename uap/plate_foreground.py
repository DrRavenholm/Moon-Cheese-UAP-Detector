"""Read-only reuse of RED detector exclusion polygons for a temporary star image.

The existing detection zones and originals are never modified. Explicit opt-in
and a confirmed alignment are required; green monitoring polygons are ignored.
"""
import hashlib
import json


def exclusions(config):
    from detection_zones import validate
    return [z for z in validate(config)['zones'] if z['type'] == 'exclude']


def signature(config):
    data=json.dumps(exclusions(config),sort_keys=True,separators=(',',':')).encode()
    return hashlib.sha256(data).hexdigest()


def coverage(width, height, zones, rotate180=False, margin=8):
    """255 means usable image pixels; 0 means a protected foreground area."""
    import cv2
    import numpy as np
    width,height=int(width),int(height)
    if min(width,height)<1:raise ValueError('Invalid image dimensions')
    allowed=np.full((height,width),255,dtype=np.uint8)
    for zone in zones:
        if zone.get('type')!='exclude':continue
        points=[]
        for x,y in zone['points']:
            if rotate180:x,y=1-x,1-y
            points.append([round(x*(width-1)),round(y*(height-1))])
        cv2.fillPoly(allowed,[np.array(points,dtype=np.int32)],0)
    if margin and zones:
        # A safety margin avoids counting stars on sharp tree/sky boundaries.
        kernel=cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(2*margin+1,2*margin+1))
        allowed=cv2.erode(allowed,kernel)
    return allowed


def temporary_mask(source, target, zones, rotate180=False):
    """Remove excluded areas ONLY in a temporary solve copy.

    Smoothly feather the boundary onto a strongly blurred background; do not
    leave hard rectangular edges that a star extractor could treat as sources.
    """
    import cv2
    import numpy as np
    image=cv2.imread(str(source),cv2.IMREAD_GRAYSCALE)
    if image is None:raise ValueError('Could not decode the selected calibration image')
    height,width=image.shape
    allowed=coverage(width,height,zones,rotate180,margin=15)
    if not zones:return source
    # Limit RAM usage on Pi 4: uint8 convolution and a single 8-bit blending map.
    blurred=cv2.GaussianBlur(image,(0,0),sigmaX=32)
    mask=(255-allowed)
    # Preserve valid source pixels, eliminate high-frequency foreground texture.
    feather=cv2.GaussianBlur(mask,(0,0),sigmaX=8)
    # Fixed-point blending bounds memory on Raspberry Pi 4: no float32 full-frame
    # intermediates (~50 MB each) during plate solve.
    a=cv2.multiply(image,255-feather,scale=1/255.0)
    b=cv2.multiply(blurred,feather,scale=1/255.0)
    output=cv2.add(a,b)
    if not cv2.imwrite(str(target),output):
        raise ValueError('Could not write temporary foreground-excluded image')
    return target
