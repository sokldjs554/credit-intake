"""Fixed regions on one pre-aligned guarantee application. Never dispatch these values."""
from io import BytesIO
import re
import subprocess

from PIL import ImageOps, Image

# PDF points for f363. Coordinates exclude currency and period suffixes.
REGIONS = {
    'annual_income': (135, 393, 282, 415),
    'requested_krw': (148, 475, 221, 491),
    'term_years': (349, 462, 390, 485),
}


def read_value(text):
    value = text.strip()
    if not re.fullmatch(r'[1-9][0-9]{0,11}|[1-9][0-9]{0,2}(?:,[0-9]{3}){1,3}', value):
        return None
    return int(value.replace(',', ''))


def recognize(crop, height):
    image = ImageOps.autocontrast(crop.convert('L'))
    image = image.resize((round(height*image.width/image.height), height), Image.Resampling.LANCZOS)
    data = BytesIO()
    ImageOps.expand(image, border=16, fill=255).save(data, format='PNG')
    result = subprocess.run(['tesseract', 'stdin', 'stdout', '-l', 'eng', '--psm', '7'],
                            input=data.getvalue(), capture_output=True, check=True, timeout=10)
    return read_value(result.stdout.decode())


def read_cell(img, box, scale):
    crop = img.crop(tuple(round(v*scale) for v in box))
    a, b = recognize(crop, 64), recognize(crop, 96)
    return dict(single=a, second=b, agreed=a if a == b else None,
                reason='unclear' if a is None or b is None else
                'disagree' if a != b else 'agree_review_only')


def read_application(img):
    scale = img.width/595.32
    if abs(img.height/scale - 841.92) > 2:
        raise ValueError('expected an aligned A4 page')
    return dict(eligible_for_registration=False,
                fields={k: read_cell(img, rect, scale) for k, rect in REGIONS.items()})
