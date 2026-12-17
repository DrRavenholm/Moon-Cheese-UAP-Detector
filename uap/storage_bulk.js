/* New preview/confirmation pathway; never manipulates per-page checkboxes. */
(()=>{'use strict';
const root=document.getElementById('storage-bulk');if(!root)return;
const $=id=>document.getElementById(id),csrf=root.dataset.csrf;
const trigger=$('storage-bulk-preview'),message=$('storage-bulk-message'),dialog=$('storage-bulk-confirm');
let token='',activeJob='',timer=null;
const say=(text,error=false)=>{message.textContent=text;message.className=error?'error':'note';};
async function api(url,data=null){const options={credentials:'same-origin',cache:'no-store'};
 if(data){const form=new FormData();form.append('csrf',csrf);
  Object.entries(data).forEach(([k,v])=>form.append(k,v));options.method='POST';options.body=form;}
 const response=await fetch(url,options);
 const payload=await response.json().catch(()=>({error:'Moon Cheese did not return a readable cleanup response.'}));
 if(!response.ok)throw Error(payload.error||'Recording cleanup failed.');return payload;}
const fmt=bytes=>`${(Number(bytes||0)/1048576).toFixed(1)} MB`;
function watch(job){activeJob=job;const box=$('storage-bulk-progress');box.hidden=false;
 if(timer)clearInterval(timer);
 const poll=async()=>{try{const state=await api('/storage/recordings/bulk/status/'+encodeURIComponent(job));
  const processed=Number(state.processed||0),total=Number(state.eligible||0);
  $('storage-bulk-bar').value=total?Math.round(100*processed/total):0;
  $('storage-bulk-count').textContent=`${state.state}: ${processed} / ${total} processed · ${state.deleted} deleted · ${state.skipped} protected/changed/skipped · ${state.failed} failed · ${fmt(state.reclaimed_bytes)} recovered.`;
  if(state.state==='complete'||state.state==='error'){clearInterval(timer);timer=null;
   say(state.state==='complete'?'Bulk cleanup finished. Refresh the recordings list to see the updated results.':state.error||'Cleanup stopped. Check the summary before retrying.',state.state==='error');}
 }catch(error){say(error.message,true);}};
 poll();timer=setInterval(poll,2000);
}
trigger.addEventListener('click',async()=>{trigger.disabled=true;token='';say('Calculating matching and protected recordings…');
 try{const fields={};for(const [key,value] of new URLSearchParams(window.location.search)){if(['q','status','visibility','protection','sort','older','date_from','date_to'].includes(key))fields[key]=value;}
  const value=await api('/storage/recordings/bulk/preview',fields);
  token=value.token;
  $('storage-bulk-details').textContent=`${value.matching} recordings match the applied filters across every page. ${value.eligible} are eligible for permanent deletion; ${value.protected} are protected or too recent to delete. Estimated recoverable recording space: ${fmt(value.bytes)}. Time zone: ${value.timezone}.`;
  $('storage-bulk-accept').disabled=value.eligible===0;
  if(!value.eligible){say('No eligible recordings match your current filters. Nothing can be deleted.');return;}
  if(typeof dialog.showModal==='function')dialog.showModal();else if(window.confirm($('storage-bulk-details').textContent+' Permanently delete?'))$('storage-bulk-accept').click();
 }catch(error){say(error.message,true);}finally{trigger.disabled=false;}});
$('storage-bulk-cancel').addEventListener('click',()=>dialog.close());
$('storage-bulk-accept').addEventListener('click',async()=>{const accept=$('storage-bulk-accept');accept.disabled=true;
 try{const created=await api('/storage/recordings/bulk/confirm',{token});dialog.close();say('Bulk deletion queued. This page may be refreshed while it processes.');watch(created.job);
 }catch(error){say(error.message,true);}finally{accept.disabled=false;}});
api('/storage/recordings/bulk/latest').then(s=>{if(s.job){watch(s.job);}}).catch(()=>{});
})();
