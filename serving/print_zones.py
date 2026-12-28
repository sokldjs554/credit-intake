"""Field positions for the 127 synthetic packet only, in 1008 × 1410 render pixels.

The six-digit number belongs to the receiving desk. It is never a business
registration number. These windows are selected only for the known demo PDFs.
"""

# Row centers for application, registration, financial, tax and account covers.
CENTERS = ((440, 528, 616, 817, 905), (1163, 419, 502), (400, 488, 576),
           (1065, 623), (573, 699, 825, 951))


def boxes(kind, index):
    center = CENTERS[kind][index]
    if kind == 4:
        return [56, center-54, 332, center+59], [340, center-54, 945, center+59]
    # The application contains a second pair of columns to the right.
    right = 675 if kind == 0 else 622 if (kind, index) == (1, 0) else 935
    left = 74 if kind == 1 else 60
    split = 273 if kind == 0 else 336
    return [left+4, center-39, split-4, center+39], [split+4, center-39, right-4, center+39]


def read_cell(im, box, folder, label=False):
    # Restore white margins around the crop without changing the glyphs.
    from PIL import Image
    from tools.amount_forms import ocr
    tile = Image.new('RGB', (276 if label else 605, 113), 'white')
    crop = im.crop(box)
    if label:
        crop = crop.convert('L').point(lambda p: 255 if p > 225 else p)
    tile.paste(crop, (0, 15))
    return ocr(tile, (0, 0, *tile.size), folder)
