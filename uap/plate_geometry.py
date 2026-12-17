"""Mathematically explicit TAN-WCS geometry for unaltered camera photographs.

Do not confuse central pixel scale (degrees/pixel) with angular coverage of a
wide-angle gnomonic field. No camera, web, installer or data-storage side effects.
"""
import math
from datetime import timezone


def pixel_sky(wcs, x, y):
    """0-based image pixel -> sky RA/Dec, honoring noncentral WCS reference pixel."""
    px=float(x)+1-float(wcs['CRPIX1'])
    py=float(y)+1-float(wcs['CRPIX2'])
    xi=math.radians(float(wcs['CD1_1'])*px+float(wcs['CD1_2'])*py)
    eta=math.radians(float(wcs['CD2_1'])*px+float(wcs['CD2_2'])*py)
    a0=math.radians(float(wcs['CRVAL1']))
    d0=math.radians(float(wcs['CRVAL2']))
    denom=math.cos(d0)-eta*math.sin(d0)
    ra=(math.degrees(a0+math.atan2(xi,denom)))%360
    dec=math.degrees(math.atan2(math.sin(d0)+eta*math.cos(d0),math.hypot(denom,xi)))
    return ra,dec


def separation(a,b):
    """Great-circle angular distance in degrees, including RA wrap."""
    ra1,dec1=map(math.radians,a)
    ra2,dec2=map(math.radians,b)
    dot=math.sin(dec1)*math.sin(dec2)+math.cos(dec1)*math.cos(dec2)*math.cos(ra1-ra2)
    return math.degrees(math.acos(max(-1.,min(1.,dot))))


def footprint(wcs,width,height):
    """Angular span across image midlines, TAN only, no promise of edge accuracy."""
    if width<2 or height<2:raise ValueError('Invalid image dimensions')
    cy=(height-1)*.5;cx=(width-1)*.5
    hfov=separation(pixel_sky(wcs,0,cy),pixel_sky(wcs,width-1,cy))
    vfov=separation(pixel_sky(wcs,cx,0),pixel_sky(wcs,cx,height-1))
    if not 0<hfov<180 or not 0<vfov<180:raise ValueError('Invalid field geometry')
    return round(hfov,2),round(vfov,2)


def crop_fov(vertical_fov, fraction):
    """Approximate central crop FOV for a gnomonic camera model."""
    return math.degrees(2*math.atan(math.tan(math.radians(vertical_fov)/2)*fraction))


def crop_wcs(wcs,left,top):
    """Return WCS in ORIGINAL image coordinates, keeping CRVAL at crop centre."""
    out=dict(wcs)
    out['CRPIX1']=float(wcs['CRPIX1'])+left
    out['CRPIX2']=float(wcs['CRPIX2'])+top
    return out


def flip_y_wcs(wcs,height):
    """Convert a bottom-left pixel-coordinate WCS to top-left image coordinates."""
    out=dict(wcs)
    out['CRPIX2']=height+1-float(wcs['CRPIX2'])
    out['CD1_2']=-float(wcs['CD1_2'])
    out['CD2_2']=-float(wcs['CD2_2'])
    return out


def pointing_to_radec(captured,latitude,longitude,bearing,elevation):
    """Approximate J2000 search hint from horizontal pointing at exposure time.

    Uses offline Skyfield sidereal time. Precession/refraction are below the
    intentionally broad search-radius uncertainty and never treated as a solve.
    """
    from skyfield.api import load
    if captured.tzinfo is None:raise ValueError('Photograph UTC capture time is missing')
    lat,lon,az,alt=map(float,(latitude,longitude,bearing,elevation))
    if not (-90<=lat<=90 and -180<=lon<=180 and 0<=az<360 and 0<=alt<=90):
        raise ValueError('Invalid detector location or approximate pointing')
    t=load.timescale(builtin=True).from_datetime(captured.astimezone(timezone.utc))
    phi,az,alt=map(math.radians,(lat,az,alt))
    dec=math.asin(max(-1,min(1,math.sin(alt)*math.sin(phi)+math.cos(alt)*math.cos(phi)*math.cos(az))))
    hourangle=math.atan2(-math.sin(az)*math.cos(alt),
                        math.sin(alt)*math.cos(phi)-math.cos(alt)*math.sin(phi)*math.cos(az))
    ra=(float(t.gmst)*15+lon-math.degrees(hourangle))%360
    return ra,math.degrees(dec)
