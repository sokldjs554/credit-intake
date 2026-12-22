"""Isolated replay of four synthetic PDF fixtures using the original 42 kit."""
from hashlib import sha256
from pathlib import Path
import json, os, sys, time, traceback

HERE = Path(__file__).resolve().parent
MANIFEST = '4e6ae32fcb84c30ac99e6b900295bf7bbbd74a79e8c54072386f1b902d523981'


def checked(root):
    manifest = root / 'SHA256SUMS'
    if not manifest.is_file() or sha256(manifest.read_bytes()).hexdigest() != MANIFEST:
        return False
    for line in manifest.read_text(encoding='utf-8').splitlines():
        expected, name = line.split('  ', 1)
        path = root / name
        if not path.is_file() or sha256(path.read_bytes()).hexdigest() != expected:
            return False
    return True


def locate(base):
    for p in (HERE, HERE.parent, HERE.parent.parent, base):
        for candidate in (p, p/'credit42', p/'run42'/'credit42'):
            if checked(candidate):
                return candidate
    from tkinter import Tk, filedialog
    print('기존 42단계 START-42.cmd를 선택하세요. 데이터 ZIP을 고르는 창이 아닙니다.')
    app = Tk()
    app.withdraw()
    try:
        name = filedialog.askopenfilename(parent=app, title='기존 START-42.cmd 선택',
            filetypes=[('START-42.cmd','START-42.cmd'),('All','*.*')])
    finally:
        app.destroy()
    if not name or not checked(Path(name).parent):
        raise SystemExit('기존 42단계 압축을 새 폴더에 모두 풀고 다시 실행하세요.')
    return Path(name).parent


def model(root, digest):
    for d in [root, *sorted(root.glob('private-40*'))]:
        if d.is_dir():
            for f in d.glob('*.onnx'):
                if f.is_file() and sha256(f.read_bytes()).hexdigest() == digest:
                    return f
    from tkinter import Tk, filedialog
    app = Tk()
    app.withdraw()
    try:
        path = filedialog.askopenfilename(parent=app, title='40단계 ocr-fp32.onnx 선택',
                                          filetypes=[('ONNX','*.onnx')])
    finally:
        app.destroy()
    if not path or sha256(Path(path).read_bytes()).hexdigest() != digest:
        raise SystemExit('40단계 FP32 모델 지문을 확인할 수 없습니다.')
    return Path(path)


def main(base):
    root = locate(base.resolve())
    os.chdir(root)
    sys.path.insert(0,str(root))
    import paired
    out = Path.home()/'credit33-results'
    out.mkdir(exist_ok=True)
    name = out / ('pdf-421-'+str(time.time_ns())+'.json')
    result = paired.run(model(out,paired.digits41.FINAL))
    result['manifest'] = MANIFEST
    result['source_sha256'] = sha256((HERE/'paired.py').read_bytes()).hexdigest()
    tmp = name.with_suffix('.part')
    tmp.write_text(json.dumps(result,indent=2,allow_nan=False),encoding='utf-8')
    tmp.replace(name)
    print('검사 완료',result['passed'],'/ 8 · 결과 파일',name.name)


if __name__ == '__main__':
    try:
        main(Path(sys.argv[1]))
    except Exception as exc:
        frame = traceback.extract_tb(exc.__traceback__)[-1]
        sys.exit('중단 · '+type(exc).__name__+' · '+frame.name+' '+str(frame.lineno))
