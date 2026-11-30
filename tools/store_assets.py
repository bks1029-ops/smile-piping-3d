#!/usr/bin/env python3
"""이지배관 — 아이콘 시안 3장(512×512)과 피처 그래픽(1024×500)을 만든다."""
import os

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = '/workspace/projects/smile-piping-3d'
OUT = os.path.join(ROOT, 'play-store-assets')
FONT = '/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.otf'


def to_icon(src, dst, size=512):
    im = Image.open(src).convert('RGB')
    w, h = im.size
    side = min(w, h)
    im = im.crop(((w - side) // 2, (h - side) // 2, (w - side) // 2 + side, (h - side) // 2 + side))
    im = im.resize((size, size), Image.LANCZOS)
    im.save(dst, 'PNG')
    print('icon', dst, im.size, im.mode)


def rounded(im, radius=0):
    return im


def banner():
    W, H = 1024, 500
    base = Image.new('RGB', (W, H), (13, 16, 20))
    d = ImageDraw.Draw(base)
    # 배경 그라데이션
    for y in range(H):
        k = y / H
        d.line([(0, y), (W, y)], fill=(int(13 + 10 * (1 - k)), int(16 + 12 * (1 - k)), int(20 + 14 * (1 - k))))
    # 오른쪽 3D 장면
    scene = Image.open(os.path.join(OUT, 'banner-scene.png')).convert('RGB')
    sw, sh = scene.size
    target_h = H
    target_w = int(sw * (target_h / sh))
    scene = scene.resize((target_w, target_h), Image.LANCZOS)
    canvas = Image.new('RGB', (W, H), (13, 16, 20))
    canvas.paste(scene, (W - target_w + 120, 0))
    # 왼쪽으로 갈수록 배경색으로 사라지는 그라데이션 마스크
    mask = Image.new('L', (W, H), 255)
    md = ImageDraw.Draw(mask)
    fade_start = int(W * 0.34)
    fade_end = int(W * 0.74)
    for x in range(fade_start, fade_end):
        v = int(255 * (x - fade_start) / max(1, (fade_end - fade_start)))
        md.line([(x, 0), (x, H)], fill=v)
    md.rectangle([0, 0, fade_start, H], fill=0)
    canvas = Image.composite(scene.crop((0, 0, W, H)), Image.new('RGB', (W, H), (13, 16, 20)), mask)
    # 위 계산은 장면을 (0,0)부터 붙인 것과 같으므로 다시 그린다
    canvas = Image.new('RGB', (W, H), (13, 16, 20))
    canvas.paste(scene, (W - target_w + 120, 0))
    grad = Image.new('L', (W, H), 0)
    gd = ImageDraw.Draw(grad)
    for x in range(W):
        if x < fade_start:
            v = 0
        elif x < fade_end:
            v = int(255 * (x - fade_start) / (fade_end - fade_start))
        else:
            v = 255
        gd.line([(x, 0), (x, H)], fill=v)
    canvas = Image.composite(canvas, base, grad)
    # 왼쪽 위 브랜드 마크 — 확정 앱 아이콘(3안)을 축소해 그대로 넣는다(2026-12-01 아이콘 확정 반영)
    icon = Image.open(os.path.join(OUT, 'icon-512.png')).convert('RGB').resize((64, 64), Image.LANCZOS)
    imask = Image.new('L', (64 * 4, 64 * 4), 0)
    ImageDraw.Draw(imask).rounded_rectangle([0, 0, 64 * 4 - 1, 64 * 4 - 1], radius=16 * 4, fill=255)
    canvas.paste(icon, (40, 44), imask.resize((64, 64), Image.LANCZOS))
    # 텍스트
    d2 = ImageDraw.Draw(canvas)
    f_title = ImageFont.truetype(FONT, 66)
    f_sub = ImageFont.truetype(FONT, 26)
    f_body = ImageFont.truetype(FONT, 19)
    d2.text((42, 130), '이지배관', font=f_title, fill=(240, 246, 252), stroke_width=2, stroke_fill=(240, 246, 252))
    d2.text((44, 212), '3D 배관 레이아웃', font=f_sub, fill=(245, 166, 35))
    d2.line([(44, 258), (368, 258)], fill=(42, 50, 61), width=2)
    d2.text((44, 278), '현장 사진·도면 위에 배관 루트를 3D로', font=f_body, fill=(166, 176, 188))
    d2.text((44, 308), '치수·직관 절단 길이 자동 계산', font=f_body, fill=(166, 176, 188))
    d2.text((44, 338), 'A4 도면 인쇄 · Fusion 360 내보내기', font=f_body, fill=(166, 176, 188))
    d2.rounded_rectangle([44, 382, 268, 420], radius=10, fill=(58, 42, 16), outline=(122, 88, 26), width=1)
    d2.text((58, 391), '무료 · 회원가입 없이 바로 사용', font=ImageFont.truetype(FONT, 16), fill=(245, 194, 122))
    path = os.path.join(OUT, 'feature-graphic-1024x500.png')
    canvas.save(path, 'PNG')
    print('banner', path, canvas.size)


def main():
    to_icon(os.path.join(OUT, 'icon-opt-1_raw.png'), os.path.join(OUT, 'icon-opt-1.png'))
    to_icon(os.path.join(OUT, 'icon-opt-2_raw.png'), os.path.join(OUT, 'icon-opt-2.png'))
    to_icon(os.path.join(OUT, 'icon-opt-3_raw.png'), os.path.join(OUT, 'icon-opt-3.png'))
    banner()


if __name__ == '__main__':
    main()
