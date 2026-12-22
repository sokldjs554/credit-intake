"""Prepare ONNX support before any local input selection. Does not modify existing .venv."""
import sys,os,subprocess,importlib.util
from pathlib import Path
def main():
    target=Path(os.environ['CREDIT40_DEPS'])
    probe="import numpy, torch, cv2, onnx, onnxruntime, ml_dtypes; from onnxruntime.quantization import quantize_static;assert onnx.__version__=='1.19.1' and onnxruntime.__version__=='1.23.2'"
    def ready():
        return subprocess.run([sys.executable,'-B','-c',probe],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode==0
    if ready():
        print('ONNX environment OK')
        return
    if sys.version_info[:2] not in ((3,11),(3,12)):
        raise SystemExit('Use the same credit36 Python 3.11 or 3.12 environment as stage 39.')
    print('Installing ONNX support into a separate folder. No documents selected.',flush=True)
    subprocess.run([sys.executable,'-m','pip','install','--disable-pip-version-check','--no-input','--no-cache-dir',
        '--only-binary=:all:','--upgrade','--no-deps','--target',str(target),
        'onnx==1.19.1','onnxruntime==1.23.2','ml_dtypes==0.5.4','protobuf==5.29.5',
        'flatbuffers==25.2.10','packaging==24.2','typing_extensions==4.15.0','coloredlogs==15.0.1','humanfriendly==10.0'],check=True)
    if not ready():
        subprocess.run([sys.executable,'-B','-c',probe],check=True)
if __name__=='__main__':main()
