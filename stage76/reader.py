"""Single-owner Tesseract 5 reader. Keep language data warm, never reuse page results."""
import ctypes as c
from ctypes.util import find_library
import os
from threading import Lock
from stage72.reader import cv2, np, read_title
from stage75.label import parse


class Reader:
    def __init__(self, force_cli=False):
        self.lock=Lock()
        self.api=None
        if force_cli:
            return
        try:
            path=find_library("tesseract")
            if not path:
                return
            lib=c.CDLL(path)
            ptr,buf,i=c.c_void_p,c.c_char_p,c.c_int
            def bind(name,out,*args):
                fn=getattr(lib,'Tess'+name)
                fn.argtypes=args
                fn.restype=out
                return fn
            if not bind('Version',buf)().startswith(b'5.'):
                return
            create=bind("BaseAPICreate",ptr)
            init=bind("BaseAPIInit3",i,ptr,buf,buf)
            self.delete=bind("BaseAPIDelete",None,ptr)
            self.clear=bind("BaseAPIClear",None,ptr)
            self.reset=bind("BaseAPIClearAdaptiveClassifier",None,ptr)
            self.mode=bind("BaseAPISetPageSegMode",None,ptr,i)
            self.image=bind("BaseAPISetImage",None,ptr,ptr,i,i,i,i)
            self.read=bind("BaseAPIGetUTF8Text",ptr,ptr)
            self.free=bind("DeleteText",None,ptr)
            api=create()
            if api:
                if init(api,os.fsencode(os.environ['TESSDATA_PREFIX']) if os.getenv('TESSDATA_PREFIX') else None,b'kor+eng'):
                    self.delete(api)
                else:
                    self.api=api
        except (OSError,AttributeError):
            self.api=None

    @property
    def backend(self):
        return 'libtesseract5' if self.api else 'cli'

    def close(self):
        with self.lock:
            if self.api:
                self.delete(self.api)
                self.api=None

    def __enter__(self):
        return self

    def __exit__(self,*args):
        self.close()

    def code(self,region):
        if region.dtype!=np.uint8 or region.ndim!=2 or not 0<region.size<=250000:
            raise ValueError('invalid OCR crop')
        with self.lock:
            if not self.api:
                return parse(read_title(region,7))
            x=cv2.resize(region,None,fx=2,fy=2,interpolation=cv2.INTER_CUBIC)
            h,w=x.shape
            self.mode(self.api,7)
            self.image(self.api,x.ctypes.data,w,h,1,x.strides[0])
            try:
                out=self.read(self.api)
                if not out:
                    raise RuntimeError('failed region recognition')
                try:
                    return parse(c.string_at(out).decode('utf8'))
                finally:
                    self.free(out)
            finally:
                self.clear(self.api)
                self.reset(self.api)


class Pool:
    """Two independent OCR handles and bounded workers, shared across PDFs."""
    def __init__(self):
        from concurrent.futures import ThreadPoolExecutor
        self.workers=ThreadPoolExecutor(2)
        self.readers=[Reader(),Reader()]
        self.backend='+'.join(r.backend for r in self.readers)

    def __enter__(self):
        return self

    def __exit__(self,*args):
        self.workers.shutdown()
        for r in self.readers:
            r.close()

    def recognize(self,jobs):
        def run(slot):
            results=[]
            reader=self.readers[slot]
            for i,image,fallback in jobs[slot::2]:
                code=reader.code(image)
                calls=1
                if not code and fallback is not None:
                    code=reader.code(fallback)
                    calls+=1
                results.append((i,code,calls))
            return results
        for group in self.workers.map(run,range(min(2,len(jobs)))):
            yield from group
