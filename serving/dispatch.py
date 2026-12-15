"""Execute the user's decision policy against the local demonstration receiver."""
from http.client import HTTPConnection, HTTPException
import json
import time
from rules import registration
from tools.check_registration import wire
from serving.registration_http import ROUTE


def request(port, method, payload, key):
    conn = HTTPConnection('127.0.0.1',port,timeout=10)
    try:
        if method=='POST':
            conn.request(method,ROUTE,body=wire(payload),
                         headers={'Content-Type':'application/json','Idempotency-Key':key})
        else:
            conn.request('GET',ROUTE+'/'+payload['submission_ref'])
        res = conn.getresponse()
        try:
            data = json.loads(res.read())
        except ValueError:
            return res.status, None
        return res.status,data
    except (OSError, HTTPException):
        return 0,None
    finally:
        conn.close()


def event_for(method, status, body):
    if method=='GET':
        if status==200:
            return 'found',body
        # Only the mock receiver's explicit absent record is eligible for retry.
        if status==404 and body=={'code':'404'}:
            return 'not_found',None
        return 'lookup_error',None
    event = {201:'created',200:'reused',0:'timeout',503:'unavailable',
             422:'rejected',409:'conflict'}.get(status,'unexpected')
    return event,body if status in (200,201) else None


def dispatch(review, raw, key, transport, wait=time.sleep):
    """The caller must freeze the current approved snapshot and key before calling."""
    payload = json.loads(raw)
    trace = []
    action = 'blocked'
    if registration.can_dispatch(review,payload['case_id'],payload['revision']):
        action = 'send'
    attempt = 0
    while action in ('send','retry','lookup'):
        method = 'GET' if action=='lookup' else 'POST'
        attempt += int(method=='POST')
        if len(trace)>=8 or attempt>4:
            raise RuntimeError('retry limit')
        status,body = transport(method,json.loads(raw),key)
        event,receipt = event_for(method,status,body)
        action,delay = registration.decide(event,payload,receipt,attempt)
        trace.append(dict(method=method,status=status,event=event,action=action,delay=delay))
        if delay:
            wait(delay)
    return dict(action=action,posts=attempt,gets=len(trace)-attempt,trace=trace)
