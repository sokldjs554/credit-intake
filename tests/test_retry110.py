"""A failed request must release its reservation before the response is visible."""
from types import SimpleNamespace
from io import BytesIO
import threading
from concurrent.futures import Future
from stage48.service import Handler,Ledger


def test_retry_inside_error_response(tmp_path):
    future=Future()
    future.set_result(None)
    ledger=Ledger(tmp_path/'records.db')
    handler=object.__new__(Handler)
    handler.server=SimpleNamespace(ledger=ledger,capacity=threading.BoundedSemaphore(1),
        deadline=1,pool=SimpleNamespace(submit=lambda *args:future))
    handler.connection=SimpleNamespace(settimeout=lambda _:None)
    handler.path='/review'
    handler.headers={'Idempotency-Key':'retry','Content-Length':'1'}
    handler.rfile=BytesIO(b'x')
    replied=[]
    def on_reply(code,**extra):
        replied.append(code)
        assert ledger.claim('retry','replacement') is None
        assert handler.server.capacity.acquire(blocking=False)
        handler.server.capacity.release()
    handler.reply=on_reply
    handler.do_POST()
    assert replied==[422]
    assert ledger.claim('retry','concurrent')[0]==409
