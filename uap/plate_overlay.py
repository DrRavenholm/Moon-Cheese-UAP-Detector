"""Conservative, independent sky-catalogue/photo cross-check.

A nearby bright feature is only a *candidate*. To label stars as verified,
require point-like features, close WCS residuals, spatial distribution and a
negative-control test against deliberately displaced catalogue positions.
Inconclusive evidence produces NO green circles, NO inferred image flip and
NO permission to save. Does not change the original photograph or camera.
"""
import math


def project_star(ra, dec, wcs):
    """Project J2000 catalogue coordinates into 0-based image pixels (TAN WCS)."""
    a0=math.radians(float(wcs['CRVAL1']));d0=math.radians(float(wcs['CRVAL2']))
    a=math.radians(float(ra));d=math.radians(float(dec))
    da=(a-a0+math.pi)%(2*math.pi)-math.pi
    cosc=math.sin(d0)*math.sin(d)+math.cos(d0)*math.cos(d)*math.cos(da)
    if cosc<0.15:return None
    east=math.cos(d)*math.sin(da)/cosc
    north=(math.cos(d0)*math.sin(d)-math.sin(d0)*math.cos(d)*math.cos(da))/cosc
    xdeg=math.degrees(east);ydeg=math.degrees(north)
    aa,bb,cc,dd=[float(wcs[k]) for k in ('CD1_1','CD1_2','CD2_1','CD2_2')]
    det=aa*dd-bb*cc
    if not math.isfinite(det) or abs(det)<1e-14:return None
    return ((dd*xdeg-bb*ydeg)/det+float(wcs['CRPIX1'])-1,
            (-cc*xdeg+aa*ydeg)/det+float(wcs['CRPIX2'])-1)


def celestial_north(wcs):
    aa,bb,cc,dd=[float(wcs[k]) for k in ('CD1_1','CD1_2','CD2_1','CD2_2')]
    det=aa*dd-bb*cc
    if abs(det)<1e-14:return None
    dx=-bb/det;dy=aa/det
    length=math.hypot(dx,dy)
    return [round(dx/length,5),round(dy/length,5)] if length>0 else None


def _candidate_sources(image, permitted):
    import cv2
    import numpy as np
    # Capped working image avoids 24 MP feature arrays on the reference Pi 4.
    h,w=image.shape
    smooth=cv2.GaussianBlur(image,(3,3),0)
    background=cv2.medianBlur(smooth,31)
    residual=cv2.subtract(smooth,background)
    eligible=residual[permitted>0]
    if eligible.size<1000:return []
    threshold=max(12.,float(np.percentile(eligible,99.5)))
    binary=np.uint8((residual>=threshold)&(permitted>0))
    count,labels,stats,centroids=cv2.connectedComponentsWithStats(binary,8)
    features=[]
    for i in range(1,count):
        area=int(stats[i,cv2.CC_STAT_AREA])
        ww=int(stats[i,cv2.CC_STAT_WIDTH]);hh=int(stats[i,cv2.CC_STAT_HEIGHT])
        if not 2<=area<=110 or max(ww,hh)>17 or min(ww,hh)<1 or max(ww,hh)/max(1,min(ww,hh))>2.5:
            continue
        x,y=map(float,centroids[i]);ix=int(round(x));iy=int(round(y))
        if ix<6 or iy<6 or ix>=w-6 or iy>=h-6 or permitted[iy,ix]==0:continue
        peak=float(residual[max(0,iy-1):iy+2,max(0,ix-1):ix+2].max())
        if peak<threshold:continue
        features.append((x,y,peak))
    return features


def _pair(predictions, detections, dx, dy, radius):
    """One-to-one nearest associations, brightest catalogue objects first."""
    if not predictions or not detections:return []
    # Bounded spatial buckets; no SciPy dependency on Raspberry Pi OS.
    buckets={}
    for idx,(x,y,_) in enumerate(detections):
        buckets.setdefault((int(x//radius),int(y//radius)),[]).append(idx)
    used=set();pairs=[]
    for x,y,mag,name in predictions:
        x+=dx;y+=dy;bx,by=int(x//radius),int(y//radius)
        closest=radius*radius;nearest=None
        for cx in (bx-1,bx,bx+1):
            for cy in (by-1,by,by+1):
                for idx in buckets.get((cx,cy),()):
                    if idx in used:continue
                    sx,sy,_=detections[idx];distance=(sx-x)**2+(sy-y)**2
                    if distance<closest:closest=distance;nearest=idx
        if nearest is None:continue
        used.add(nearest)
        sx,sy,peak=detections[nearest]
        pairs.append((sx,sy,math.sqrt(closest),mag,name,peak))
    return pairs


def _score(pairs, width, height, radius, controls):
    """Bound false-positive rates using shifted sky models and local residuals."""
    import statistics
    if len(pairs)<8:return False,'Fewer than eight strong point-like catalogue/photo candidates.'
    xs=[p[0] for p in pairs];ys=[p[1] for p in pairs]
    if max(xs)-min(xs)<width*.22 or max(ys)-min(ys)<height*.16:
        return False,'Matches are insufficiently distributed across the sky image.'
    # Multiple independent image regions rather than several nearby objects.
    regions={(min(3,int(x/(width/4))),min(2,int(y/(height/3)))) for x,y in zip(xs,ys)}
    if len(regions)<4:return False,'Matches occupy too few independent image regions.'
    residuals=[p[2] for p in pairs]
    if statistics.median(residuals)>radius*.52 or sorted(residuals)[int(.8*(len(pairs)-1))]>radius*.84:
        return False,'The photo-star positional residuals are too large.'
    if controls and (len(pairs)<max(8,2*max(controls)+3)):
        return False,'Coincidental bright-feature matches are too common in displaced-sky control tests.'
    return True,'Independent point-source, geometry and displaced-sky checks passed.'


def crosscheck(source,wcs,max_markers=80,excluded_zones=None,zone_rotation=0):
    """Return verified bright-star positions only; fail closed on uncertainty.

    Exclusion-zone coordinates are normalised to the full photograph. The
    rendered original is always untouched and matches emitted centroids.
    """
    try:
        import cv2
        from sky_map_engine import catalogue
        stars=catalogue().get('stars') or []
        if not stars:
            return {'markers':[],'north':None,'verified':False,
                    'note':'Download Stars and star names in Sky Maps Data & Updates for independent verification.'}
        image=cv2.imread(str(source),cv2.IMREAD_GRAYSCALE)
        if image is None or min(image.shape[:2])<300:
            return {'markers':[],'north':None,'verified':False,'note':'The original photograph cannot be checked for star alignment.'}
        height,width=image.shape[:2];scale=min(1.0,1600./max(width,height))
        small=cv2.resize(image,(round(width*scale),round(height*scale)),interpolation=cv2.INTER_AREA) if scale<1 else image
        sh,sw=small.shape[:2]
        from plate_foreground import coverage
        permitted=coverage(sw,sh,excluded_zones or [],bool(zone_rotation),margin=4)
        detections=_candidate_sources(small,permitted)
        if not detections:return {'markers':[],'north':None,'verified':False,'detected_features':0,
                'note':'No sufficiently compact star-like features in unexcluded sky regions; no stars verified.'}
        radius=3.25  # on analysis image, NOT 20 full-resolution pixels indiscriminately
        candidates=[]
        for row in stars:
            if len(row)<3:continue
            try:
                mag=float(row[2]);
                if mag>5.8:continue
                xy=project_star(row[0],row[1],wcs)
            except (TypeError,ValueError,OverflowError):continue
            if not xy:continue
            x,y=xy
            if not (.12*width<=x<=.88*width and .12*height<=y<=.88*height):continue
            candidates.append((x*scale,y*scale,mag,str(row[3])[:35] if len(row)>3 else ''))
        candidates.sort(key=lambda p:p[2])
        outcomes=[]
        for flip in (False,True):
            predicted=[]
            for x,y,mag,name in candidates:
                if flip:y=sh-1-y
                ix,iy=int(round(x)),int(round(y))
                if not(5<=ix<sw-5 and 5<=iy<sh-5) or permitted[iy,ix]==0:continue
                predicted.append((x,y,mag,name))
            actual=_pair(predicted,detections,0,0,radius)
            # False-match baseline: same stars but shifted to unrelated positions.
            controls=[len(_pair(predicted,detections,dx,dy,radius)) for dx,dy in
                      ((31,17),(-37,23),(41,-29),(-19,-35))]
            passed,reason=_score(actual,sw,sh,radius,controls)
            outcomes.append((passed,actual,reason,flip,controls))
        valid=[item for item in outcomes if item[0]]
        if len(valid)!=1:
            reason=('Both image-Y orientations appear plausible; orientation remains unverified.' if len(valid)>1 else
                    'No image orientation passed strict star-pattern checks. '+outcomes[0][2])
            return {'markers':[],'north':None,'image_y_flipped':False,'verified':False,
                    'detected_features':len(detections),'candidate_matches':max(len(o[1]) for o in outcomes),
                    'control_matches':max(max(o[4]) for o in outcomes),
                    'note':reason+' Green star circles and trusted saving are withheld.'}
        passed,pairs,reason,flipped,controls=valid[0]
        # Even if only one passed, guard against near-equal suspicious candidates.
        other=outcomes[0 if flipped else 1]
        if len(pairs)<len(other[1])+5:
            return {'markers':[],'north':None,'verified':False,'detected_features':len(detections),
                    'candidate_matches':len(pairs),'note':'Image-up orientation is not uniquely supported by the star matches.'}
        corrected=dict(wcs)
        if flipped:
            from plate_geometry import flip_y_wcs
            corrected=flip_y_wcs(wcs,height)
        markers=[{'x':round(x/sw*100,3),'y':round(y/sh*100,3),'mag':mag,
                  'name':name,'residual_px':round(res/scale,2)}
                 for x,y,res,mag,name,_ in pairs[:max_markers]]
        return {'markers':markers,'north':celestial_north(corrected),'image_y_flipped':flipped,
                'verified':True,'detected_features':len(detections),'reference_matches':len(pairs),
                'control_matches':max(controls),'median_residual_px':round(sorted(p[2] for p in pairs)[len(pairs)//2]/scale,2),
                'note':'Verified catalogue/photo point sources, unique orientation and shifted-sky false-match controls. '
                        'Wide-lens edge positions remain approximate.'}
    except Exception:
        return {'markers':[],'north':None,'verified':False,
                'note':'Independent photo-star verification unavailable; no calibration can be trusted from this solve.'}
