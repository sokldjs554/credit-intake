"""CPU recognition for numeric review. No thresholds fitted on private samples."""
from hashlib import sha256
from pathlib import Path
import cv2
import numpy as np

FINAL = "4a01b53820c3bef2b102c9c703823328c746ed410c8a597ba4dc3419155bc76b"
FIXTURE = "26066aab5ceccd615d650c193dea97d6303f5491aa72b0c5379f797a04a90f4d"


def prepare(gray):
    low, high = np.percentile(gray, (2, 95))
    ink = np.clip((high-gray) / max(1., high-low), 0, 1).astype('float32')
    width = max(1, min(160, round(gray.shape[1]*32/gray.shape[0])))
    out = np.zeros((1, 1, 32, 160), np.float32)
    out[0, 0, :, :width] = cv2.resize(ink, (width, 32), interpolation=cv2.INTER_AREA)
    return out


def cpu_model(path, *, fixture=False):
    import onnxruntime as ort
    data = Path(path).read_bytes()
    if sha256(data).hexdigest() != (FIXTURE if fixture else FINAL):
        raise ValueError("OCR model fingerprint mismatch")
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = opts.inter_op_num_threads = 1
    session = ort.InferenceSession(data, opts, providers=['CPUExecutionProvider'])
    return lambda x: session.run(['logits'], {'ink': x})[0]


def read(forward, gray):
    def decode(a):
        z = forward(prepare(a))
        if z.shape != (1, 40, 11) or not np.isfinite(z).all():
            raise ValueError("invalid OCR output")
        ids = z[0].argmax(-1)
        return ''.join(str(v-1) for i, v in enumerate(ids)
                       if v and (i == 0 or v != ids[i-1]))

    raw = decode(gray)
    white = int(np.percentile(gray, 95))
    b = max(1, round(len(gray)*.08))
    second = decode(np.pad(gray, b, constant_values=white))
    if not second or second == raw:
        return raw, (raw, second)
    third = decode(np.pad(gray, max(b+1, round(len(gray)*.16)), constant_values=white))
    return (second if second == third else raw), (raw, second, third)


def review_number(forward, gray, value):
    """Crop only synthetic six-digit ID slots. Keep all dark components together."""
    rect = cv2.boundingRect(np.uint8(gray < 128))
    x, y, w, h = rect
    if h < 6 or w < 6 or int(gray.max()) == int(gray.min()):
        return dict(candidate='', status='empty', views=[])
    roi = gray[y:y+h, x:x+w]
    view = np.pad(roi, max(1,round(.12*h)),constant_values=int(np.percentile(gray,95)))
    candidate, votes = read(forward, view)
    if len(candidate) != 6:
        status = 'invalid'
    elif votes.count(candidate) < 2:
        status = 'unstable'
    elif not value:
        status = 'missing_base'
    elif candidate != value:
        status = 'conflict'
    else:
        status = 'agree'
    return dict(candidate=candidate, status=status, views=list(votes))
