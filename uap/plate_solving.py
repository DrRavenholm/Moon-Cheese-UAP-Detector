"""Optional offline ASTAP plate solving. No camera is opened by this module.

All image selections are validated against saved Moon Cheese photographs. Solutions
are provisional until an administrator explicitly saves the calibration.
"""
import json
import math
import os
import re
import secrets
import shutil
import subprocess
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from common import DATA, read_config
from photography import ROOT as PHOTO_ROOT, output_path, result_path
from sky_map_data import ROOT as SKY_DATA
from plate_diagnostics import image_quality, prepare_background_equalized, parse_analysis, failure_reason
from plate_geometry import pixel_sky, footprint, crop_fov, crop_wcs, flip_y_wcs, pointing_to_radec

ROOT = DATA / 'plate-solving'
REQUESTS = ROOT / 'requests'
RESULTS = ROOT / 'results'
CALIBRATION = ROOT / 'camera-calibration.json'
SETUP_REQUEST = ROOT / 'install-request.json'
SETUP_STATUS = ROOT / 'install-status.json'
TOKEN = re.compile(r'^[0-9a-f]{32}$')
W08 = SKY_DATA / 'plate_solver' / 'w08_0101.001'


def _write(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o750)
    tmp = path.parent / ('.'+path.name+'.'+secrets.token_hex(8))
    try:
        with tmp.open('x', encoding='utf-8') as stream:
            os.chmod(tmp, 0o600)
            json.dump(obj, stream, ensure_ascii=False)
            stream.flush(); os.fsync(stream.fileno())
        os.replace(tmp, path)
    finally: tmp.unlink(missing_ok=True)


def _read(path):
    try:
        obj=json.loads(path.read_text(encoding='utf-8'))
        return obj if isinstance(obj,dict) else {}
    except (ValueError,OSError):return {}


def solver_path():
    return shutil.which('astap_cli') or shutil.which('astap')


def setup_status():
    status=_read(SETUP_STATUS)
    return {'solver_installed':bool(solver_path()), 'index_installed':W08.is_file() and W08.stat().st_size>100000,
            'setup':status,'calibration':_read(CALIBRATION)}


def photo_source(token):
    if not isinstance(token,str) or not TOKEN.fullmatch(token):raise ValueError('Invalid photograph reference')
    # Safe exact filenames, only files produced by Moon Cheese Photography.
    for ext in ('jpg','png'):
        source=output_path(token,ext)
        if source.is_file() and not source.is_symlink() and 10_000 < source.stat().st_size < 80_000_000:
            return source
    raise ValueError('The saved full-resolution photograph is no longer available')


def photograph_details(token, path=None):
    from plate_timestamp import details
    source=path or photo_source(token)
    from common import read_config
    return details(_read(result_path(token)),source,read_config())


def photograph_date(token, path):
    from datetime import datetime
    return datetime.fromisoformat(photograph_details(token,path)['capture_utc'])


def photograph_info(token):
    # Administrator-only HTTP route calls this; no filesystem paths exposed.
    source=photo_source(token)
    result=photograph_details(token,source)
    result['photograph_token']=token
    return result


def queue_solve(token, *, field_height=67.0, auto_retry=True, pointing='none', bearing=None, elevation=None, central_crop=True,
                time_override='',time_confirmed=False,use_red_zones=False,zones_confirmed=False,zones_rotated=False):
    source=photo_source(token)
    if not 20 <= float(field_height) <= 85: raise ValueError('Choose a plausible vertical field of view, 20–85 degrees')
    if pointing not in ('none','manual','zenith'):raise ValueError('Choose a valid camera pointing option.')
    if pointing=='manual':
        try:bearing=float(bearing);elevation=float(elevation)
        except (TypeError,ValueError):raise ValueError('Enter the approximate camera-centre bearing and elevation.')
        if not (math.isfinite(bearing) and 0<=bearing<360 and math.isfinite(elevation) and 0<=elevation<=90):
            raise ValueError('Enter a camera-centre bearing of 0–359° and elevation of 0–90°.')
    capture_override=None
    if time_override:
        from plate_timestamp import override_utc
        capture_override=override_utc(time_override,time_confirmed).isoformat()
    if use_red_zones:
        if not zones_confirmed:
            raise ValueError('Check the red zones over the selected photograph and confirm their alignment first.')
        from detection_zones import read as read_zones
        from plate_foreground import exclusions,signature
        zone_config=read_zones()
        if not exclusions(zone_config):
            raise ValueError('No saved red Detection Zones are available for calibration masking.')
        zones_hash=signature(zone_config)
    else:
        zones_hash=None
    if not solver_path():raise ValueError('Install ASTAP before solving a photograph')
    if not W08.is_file():raise ValueError('Download the W08 wide-field star index first')
    REQUESTS.mkdir(parents=True,exist_ok=True,mode=0o750)
    if list(REQUESTS.glob('*.json')):raise ValueError('A calibration solve is already queued')
    jobid=secrets.token_hex(16)
    _write(RESULTS/(jobid+'.json'),{'state':'queued','message':'Waiting for offline plate solver','token':token})
    _write(REQUESTS/(jobid+'.json'),{'token':token,'field_height':float(field_height),
                                   'auto_retry':bool(auto_retry),'pointing':pointing,'bearing':bearing,'elevation':elevation,
                                   'central_crop':bool(central_crop),'time_override':capture_override,
                                   'use_red_zones':bool(use_red_zones),'zone_signature':zones_hash,
                                   'zones_rotated':bool(zones_rotated),'created':time.time()})
    return jobid


def result(jobid):
    if not TOKEN.fullmatch(str(jobid)):raise ValueError('Invalid calibration job')
    obj=_read(RESULTS/(jobid+'.json'))
    if not obj:raise ValueError('Calibration job not found')
    return obj


def latest_result():
    """Read the last completed private solve report after page reload.

    A job token is never guessed from a URL, and results are not public.
    """
    if not RESULTS.is_dir():
        return {}
    cutoff=time.time()-7*86400
    for path in sorted(RESULTS.glob('*.json'), key=lambda f:f.stat().st_mtime, reverse=True)[:15]:
        if path.is_symlink() or not TOKEN.fullmatch(path.stem) or path.stat().st_mtime<cutoff:
            continue
        payload=_read(path)
        if payload.get('state') in ('solved','error'):
            # Send only diagnostic context, not the photo, WCS or camera location.
            return {'state':payload['state'],'message':str(payload.get('message',''))[:240],
                    'diagnostics':payload.get('diagnostics',{}),'attempts':payload.get('attempts',[]),
                    'reported_utc':datetime.fromtimestamp(path.stat().st_mtime,timezone.utc).isoformat()}
    return {}


def _prune_result_history():
    """Keep seven days / at most 100 short diagnostic records."""
    if not RESULTS.is_dir():return
    now=time.time()
    known=[]
    for file in RESULTS.glob('*.json'):
        if file.is_symlink() or not TOKEN.fullmatch(file.stem):
            continue
        try:
            stat=file.stat()
            if stat.st_mtime<now-7*86400 or stat.st_size>200000:
                file.unlink(missing_ok=True)
            else:
                known.append((stat.st_mtime,file))
        except OSError:pass
    for _,file in sorted(known,reverse=True)[100:]:
        file.unlink(missing_ok=True)


def parse_ini(content):
    fields={}
    for line in content.splitlines():
        if '=' in line:
            k,v=line.split('=',1)
            k=k.strip().upper()
            if re.fullmatch(r'[A-Z][A-Z0-9_]{0,20}',k): fields[k]=v.split(' // ',1)[0].strip()
    if fields.get('PLTSOLVD','').upper() not in ('T','TRUE'):
        detail=fields.get('ERROR','No reliable matching star pattern was found')[:180]
        raise ValueError('Plate solving failed: '+detail)
    keys=['CRVAL1','CRVAL2','CRPIX1','CRPIX2','CD1_1','CD1_2','CD2_1','CD2_2']
    try: output={k:float(fields[k]) for k in keys}
    except (KeyError,ValueError,OverflowError):raise ValueError('ASTAP returned an incomplete astrometric solution')
    if not all(math.isfinite(v) for v in output.values()):raise ValueError('ASTAP returned invalid coordinates')
    if not 0<=output['CRVAL1']<360 or not -90<=output['CRVAL2']<=90:
        raise ValueError('Plate-solved celestial coordinates are out of range')
    determinant=output['CD1_1']*output['CD2_2']-output['CD1_2']*output['CD2_1']
    if abs(determinant)<1e-13 or abs(determinant)>1:
        raise ValueError('Plate-solved image scale is invalid')
    output['CROTA2']=float(fields.get('CROTA2',0)) if 'CROTA2' in fields else None
    return output


def _orientation(solution, captured, lat, lon, width, height):
    """True image-centre altitude/azimuth and direction toward top-edge pixels."""
    from skyfield.api import load, load_file, wgs84, Star
    ephemeris=SKY_DATA/'planets'/'de440s.bsp'
    if not ephemeris.is_file():raise ValueError('Download the planetary ephemeris to determine bearing and elevation')
    earth=load_file(str(ephemeris))['earth']
    skytime=load.timescale(builtin=True).from_datetime(captured)
    place=earth+wgs84.latlon(latitude_degrees=lat, longitude_degrees=lon)
    def altaz(x,y):
        a,d=pixel_sky(solution,x,y)
        star=Star(ra_hours=a/15.0, dec_degrees=d)
        alt,az,_=place.at(skytime).observe(star).apparent().altaz()
        return float(alt.degrees),float(az.degrees)
    x=(width-1)/2;y=(height-1)/2
    alt,az=altaz(x,y)
    up_alt,up_az=altaz(x,max(0,y-100))
    east=math.radians(((up_az-az+180)%360)-180)*math.cos(math.radians(alt))
    north=math.radians(up_alt-alt)
    bearing_up=math.degrees(math.atan2(east,north))%360 if abs(east)+abs(north)>1e-12 else None
    return {'bearing_deg':round(az,3),'elevation_deg':round(alt,3),
            'image_up_heading_deg':round(bearing_up,3) if bearing_up is not None else None}


class PlateSolveError(ValueError):
    """User-safe failure with bounded, structured diagnostic evidence."""
    def __init__(self, message, *, diagnostics=None, attempts=None):
        super().__init__(message)
        self.diagnostics = diagnostics or {}
        self.attempts = attempts or []


def _ini_fields(content):
    output = {}
    for line in (content or '').splitlines():
        if '=' not in line:
            continue
        key, value = line.split('=', 1)
        key = key.strip().upper()
        if key in ('PLTSOLVD', 'ERROR', 'WARNING'):
            output[key] = value.split(' // ', 1)[0].strip()[:240]
    return output


def _attempt_plan(source,prepared,fov,auto_retry,hint=None,cropped=None):
    """Bounded ASTAP plan: preserve first-pass behaviour and exact fallback."""
    attempts=[]
    if hint:
        attempts.append(('Position-assisted original',source,fov,hint,None,0,False))
        if auto_retry and prepared is not None:
            attempts.append(('Position-assisted gradient correction',prepared,fov,hint,None,0,False))
    attempts.append(('Original photograph',source,fov,None,None,0,False))
    if prepared is not None and auto_retry:
        attempts += [
            ('Sky-gradient corrected',prepared,fov,None,None,0,False),
            ('Sky-gradient corrected · narrower FOV',prepared,max(20,round(fov*.85,2)),None,None,0,False),
            ('Sky-gradient corrected · wider FOV',prepared,min(85,round(fov*1.15,2)),None,None,0,False),
        ]
    if cropped is not None and auto_retry:
        crop_path,left,top,crop_fraction=cropped
        attempts.append(('Central crop · wide-angle retry',crop_path,round(crop_fov(fov,crop_fraction),2),None,(left,top),0,False))
    if auto_retry:
        # ASTAP's documented -z 1 and -speed slow target broad/blurred source
        # features without making every fast solve use the expensive mode.
        attempts.append(('High-detail, slow search',source,fov,hint,None,1,True))
        if cropped is not None:
            crop_path,left,top,crop_fraction=cropped
            attempts.append(('Central crop · high-detail slow search',crop_path,round(crop_fov(fov,crop_fraction),2),hint,(left,top),1,True))
    return attempts


def solve(token, field_height, *, executable=None, root=None, timeout=45, auto_retry=True,
          progress=None,pointing='none',bearing=None,elevation=None,central_crop=True,
          time_override=None,use_red_zones=False,zone_signature=None,zones_rotated=False):
    """Run a bounded offline ASTAP attempt sequence with diagnostics on failure."""
    source = photo_source(token)
    exe = executable or solver_path()
    if not exe:
        raise ValueError('ASTAP command-line solver is not installed')
    dbroot = Path(root) if root is not None else W08.parent
    if not (dbroot/'w08_0101.001').is_file():
        raise ValueError('ASTAP W08 wide-field star index is missing')
    fov = float(field_height)
    if not math.isfinite(fov) or not 20 <= fov <= 85:
        raise ValueError('Choose an approximate vertical field of view from 20 to 85 degrees')
    ROOT.mkdir(parents=True,exist_ok=True,mode=0o750)
    photo_time=photograph_details(token,source)
    if time_override:
        from plate_timestamp import override_utc
        # Queue worker checks previously confirmed UTC, not untrusted form values.
        exposure_date=override_utc(time_override,True)
        photo_time['capture_utc']=exposure_date.isoformat()
        try:
            from zoneinfo import ZoneInfo
            photo_time['local_time']=exposure_date.astimezone(ZoneInfo(photo_time['local_timezone'])).isoformat()
        except (ValueError,KeyError,ImportError):pass
        photo_time['timestamp_source']='administrator_confirmed_utc'
        photo_time['timestamp_confidence']='confirmed_by_admin'
        photo_time['timestamp_note']='Administrator-entered UTC for this solve only; original photo unchanged.'
    else:
        exposure_date=photograph_date(token,source)
    zones=[]
    if use_red_zones:
        from detection_zones import read as read_zones
        from plate_foreground import exclusions,signature
        current=read_zones()
        if signature(current)!=zone_signature:
            raise PlateSolveError('Red Detection Zones changed after calibration was queued. Review the overlay and retry.')
        zones=exclusions(current)
        if not zones:raise PlateSolveError('There are no saved red exclusion zones to use.')
    hint=None
    if pointing in ('manual','zenith'):
        try:
            from sky_map_engine import coordinates
            lat,lon=coordinates()
            if pointing=='zenith':bearing,elevation=0,90
            ra,dec=pointing_to_radec(exposure_date,lat,lon,bearing,elevation)
            hint={'ra':round(ra/15,7),'spd':round(dec+90,7),'radius':35 if pointing=='zenith' else 45}
        except (ValueError,TypeError,ImportError,OSError) as exc:
            # Hint is optional: the original, unrestricted solve is mandatory.
            hint=None
    diagnostics = {'requested_fov_deg':round(fov,2),
                   'solver':'ASTAP offline', 'auto_retry':bool(auto_retry),
                   'pointing_hint':pointing if hint else 'unavailable',
                   'pointing_note':'Approximate initial search only; full-sky fallback retained.' if hint else 'Full-sky search.',
                   'photo_timestamp_source':photo_time['timestamp_source'],
                   'photo_timestamp_confidence':photo_time['timestamp_confidence'],
                   'used_red_zones':bool(zones),'red_zone_count':len(zones),
                   'red_zone_mask_rotated':bool(zones_rotated)}
    attempts=[]

    def update(message):
        if progress:
            progress(message, dict(diagnostics), list(attempts))

    with tempfile.TemporaryDirectory(prefix='mc-plates-',dir=str(ROOT)) as tmp:
        workspace = Path(tmp)
        update('Analysing image quality before star matching…')
        try:
            diagnostics['image'] = image_quality(source)
        except (ImportError, ValueError, OSError) as exc:
            diagnostics['image_warning'] = 'Image-quality statistics unavailable; the original image will still be tried.'
        # -analyse is ASTAP's own star detector; results are more informative
        # than the separate heuristic count above. It does not require a solve.
        try:
            check = subprocess.run([exe, '-f', str(source), '-analyse', '30'],
                        capture_output=True, text=True, timeout=22,
                        stdin=subprocess.DEVNULL, check=False)
            diagnostics.update(parse_analysis(check.stdout))
        except (OSError, subprocess.TimeoutExpired):
            diagnostics['analysis_note'] = 'ASTAP star-count analysis unavailable.'

        solve_image=source
        if zones:
            try:
                from plate_foreground import temporary_mask
                solve_image=temporary_mask(source,workspace/'temporary-red-exclusion.png',zones,bool(zones_rotated))
                diagnostics['foreground_note']='Optional red polygons excluded on temporary processing copies only.'
            except (ImportError,OSError,ValueError) as exc:
                raise PlateSolveError('Could not safely prepare selected red-zone calibration mask.',diagnostics=diagnostics)
        prepared=None
        if auto_retry:
            try:
                prepared=prepare_background_equalized(solve_image,workspace/'gradient-corrected.png')
            except (ImportError, ValueError, OSError):
                diagnostics['preprocessing_note'] = 'Temporary sky-gradient correction could not be prepared.'

        cropped=None
        if auto_retry and central_crop:
            try:
                import cv2
                original=cv2.imread(str(solve_image),cv2.IMREAD_GRAYSCALE)
                if original is not None and min(original.shape[:2])>=600:
                    h,w=original.shape[:2]
                    fraction=.67
                    cw,ch=int(w*fraction),int(h*fraction)
                    left,top=(w-cw)//2,(h-ch)//2
                    crop_path=workspace/'central-crop.png'
                    if cv2.imwrite(str(crop_path),original[top:top+ch,left:left+cw]):
                        cropped=(crop_path,left,top,fraction)
                    del original
            except (ImportError,OSError,ValueError):
                diagnostics['crop_note']='Central crop retry could not be prepared.'
        plan=_attempt_plan(solve_image, prepared, fov, auto_retry,hint,cropped)
        if zones:
            plan=[(label.replace('Original photograph','Full-frame photo with red zones masked'),
                   input_photo,try_fov,search_hint,crop_offset,downsample,slow)
                  for label,input_photo,try_fov,search_hint,crop_offset,downsample,slow in plan]
        solution=None
        used_crop=None
        selected_source=source
        for index,(label, input_photo, try_fov, search_hint, crop_offset, downsample, slow) in enumerate(plan,1):
            update('ASTAP attempt '+str(index)+' of '+str(len(plan))+': '+label+'…')
            prefix=str(workspace/('attempt-'+str(index)))
            command=[exe,'-f',str(input_photo),'-fov',str(try_fov),'-r','180',
                     '-D','w08','-d',str(dbroot),'-z',str(downsample),'-o',prefix]
            if slow:command += ['-speed','slow']
            if search_hint:
                command += ['-ra',str(search_hint['ra']),'-spd',str(search_hint['spd']),'-r',str(search_hint['radius'])]
                # Existing -r 180 is replaced, not duplicated on ASTAP command lines.
                radius_index=command.index('-r');del command[radius_index:radius_index+2]
            began=time.monotonic()
            entry={'attempt':index,'method':label,'fov_deg':try_fov,'downsampling':downsample,'slow_search':slow}
            try:
                run=subprocess.run(command,capture_output=True,text=True,
                        timeout=max(5,min(45,float(timeout))),
                        stdin=subprocess.DEVNULL,check=False)
                entry['exit_code']=int(run.returncode)
                entry['astap_analysis']=parse_analysis(run.stdout)
                ini=Path(prefix+'.ini')
                parsed=_ini_fields(ini.read_text(encoding='utf-8',errors='replace')[:20000]) if ini.is_file() else {}
                entry['warning']=parsed.get('WARNING','')
                entry['reason']=failure_reason(run.returncode, parsed.get('ERROR',''))
                if ini.is_file():
                    try:
                        solution=parse_ini(ini.read_text(encoding='utf-8',errors='replace')[:20000])
                        entry['state']='solved'
                        entry['reason']='ASTAP solved and returned a complete coordinate solution.'
                        if crop_offset:
                            solution=crop_wcs(solution,crop_offset[0],crop_offset[1])
                            used_crop=True
                        else:used_crop=False
                        selected_source=input_photo
                    except ValueError as exc:
                        entry['state']='failed'
                        # Preserve the source-reported failure, not generic JSON/HTML.
                        entry['reason']=str(exc)[:240]
                else:
                    entry['state']='failed'
                    entry['reason']=failure_reason(run.returncode)
                    if run.returncode==0:
                        entry['reason']='No ASTAP result file was produced; check the solver installation.'
            except subprocess.TimeoutExpired:
                entry.update(state='timed_out',reason='ASTAP exceeded this attempt’s time limit.')
            except OSError:
                entry.update(state='failed',reason='ASTAP could not start; verify the installed solver.')
            entry['elapsed_seconds']=round(time.monotonic()-began,1)
            attempts.append(entry)
            update('ASTAP '+('found a star-field solution.' if solution else 'attempt '+str(index)+' completed without a solution.'))
            if solution is not None:
                diagnostics['successful_attempt']=index
                break

        if solution is None:
            code=next((a.get('exit_code') for a in reversed(attempts) if a.get('exit_code') is not None),None)
            detected=diagnostics.get('astap_detected_stars')
            if code in (32,33):
                message='ASTAP could not load the W08 database. Check the installed database.'
            elif code==16:
                message='ASTAP could not read the calibration photograph.'
            elif code==2 or (detected is not None and detected<25):
                message='Plate solving failed: ASTAP found too few usable stars in the selected photograph.'
            else:
                message='Plate solving failed: no reliable star-pattern match, including the bounded retry attempts.'
            raise PlateSolveError(message,diagnostics=diagnostics,attempts=attempts)

    # Original pixel dimensions are essential for the crop-WCS offset, WCS
    # footprint and image-up heading. No analysis result is written to source.
    import cv2
    original=cv2.imread(str(source),cv2.IMREAD_GRAYSCALE)
    if original is None:raise PlateSolveError('The original calibration photograph could not be reopened.',diagnostics=diagnostics,attempts=attempts)
    height,width=original.shape[:2]
    # Independent, evidence-based overlay against the ORIGINAL photograph.
    # Do not draw markers from transformed/preprocessed pixel positions.
    from plate_overlay import crosscheck
    overlay=crosscheck(source,solution,excluded_zones=zones,zone_rotation=zones_rotated)
    if overlay.pop('image_y_flipped',False):
        solution=flip_y_wcs(solution,height)
        diagnostics['wcs_coordinate_convention']='Confirmed bottom-up source coordinates, converted to original image pixels.'
    lat,lon=None,None
    try:
        from sky_map_engine import coordinates
        lat,lon=coordinates()
        orientation=_orientation(solution,exposure_date,lat,lon,width,height)
    except (ValueError,ImportError,KeyError,OSError):
        orientation={'bearing_deg':None,'elevation_deg':None,'image_up_heading_deg':None}
    try:
        approx_hfov,approx_vfov=footprint(solution,width,height)
    except (ValueError,KeyError,TypeError):
        approx_hfov=approx_vfov=None
    centre_ra,centre_dec=pixel_sky(solution,(width-1)/2,(height-1)/2)
    match_count=len(overlay.get('markers',[]))
    trustworthy=(overlay.get('verified') is True and match_count>=8 and not used_crop
                 and orientation['bearing_deg'] is not None and
                 photo_time['timestamp_source']!='file_mtime')
    if used_crop:diagnostics['crop_solution_note']='Crop solution is provisional; full-frame geometry and distortion remain unverified.'
    return {'state':'solved','message':'ASTAP matched the photograph against its offline star index',
            'token':token,'capture_utc':exposure_date.isoformat(), 'photo_time':photo_time, 'solved_utc':datetime.now(timezone.utc).isoformat(),
            'latitude':lat,'longitude':lon,'ra_deg':round(centre_ra,6),
            'dec_deg':round(centre_dec,6),**orientation,
            'rotation_deg':solution.get('CROTA2'),'approx_hfov_deg':approx_hfov,'approx_vfov_deg':approx_vfov,
            'wcs':{key:value for key,value in solution.items() if key!='CROTA2'},
            'overlay':overlay, 'diagnostics':diagnostics, 'attempts':attempts,
            'verified':trustworthy,'crop_only':bool(used_crop),'match_count':match_count,
            'warning':('A solution was found, but unique star-pattern verification, photo timestamp or geometry is insufficient for trusted saving. ' if not trustworthy else '') + ('The sky location was solved, but local bearing/elevation are unavailable. Check detector location and download the JPL planetary ephemeris. ' if orientation['bearing_deg'] is None else '') + 'Wide-angle lens distortion is not yet calibrated. Angular measurements are approximate, especially near image edges. Existing camera settings have not changed.'}


def process_requests():
    _prune_result_history()
    REQUESTS.mkdir(parents=True,exist_ok=True,mode=0o750)
    ROOT.mkdir(parents=True,exist_ok=True,mode=0o750)
    for task in sorted(REQUESTS.glob('*.json')):
        if task.is_symlink() or task.stat().st_size>2048:task.unlink(missing_ok=True);continue
        jobid=task.stem
        if not TOKEN.fullmatch(jobid):task.unlink(missing_ok=True);continue
        job=_read(task);task.unlink(missing_ok=True)
        token=job.get('token','')
        try:
            if not isinstance(token,str) or not TOKEN.fullmatch(token):raise ValueError('Invalid image reference')
            _write(RESULTS/(jobid+'.json'),{'state':'running','message':'ASTAP is matching stars offline','token':token})
            def report(message, diagnostics, attempts):
                _write(RESULTS/(jobid+'.json'),{'state':'running','message':message,'token':token,
                       'diagnostics':diagnostics,'attempts':attempts})
            payload=solve(token,float(job.get('field_height',67)),
                          auto_retry=job.get('auto_retry',True),pointing=job.get('pointing','none'),
                          bearing=job.get('bearing'),elevation=job.get('elevation'),
                          central_crop=job.get('central_crop',True),progress=report,
                          time_override=job.get('time_override'),use_red_zones=job.get('use_red_zones',False),
                          zone_signature=job.get('zone_signature'),zones_rotated=job.get('zones_rotated',False))
            _write(RESULTS/(jobid+'.json'),payload)
        except PlateSolveError as exc:
            _write(RESULTS/(jobid+'.json'),{'state':'error','message':str(exc)[:240],
                  'token':token,'diagnostics':exc.diagnostics,'attempts':exc.attempts})
        except Exception as exc:
            _write(RESULTS/(jobid+'.json'),{'state':'error','message':str(exc)[:240],'token':token})


def save_calibration(jobid):
    payload=result(jobid)
    if payload.get('state')!='solved':raise ValueError('Only a successful plate solution can be saved')
    if (payload.get('crop_only') or not payload.get('verified') or
            not payload.get('overlay',{}).get('verified') or int(payload.get('match_count',0))<8):
        raise ValueError('Calibration cannot be saved until at least eight independently validated, spatially distributed catalogue/photo stars are verified in the full original image and a valid local direction is available.')
    photo_source(payload['token'])
    selected={k:payload[k] for k in ('token','capture_utc','solved_utc','latitude','longitude',
        'ra_deg','dec_deg','bearing_deg','elevation_deg','image_up_heading_deg','rotation_deg',
        'approx_hfov_deg','approx_vfov_deg','wcs','overlay','warning','photo_time')}
    selected['saved_utc']=datetime.now(timezone.utc).isoformat()
    _write(CALIBRATION,selected)
    return selected
