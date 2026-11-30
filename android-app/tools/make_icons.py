#!/usr/bin/env python3
"""이지배관 런처 아이콘 생성 — favicon.svg(64×64) 디자인을 그대로 그린다.

- mipmap-{m,h,xh,xxh,xxxh}dpi/ic_launcher.png      (48·72·96·144·192)
- mipmap-*/ic_launcher_round.png                    (원형 런처용, 같은 그림)
- mipmap-*/ic_launcher_foreground.png               (adaptive icon 전경 108dp · 안전 영역 66%)
- mipmap-anydpi-v26/ic_launcher.xml · ic_launcher_round.xml
- store/icon-512.png                               (Play Console 등록용 512×512)
"""
import os
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES = os.path.join(ROOT, 'app', 'src', 'main', 'res')
STORE = os.path.join(ROOT, 'store')

BG = (0x0d, 0x10, 0x14, 255)
GOLD = (0xf5, 0xa6, 0x23, 255)
BLUE = (0x8f, 0xb6, 0xff, 255)
GREEN = (0x3f, 0xb9, 0x50, 255)

# favicon.svg 좌표 (64 단위)
GOLD_PATH = [(12, 44), (12, 28), (22, 28), (22, 44)]
BLUE_PATH = [(22, 34), (34, 34), (34, 44)]
GREEN_C = (44, 24)
GREEN_R = 8
ART_BOX = (9.0, 16.0, 52.0, 47.0)   # 선 굵기까지 포함한 그림 영역


def stroke(draw, pts, color, w, ox=0.0, oy=0.0, scale=1.0):
    """둥근 끝·둥근 꼭짓점 선 — PIL line 은 끝이 각지므로 점마다 원을 얹는다."""
    pp = [((x - ox) * scale, (y - oy) * scale) for x, y in pts]
    draw.line(pp, fill=color, width=max(1, int(round(w * scale))), joint='curve')
    r = w * scale / 2.0
    for x, y in pp:
        draw.ellipse([x - r, y - r, x + r, y + r], fill=color)


def rounded_bg(size, radius_ratio=14 / 64.0, color=BG, circle=False):
    img = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if circle:
        d.ellipse([0, 0, size - 1, size - 1], fill=color)
    else:
        r = int(round(size * radius_ratio))
        d.rounded_rectangle([0, 0, size - 1, size - 1], radius=r, fill=color)
    return img, d


def render(size, bg=True, circle=False, art_scale=None, ss=4):
    """size px 아이콘. art_scale 을 주면 그림만 그 비율로 줄여 가운데 둔다(adaptive 전경)."""
    big = size * ss
    if bg:
        img, d = rounded_bg(big, circle=circle)
    else:
        img = Image.new('RGBA', (big, big), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
    if art_scale is None:
        s = big / 64.0
        ox = oy = 0.0
    else:
        s = (big * art_scale) / 64.0
        cx, cy = 64 / 2.0, 64 / 2.0
        ox = cx - (big / 2.0) / s
        oy = cy - (big / 2.0) / s
    stroke(d, GOLD_PATH, GOLD, 6, ox, oy, s)
    stroke(d, BLUE_PATH, BLUE, 6, ox, oy, s)
    cxp = (GREEN_C[0] - ox) * s
    cyp = (GREEN_C[1] - oy) * s
    r = GREEN_R * s
    d.ellipse([cxp - r, cyp - r, cxp + r, cyp + r], outline=GREEN, width=max(1, int(round(5 * s))))
    return img.resize((size, size), Image.LANCZOS)


DENSITIES = {'mdpi': 1, 'hdpi': 1.5, 'xhdpi': 2, 'xxhdpi': 3, 'xxxhdpi': 4}

for name, mult in DENSITIES.items():
    out = os.path.join(RES, f'mipmap-{name}')
    os.makedirs(out, exist_ok=True)
    size = int(round(48 * mult))
    render(size).save(os.path.join(out, 'ic_launcher.png'))
    render(size, circle=True).save(os.path.join(out, 'ic_launcher_round.png'))
    # adaptive icon 전경: 108dp 캔버스, 안전 영역(72dp) 안에 그림이 들어가게 66%로 줄인다
    fg = int(round(108 * mult))
    render(fg, bg=False, art_scale=0.66).save(os.path.join(out, 'ic_launcher_foreground.png'))

anydpi = os.path.join(RES, 'mipmap-anydpi-v26')
os.makedirs(anydpi, exist_ok=True)
for fn in ['ic_launcher.xml', 'ic_launcher_round.xml']:
    with open(os.path.join(anydpi, fn), 'w', encoding='utf-8') as f:
        f.write('''<?xml version="1.0" encoding="utf-8"?>
<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">
    <background android:drawable="@color/ic_launcher_background" />
    <foreground android:drawable="@mipmap/ic_launcher_foreground" />
    <monochrome android:drawable="@mipmap/ic_launcher_foreground" />
</adaptive-icon>
''')

os.makedirs(STORE, exist_ok=True)
render(512).save(os.path.join(STORE, 'icon-512.png'))
print('아이콘 생성 완료:', RES, STORE)
