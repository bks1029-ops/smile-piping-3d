#!/usr/bin/env python3
"""v107 대조 한 장 — 3D · 2D 평면 · P&ID 를 세로로 붙여 한 눈에 비교한다.

입력: /workspace/shots-v107-live-yaw/{01-3d,02-2d-plan,03-pid}.png (라이브 캡처)
결과: preview-v107-compare.png (도면 부분만 잘라 붙이고 위에 제목)
"""
from PIL import Image, ImageDraw, ImageFont

SRC = '/workspace/shots-v107-live-yaw'
OUT = '/workspace/projects/smile-piping-3d/preview-v107-compare.png'
TITLES = [('01-3d.png', '3D — 펌프 2대 모두 가로(+X 모터 · +Z 흡입)'),
          ('02-2d-plan.png', '2D 평면 — 같은 방향'),
          ('03-pid.png', 'P&ID — 같은 방향 (v107에서 3D와 일치)')]
# 잘라 낼 영역(도면 부분만) — 780×1688 기준 비율
CROP = (0, 0.30, 1.0, 0.72)
FONT = '/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.otf'


def load_font(size):
    for path in (FONT, '/usr/share/fonts/truetype/nanum/NanumGothic.ttf'):
        try:
            return ImageFont.truetype(path, size)
        except Exception:
            continue
    return ImageFont.load_default()


panels = []
for name, title in TITLES:
    im = Image.open(f'{SRC}/{name}').convert('RGB')
    w, h = im.size
    box = (int(CROP[0] * w), int(CROP[1] * h), int(CROP[2] * w), int(CROP[3] * h))
    panels.append((im.crop(box), title))

pad, head = 10, 46
width = max(p.size[0] for p, _ in panels) + pad * 2
height = sum(p.size[1] + head for p, _ in panels) + pad * (len(panels) + 1)
canvas = Image.new('RGB', (width, height), (18, 22, 27))
draw = ImageDraw.Draw(canvas)
font = load_font(26)
y = pad
for im, title in panels:
    draw.text((pad + 4, y + 8), title, fill=(240, 222, 168), font=font)
    y += head
    canvas.paste(im, (pad, y))
    y += im.size[1] + pad
canvas.save(OUT, optimize=True)
print('saved', OUT, canvas.size)
