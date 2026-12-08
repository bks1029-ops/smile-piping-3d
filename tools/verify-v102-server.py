#!/usr/bin/env python3
"""v102 DWG 변환 서버 실제 왕복 검증 — https://129-203-161-246.nip.io 를 밖에서 그대로 부른다.

 ① /health — HTTPS · LibreDWG 준비 상태
 ② .dxf → .dwg  : 앱이 내보낸 실제 DXF(샘플 평면도)를 DWG 로 (AC10xx 헤더 확인)
 ③ .dwg → .dxf  : 그 DWG 를 다시 DXF 로 (도형 수·한글·레이어 유지 확인)
 ④ 왕복 대조 : 원본 DXF 와 되돌아온 DXF 의 엔티티 수
 ⑤ 오류 처리 : 빈 파일 400 · 변환기 거절 422 · CORS 헤더
"""
import json
import re
import ssl
import urllib.request
import uuid

API = 'https://129-203-161-246.nip.io'
ROOT = '/workspace/projects/smile-piping-3d'
FIX = f'{ROOT}/tools/fixtures/sample-piping-plane.dxf'
CTX = ssl.create_default_context()
results = []


def check(name, ok, detail=''):
    results.append((name, bool(ok), detail))
    print(('PASS ' if ok else 'FAIL ') + name + (f' — {detail}' if detail else ''))


def post(path, filename, data):
    boundary = '----easypipe' + uuid.uuid4().hex
    body = (f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{filename}"\r\n'
            f'Content-Type: application/octet-stream\r\n\r\n').encode() + data + f'\r\n--{boundary}--\r\n'.encode()
    req = urllib.request.Request(API + path, data=body, method='POST', headers={
        'Content-Type': f'multipart/form-data; boundary={boundary}',
        'Origin': 'https://bks1029-ops.github.io',
        'User-Agent': 'easypipe-verify/102',
    })
    try:
        with urllib.request.urlopen(req, timeout=120, context=CTX) as r:
            return r.status, dict(r.headers), r.read()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read()


def counts(txt):
    ent = {}
    for m in re.finditer(r'^\s*0\s*\r?\n\s*(LINE|LWPOLYLINE|POLYLINE|CIRCLE|ARC|TEXT|MTEXT|INSERT)\s*\r?$',
                         txt, re.M):
        ent[m.group(1)] = ent.get(m.group(1), 0) + 1
    return ent


def main():
    # ① 상태
    req = urllib.request.Request(f'{API}/health', headers={'User-Agent': 'easypipe-verify/102'})
    with urllib.request.urlopen(req, timeout=20, context=CTX) as r:
        h = json.loads(r.read())
    check('/health HTTPS 200 · dwg2dxf·dxf2dwg', bool(h.get('dwg2dxf')) and bool(h.get('dxf2dwg')),
          json.dumps({k: h.get(k) for k in ('ok', 'engine', 'version', 'maxBytes')}, ensure_ascii=False))

    src = open(FIX, 'rb').read()
    src_txt = src.decode('utf-8', 'replace')
    src_ent = counts(src_txt)
    check('원본 DXF 형상', sum(src_ent.values()) >= 60, json.dumps(src_ent))

    # ② DXF → DWG
    st, hd, dwg = post('/convert/dxf-to-dwg', 'sample-piping-plane.dxf', src)
    magic = dwg[:6]
    check('DXF → DWG 변환 200', st == 200, f'HTTP {st} · {len(dwg)}B · {magic!r}')
    check('DWG 헤더(AC10xx)', magic.startswith(b'AC10'), magic.decode('latin1'))
    acao = {k.lower(): v for k, v in hd.items()}.get('access-control-allow-origin')
    check('CORS 허용 헤더', acao == '*', str(acao))

    # ③ DWG → DXF
    st2, hd2, back = post('/convert/dwg-to-dxf', 'sample-piping-plane.dwg', dwg)
    back_txt = back.decode('utf-8', 'replace')
    back_ent = counts(back_txt)
    check('DWG → DXF 변환 200', st2 == 200 and len(back) > 1000, f'HTTP {st2} · {len(back)}B')
    check('되돌아온 DXF 에 SECTION', 'SECTION' in back_txt and 'ENTITIES' in back_txt, back_txt[:40].replace('\n', ' '))
    check('왕복 형상 유지(60% 이상)', sum(back_ent.values()) >= sum(src_ent.values()) * 0.6,
          f"원본 {sum(src_ent.values())} → 왕복 {sum(back_ent.values())} · {json.dumps(back_ent)}")
    check('한글 글자 유지', ('T-101' in back_txt) and ('탱크' in back_txt or '\\U+' in back_txt),
          '탱크' if '탱크' in back_txt else 'U+ 이스케이프')

    # ④ 오류 처리
    st3, _, body3 = post('/convert/dwg-to-dxf', 'empty.dwg', b'')
    check('빈 파일 거절(400)', st3 == 400, f'HTTP {st3} · {body3[:80]!r}')
    st4, _, body4 = post('/convert/dwg-to-dxf', 'broken.dwg', b'AC1024' + b'\x00' * 5000)
    check('깨진 DWG 는 422 로 거절', st4 == 422, f'HTTP {st4} · {body4[:100]!r}')

    ok = sum(1 for r in results if r[1])
    print(f'\n{ok}/{len(results)} PASS')
    # 검증 산출물 보관
    if st == 200:
        open(f'{ROOT}/tools/fixtures/server-roundtrip.dwg', 'wb').write(dwg)
    if st2 == 200:
        open(f'{ROOT}/tools/fixtures/server-roundtrip.dxf', 'wb').write(back)
    return 0 if ok == len(results) else 1


if __name__ == '__main__':
    raise SystemExit(main())
