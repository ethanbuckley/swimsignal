"""Convert the PNG screenshots to JPEG (quality 84) to keep the repository light, then build side-by-side
comparison sheets of the three prototypes in screenshots/compare/. Run from the repository root:
    python3 prototypes/redesign-2026-12/tools/compress_shots.py
"""
import glob
import os
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.join(os.path.dirname(__file__), '..', 'screenshots')

def to_jpeg(path):
    im = Image.open(path).convert('RGB')
    out = path[:-4] + '.jpg'
    im.save(out, 'JPEG', quality=84, optimize=True, progressive=True)
    os.remove(path)
    return out

for p in glob.glob(os.path.join(ROOT, '*', '*.png')):
    to_jpeg(p)

PAIRS = {  # sheet name -> file in each prototype folder
    'home-desktop': 'home-desktop', 'home-mobile': 'home-mobile', 'place-desktop': 'place-desktop',
    'place-mobile': 'place-mobile', 'map-desktop': 'map-desktop', 'map-mobile': 'map-mobile',
    'days-desktop': 'days-desktop', 'days-mobile': 'days-mobile', 'you-mobile': 'you-mobile',
    'place-none-mobile': 'place-none-mobile', 'place-official-mobile': 'place-official-mobile',
    'stale-mobile': 'stale-mobile', 'tablet-home': 'tablet-home',
}
NAMES = {'a': 'A  Premium environmental intelligence', 'b': 'B  Immersive outdoor exploration',
         'c': 'C  Map-first environmental forecasting'}
try:
    FONT = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 30)
except OSError:
    FONT = ImageFont.load_default()

os.makedirs(os.path.join(ROOT, 'compare'), exist_ok=True)
for sheet, name in PAIRS.items():
    ims = []
    for k in 'abc':
        f = os.path.join(ROOT, k, name + '.jpg')
        if not os.path.exists(f):
            break
        ims.append((k, Image.open(f).convert('RGB')))
    if len(ims) < 3:
        continue
    mobile = 'mobile' in sheet
    w = 640 if mobile else 1200
    max_h = 2600 if mobile else 1500  # crop long full-page captures to the first screens
    scaled = []
    for k, im in ims:
        h = round(im.height * w / im.width)
        im = im.resize((w, h), Image.LANCZOS).crop((0, 0, w, min(h, max_h)))
        scaled.append((k, im))
    gap, head = 40, 70
    H = head + max(im.height for _, im in scaled) + gap
    W = gap + sum(im.width + gap for _, im in scaled)
    sheet_im = Image.new('RGB', (W, H), (236, 239, 240))
    d = ImageDraw.Draw(sheet_im)
    x = gap
    for k, im in scaled:
        d.text((x, 20), NAMES[k], fill=(20, 32, 44), font=FONT)
        sheet_im.paste(im, (x, head))
        x += im.width + gap
    sheet_im.save(os.path.join(ROOT, 'compare', sheet + '.jpg'), 'JPEG', quality=80, optimize=True, progressive=True)
    print('sheet', sheet, sheet_im.size)
