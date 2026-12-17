"""Honest timestamps for Moon Cheese photo astronomy; originals never changed."""
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
import math


def _parse_utc(value):
    if not isinstance(value,str) or len(value)>45:raise ValueError('Invalid timestamp')
    dt=datetime.fromisoformat(value.replace('Z','+00:00'))
    if dt.tzinfo is None:raise ValueError('Photograph time must have an explicit UTC offset')
    dt=dt.astimezone(timezone.utc)
    if not 2000<=dt.year<=2100:raise ValueError('Photograph time is outside supported range')
    return dt


def details(payload, path, config=None):
    """Return UTC, displayed detector-local time, confidence and capture source.

    Earlier photos record created_utc AFTER capture; file mtime is an even
    weaker fallback. Never call either a verified exposure timestamp.
    """
    payload=payload if isinstance(payload,dict) else {}
    source='file_mtime';note='File modified time, not a confirmed exposure time.'
    confidence='uncertain'
    try:
        if payload.get('capture_midpoint_utc'):
            captured=_parse_utc(payload['capture_midpoint_utc'])
            source='capture_window';confidence='estimated'
            note='Estimated midpoint of the camera capture window; not an exact sensor-exposure timestamp.'
        elif payload.get('created_utc'):
            captured=_parse_utc(payload['created_utc'])
            source='saved_after_capture';confidence='approximate'
            note='Recorded after photograph capture, not at the precise exposure midpoint.'
        else:raise ValueError('No saved timestamp')
    except (TypeError,ValueError,OverflowError):
        captured=datetime.fromtimestamp(path.stat().st_mtime,timezone.utc)
    config=config or {}
    zone_name=str(config.get('schedule_timezone') or 'UTC')
    try:zone=ZoneInfo(zone_name)
    except (ZoneInfoNotFoundError,ValueError):zone=timezone.utc;zone_name='UTC'
    local=captured.astimezone(zone)
    return {'capture_utc':captured.isoformat(timespec='seconds'),
            'local_time':local.isoformat(timespec='seconds'),'local_timezone':zone_name,
            'timestamp_source':source,'timestamp_confidence':confidence,'timestamp_note':note,
            'rotation_at_capture':payload.get('rotation_180') if type(payload.get('rotation_180')) is bool else None,
            'width':payload.get('width'),'height':payload.get('height')}


def override_utc(text, confirmed):
    if not confirmed:raise ValueError('Confirm that you have checked the original photograph capture time before overriding it.')
    # Require explicit Z or offset, never silently interpret as browser local.
    dt=_parse_utc(text)
    if dt>datetime.now(timezone.utc)+timedelta(hours=24):
        raise ValueError('The photograph time cannot be in the distant future.')
    return dt
