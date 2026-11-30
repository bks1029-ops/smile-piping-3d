#!/usr/bin/env python3
"""이지배관 런처 아이콘 생성 — 확정 시안 3안(play-store-assets/icon-512.png) 기반.

원본은 다크 배경 위에 골드·스틸 플랜지 엘보를 3D 렌더한 512×512 PNG(RGB)다.
그 그림을 그대로 잘라 쓰되, 런처 마스크(원형·스퀘어클·둥근사각)에서 잘리지 않게
피사체만 따로 앉힌다.

산출물
- mipmap-{m,h,xh,xxh,xxxh}dpi/ic_launcher.png           (48·72·96·144·192, 둥근사각 배경)
- mipmap-*/ic_launcher_round.png                       (원형 배경)
- mipmap-*/ic_launcher_foreground.png                  (adaptive 전경 108dp, 투명 배경)
- mipmap-*/ic_launcher_monochrome.png                  (테마 아이콘용 실루엣 108dp)
- mipmap-anydpi-v26/ic_launcher.xml · ic_launcher_round.xml
- store/icon-512.png                                   (Play Console 등록용 512×512)

실행: python3 tools/make_icons_opt3.py
"""
import os

import numpy as np
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # android-app/
PROJ = os.path.dirname(ROOT)                                          # projects/smile-piping-3d/
RES = os.path.join(ROOT, 'app', 'src', 'main', 'res')
STORE = os.path.join(ROOT, 'store')
SRC = os.path.join(PROJ, 'play-store-assets', 'icon-opt-3.png')

BG = (0x0d, 0x10, 0x14)          # res/values/colors.xml 의 ic_launcher_background 와 같은 값

# 원본에서 피사체(엘보 + 바닥 플랜지)만 남기는 크롭 — 512×512 좌표
#   실제 피사체: x 84~445, y 80~423 (밝기 문턱값 85 로 잰 값)
#   아래로는 바닥 반사가 y 428~503 에 있어, 452 까지만 넣고 알파로 부드럽게 지운다.
CROP = (66, 53, 464, 452)        # left, top, right, bottom  (398×399 ≈ 정사각)
SUBJECT = (84, 80, 446, 424)     # 크롭 안에서의 피사체 경계(계산용)

SS = 4                           # 슈퍼샘플링 배율


def load_art():
    """원본 → 크롭 + 테두리 비네트(알파 페이드) RGBA."""
    src = Image.open(SRC).convert('RGB').crop(CROP)
    w, h = src.size
    rgba = np.dstack([np.asarray(src).astype(np.float32),
                      np.full((h, w), 255.0, np.float32)])
    yy, xx = np.mgrid[0:h, 0:w]
    # 테두리에서 안쪽으로 18% 구간을 부드럽게 투명으로 — 배경색과 이음새가 보이지 않게
    nx = np.abs((xx + 0.5) / w - 0.5) * 2.0
    ny = np.abs((yy + 0.5) / h - 0.5) * 2.0
    edge = np.maximum(nx, ny)
    fade_start, fade_end = 0.80, 1.0
    a = np.clip((fade_end - edge) / (fade_end - fade_start), 0.0, 1.0)
    a = a * a * (3 - 2 * a)      # smoothstep
    # 아래쪽 반사(y 428~)는 조금 더 빨리 지운다
    fade_y = np.clip((CROP[3] - (yy + CROP[1])) / 26.0, 0.0, 1.0)
    a = a * (0.25 + 0.75 * np.where(yy + CROP[1] > 424, fade_y, 1.0))
    rgba[:, :, 3] = rgba[:, :, 3] * a
    art = Image.fromarray(np.clip(rgba, 0, 255).astype(np.uint8), 'RGBA')
    return art, (SUBJECT[0] - CROP[0], SUBJECT[1] - CROP[1],
                 SUBJECT[2] - CROP[0], SUBJECT[3] - CROP[1])


ART, SUB = load_art()
SUB_W = SUB[2] - SUB[0]
SUB_H = SUB[3] - SUB[1]
SUB_CX = (SUB[0] + SUB[2]) / 2.0
SUB_CY = (SUB[1] + SUB[3]) / 2.0


def place_art(canvas_px, subject_frac, dy_frac=0.0):
    """투명 캔버스(canvas_px)에 피사체 너비가 canvas 의 subject_frac 이 되게 앉힌다."""
    target_w = canvas_px * subject_frac
    k = target_w / SUB_W                      # 원본 → 캔버스 배율
    art = ART.resize((max(1, round(ART.width * k)), max(1, round(ART.height * k))),
                     Image.LANCZOS)
    layer = Image.new('RGBA', (canvas_px, canvas_px), (0, 0, 0, 0))
    ox = round(canvas_px / 2.0 - SUB_CX * k)
    oy = round(canvas_px / 2.0 - SUB_CY * k + canvas_px * dy_frac)
    layer.alpha_composite(art, (ox, oy))
    return layer


def rounded_mask(canvas_px, radius_ratio, circle=False):
    m = Image.new('L', (canvas_px * SS, canvas_px * SS), 0)
    d = ImageDraw.Draw(m)
    big = canvas_px * SS
    if circle:
        d.ellipse([0, 0, big - 1, big - 1], fill=255)
    else:
        d.rounded_rectangle([0, 0, big - 1, big - 1],
                            radius=int(round(big * radius_ratio)), fill=255)
    return m.resize((canvas_px, canvas_px), Image.LANCZOS)


def legacy(size, circle=False, subject_frac=0.80):
    """둥근사각(또는 원형) 배경 + 그림 — adaptive 를 안 쓰는 런처용."""
    big = size * SS
    bg = Image.new('RGBA', (big, big), BG + (255,))
    art = place_art(big, subject_frac, dy_frac=0.01)
    bg.alpha_composite(art)
    bg.putalpha(rounded_mask(size, 14 / 64.0, circle=circle).resize((big, big), Image.LANCZOS))
    return bg.resize((size, size), Image.LANCZOS)


def adaptive_foreground(px, subject_frac=0.63):
    """108dp 캔버스 전경 — 100dp 마스크 원(반지름 50dp) 안에 피사체가 들어간다."""
    return place_art(px, subject_frac, dy_frac=0.0)


def monochrome(px, SS=4):
    """테마 아이콘(단색) — 사진을 실루엣으로 따면 뭉개져서, 같은 엘보·플랜지를
    단순한 기하 도형으로 그린 글리프를 쓴다(108dp 격자 기준)."""
    big = px * SS
    im = Image.new('L', (big, big), 0)
    d = ImageDraw.Draw(im)
    s = big / 108.0
    R = lambda v: v * s                     # noqa: E731
    w = R(23)
    r = w / 2.0
    # 배관: 왼쪽 끝 → 오른쪽 → 아래로 (모서리만 둥글게, 끝은 평평하게)
    d.line([(R(34), R(45)), (R(60), R(45))], fill=255, width=int(w))
    d.line([(R(60), R(45)), (R(60), R(73))], fill=255, width=int(w))
    d.ellipse([R(60) - r, R(45) - r, R(60) + r, R(45) + r], fill=255)
    # 플랜지 판 두 장
    d.rounded_rectangle([R(21), R(29), R(32), R(61)], radius=R(3), fill=255)
    d.rounded_rectangle([R(43), R(71), R(77), R(82)], radius=R(3), fill=255)
    # 판과 배관 사이 홈
    d.rectangle([R(33), R(33), R(36), R(57)], fill=0)
    d.rectangle([R(44), R(66), R(76), R(69)], fill=0)
    a = im.resize((px, px), Image.LANCZOS)
    layer = Image.new('RGBA', (px, px), (0, 0, 0, 0))
    layer.alpha_composite(Image.merge('RGBA', [Image.new('L', (px, px), 255)] * 3 + [a]))
    return layer


DENSITIES = {'mdpi': 1, 'hdpi': 1.5, 'xhdpi': 2, 'xxhdpi': 3, 'xxxhdpi': 4}

for name, mult in DENSITIES.items():
    out = os.path.join(RES, f'mipmap-{name}')
    os.makedirs(out, exist_ok=True)
    size = int(round(48 * mult))
    legacy(size).save(os.path.join(out, 'ic_launcher.png'))
    legacy(size, circle=True, subject_frac=0.74).save(os.path.join(out, 'ic_launcher_round.png'))
    fg = int(round(108 * mult))
    adaptive_foreground(fg).save(os.path.join(out, 'ic_launcher_foreground.png'))
    monochrome(fg).save(os.path.join(out, 'ic_launcher_monochrome.png'))

anydpi = os.path.join(RES, 'mipmap-anydpi-v26')
os.makedirs(anydpi, exist_ok=True)
for fn in ['ic_launcher.xml', 'ic_launcher_round.xml']:
    with open(os.path.join(anydpi, fn), 'w', encoding='utf-8') as f:
        f.write('''<?xml version="1.0" encoding="utf-8"?>
<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">
    <background android:drawable="@color/ic_launcher_background" />
    <foreground android:drawable="@mipmap/ic_launcher_foreground" />
    <monochrome android:drawable="@mipmap/ic_launcher_monochrome" />
</adaptive-icon>
''')

os.makedirs(STORE, exist_ok=True)
Image.open(SRC).convert('RGB').save(os.path.join(STORE, 'icon-512.png'))

print('아이콘 생성 완료')
print('  피사체 크롭', CROP, '· 피사체', (SUB_W, SUB_H))
print(' ', RES)
print(' ', os.path.join(STORE, 'icon-512.png'))
