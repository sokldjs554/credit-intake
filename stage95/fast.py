"""Per-request render cache. Persistent OCR handles are isolated by worker."""
import ctypes
import os
from concurrent.futures import ThreadPoolExecutor
from contextvars import ContextVar
from time import perf_counter
import fitz
import numpy as np


active = ContextVar('current_raster_cache', default=None)


def raster(page, scale):
    state = active.get()
    key = (page.number, scale)
    if state is not None and key in state.frames:
        state.hits += 1
        return state.frames[key]
    pix = page.get_pixmap(matrix=fitz.Matrix(scale,scale), colorspace=fitz.csGRAY)
    image = np.frombuffer(pix.samples,np.uint8).reshape(pix.height,pix.width)
    if state is not None:
        state.frames[key] = image
    return image


def recognize(reader, pix):
    with reader.lock:
        try:
            image = np.frombuffer(pix.samples,np.uint8)
            reader.mode(reader.api, 6)
            reader.image(reader.api,image.ctypes.data,pix.width,pix.height,1,pix.stride)
            ptr = reader.read(reader.api)
            if not ptr:
                raise RuntimeError('Tesseract returned no text buffer')
            try:
                return ctypes.string_at(ptr).decode('utf8')
            finally:
                reader.free(ptr)
        finally:
            reader.clear(reader.api)
            reader.reset(reader.api)


def fallback(crops, ocr):
    state = active.get()
    if state is None:
        with ThreadPoolExecutor(3) as pool:
            return list(pool.map(ocr,(p.tobytes('png') for p in crops)))
    state.calls += len(crops)
    # MuPDF objects never cross worker boundaries.
    from types import SimpleNamespace
    data = [SimpleNamespace(samples=p.samples,width=p.width,height=p.height,stride=p.stride) for p in crops]
    def run(slot):
        return [(i,recognize(state.readers[slot], data[i])) for i in range(slot,len(data),3)]
    out = [None]*len(data)
    for result in state.executor.map(run,range(min(3,len(data)))):
        for i,value in result:
            out[i] = value
    return out


class FastOCR:
    """One sequential consumer per worker process, one PDF per call."""
    def __init__(self):
        from threading import Lock
        from stage76.reader import Reader
        self.lock = Lock()
        self.executor = ThreadPoolExecutor(3)
        self.readers = [Reader() for _ in range(3)]
        if not all(r.api for r in self.readers):
            self.close()
            raise RuntimeError('requires libtesseract 5')
    def close(self):
        self.executor.shutdown()
        for r in self.readers:
            r.close()
    def __enter__(self):
        return self
    def __exit__(self,*_):
        self.close()
    def run(self,fn,*args):
        with self.lock:
            self.frames = {}
            self.hits = self.calls = 0
            token = active.set(self)
            try:
                r = fn(*args)
                r['cache'] = dict(raster_hits=self.hits, pooled_calls=self.calls)
                return r
            finally:
                self.frames.clear()
                active.reset(token)
