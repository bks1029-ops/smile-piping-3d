#!/usr/bin/env python3
"""실무형 배관 평면도 DXF 샘플을 만든다 (ezdxf) — 이지배관 DXF 불러오기 검증용.

한국 현장 2D 위생·배관 시공 도면 스타일:
  · 레이어: 배관(PIPE) · 기기(EQUIP) · 밸브(VALVE) · 치수(DIM) · 문자(TEXT) · 축선(AXIS)
  · 100A/150A 관 외경 이중선(LWPOLYLINE) · 밸브(CIRCLE+LINE) · 탱크/펌프 사각형
  · 관경·높이 문자(`CW 100A`, `BOP FL+2700`) · 치수선
좌표 단위는 mm, 도면 크기 약 12m × 8m.
"""
import os

import ezdxf


def build(path):
    doc = ezdxf.new('R2010', setup=True)
    doc.units = ezdxf.units.MM
    for name, color in [('배관', 7), ('기기', 5), ('밸브', 2), ('치수', 3), ('문자', 7), ('축선', 8)]:
        if name not in doc.layers:
            doc.layers.add(name, color=color)

    msp = doc.modelspace()

    # ── 축선(그리드) ───────────────────────────────────────────────
    for x in range(0, 12001, 3000):
        msp.add_line((x, -500), (x, 8500), dxfattribs={'layer': '축선'})
        msp.add_circle((x, -500), 150, dxfattribs={'layer': '축선'})
        msp.add_text(f'A', height=180, dxfattribs={'layer': '문자'}).set_placement((x, -900), align=ezdxf.enums.TextEntityAlignment.MIDDLE_CENTER)
    for i, y in enumerate(range(0, 8500, 3000), start=1):
        msp.add_line((-500, y), (12500, y), dxfattribs={'layer': '축선'})
        msp.add_text(str(i), height=180, dxfattribs={'layer': '문자'}).set_placement((-900, y), align=ezdxf.enums.TextEntityAlignment.MIDDLE_CENTER)

    # ── 장비(기기) ─────────────────────────────────────────────────
    # 탱크 (원형, 평면)
    msp.add_circle((1500, 1500), 900, dxfattribs={'layer': '기기'})
    msp.add_circle((1500, 1500), 560, dxfattribs={'layer': '기기'})
    msp.add_line((600, 1500), (2400, 1500), dxfattribs={'layer': '기기'})
    msp.add_line((1500, 600), (1500, 2400), dxfattribs={'layer': '기기'})
    msp.add_text('T-101 탱크', height=220, dxfattribs={'layer': '문자'}).set_placement((1500, 2750), align=ezdxf.enums.TextEntityAlignment.MIDDLE_CENTER)
    # 펌프
    msp.add_lwpolyline([(1500, 4200), (2400, 4200), (2400, 5000), (1500, 5000)], close=True, dxfattribs={'layer': '기기'})
    msp.add_circle((1950, 4600), 280, dxfattribs={'layer': '기기'})
    msp.add_text('P-101', height=200, dxfattribs={'layer': '문자'}).set_placement((1950, 3950), align=ezdxf.enums.TextEntityAlignment.MIDDLE_CENTER)
    # 열교환기
    msp.add_lwpolyline([(7500, 5200), (10200, 5200), (10200, 6000), (7500, 6000)], close=True, dxfattribs={'layer': '기기'})
    msp.add_arc((7500, 5600), 400, 90, 270, dxfattribs={'layer': '기기'})
    msp.add_arc((10200, 5600), 400, 270, 450, dxfattribs={'layer': '기기'})
    msp.add_text('HX-101 열교환기', height=200, dxfattribs={'layer': '문자'}).set_placement((8850, 6350), align=ezdxf.enums.TextEntityAlignment.MIDDLE_CENTER)

    # ── 배관 — 외경 이중선(100A 114.3mm / 150A 165.2mm) ─────────────
    def pipe(points, od, layer='배관'):
        half = od / 2
        for sign in (1, -1):
            off = []
            for i, (x, y) in enumerate(points):
                off.append((x, y + sign * half))
            msp.add_lwpolyline(off, dxfattribs={'layer': layer})
        msp.add_line(points[0], points[-1], dxfattribs={'layer': layer})
        msp.add_text('', height=1) if False else None

    pipe([(2400, 1500), (2400, 4600)], 114.3)
    pipe([(2400, 4600), (7500, 4600)], 114.3)
    pipe([(7500, 4600), (7500, 5600)], 165.2)
    pipe([(7500, 5600), (8850, 5600)], 165.2)

    # 관경·높이 문자
    msp.add_text('CW 100A', height=200, dxfattribs={'layer': '문자'}).set_placement((4900, 4780))
    msp.add_text('BOP FL+2700', height=200, dxfattribs={'layer': '문자'}).set_placement((4900, 4420))
    msp.add_text('CW 150A', height=200, dxfattribs={'layer': '문자'}).set_placement((7550, 5850))

    # ── 밸브(보우타이) 100A ───────────────────────────────────────
    def valve(cx, cy, vertical=False):
        L, W = 130, 95
        if vertical:
            msp.add_lwpolyline([(cx - W, cy - L), (cx + W, cy - L), (cx, cy)], close=True, dxfattribs={'layer': '밸브'})
            msp.add_lwpolyline([(cx - W, cy + L), (cx + W, cy + L), (cx, cy)], close=True, dxfattribs={'layer': '밸브'})
        else:
            msp.add_lwpolyline([(cx - L, cy - W), (cx - L, cy + W), (cx, cy)], close=True, dxfattribs={'layer': '밸브'})
            msp.add_lwpolyline([(cx + L, cy - W), (cx + L, cy + W), (cx, cy)], close=True, dxfattribs={'layer': '밸브'})

    valve(3300, 4600)
    valve(5200, 4600)
    valve(7500, 5100, vertical=True)
    msp.add_text('GV', height=160, dxfattribs={'layer': '문자'}).set_placement((3300, 4380), align=ezdxf.enums.TextEntityAlignment.MIDDLE_CENTER)
    msp.add_text('BV', height=160, dxfattribs={'layer': '문자'}).set_placement((5200, 4380), align=ezdxf.enums.TextEntityAlignment.MIDDLE_CENTER)

    # ── 치수선(간단) ──────────────────────────────────────────────
    for x0, x1, y in [(2400, 7500, 3600), (7500, 8850, 6300)]:
        msp.add_line((x0, y), (x1, y), dxfattribs={'layer': '치수'})
        msp.add_line((x0, y - 80), (x0, y + 80), dxfattribs={'layer': '치수'})
        msp.add_line((x1, y - 80), (x1, y + 80), dxfattribs={'layer': '치수'})
        msp.add_text(f'{int(x1 - x0)}', height=170, dxfattribs={'layer': '치수'}).set_placement(((x0 + x1) / 2, y + 200), align=ezdxf.enums.TextEntityAlignment.MIDDLE_CENTER)

    # 표제
    msp.add_text('보일러실 위생배관 평면도', height=320, dxfattribs={'layer': '문자'}).set_placement((1500, 7600))
    msp.add_text('SCALE 1:50', height=220, dxfattribs={'layer': '문자'}).set_placement((10500, 7600))

    os.makedirs(os.path.dirname(path), exist_ok=True)
    doc.saveas(path)
    return path


if __name__ == '__main__':
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    out = os.path.join(root, 'tools', 'fixtures', 'sample-piping-plane.dxf')
    print('saved', build(out), os.path.getsize(out), 'bytes')
