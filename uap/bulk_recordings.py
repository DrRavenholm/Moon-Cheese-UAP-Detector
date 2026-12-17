"""Administrator-confirmed, crash-visible, bounded deletion of filtered event recordings.

The dashboard only queues requests. A separate systemd worker handles file removal;
original photo, scheduled-job and timelapse roots are never touched.
"""
import fcntl
import hashlib
import json
import os
import secrets
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from common import DATA, RECORDINGS, THUMBS, connection, read_config
from storage import safe_file
from storage_support import media_rows, recording_utc_range, _event_utc, RECORD_STATUSES

ROOT = DATA/'bulk-recording-deletion'
PREVIEWS = ROOT/'previews'
REQUESTS = ROOT/'requests'
RESULTS = ROOT/'results'
FIELDS = ('id','kind','status','time_utc','video','thumbnail','note','pinned','public')
PROTECTED = ('flagged','identified','unresolved')
ALLOWED = {'status':RECORD_STATUSES,'visibility':('all','public','private'),
           'protection':('all','protected','unprotected'),
           'sort':('newest','oldest','largest'),'older':('0','7','30','60','90','180')}


def _folders():
    for folder in (PREVIEWS,REQUESTS,RESULTS):folder.mkdir(parents=True,exist_ok=True,mode=0o750)


def _save(path,data):
    _folders()
    import tempfile
    fd,tmp=tempfile.mkstemp(dir=path.parent,prefix='.bulk-',suffix='.tmp')
    try:
        os.fchmod(fd,0o600)
        with os.fdopen(fd,'w',encoding='utf8') as stream:
            json.dump(data,stream,separators=(',',':'))
            stream.flush();os.fsync(stream.fileno())
        os.replace(tmp,path)
    finally:
        Path(tmp).unlink(missing_ok=True)


def _load(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size>2500000:return {}
    try:
        obj=json.loads(path.read_text(encoding='utf8'))
        return obj if isinstance(obj,dict) else {}
    except (OSError,ValueError):return {}


@contextmanager
def _lock(nonblocking=False):
    _folders()
    with (ROOT/'.job-lock').open('a+') as stream:
        try:fcntl.flock(stream.fileno(),fcntl.LOCK_EX | (fcntl.LOCK_NB if nonblocking else 0))
        except BlockingIOError:raise ValueError('A recording cleanup is already running. Review its progress first.')
        try:yield
        finally:fcntl.flock(stream.fileno(),fcntl.LOCK_UN)


def parse_filters(args):
    chosen={}
    for name,allowed in ALLOWED.items():
        value=str(args.get(name,'all' if name not in ('sort','older') else 'newest' if name=='sort' else '0'))
        if value not in allowed:raise ValueError('Invalid recording filter: '+name)
        chosen[name]=value
    chosen['q']=str(args.get('q','')).strip()[:100]
    for name in ('date_from','date_to'):
        val=str(args.get(name,'')).strip()
        if len(val)>16:raise ValueError('The date/time range is invalid.')
        chosen[name]=val
    chosen['tzname']=read_config().get('schedule_timezone') or 'Europe/London'
    recording_utc_range(chosen['date_from'],chosen['date_to'],chosen['tzname'])
    return chosen


def _rows(filters):
    return media_rows('recordings',query=filters['q'],status=filters['status'],visibility=filters['visibility'],
                      sort=filters['sort'],older=filters['older'],protection=filters['protection'],
                      date_from=filters['date_from'],date_to=filters['date_to'],tzname=filters['tzname'])


def _fingerprint(row):
    return hashlib.sha256(json.dumps([row.get(k) for k in FIELDS],separators=(',',':')).encode('utf8')).hexdigest()


def _recent(row):
    timestamp=_event_utc(row.get('time_utc'))
    return timestamp is None or (datetime.now(timezone.utc)-timestamp).total_seconds()<180


def preview(args):
    filters=parse_filters(args)
    rows=_rows(filters)
    if len(rows)>20000:raise ValueError('Too many matching events for one operation; narrow the filters to 20,000 or fewer.')
    # Retain a server-side exact snapshot, never accept IDs or counts from a browser.
    eligible=[r for r in rows if not r['protected'] and not _recent(r)]
    snapshot=[{'id':r['id'],'fingerprint':_fingerprint(r)} for r in eligible]
    token=secrets.token_hex(16)
    payload={'token':token,'created':time.time(),'filters':filters,'snapshot':snapshot,
             'matching':len(rows),'eligible':len(eligible),'protected':len(rows)-len(eligible),
             'bytes':sum(r['bytes'] for r in eligible)}
    _save(PREVIEWS/(token+'.json'),payload)
    return {k:payload[k] for k in ('token','matching','eligible','protected','bytes')} | {'timezone':filters['tzname']}


def queue(token):
    if not isinstance(token,str) or len(token)!=32 or any(c not in '0123456789abcdef' for c in token):
        raise ValueError('Invalid bulk deletion confirmation.')
    with _lock(nonblocking=True):
        payload=_load(PREVIEWS/(token+'.json'))
        if not payload or time.time()-payload.get('created',0)>600:
            raise ValueError('This deletion preview expired. Review the current filters and counts again.')
        if not payload.get('snapshot'):
            raise ValueError('No eligible recordings match that preview.')
        for f in RESULTS.glob('*.json'):
            state=_load(f).get('state')
            if state in ('queued','running'):
                raise ValueError('A recording cleanup is already queued or running. Check its progress first.')
        jobid=secrets.token_hex(16)
        summary={'job':jobid,'state':'queued','created_utc':datetime.now(timezone.utc).isoformat(),
                 'matching':payload['matching'],'eligible':payload['eligible'],'protected':payload['protected'],
                 'processed':0,'deleted':0,'skipped':0,'failed':0,'reclaimed_bytes':0}
        _save(RESULTS/(jobid+'.json'),summary)
        _save(REQUESTS/(jobid+'.json'),{'snapshot':payload['snapshot'],'summary':summary})
        (PREVIEWS/(token+'.json')).unlink(missing_ok=True)
        return summary


def status(jobid):
    if not isinstance(jobid,str) or len(jobid)!=32 or any(c not in '0123456789abcdef' for c in jobid):
        raise ValueError('Invalid cleanup job.')
    result=_load(RESULTS/(jobid+'.json'))
    if not result:raise ValueError('Cleanup status unavailable.')
    return result


def latest():
    if not RESULTS.is_dir():return {}
    files=sorted(RESULTS.glob('*.json'),key=lambda p:p.stat().st_mtime,reverse=True)[:15]
    for file in files:
        if not file.is_symlink() and len(file.stem)==32:
            value=_load(file)
            if value:return value
    return {}


def _delete_one(reference):
    """Recheck immutable preview and protections under DB write lock.

    Unlink only named safe files that are not shared with another event. A file
    removal failure leaves the event in SQLite and is reported as a failure.
    """
    try:eid=int(reference['id'])
    except (ValueError,KeyError,TypeError):return 'skipped',0
    with connection() as db:
        db.execute('BEGIN IMMEDIATE')
        rec=db.execute('SELECT '+','.join(FIELDS)+' FROM events WHERE id=?',(eid,)).fetchone()
        if rec is None:return 'skipped',0
        row=dict(rec)
        if (_fingerprint(row)!=reference.get('fingerprint') or row['pinned'] or row['public']
                or row['status'] in PROTECTED or _recent(row)):
            return 'skipped',0
        video_name=row['video']
        if not video_name:return 'skipped',0
        # Never unlink a file if the name is malformed or could escape RECORDINGS.
        if video_name!=Path(video_name).name or not video_name.lower().endswith('.mp4') or video_name.startswith('.'):
            return 'skipped',0
        path=safe_file(RECORDINGS,video_name,'.mp4')
        if (RECORDINGS/video_name).is_symlink():return 'skipped',0
        size=path.stat().st_size if path else 0
        shared=db.execute('SELECT 1 FROM events WHERE id<>? AND video=? LIMIT 1',(eid,video_name)).fetchone()
        thumbname=row['thumbnail']
        thumb=safe_file(THUMBS,thumbname,'.jpg') if thumbname else None
        if thumbname and (thumbname!=Path(thumbname).name or not thumbname.lower().endswith('.jpg') or thumbname.startswith('.') or (THUMBS/thumbname).is_symlink()):
            return 'skipped',0
        shared_thumb=bool(thumbname and db.execute('SELECT 1 FROM events WHERE id<>? AND thumbnail=? LIMIT 1',(eid,thumbname)).fetchone())
        try:
            if thumb and not shared_thumb:thumb.unlink()
            if path and not shared:path.unlink()
        except OSError:return 'failed',0
        # Final recheck enforces the same policy even if future schema evolves.
        removed=db.execute('DELETE FROM events WHERE id=? AND pinned=0 AND public=0 '
                           "AND status NOT IN ('flagged','identified','unresolved')",(eid,)).rowcount
        return ('deleted' if removed else 'skipped'), (size if removed and not shared else 0)


def run_pending():
    _folders()
    # systemd launches only one worker; lock also protects manual invocations.
    with _lock():
        for task in sorted(REQUESTS.glob('*.json')):
            if task.is_symlink() or len(task.stem)!=32:continue
            jobid=task.stem
            payload=_load(task)
            if not payload or payload.get('summary',{}).get('job')!=jobid or not isinstance(payload.get('snapshot'),list):
                task.unlink(missing_ok=True)
                continue
            snapshot=payload['snapshot']
            # When service is interrupted, the request remains on disk and
            # the next systemd activation resumes from the last saved batch.
            summary=_load(RESULTS/(jobid+'.json')) or payload['summary']
            if summary.get('state')=='complete':
                task.unlink(missing_ok=True)
                continue
            summary['state']='running'
            _save(RESULTS/(jobid+'.json'),summary)
            try:
                for index in range(int(summary.get('processed',0)),len(snapshot),25):
                    for item in snapshot[index:index+25]:
                        outcome,size=_delete_one(item)
                        summary['processed']+=1
                        summary[outcome]+=1
                        summary['reclaimed_bytes']+=size
                    _save(RESULTS/(jobid+'.json'),summary)
                    time.sleep(0.05)  # yield briefly to detection/service workloads
                summary['state']='complete'
            except Exception:
                # Safely stop on unexpected errors, preserve exact processed counts.
                summary['state']='error'
                summary['error']='Cleanup stopped unexpectedly. Review the counts and select a new preview to retry.'
            summary['finished_utc']=datetime.now(timezone.utc).isoformat()
            _save(RESULTS/(jobid+'.json'),summary)
            task.unlink(missing_ok=True)  # prevent a persistent path-trigger loop
        # Keep a bounded private history (results still visible after refresh).
        files=sorted(RESULTS.glob('*.json'),key=lambda p:p.stat().st_mtime,reverse=True)
        for old in files[25:]:old.unlink(missing_ok=True)
        for old in PREVIEWS.glob('*.json'):
            if old.stat().st_mtime<time.time()-3600:old.unlink(missing_ok=True)


if __name__=='__main__':
    run_pending()
