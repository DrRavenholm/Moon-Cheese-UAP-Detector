/* Moon Cheese private offline plate-solving review. Catalogue crosses are drawn
   ONLY from verified photo/sky coincidences supplied by the plate worker. */
(()=>{'use strict';
const root=document.getElementById('plate-calibration');if(!root)return;
const $=id=>document.getElementById(id),csrf=root.dataset.csrf;
let token='',job='',overlay=[],north=null,originalHold=80;
const msg=(s,error=false)=>{$('plate-error').textContent=error?s:'';$('plate-job-status').textContent=error?'Plate solving failed — review the diagnostic details below.':s;};
const post=async(url,payload)=>{const body=new FormData();body.append('csrf',csrf);Object.entries(payload).forEach(([k,v])=>body.append(k,v));
 const response=await fetch(url,{method:'POST',body,credentials:'same-origin'});
 if(!(response.headers.get('content-type')||'').toLowerCase().includes('json'))throw Error('The calibration server returned an unexpected response; check Moon Cheese service logs.');
 const result=await response.json();if(!response.ok)throw Error(result.error||'Calibration action failed');return result;};
const get=async(url)=>{const r=await fetch(url,{credentials:'same-origin',cache:'no-store'});if(!(r.headers.get('content-type')||'').includes('json'))throw Error('The calibration service returned an unexpected response.');
 const v=await r.json();if(!r.ok)throw Error(v.error||'Calibration status unavailable');return v;};
const photoUrl=t=>'/storage/photos/'+encodeURIComponent(t)+'/original';
const pointing=$('plate-pointing');
function updatePointing(){const manual=pointing.value==='manual';
 $('plate-pointing-coordinates').hidden=!manual;
 $('plate-pointing-coordinates').style.display=manual?'flex':'none';
 $('plate-pointing-note').textContent=pointing.value==='zenith'?
 'Zenith means 90° elevation, directly overhead. No bearing or elevation measurement is needed.':
 'Manual bearing and elevation are optional estimates of the optical centre, not of the image top edge.';
}
pointing.addEventListener('change',updatePointing);updatePointing();
let savedZones=[];
const preview=$('plate-zone-preview'),mask=$('plate-use-red-zones'),zoneControls=$('plate-zone-controls');
function drawZonePreview(){preview.replaceChildren();const show=mask.checked&&savedZones.length>0;
 preview.hidden=!show;zoneControls.hidden=!show;
 if(!show)return;
 const rotate=$('plate-mask-rotation').value==='180';
 for(const zone of savedZones){
  const poly=document.createElementNS('http://www.w3.org/2000/svg','polygon');
  poly.setAttribute('points',zone.points.map(([x,y])=>`${(rotate?1-x:x)*1000},${(rotate?1-y:y)*1000}`).join(' '));
  poly.setAttribute('fill','rgba(255,58,58,.24)');poly.setAttribute('stroke','#ff5555');
  poly.setAttribute('stroke-width','3');preview.append(poly);
 }
 $('plate-zone-count').textContent=`${savedZones.length} existing red exclusion zone(s). Ensure every red shape aligns with the foreground in THIS photograph.`;
}
mask.addEventListener('change',()=>{$('plate-zone-confirm').checked=false;drawZonePreview();});
$('plate-mask-rotation').addEventListener('change',()=>{$('plate-zone-confirm').checked=false;drawZonePreview();});
async function loadZones(){try{const data=await get('/settings/detection-zones');
 savedZones=Array.isArray(data.zones)?data.zones.filter(z=>z.type==='exclude'&&Array.isArray(z.points)):[];
 if(!savedZones.length){mask.checked=false;mask.disabled=true;
  $('plate-zone-count').textContent='No red zones are saved. Create them in Detection Zones first.';
 }
 drawZonePreview();
 }catch(e){mask.checked=false;mask.disabled=true;$('plate-zone-count').textContent='Red zones unavailable.';}}
loadZones();
async function loadPhotoInfo(t){
 $('plate-time-local').textContent='Loading…';$('plate-time-utc').textContent='Loading…';
 try{const p=await get('/sky-maps/calibration/photo/'+encodeURIComponent(t));if(t!==token)return;
  $('plate-time-local').textContent=`${p.local_time.replace('T',' ')} (${p.local_timezone})`;
  $('plate-time-utc').textContent=p.capture_utc.replace('T',' ');
  $('plate-time-provenance').textContent=`Time source: ${p.timestamp_source.replaceAll('_',' ')} · ${p.timestamp_confidence}. ${p.timestamp_note}`;
  $('plate-time-override').value=p.capture_utc.slice(0,19);
  $('plate-time-correct').checked=false;
  if(p.timestamp_source==='file_mtime')$('plate-time-provenance').textContent+=' IMPORTANT: a file modification time is not trustworthy for precise astronomical calibration. Confirm the original UTC capture time before attempting trusted saving.';
 }catch(e){if(t!==token)return;
  $('plate-time-local').textContent='Unavailable';$('plate-time-utc').textContent='Unavailable';
  $('plate-time-provenance').textContent='Photograph time metadata could not be read. '+e.message;
 }}
function choose(t){if(!/^[0-9a-f]{32}$/.test(t))return;
 token=t;job='';lensStatus();loadPhotoInfo(t);$('plate-result').hidden=true;$('plate-save').disabled=false;
 $('plate-selected-area').hidden=false;$('plate-image').src=photoUrl(t);
 $('plate-capture-status').textContent='Ready to solve the selected photograph.';
}
$('plate-saved-photo').addEventListener('change',e=>{if(e.target.value)choose(e.target.value);});
if(root.dataset.initialPhoto){$('plate-saved-photo').value=root.dataset.initialPhoto;choose(root.dataset.initialPhoto);}
let lastReady='';
async function refreshSupport(){try{const status=await get('/sky-maps/calibration/support');
 $('plate-solver-state').textContent=status.solver_installed?'Installed':'Not installed';
 $('plate-index-state').textContent=status.index_installed?'Downloaded':'Not downloaded';
 if(status.setup&&status.setup.message)$('plate-setup-message').textContent=status.setup.message;
 $('plate-solve').disabled=!(status.solver_installed&&status.index_installed);
 const ready=status.solver_installed&&status.index_installed;
 if(ready&&lastReady==='')$('plate-capture-status').textContent='Offline plate-solving support is ready.';
 lastReady=ready?'ready':'missing';
 }catch(e){/* Keep last state during temporary worker downtime. */}}
setInterval(refreshSupport,5000);
async function restoreLatestDiagnostics(){
 try{
  const previous=await get('/sky-maps/calibration/last-result');
  if(previous&&previous.state==='error'&&!job){
   renderDiagnostics(previous);
   $('plate-job-status').textContent='Previous solve failed · '+(previous.reported_utc||'')+'. The diagnostic attempts are retained below.';
   $('plate-error').textContent=previous.message||'';
  }
 }catch(e){/* An old result is optional. */}
}
restoreLatestDiagnostics();


$('plate-capture').addEventListener('click',async()=>{const b=$('plate-capture');b.disabled=true;$('plate-error').textContent='';
 try{const exposure=Number($('plate-exposure').value),gain=Number($('plate-gain').value);
  if(!Number.isFinite(exposure)||exposure<0.5||exposure>60||!Number.isFinite(gain)||gain<1||gain>16)throw Error('Choose valid exposure and gain.');
  const data=await post('/sky-maps/calibration/capture',{exposure_s:exposure,gain});
  $('plate-capture-status').textContent='Preparing the camera and taking your calibration photograph…';
  const purl=root.dataset.photographyUrl.replace('__TOKEN__',data.token);
  for(let n=0;n<180;n++){
   await new Promise(res=>setTimeout(res,1500));const state=await get(purl);
   $('plate-capture-status').textContent=state.message||state.state;
   if(state.state==='done'){choose(data.token);return;}
   if(state.state==='error')throw Error(state.message||'Photograph capture failed');
  }
  throw Error('Photograph did not finish within the expected time; check Photography.');
 }catch(e){$('plate-error').textContent=e.message;}finally{b.disabled=false;}});

function renderOverlay(){const layer=$('plate-visual-overlay');layer.replaceChildren();
 const showMarkers=$('plate-show-markers').checked,showNames=$('plate-show-labels').checked;
 for(const star of overlay){if(!showMarkers)break;
  const x=Number(star.x),y=Number(star.y);
  if(!Number.isFinite(x)||!Number.isFinite(y)||x<0||x>100||y<0||y>100)continue;
  const mark=document.createElement('span');mark.className='plate-star-point';mark.style.left=x+'%';mark.style.top=y+'%';
  mark.title=star.name?`${star.name} — cross-checked catalogue star`:'Cross-checked catalogue star';
  if(showNames&&star.name){const caption=document.createElement('span');caption.className='plate-star-name';caption.textContent=star.name;mark.append(caption);}
  layer.append(mark);
 }
 $('plate-centre').hidden=!$('plate-show-centre').checked;
 const showNorth=$('plate-show-north').checked&&Array.isArray(north)&&north.length===2;
 $('plate-north').hidden=!showNorth;
 // Image coordinates point down, so clockwise rotation of a vertical arrow
 // follows atan2(dx,-dy), not the raw celestial position angle.
 if(showNorth){const angle=Math.atan2(north[0],-north[1])*180/Math.PI;
  $('plate-north-arrow').style.display='inline-block';$('plate-north-arrow').style.transform=`rotate(${angle}deg)`;}
 layer.style.opacity=(Number($('plate-overlay-opacity').value)||0)/100;
 $('plate-opacity-label').textContent=$('plate-overlay-opacity').value+'%';
 $('plate-centre').style.opacity=layer.style.opacity;$('plate-north').style.opacity=layer.style.opacity;
}
for(const id of ['plate-show-markers','plate-show-labels','plate-show-centre','plate-show-north','plate-overlay-opacity']){
 $(id).addEventListener('input',renderOverlay);$(id).addEventListener('change',renderOverlay);
}
$('plate-original').addEventListener('click',()=>{const slider=$('plate-overlay-opacity');
 if(Number(slider.value)>0){originalHold=Number(slider.value);slider.value='0';$('plate-original').textContent='Show overlay';}
 else{slider.value=String(originalHold||80);$('plate-original').textContent='Original photo';}
 renderOverlay();});
$('plate-retry').addEventListener('click',()=>{$('plate-result').hidden=true;job='';$('plate-job-status').textContent='Choose a different photograph above, then solve again.'; $('plate-selected-area').scrollIntoView({behavior:'smooth',block:'start'});});

function renderDiagnostics(v){
 const diagnostics=v&&v.diagnostics||{},attempts=Array.isArray(v&&v.attempts)?v.attempts:[];
 const box=$('plate-diagnostics');if(!box)return;
 box.hidden=Object.keys(diagnostics).length===0&&attempts.length===0;
 if(box.hidden)return;
 const image=diagnostics.image||{};
 const pieces=[];
 if(image.width&&image.height)pieces.push(`Photograph: ${image.width} × ${image.height}`);
 if(Number.isFinite(Number(image.star_like_features)))pieces.push(`${image.star_like_features} estimated compact bright features (not confirmed stars)`);
 if(Number.isFinite(Number(diagnostics.astap_detected_stars)))pieces.push(`ASTAP detected: ${diagnostics.astap_detected_stars} usable stars`);
 if(Number.isFinite(Number(diagnostics.astap_median_hfd)))pieces.push(`ASTAP median HFD: ${diagnostics.astap_median_hfd}`);
 if(diagnostics.photo_timestamp_source)pieces.push(`Time: ${diagnostics.photo_timestamp_source.replaceAll('_',' ')} (${diagnostics.photo_timestamp_confidence})`);
 if(diagnostics.used_red_zones)pieces.push(`${diagnostics.red_zone_count} red zone(s) masked on temporary copies`);
 if(diagnostics.astap_median_hfd>=8)pieces.push('Broad light sources (HFD ≥ 8); focus/trailing/noise possible, not confirmed');
 if(diagnostics.requested_fov_deg)pieces.push(`Initial FOV estimate: ${diagnostics.requested_fov_deg}°`);
 $('plate-diag-intro').textContent=pieces.join(' · ')||'ASTAP is preparing the photograph.';
 const list=$('plate-diag-attempts');list.replaceChildren();
 for(const attempt of attempts){
  const item=document.createElement('li');
  const header=document.createElement('strong');header.textContent=`${attempt.method||'Attempt'} · ${attempt.fov_deg||'?'}° · ${attempt.state||'running'}`;
  item.append(header);
  const reason=document.createElement('div');reason.className='plate-attempt-reason';
  const seconds=Number.isFinite(Number(attempt.elapsed_seconds))?` · ${attempt.elapsed_seconds} seconds`:'';
  reason.textContent=(attempt.reason||'')+seconds;
  item.append(reason);list.append(item);
 }
 if(v.state==='error')box.open=true;
}

$('plate-solve').addEventListener('click',async()=>{const b=$('plate-solve');b.disabled=true;$('plate-result').hidden=true;$('plate-error').textContent='';$('plate-diagnostics').hidden=true;$('plate-job-status').textContent='Preparing ASTAP…';
 try{if(!token)throw Error('Select a saved photograph or take a new one first.');
  const queued=await post('/sky-maps/calibration/solve',{token,field_height:$('plate-fov').value,auto_retry:$('plate-auto-retry').checked?'yes':'no',
   pointing:pointing.value,bearing:$('plate-bearing-hint').value,elevation:$('plate-elevation-hint').value,
   central_crop:$('plate-central-crop').checked?'yes':'no',
   time_override:$('plate-time-correct').checked?$('plate-time-override').value+'Z':'',
   time_confirmed:$('plate-time-correct').checked?'yes':'no',
   use_red_zones:mask.checked?'yes':'no',
   zones_confirmed:$('plate-zone-confirm').checked?'yes':'no',
   zones_rotated:$('plate-mask-rotation').value==='180'?'yes':'no'});job=queued.job;
  msg('ASTAP is comparing star patterns with the offline index…');
  for(let n=0;n<360;n++){
   await new Promise(res=>setTimeout(res,1500));const v=await get('/sky-maps/calibration/status/'+job);
   renderDiagnostics(v);
   if(v.state==='error')throw Error(v.message||'Plate solving failed');
   if(v.state==='solved'){
    const degrees=value=>value==null?'Unavailable':`${Number(value).toFixed(2)}°`;
    $('plate-bearing').textContent=degrees(v.bearing_deg);$('plate-elevation').textContent=degrees(v.elevation_deg);
    $('plate-up').textContent=degrees(v.image_up_heading_deg);$('plate-rotation').textContent=degrees(v.rotation_deg);
    $('plate-radec').textContent=`RA ${degrees(v.ra_deg)} · Dec ${degrees(v.dec_deg)}`;
    $('plate-field').textContent=v.approx_hfov_deg!=null&&v.approx_vfov_deg!=null?`${degrees(v.approx_hfov_deg)} × ${degrees(v.approx_vfov_deg)}`:'Unavailable';
    overlay=Array.isArray(v.overlay?.markers)?v.overlay.markers:[];
    north=v.overlay?.north||null;
    $('plate-marker-status').textContent=(overlay.length?`${overlay.length} independently cross-checked star positions. `:'No star circles available. ')+(v.overlay?.note||'No catalogue/photo cross-check available.');
    $('plate-matched').textContent=overlay.length.toString();$('plate-warning').textContent=v.warning||'';
    if(v.photo_time){$('plate-time-utc').textContent=v.photo_time.capture_utc.replace('T',' ');
      $('plate-time-local').textContent=`${v.photo_time.local_time.replace('T',' ')} (${v.photo_time.local_timezone})`;
      $('plate-time-provenance').textContent=`Time used by solver: ${v.photo_time.timestamp_source.replaceAll('_',' ')} · ${v.photo_time.timestamp_note}`;}
    $('plate-review-photo').src=photoUrl(token);
    $('plate-result').hidden=false;
    $('plate-save').disabled=!v.verified;
    $('plate-save').textContent=v.verified?'Save this calibration':'Save unavailable — verification required';
    $('plate-solve-confidence').textContent=v.verified?
      'Conservative full-image star-pattern, orientation and false-match checks passed. Review the photograph before saving.':
      'Unverified or crop-only solution: robust star alignment, unambiguous orientation, timestamp and local direction are required before saving.';
    renderOverlay();msg('ASTAP identified the sky position. Inspect the photo overlay before saving.');return;
   }msg(v.message||'Plate solver is running…');
  }
  throw Error('The solver did not return a result. Check calibration worker status.');
 }catch(e){msg(e.message,true);}finally{b.disabled=false;}});
$('plate-save').addEventListener('click',async()=>{try{if(!job)throw Error('Run a successful plate solve first.');
 await post('/sky-maps/calibration/save',{job});
 msg('Calibration saved. Your existing camera controls have not changed. The approximate camera footprint is now available on Sky Maps.');
 $('plate-save').disabled=true;
 }catch(e){$('plate-error').textContent=e.message;}});

// Lens profiles remain OPTIONAL and not applied to saved recordings or live predictions.
async function lensStatus(){try{const state=await get('/sky-maps/calibration/lens/status');
 $('plate-lens-preview-button').disabled=!state.available||!token;
 $('plate-lens-details').textContent=state.available?`${state.sensor} · ${state.lens} · ${state.resolution} · rotation ${state.rotation}° · ${state.scope}. Stored for preview only, not validated for overlay use.`:'Current geometric correction: Not calibrated.';
}catch(e){$('plate-lens-message').textContent='Lens profile status could not be read.';}}
$('plate-lens-import-form').addEventListener('submit',async(event)=>{event.preventDefault();
 const button=event.target.querySelector('button');button.disabled=true;
 try{const file=$('plate-lens-file').files[0];if(!file||file.size>65536)throw Error('Select a valid JSON profile no larger than 64 KB.');
  const body=new FormData();body.append('csrf',csrf);body.append('profile',file);
  const r=await fetch('/sky-maps/calibration/lens/import',{method:'POST',credentials:'same-origin',body});
  const data=await r.json();if(!r.ok)throw Error(data.error||'Profile import failed.');
  $('plate-lens-message').textContent='Profile imported and checked. It is unverified and will only be used for the derived preview.';
  await lensStatus();
 }catch(e){$('plate-lens-message').textContent=e.message;}finally{button.disabled=false;}});
$('plate-lens-preview-button').addEventListener('click',async()=>{
 try{if(!token)throw Error('Select a saved photograph first.');
  const path='/sky-maps/calibration/lens/preview/'+encodeURIComponent(token);
  const response=await fetch(path,{credentials:'same-origin',cache:'no-store'});
  if(!response.ok){const data=await response.json();throw Error(data.error||'Preview failed.');}
  const blob=await response.blob();if($('plate-lens-preview-image').dataset.blob)URL.revokeObjectURL($('plate-lens-preview-image').dataset.blob);
  const url=URL.createObjectURL(blob);$('plate-lens-preview-image').dataset.blob=url;
  $('plate-lens-preview-image').src=url;$('plate-lens-preview-image').hidden=false;
 }catch(e){$('plate-lens-message').textContent=e.message;}});
lensStatus();
})();
