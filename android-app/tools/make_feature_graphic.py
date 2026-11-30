#!/usr/bin/env python3
"""Play 스토어 '그래픽 이미지'(1024×500) 생성 — 아이콘 + 앱 이름 + 한 줄 소개."""
import os

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STORE = os.path.join(ROOT, 'store')
FONT_BOLD = '/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Bold.otf'
FONT_REG = '/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.otf'
if not os.path.exists(FONT_BOLD):
    FONT_BOLD = '/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.otf'

W, H = 1024, 500
SS = 2  # 슈퍼샘플링

img = Image.new('RGB', (W * SS, H * SS), (14, 17, 22))
d = ImageDraw.Draw(img)

# 배경: 왼쪽은 살짝 밝은 남색, 오른쪽은 검정에 가깝게 — Play 가 오른쪽에 재생 버튼을 얹는다
for x in range(W * SS):
    t = x / (W * SS)
    r = int(14 + 8 * (1 - t))
    g = int(17 + 12 * (1 - t))
    b = int(22 + 20 * (1 - t))
    d.line([(x, 0), (x, H * SS)], fill=(r, g, b))

# 옅은 격자 — 도면 느낌
for gx in range(0, W * SS, 64 * SS // 2):
    d.line([(gx, 0), (gx, H * SS)], fill=(255, 255, 255, 8) if False else (24, 30, 38))
for gy in range(0, H * SS, 64 * SS // 2):
    d.line([(0, gy), (W * SS, gy)], fill=(24, 30, 38))

# 아이콘
icon = Image.open(os.path.join(STORE, 'icon-512.png')).convert('RGBA')
icon_size = int(220 * SS)
icon = icon.resize((icon_size, icon_size), Image.LANCZOS)
img.paste(icon, (int(72 * SS), int((H - 220) / 2 * SS)), icon)

try:
    f_title = ImageFont.truetype(FONT_BOLD, int(84 * SS))
    f_sub = ImageFont.truetype(FONT_REG, int(34 * SS))
    f_tag = ImageFont.truetype(FONT_REG, int(26 * SS))
except Exception:
    f_title = f_sub = f_tag = ImageFont.load_default()

gold = (245, 166, 35)
text = (240, 244, 248)
muted = (150, 165, 180)

x0 = int(340 * SS)
d.text((x0, int(120 * SS)), '이지배관', font=f_title, fill=text)
d.text((x0, int(225 * SS)), '현장 사진·도면으로 3D 배관 루트', font=f_sub, fill=text)
d.text((x0, int(272 * SS)), 'A4 도면 인쇄 · PDF 저장까지', font=f_sub, fill=text)

# 강조 막대
d.rectangle([x0, int(345 * SS), x0 + int(8 * SS), int(400 * SS)], fill=gold)
d.text((x0 + int(26 * SS), int(348 * SS)), '사진 올리기 → 3D 배관 → 도면 인쇄', font=f_tag, fill=muted)

img.resize((W, H), Image.LANCZOS).save(os.path.join(STORE, 'feature-graphic-1024x500.png'))
print('저장:', os.path.join(STORE, 'feature-graphic-1024x500.png'))
