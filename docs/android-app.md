# 이지배관 — 안드로이드 앱 (AAB · APK)

`projects/smile-piping-3d/`의 웹앱을 그대로 안에 담아 띄우는 안드로이드 앱이다. 별도 서버 없이
앱 안의 애셋으로 돌아가고, 사진첩·인쇄·파일 저장·음성 명령만 네이티브로 연결했다.

| 항목 | 값 |
| --- | --- |
| 앱 이름 | 이지배관 |
| 패키지(applicationId) | `com.smile.easypipe` |
| 최신 버전 | **versionCode `70` · versionName `1.0.68`** (2026-12-28 · v157: `🧮 오프셋 계산기` — 45° 엘보 절단길이(가로·세로 중 하나만 넣어도 ×√2, 둘 다면 짧은 쪽 기준 + 남는 직관) · 각도 구하기(atan2 → 임의 각도 엘보 R×tan(각도/2)) · KS B 1522/ASME B16.9 표 15A~600A LR/SR · 루트 갭 양쪽 2곳 · 동적 직각삼각형 SVG 도해 · 결과 복사) |
| SDK | minSdk 26 · targetSdk 36 · compileSdk 36 |
| 진입 화면 | `https://appassets.androidplatform.net/assets/index.html` (WebViewAssetLoader) |
| 결과물 | `downloads/easypipe-v1.0.68.apk` · `downloads/easypipe-v1.0.68.aab` |
| 다운로드 페이지 | https://bks1029-ops.github.io/smile-piping-3d/download.html |
| 버전 정보 | `version.json` (versionName·versionCode·웹 `?v=`·APK 경로·MD5) |
| 아이콘 | 확정 시안 3안(골드·스틸 플랜지 엘보) — `python3 tools/make_icons_opt3.py` |

## 빌드

```bash
export JAVA_HOME=/workspace/.cache/android-build/jdk-17.0.21.1+2
export ANDROID_HOME=/workspace/.cache/android-build/sdk
export GRADLE_USER_HOME=/workspace/.cache/android-build/gradle-home
cd projects/smile-piping-3d/android-app
/workspace/.cache/android-build/gradle-8.4/bin/gradle bundleRelease assembleRelease --no-daemon
```

- 산출물: `app/build/outputs/bundle/release/app-release.aab`, `app/build/outputs/apk/release/app-release.apk`
- `preBuild`의 `syncWebAssets`가 `projects/smile-piping-3d/`의 `index.html · favicon.svg · css/ · js/ ·
  vendor/`를 `app/src/main/assets/`로 복사한다. **웹앱을 고치고 다시 빌드하면 앱에도 그대로 반영**된다.
- 빌드 뒤 확인: `apksigner verify -v`(v2 서명), `aapt2 dump badging`(versionCode/Name),
  APK `assets/js/*.js`에 새 `?v=`가 들어갔는지.

## 서명 키 (잃어버리면 업데이트 불가)

- 키스토어: `android-app/.signing/easypipe-release.jks` (PKCS12, 별칭 `easypipe-release`, 유효 2054-04-17)
- 비밀번호·경로: `android-app/keystore.properties` (권한 600, `.gitignore`로 git 제외)
- 인증서 SHA-256: `89:51:9B:CA:62:28:86:FD:2F:F2:93:46:DF:5B:25:FB:16:A7:25:EC:7E:6A:70:D6:B0:19:93:2E:3C:25:0F:86`
- **이 두 파일은 반드시 따로 백업한다.** 잃어버리면 같은 앱으로 다시 업데이트를 올릴 수 없다.

## 네이티브 연동 (`app/src/main/java/com/smile/easypipe/MainActivity.kt`)

1. **사진첩 바로 열기** — `<input type="file" accept="image/*">`를 감지해 Android Photo Picker
   (`PickVisualMedia` / `PickMultipleVisualMedia`, 최대 10장)를 연다. `.json` 등은 `ACTION_OPEN_DOCUMENT`.
2. **인쇄 / PDF 저장** — `window.print()`를 가로채 `PrintManager` + `createPrintDocumentAdapter("이지배관_도면")`,
   #ppOrient에 맞춰 A4 가로/세로를 지정한다. v1.0.52부터는 `PrintDocumentAdapter.onFinish()`·`onResume`에서
   웹앱의 `recoverAfterPrint('native')`를 불러(WebView 는 afterprint 이벤트를 보내지 않는다) 버튼이 먹통으로 남지 않는다.
3. **파일 저장** — `a[download]`(blob:/data:)로 내리는 PNG·JSON·`.py`·`.obj`를 JS 브리지가 base64로 받아
   `Downloads` 폴더에 저장한다(Android 10+ MediaStore, 9 이하 저장소 권한).
4. **음성 명령** — 🎤 버튼이 안드로이드 음성 인식(ko-KR)을 열고 인식 문장을 `runCommandLine()`으로 실행한다.
5. 그 밖에: 뒤로가기 = 웹앱 창 닫기 → 앱 종료, 화면 회전 시 WebView 재생성 방지, edge-to-edge 처리,
   앱 전환 시 도면 즉시 저장(`flushPendingSave`).
6. **광고 (v1.0.25 → v1.0.31)** — AdMob 보상형 광고 전용(구독·Google Play Billing 제거). 아래 「광고」 절 참고.

## 광고 (v1.0.25 → v1.0.31 구독 제외)

인쇄(PDF 저장)·내보내기(PNG·JSON·`.py`·`.obj`·DXF·DWG)·공유는 앱에서 **보상형 광고 1편**을 끝까지 보면 30분 동안 열린다(웹앱은 그대로). v1.0.31(33)부터 광고 제거 월정액 구독과 Google Play Billing을 완전히 뺐다 — `com.android.vending.BILLING` 권한 없음.

| 항목 | 값 |
| --- | --- |
| AdMob 게시자 | `pub-9123903300166101` (`SMILEENG` · `bks1029@gmail.com`) |
| AdMob 앱 ID | `ca-app-pub-9123903300166101~1214628170` (AdMob 콘솔 `이지배관 - 3D 배관 도면`, 2026-12-14 등록) |
| 보상형 광고 단위 | `ca-app-pub-9123903300166101/3970598117` (`이지배관_보상형_출력무료`, 리워드 1 · "도면 출력 무료 이용") |
| debug 분기 | 앱 ID `ca-app-pub-3940256099942544~3347511713` · 보상형 `.../5224354917` (Google 공식 테스트) |
| 무료 이용 시간 | 보상형 1편 → **30분**(`FREE_PASS_MS`) — 앱을 꺼도 유지(`easypipe_ads` SharedPreferences) |
| SDK | `com.google.android.gms:play-services-ads:23.6.0` (v1.0.31부터 billing 라이브러리 없음) |

### 웹 ↔ 네이티브 브리지 (`window.EasyPipe` + `window.EasyPipeAds`)

| 호출 | 방향 | 내용 |
| --- | --- | --- |
| `getAdsState()` | 웹 → 앱 (동기) | `{native, adFreeUntil, testMode, adReady}` JSON |
| `showRewarded(id)` | 웹 → 앱 | 보상형 광고 로드·표시. 끝까지 보면 `adFreeUntil = now + 30분` 저장 |
| `onReward(id, 성공, 안내문)` | 앱 → 웹 | `window.EasyPipeAds.onReward` 콜백 — 웹 게이트가 결과를 받아 원래 작업 실행 |

- 웹 쪽 구현: `js/monetize.js` (`gateOutput(라벨, 실행)`). 앱이 아니면(브라우저) 그대로 실행한다.
- 앱 시작 시 `MobileAds.initialize` + 보상형 미리 로드(실패하면 30초 뒤 재시도).
- 광고 단위가 비어 있으면 창에서 "지금은 광고가 준비되지 않았습니다"만 안내한다.

## 릴리스 이력

| 버전 | versionCode | 날짜 | 크기(APK) | 내용 |
| --- | --- | --- | --- | --- |
| **1.0.68** | **70** | 2026-12-28 | 9,871,185 B | **🧮 오프셋 계산기 — 45° 엘보 절단길이 · 각도 구하기** (웹 v157) — 사용자 요청("이거를 이지배관에서 쉽게 계산할수있게 계산기를 만들수 있어? 가로 세로 치수 넣으면 기본은 45도를 많이 사용하니까 45도 엘보 사용했을때 파이프 절단길이를 구해주는 계산기인데 각도를 구하는 계산 기능도 할 수 있게"). ① 진입 — 모바일 ☰ 도구 서랍 맨 위 `🧮 오프셋 계산기` · 데스크톱(≥1280px) 상단 바 ⚙ 옆 버튼(861~1279px은 사이드바 맨 위 버튼) → 자체 모달 `#offsetCalcRoot`(모바일 하단 시트, 3D 장면·선택 불변 · ✕·배경 탭·ESC·뒤로가기 닫기). ② `js/offset-calc.js` 신규 — `store.js` `ELBOW_FACE`(R) · `ELBOW45_FACE`(45° 테이크오프) 15A~600A 20종 재사용 · LR(1.5D) ↔ SR(1.0D, R=LR×2/3 · 테이크오프 R×tan(각도/2)). ③ 탭 1 `45° 엘보`(기본) — 세로/가로 하나만: 중심~중심=입력×√2 · 둘 다 & 차이>0.5mm: 짧은 쪽×√2 + 남는 직관 `|가로−세로|` · 절단 = 중심~중심 − 엘보×2 − 루트 갭×2. ④ 탭 2 `각도 구하기` — 빗변=√(가로²+세로²) · 각도=atan2(세로,가로) 36.9°(약 37°) · 엘보 1개=R×tan(각도/2) 50.8mm(37° 기준 51.0mm) · 절단=빗변−엘보×2−루트 갭×2 · 0 이하·0°/90°·음수 안내. ⑤ 동적 직각삼각형 SVG 도해(가로·세로·빗변·각도·양쪽 엘보·✂ 절단·직관) · 최종 절단길이 큼직한 숫자 + 현장 반올림 · `📋 결과 복사`(한 줄 요약, 클립보드). `?v=157` · versionCode 70 · versionName 1.0.68. |
| **1.0.67** | **69** | 2026-12-27 | 9,825,519 B | **두 손가락 핀치 — 확대 중심 자동 이동 · 거리 비례 보폭 · 핀치 직후 오작동 탭 차단** (웹 v156) — 사용자 영상 2건 실측(2026-12-27 20:27~20:28, `34972` `"확대가 왜이렇게 안되니 ㅜㅜ"` · `34973` `"여기를 찍으면 확대가 정상으로 되네"`). ① `js/main.js` `pinchPivotTarget`·`pinchPivotAnim` — 핀치 시작(둘째 손가락) 때 두 손가락 중간 좌표(±16px 둘레 → `nearestPick` 32px → 바닥)로 레이캐스트해 배관·부속·노즐·장비를 잡아 `controls.target` 을 150ms 동안 부드럽게 옮긴다(카메라 위치 불변 · 시선 회전 7.9°). ② `stepOrbit` — 핀치 확대·축소 보폭 `prev × 0.35`(3.5m 절대 상한 제거) · `pinchGuardActive` 중 panGain 최대 3배. ③ `multiTouchTapBlocked`·`_lastMultiTouchAt`·`_pinchGesture`·`MULTI_TAP_GUARD_MS 300` — 핀치 뒤 300ms 탭 차단(바닥 `새 시작점으로`·선택 해제 오탭 방지). `?v=156` · versionCode 69 · versionName 1.0.67. |
| **1.0.66** | **68** | 2026-12-23 | 9,815,419 B | **↔️ 좌우 맞춤 — 포트 점(엘보 입구)의 수평 좌표(X·Z)에 맞춤 · 안내 토스트 축 이름** (웹 v155) — 사용자 제보 2026-12-23 12:06 (`34906` 캡처: `"좌우맞춤했는데 안움직여"` · `"이미 엘보랑 일직선이래"`). ① `js/main.js` `alignSelectedToTarget` — 배관(중심선) 대상은 기존대로, 부속·엘보·티·밸브·장비의 **포트 점** 대상은 tAxis 성분을 빼기 전 실제 수평 오프셋 `rawX·rawZ` 로 그 점의 X·Z 에 맞춘다(기준점: 배관이면 고른 포트 끝 · 부속·장비면 몸체 중심 → 티 분기관 중심이 입구 아래 0.0mm). 수평 배관 위에 얹힌 부속(`supportHorizontalAxisOf`)은 그 배관 축 방향으로만 미끄러져 배관을 벗어나지 않는다. ② 안 움직일 때 토스트에 어느 축이 맞았는지 표시 — `이미 …와 좌우(X)·앞뒤(Z) 맞음 · 0.0mm` · `이미 … 일직선입니다 · 앞뒤(Z) 이미 맞음 · 0.0mm` · `↔️ 좌우(X) 이미 맞음 · 앞뒤(Z) +60mm 차이 — 얹힌 배관(X축) 위라 그 축으로만 이동합니다` · `이미 … 전체 일직선입니다 · 높이(Y)·앞뒤(Z) 맞음 · 0.0mm`. `?v=155` · versionCode 68 · versionName 1.0.66. |
| **1.0.65** | **67** | 2026-12-22 | 9,811,923 B | **실제 간섭만 우회 — 과민 50mm 마진 제거 · 우회 이유 표시 · 직선 후보 보장** (웹 v154) — 사용자 제보 `34884`·`34888`(`"걸리는게 없는데 왜 자꾸 뭘 피해가는거야"` · `"가까워도 실제 걸리는게 아니면 우회하지않게 해줘"`). ① `js/main.js` `linkObstacles`·`routeCollision` `margin` 0.05 → **0.002**(2mm): 배관은 실제 외경 합(`ob.r + newR`)이 겹칠 때만 충돌, 장비 `rawBox` 패딩 `newR + 0.002`. 접속부 면제 반경(`zone`·`inCorridor`)은 50mm 유지. ② `linkRoutes` `res.avoidOf(r)` — 충돌 없는 우회로를 골랐을 때 더 짧은/직선 후보가 실제로 걸린 장애물 `hits[0].name` 을 `#linkBarInfo` `↪ … 피함`(관경 바로 뒤) + 토스트 `🚧 … 걸려 우회 — 직선은 🔀 다른 길`. 곧게 가면 표시 없음. ③ 실제 간섭으로 우회로가 1순위여도 직선 [A,B] 후보를 `🔀 다른 길` 인덱스 1(한 번에)에 배치 · 최단 후보 유지(8개 한도). `?v=154` · versionCode 67 · versionName 1.0.65. |
| **1.0.64** | **66** | 2026-12-22 | 9,808,599 B | **회전·복제·맞춤 3종·직선 연결·50mm 토스트·티↔엘보 톱니** (웹 v153) — ① `js/main.js` `rot3` — `matedCount>=2` 도 회전축이 유로 축과 나란하면(수직 부속 `좌·우 45°`=월드 Y) `spinInPlace` 로 접합면 0.0mm 유지 회전. ② `sideSpot` — 카메라 화면 오른쪽 우선 · 같은 반경 오른→왼→앞→뒤 · 크기 비례 간격 `0.10+0.25×size`(0.15~0.40m). ③ `togglePickAlign(kind)`·`alignSelectedToTarget(..., kind)` — `↕️ 높이 맞춤`(`pickaligny`)·`↔️ 좌우 맞춤`(`pickalign`)·`🎯 전체 일직선`(`pickalign3d`) · `ΔY/ΔX/ΔZ` 토스트 · Undo · ESC/빈 곳 취소 · 초록 가이드. ④ `moveSelectedStep` — `blocked`/`clamped` 짧은 토스트 `↔️ 최소 50mm 한계 — Nmm만 이동 (같이 선택해서 이동)`. ⑤ `outDirAtCursor(p, toward)` · `straight` dedupe 재평가 · `routeCollision` `straightSkip` · `cmpCand` 직선 우선 · 6개 밖 직선 후보 유지. ⑥ `builders.js` 엘보 토러스 단면 `PIPE_SEG`(28각) 통일 · `pathElbows` 짧은 다리 꼭짓점 엘보 생략(`skipped`→`legBad`). `?v=153` · versionCode 66 · versionName 1.0.64. |
| **1.0.63** | **65** | 2026-12-22 | 9,798,359 B | **v150·v151 롤백 — v149 직교 스냅·45°/90° 자동 엘보 복원** (웹 v152) — 사용자 지시 `34861`(`"화면틀어져도 배관이 이렇게 그려지면 안돼지 전으로 다시 돌려줘 45도 각도를 썼을 경우 자동으로 엘보가 붙는걸 말한건데 잘못알아들은거 같네"`). `js/main.js`·`js/cmd.js`·`index.html`을 v149(`d6318d02`)과 동일 동작으로 되돌림(버전 쿼리 `?v=152`만 새로) — `viewBasis()` 90° 축 스냅 · `dirToWorld` · `cornerJoin` `legs 120~150 → 45° 엘보` / `80~100 → 90° 엘보` / `30~60` 안내 · 임의 각도 회전 엘보(`bendDeg`)·`bend < 25` 차단·`viewVectors`/`dirToWorldVec` 0. 안내 문구 v149 복원. `?v=152` · versionCode 65 · versionName 1.0.63. |
| **1.0.62** | **64** | 2026-12-21 | 9,803,975 B | **미세 각도 배관 명령 시 불필요한 엘보 차단** (웹 v151) — 사용자 지적 `34856`(`"엘보가 붙으면 안돼 / 배관을 그린다고 명령했는데 왜 마음대로 엘보를 그려"`). `js/main.js` `cornerJoin` — `bend < 25`면 엘보를 새로 만들지 않고 `{ face: 0, fixed: false }`로 그 방향 그대로 직관만 잇는다(auto·arbitrary·명시 엘보 모두 · 이미 엘보가 있는 커서 앞에서도 중복 엘보 0). `bend >= 25`에서만 45°±5° `elbow45` · 90°±5° `elbow` · 25°~175° `bend`° 회전 엘보 1개. `?v=151` · versionCode 64 · versionName 1.0.62. |
| **1.0.60** | **62** | 2026-12-21 | 9,798,359 B | **엘보 자동조준 제거 · 🎯 이쪽 보게 돌리기(엘보) · 직선 🔗 연결 1순위** (웹 v149) — ① `js/main.js` 엘보 `🎯 자동 조준 — 상대 배관 끝 찍기`(`data-act="aim"`·`aimPick`·`armAimElbow`·`tryAimAt`·`aimElbowAt`) 완전 제거. ② `rot3Field` `aimEligible`에 `elbowLike` 추가 · `togglePickAim`·`tryPickAimAt` → `turnElbowTo(spec, target, label)` — 입구 배관 축 u(= legA.axis)에 수직인 평면으로 대상·출구 방향을 투영해 회전각 delta(`atan2(u·(bp×wp), bp·wp)`) 계산, `inDir`·`outDir`를 u 둘레로 강체 회전(꺾임 `bend`·`spec.bend` 불변 · yaw/pitch/roll은 흡수), `reseatFitting` 입구 접합면 0.000m 유지 · `syncCursorToElbow` 새 출구로 커서 · `pushUndo('🎯 이쪽 보게 돌리기')` 1회 · 각도 토스트. ③ `linkRoutes` 직선 1순위 — 양쪽 접속 방향과 A→B 가 cos ≥ 0.85 이고 수평 투영 일치(≥ 0.99)면 높이차가 있어도 `[A, B]` 0엘보 직관(`straight`) 후보를 추가(`al=1` · `score +0.9`) → `ranked()`·`isCleanDirect`에서 2엘보 우회보다 먼저 선택. ④ `?v=149` · versionCode 62 · versionName 1.0.60. |
| **1.0.59** | **61** | 2026-12-21 | 9,794,379 B | **🎯 이쪽 보게 돌리기 · 대각선 🔗 연결 · ➡️ 늘리기 길이 수정 · 속성창 스크롤 고정** (웹 v148) — ① `data-act="pickaim"` — 티·외벽 소켓·외벽 니쁠·계기 속성창(3축 회전 아래), `#pickBar` 안내 → 3D 대상 탭(`connectTargetAt(44, skipEquipId)`) → 티는 본관 축 둘레 `roll` 계산(분기 내적 ≥ 0.999), 외벽 부속·계기는 `orbitGaugeOnPipe` 공전(외벽 0mm 유지) · Undo 1회 · 각도 토스트. ② `linkRoutes` 대각 후보(일직선 0엘보 · 교점 1꺾임 · 스텁 2꺾임) · `pathElbows` `anyBend` 임의 각도 회전 엘보 · `ranked` 대각 `toDir` 정면 진입 · `commitLinkRoute`·`makeEquipment` `bend` 전달(`65° 엘보`). ③ `insertIntoPipe` push 필요 길이 `INSERT_MIN_SIDE×2`(100mm) · 클램핑 양끝 50mm — 200mm 배관 + 면간 210mm 티 push 성공(100+210+100). ④ `renderProps` `prevScroll` 저장·동기+`rAF` 복원(`keepScroll`) · `overflow-anchor: none` · `btn.blur()` — 이동 버튼 5회 클릭 scrollTop 변화 0px. ⑤ `?v=148` · versionCode 61 · versionName 1.0.59. |
| **1.0.58** | **60** | 2026-12-21 | 9,774,219 B | **🔩 외벽 용접 소켓 · 외벽 용접 니쁠 · 유니온 외경 1:1 수정** (웹 v147) — ① `socket`(용접 소켓·SK) 신규: 관경별 소켓 외경 `boreOd×1.30`·길이 `boreOd×1.25`, 두꺼운 원통 + 단면 링 + 어두운 내경 + 암나사(PT) 링. ② `mount:'side'` 외벽 용접 — `normal`·`wallR`·`wallAxis` 저장, 바닥이 관 곡면 처짐만큼 파고들어 틈 0.0mm. ③ `wallWeldBead`·`weldRingGeo` — 원통 곡면 사딜 곡선을 따라 앉는 다단 용접 비드 3겹 + 열영향부 링 2겹. ④ `buildWallNipple` — 바깥 수나사 니쁠 + 용접 비드(`wallNippleLen`). ⑤ 끼워넣기 `🔩 외벽 용접` 그룹에 용접 소켓·니쁠만(유니온·인라인 장니플 제거) — 위치(mm)·분기 관경(15A~100A 기본 25A)·방향(위/앞/뒤/아래) 모달, 배관 미절단. ⑥ 바깥 나사 끝이 접속구(`end`) — 이어 그리기·3축 회전 공전·2D/P&ID/DXF/BOM/Fusion 연동. ⑦ 유니온 외경 수정(`unionDims`·`applyUnionSize`·`buildUnion`) — 소켓 끝단 반지름 = `boreOd/2` 1:1(150A Ø165.2·w 298mm). ⑧ `?v=147` · versionCode 60 · versionName 1.0.58. |
| **1.0.57** | **59** | 2026-12-21 | 9,735,039 B | **🎯 직선 맞춤 · 📏 가상 연장선** (웹 v146) — 사용자 제보(v145 사진 34821: 가로 배관 위 티 분기관을 위쪽 세로 배관과 일직선으로 맞추려는데 기존 🧲 맞춤은 60mm 안에서만 동작). ① **🎯 직선 맞춤** — 위치 이동 패널 `🎯 직선 맞춤` 버튼(`data-act="pickalign"`) → 대상 선택 모드(버튼 `.on` · `#pickBar` 안내 바 · 토스트 · 다시 누르기/ESC/빈 바닥 탭 취소) → 3D에서 다른 배관·부속을 탭하면 그 중심선·포트 축에 0.0mm 일직선. 어긋난 수평 축(X·Z) 하나만 이동(Y·얹힌 가로 배관 축 유지 — 세로축 상대는 얹힌 배관 축을 먼저 봄). `pushUndo('🎯 직선 맞춤')` · 완료 후 자동 해제 · 토스트 `🎯 …와 일직선 맞춤 · 0.0mm (X -500mm 이동)` + 되돌리기. ② **📏 가상 연장선** — 티 3포트·밸브·엘보·플랜지·노즐·배관 양 끝을 따라 ±6m(`GUIDE_HALF_LEN`) 반투명 점선(`LineDashedMaterial` · scene 직속 그룹) 상시 표시. 다른 배관 중심선·부속 포트와 5mm(`GUIDE_ALIGN_TOL`) 안 일직선이면 밝은 초록 `#4ade80`(기본 `#ffc247`) 강조. 선택 해제·2D·P&ID에서 숨김 · 보폭 이동·드래그·회전 중 실시간 갱신 · `captureView`/인쇄 제외. ③ 버전 `?v=146` · versionCode 59 · versionName 1.0.57. |
| **1.0.56** | **58** | 2026-12-20 | 9,713,479 B | **🔧 스팀트랩·MOV 밸브 · 니플/소켓 끼워넣기** (웹 v145) — 사용자 요청 "배관 중간에 끼워넣기에 니플이나 소켓도 있어야겠다" · "트랩도 추가해줘 … 사진같은 스타일 … 플렌지타입 나사타입이 있어" · "mov밸브도 추가 해줘" · "최대한 비슷하게 딱봐도 알수있게". ① **끼워넣기(`INSERT_GROUPS`) 확장** — 피팅에 `nipple`(니쁠 100mm) · `union`(유니온 206mm), 밸브에 `steam_trap` · `mov` 추가(trim·push 양쪽 접합면 틈 0.000m). ② **스팀트랩(`steam_trap`, `buildSteamTrap`)** — 삼양 YAF-14F/S 볼플로트식: 흑철 몸통 + 양단 KS 10K 플랜지(또는 나사·단조 소켓 보스) + 육각 볼트 6개 체결 덮개 + 뒤쪽 둥근 플로트 챔버 + 파란 명판. 면간거리 관경별 표(15A/20A 170 · 25A 200 · 32A 210 · 40A 270 · 50A 300 · 100A 406 · 600A 1500mm). 속성 `conn` 플랜지 ↔ 나사(단조). ③ **MOV 밸브(`mov`, `buildMovValve`)** — 스텐 글로브 바디(볼트 보닛 6 + 명판) + 파란 U자 요크·스템·커플링 + 파란 다이어프램 구동기(테두리 볼트·너트 링 10 + 돔) / `movStyle: motor`는 전동 액추에이터(기어박스·모터·단자함·핸드휠·상단 표시기). 면간거리 KS 10K 글로브 표(15A 108 · 40A 165 · 50A 203 · 100A 292 · 200A 495 · 600A 1295mm). 속성 구동 방식(다이어프램/전동) · 구동기 색(파랑 `#1f5fd0` / 적색 `#c0392b`) · 접합(플랜지/나사·단조). ④ 속성 패널·`normalizeState` 저장 복원·2D 평면(보우타이+챔버/구동기 원)·P&ID(`twod.js`·`dxf.js`)·BOM·DXF·Fusion(`build_steam_trap`·`build_mov_valve`)·`ai.js` 분석·`cmd.js` 별칭 연동. |
| **1.0.55** | **57** | 2026-12-20 | 9,683,219 B | **📐 2D·P&ID 치수 줌 연동 · 겹침 정리** (웹 v144) — ① `twod.js` 화면 렌더에서 배율 S(px/m) < `DIM_SCALE_ON`(30) 이면 선택 배관(`p.sel`) 치수만 남기고 일반 치수(`LAYERS.DIM` 선·화살촉·숫자, 접힘 `Z` 라벨) 숨김 · S≥30 에서도 치수선 화면 길이(`dimLen`×S) < `DIM_SPAN_MIN_PX`(58px) 인 짧은 치수는 더 확대해야 등장 — 긴 치수부터 차례로 ② 치수 숫자 무조건 그리기 예외 제거 — 선택 배관이 아니면 다른 글자·치수와 겹칠 때 생략, 일반 치수 숫자는 제자리만 ③ `dxf.js` `nextDimMeta`(`dimId`·`dimLen`) ④ 인쇄·`capture`(흰 배경·어두운 컷·썸네일)는 모든 치수 유지 |
| **1.0.54** | **56** | 2026-12-19 | 9,680,147 B | **⚡ 3D 드래그·확대 성능 최적화** (웹 v143) — ① `renderer.shadowMap.autoUpdate=false` + 씬 변경(`refreshScene`·`applyFocusView`)에서만 `markShadowDirty()` — 카메라 회전·줌 중 그림자 패스 0회 ② `raycastNearest`(정렬 없음) · `surfaceAhead(dir, quick)` 중심 1발 우선 · `anchorOrbitTarget` 스로틀(110ms/4cm) · `settleOrbitTarget` 도 최소 히트 ③ `tick3d` 는 카메라·내용이 바뀐 프레임에만 `updateCmdMarker`·`updateAxisLabelScale`·`updateDims`·`updateMemos` · `updateDims`/`updateMemos` 는 좌표가 같으면(0.5px) 겹침 재탐색·transform 쓰기 생략(모드·선택 변경은 `force` 즉시) ④ 조작 중 동적 해상도 — 드래그 8px 이상 움직일 때 `setPixelRatio` 1.5 → 멈추면 2 복원(톡 누르기는 그대로) ⑤ `camMoved` 프레임마다 `_activeUntil` 연장 — `damping 0.075` 관성 끝까지 감속 후 `sleep3d()` · OrbitControls `change` 는 1mm 이상 실제 이동에만 깨움(팬 후에도 정지 시 render 0) |
| **1.0.53** | **55** | 2026-12-19 | 9,667,859 B | **🫧 3D 말풍선 축소·자동 숨김 · 멀리서 확대 속도 · 🔋 On-Demand 3D 렌더링(정지 화면 배터리 절전)** (웹 v142) — ① 말풍선 `memoScaleAt` = `clamp(5/d, 0.22, 1.1)` 로 치수 라벨(최소 0.42)과 분리 — 배관과 함께 더 작아지고 거리 `>17m` 면 숨김 · 확대하면 다시 표시 ② `stepOrbit` 확대 상한 `0.6m` → `min(3.5, max(0.6, prev×0.25))` — 30m 휠 한 칸 0.6m → 2.5m · 코앞 정밀도 유지 ③ On-Demand 렌더 — `markDirty()` 로 깨고 `IDLE_GRACE_MS=400ms` 조용하면 `sleep3d()` 가 rAF 루프를 끔(정지 시 render·updateDims·updateMemos 0) · OrbitControls change·휠·포인터·UI·장면 수정·resize·모드 전환에서 즉시 재개 · captureView 는 직접 render |
| **1.0.52** | **54** | 2026-12-19 | 9,661,683 B | **🔓 숨김 개발자 모드(광고 면제) · A4 인쇄 복귀 강화 · 3D 치수 등각 500 라벨 · 2D/P&ID 우대각 상단 배너 여백 · 흰 배경 컷 상하 중앙 · 💾 저장 파일 이름 변경** (웹 v141) — ① `#appVer` 2.5초 안 5연속 탭 = 개발자 모드 토글(`localStorage easypipe_dev_ad_free_v1`) · `monetize.js hasAccess()` 광고 면제 · 토스트만 표시 ② `recoverAfterPrint` 호출 경로 다각화(afterprint · beforeprint · 반환 직후 · 폴링 · focus · visibilitychange · pointerdown/keydown · 120초) · Android `PrintDocumentAdapter.onFinish`/`onResume` → `recoverAfterPrint('native')` ③ 3D 치수 `전체` 등각에서 겹친 라벨 가까운 빈 자리로 비켜 `1,000`·`500` 모두 표시 ④ `twoD.usable()` 토스트 진입 중 opacity 필터 제거 + 상단 배너 자리 46px 상시 확보 ⑤ `twoD.capture()` 흰 배경 컷 도면 프레임 안 상하 가운데 정렬 ⑥ `askSaveName()` — JSON·Fusion(.py)·OBJ·DXF·DWG·PNG·컷 PNG·담은 컷 모두 저장 직전 파일 이름 모달(기본 이름 미리 채움·확장자 자동 보충·취소 시 저장 안 함)·컷 모두 저장 `#ppSaveAll`(`이름-1.png`…) |
| **1.0.51** | **53** | 2026-12-19 | 9,644,019 B | **📐 CAD 뷰 2D·P&ID 연동 · 컷 썸네일=PNG 원본 · DXF/A4 인쇄 복구 · 정면·측면 치수·펌프 호 · 🧲 맞춤 먼 거리 · #48293 장비 복제 겹침** (웹 v140) — ① `📐 CAD 뷰`가 2D·P&ID 5보기에도: 밝은 도면 바탕 `#f4f6f9`·어두운 선, 끄면 기존 2D 다크 · 2D 도구 바 `📐 CAD` 토글(3D 보기 바와 상태 공유) ② 컷 썸네일 = 저장 PNG 원본의 축소본 · PNG 하단 푸터 띠(구분선·축척기 안쪽) ③ `📤 DXF 내보내기` 안내 토스트 먼저·Blob→data URL 폴백·막힘 안내 창 · A4 인쇄 후 상태 복구(`recoverAfterPrint`) ④ 정면·측면 접힘 치수 `Z 500`·`X 1,000`(축 먼저·바닥선 띠 밖·점선 지시선) · 펼친 단면 기호 MASK 제거로 펌프 원 호 연속 · safe rect ⑤ `🧲 맞춤` 먼 거리 판정(500mm → "60mm 안에 …") ⑥ #48293 장비 복제 겹침 해결(회전 반영 바운딩+0.4m, 충돌 회피) |
| **1.0.50** | **52** | 2026-12-19 | 9,628,927 B | **📏 3D 치수 3단계 모드 · 📝 명령창 말풍선 · 도면 지시선 태그 말풍선** (웹 v139) — ① 3D 치수 모드 `selected`(기본)/`all`/`off` — `📏 치수` 버튼 순환(토스트) · `localStorage('smilePiping3D.dimsMode')` 기억(구버전 `dimsAll='off'` 존중) · 고른 배관만 라벨, 아무것도 안 고르면 0개(마지막 배관 폴백 제거) · 여러 개 선택 시 고른 배관 모두 · 손 그리기 중엔 방금 그린 배관 · 2D/P&ID 치수선 그대로 ② 명령창 `말풍선`/`메모`/`주석` — 고른 대상 있으면 `spec.memo`(여러 개면 모두), 없으면 커서 자리 `state.notes`; 내용까지 치면 바로, 키워드만 치면 모달(기존 memo 미리 채움) · undo · toast ③ 말풍선 디자인 3안(도면 지시선 태그) — 📝 이모지 제거 · 7px 빨간 기준점 + 45° 사선 지시선 + 직각 태그 박스(아래 2px 포인트 선) · 다크/CAD 색감 · backdrop blur ④ 원근 배율 `scale(clamp(5/d,0.42,1.1))` 로 치수 라벨·말풍선이 줌아웃 시 함께 작아짐(말풍선 origin 0 100% = 기준점) ⑤ 모바일 390×844 바텀시트 — `≡` 서랍 열면 속성 시트 닫힘 · 속성 열리면 서랍 닫힘(겹침 0) |
| 1.0.49 | 51 | 2026-12-19 | 9,617,959 B | **📐 CAD 보기 모드 & 플랜트 3D 부속 디테일** (웹 v138) — ① 상단 보기 바 `📐 CAD 뷰` 토글(`localStorage`): 밝은 도면 바탕 `#f4f6f9`·밝은 격자·모든 메시에 `EdgesGeometry`(32°) 외곽선·매트 균일 조명·치수 라벨/배지 흰 카드, 끄면 기존 다크 그대로 ② CAD 켜면 부속 디테일: 플랜지 볼트·너트 링(`InstancedMesh`, 100A 8·50A 4)·벨로우즈 타이로드 2~4개+너트·압력계 눈금판(캔버스 텍스처)+빨간 바늘+니들밸브 핸들·스트레이너 캡 볼트·게이트밸브 보닛 볼트 6·버터플라이 레버+볼트 4 ③ `H빔 파이프 랙`(`rack`) — H빔 기둥 2+가로대+U볼트 클램프 2조(관경 비례)·바닥 배치·2D/P&ID/DXF/Fusion |
| 1.0.48 | 50 | 2026-12-19 | 9,592,535 B | **2D 치수·패널·펌프 호·맞춤 안내 + 집중 보기 큰 장비 유지** (웹 v137) — ① 실사용 예시 도면 경로 일관화(2D·P&ID에서 불러오기 → 항상 3D 명령 경로 · 1,000/500 직각) ② 접힘 치수 = 치수선 막대(화살촉·틱·지시선) ③ 짧은 구간 `offMin 0.27` 제거 → 치수선 0.15m ④ P&ID 치수 끝점 엘보 중심 ⑤ 2D 맞춤 safe rect(서랍·속성·인쇄 패널·twoPad·모바일 바텀시트) ⑥ 단면 기호 MASK 1.05r → 펌프 원 호 안 끊김 ⑦ 🧲 맞춤 이미 맞은 상태 안내 구분 ⑧ 👁️ 이 배관만 보기에서 큰 장비(펌프·탱크·열교환기 등) 유지 |
| **1.0.32** | **34** | 2026-12-16 | 9,375,755 B | **👁️ 배관 집중 보기(부분 수정)** (웹 v121) — [👁️ 이 배관만 보기] 이어진 한 가닥만 격리 · [🔍 주변만 보기] ±2칸·배너 [−1칸][+1칸] · [☑️ 여러 개 선택]→[👁️ 고른 것만 보기] · 긴 다단 배관 구간 단위 부분 숨김 · 숨긴 것은 레이캐스트/터치 픽 제외 · 새 배관·부속 자동 표시 · [전체 보기] 복귀 |
| **1.0.31** | **33** | 2026-12-16 | 9,351,687 B | **광고 전용(구독 제외)** — 광고 제거 월정액(`easypipe_ad_free_monthly`)·Google Play Billing 라이브러리·`com.android.vending.BILLING` 권한·구독 UI/복원 제거, AdMob 보상형 광고(30분 무료)만 유지. 웹 v120(`js/monetize.js` 광고 보상 게이트만) · `privacy.html` 결제 조항 삭제 |
| **1.0.26** | **27** | 2026-12-14 | 9,604,687 B | ① **카메라 확대가 1.2m에서 막히던 문제** — 최소 거리 0.08m(80mm) ② **회전 중심을 물체 표면에 앉힘** — 앞이 트였으면 시선 방향으로 계속 파고들고, 배관을 뚫기 직전에 표면으로 당김 ③ **화면 이동(Pan) 속도 보정** — 0.5m 이하에서 최대 2배(8cm에서 손가락 120px→화면 99px) ④ **톡·투톡 중심 맞춤** ⑤ **`🔗 잇기` 원점(0,0) 튐** — 음수 좌표 경로가 원점 축 삼각대까지 날아가던 버그, 불필요한 꺾임 제거(L·U자) (웹 v115) |
| **1.0.25** | **26** | 2026-12-14 | 9,589,807 B | ① **광고·구독** — 인쇄·내보내기·공유에 AdMob 보상형 광고(30분 무료) 또는 광고 제거 월정액(월 4,900원, Play Billing `easypipe_ad_free_monthly`) 게이트. APK가 5.8MB→9.5MB로 늘어난 것은 광고·결제 SDK 때문 ② **레듀샤 2차 관경 연동**(출구 밸브·배관까지 함께) ③ **엘보 각도 직접 입력·±5°/±1° 미세 회전·🎯 자동 조준**(임의 각도 곡관) ④ **`🔗 잇기` 정석 경로·엘보 자동 삽입·미리보기/다른 길** ⑤ **티 `분기구로 붙이기`** ⑥ **`연결된 것 모두` 10mm 정밀화** ⑦ **배관 색상 구분** ⑧ **메모(부속 메모·독립 말풍선)** (웹 v114) |
| **1.0.24** | **25** | 2026-12-10 | 3D 접합부 3건 — ① 용접형 부속(엘보·티·레듀샤·캡) 끝면 안쪽 경계선 띠 + 배관·부속 원통 28각 통일(접합부 톱니 제거) ② 인라인 부속 조이스틱 방향 반영·막힌 접합면 건너뛰기(레듀샤가 배관 속으로 박히던 문제) ③ `🔗 연결된 것 모두` 정밀 판정(스쳐 지나가는 별개 계통 제외) (웹 v113) |
| **1.0.23** | **24** | 2026-12-10 | 5,804,203 B | 2D **45° 엘보 벽선 X자 꼬임·수염** 수정 — 점별 단위 법선 오프셋(miter 4×rw 확대 제거) · 내접/역행/자기교차 시 miter 1점 · 접합면 벽점을 호 접선·유로 축에 맞춤 · 배관이 엘보를 관통하던 `trimPipeEndsToFaces` 수정(축 방향 최근접 면 하나) (웹 v112) |
| **1.0.22** | **23** | 2026-12-09 | 5,798,083 B | P&ID 레듀샤 방향(큰 관→작은 관)·엘보 교차 꼭짓점 1점·수직관 직선성(axial) · 2D 좌·우대각 엘보 호(3D 호 투영·45° 포함) (웹 v111) |
| **1.0.21** | **22** | 2026-12-09 | 5,785,611 B | ① 엘보 자동 붙이기가 중간 부속(레듀샤·니쁠·플랜지·밸브)을 밟고 넘어가던 버그(150A+150×100 레듀샤+↑500에서 레듀샤가 사라지고 Z-파이팅) ② P&ID 기호를 블로그 「배관·P&ID 기호 표」대로(레듀샤 동심 삼각형·게이트 ▷|◁·볼 ▷○◁·체크 ▷◀·버터플라이 |●|·플랜지 ||·캡 ⊐·계기 ○+PI/TI/FI) ③ 긴 배관 끝점을 탭해도 카메라가 배관 가운데로 튀지 않음 ④ 엘보 끝면에 붙인 레듀샤·밸브가 그 면의 방향으로 앉음 ⑤ ✂ 직관 절단 길이 직접 수정(물린 쪽 고정·안 물린 쪽으로) ⑥ 카메라 near 0.1→0.01(엘보 코앞 클리핑) ⑦ 2D·P&ID 엘보 이음(직관 관통·호 어긋남) ⑧ 대각 뷰 치수 숫자 누락 ⑨ 일직선 배관 총 기장 치수 1개 (웹 v110) |
| **1.0.20** | **21** | 2026-12-08 | 5,753,423 B | 2D 평면 티·엘보·밸브를 배관 이중선으로 — 티 본관·분기지관 끊김 0(수직 분기는 라이저 원), 엘보 호 중심을 접합면 교점으로(중심선과 일치), 밸브·레듀샤·플랜지 틈 메우기 + 배관 끝 틈 12cm 자동 연결 (웹 v108) |
| 1.0.19 | 20 | 2026-12-08 | 5,743,611 B | 2D 평면·P&ID 장비 자세를 3D와 같은 `equipBasis` 로 — 좌·우 회전(yaw)·dir·roll 반영(3D는 가로, P&ID는 세로로 그려지던 버그) · 대각 보기 펌프 부품 자리 (웹 v107) |
| **1.0.18** | **19** | 2026-12-08 | 5,741,263 B | P&ID 배관 잇기(접합면·노즐 0mm) · 펌프 방향 = 2D 평면/3D · 바깥 길이 치수 복원 · P&ID에서도 보기 5종+방향키 (웹 v106) |
| **1.0.17** | **18** | 2026-12-08 | 5,733,995 B | P&ID를 2D 평면과 같은 자리의 단선+기호로 전면 재작성(글자·화살표 0, 엘보·티 이음, P&ID 좌표·DXF도 평면 기준) (웹 v105) |
| 1.0.16 | 17 | 2026-12-08 | 5,752,487 B | 2D 평면 사각 탱크·펌프 방향·엘보 이음 · 글자 최소화 · P&ID 재배치 · 좌대각/우대각 · 2줄 슬림 바 (웹 v104) |
| 1.0.15 | 16 | 2026-12-08 | 5,737,147 B | CAD 스타일 치수 · 2D 평면/정면/측면 · P&ID 흐름 전개 (웹 v103) |
| **1.0.14** | **15** | 2026-12-08 | 5,707,975 B | 2D·P&ID 겹침 수정(자동 이름 생략·회전 글자 OBB·레인 배치) + **DWG↔DXF 변환 서버 연결**(LibreDWG·HTTPS) (웹 v102) |
| **1.0.13** | **14** | 2026-12-08 | 5683205 B | 2D 평면·P&ID 모드 + DXF 자체 입출력, 인쇄 표제란, DWG 안내 (웹 v101) |
| 1.0.12 | 13 | 2026-12-06 | 5,564,148 B | 니쁠·레듀샤·유니온 접속구 — 니쁠 위 티·엘보·밸브를 회전해도 캡으로 내려앉지 않음(0mm), 니쁠 몸통 탭 = 설정창 (웹 v100) |
| 1.0.11 | 12 | 2026-12-06 | 5,561,352 B | 엔드캡 표준 규격·실물 형상, 단조 티 T자·돌출 0, 티 몸통 탭 = 설정창 (웹 v99) |
| 1.0.10 | 11 | 2026-12-05 | 5,549,900 B | 입형 다단 부스터 펌프, `150a 1000` 방향, 빈 시작점 엘보, 티 기본 일반 용접, 계기 외벽 공전 (웹 v98) |
| 1.0.9 | 10 | 2026-12-03 | 5,532,000 B | 플렉시블 조인트 기본형·표준 면간거리 (웹 v97) |
| 1.0.8 | 9 | 2026-12-01 | 5,525,568 B | 니쁠(장니플) 100mm·양/편나사, 온도계 다이얼 밀착 (웹 v96) — **플레이스토어 제출본** |
| 1.0.7 | 8 | 2026-12-01 | 5,512,624 B | 계기 축소·헤드 회전, 단조밸브, 안전밸브 토출 (웹 v95) |
| 1.0.6 | 7 | 2026-12-01 | 5,494,656 B | 45° 조이스틱, 엘보 커서, 소켓→단조, 압력계/온도계 분리 (웹 v94) |

## 플레이스토어 상태 (2026-12-14 기준)

- `SMILEENG` 조직 계정(`bks1029@gmail.com`), 앱 ID `4974919374632976076`,
  주소 `https://play.google.com/store/apps/details?id=com.smile.easypipe`.
- 2026-12-02 **v1.0.8(versionCode 9)을 프로덕션 178개국 전체 출시로 제출** → 승인·공개(첫 출시본).
- 2026-12-14 **v1.0.24(versionCode 25)를 프로덕션 전체 출시(100%)·전체 국가(178개)로 제출**했다(`검토를 위해 변경사항 전송` → 빠른 검사 통과 → `검토 중`, 프로덕션 트랙 표시 `활성 · 출시 버전 25 (1.0.24) 검토 중`).
  - 업로드 파일 `downloads/easypipe-v1.0.24.aab`(3,715,984 B), 출시명 `25 (1.0.24)`, 신규 설치 3.51MB.
  - 릴리스 노트(ko-KR): 2D 도면 모드·P&ID 자동 변환·DWG↔DXF·용접 접합부 경계선·레듀샤 방향·직관 절단 길이 입력·`연결된 것 모두` 이동·45° 엘보/대각 치수·카메라 근접 클리핑.
  - 경고 1건(난독화 해제 파일 없음) — 제출을 막지 않음.
- 수익화(2026-12-02 확정 → 2026-12-14 구현): AdMob 보상형 광고 보고 무료 인쇄·내보내기·공유 +
  광고 제거 월정액(월 4,900원, Google Play Billing `easypipe_ad_free_monthly`). v1.0.25에 코드·광고 단위·`광고 포함: 예`까지 넣었다.
- 2026-12-16 **Play 결제(수익 창출) 설정 — 완료**:
  - 결제 프로필 `스마일산업`(`8797-2604-1177`) 연결됨(메인 세션에서 완료). 결제 수단 추가·15% 수수료 프로그램은 하지 않음.
  - 구독 상품 **`easypipe_ad_free_monthly` · 「이지배관 광고 제거 월정액」** 생성, 혜택 `인쇄·내보내기·공유 광고 없이 이용`.
  - 기본 요금제 **`monthly`** — 매월 자동 갱신 · 대한민국 **KRW 4,900** (다른 174개 국가/지역 자동 환율 환산, 총 175개) · **활성**.
  - 앱 콘텐츠 11개 선언 모두 조치됨(광고 ID·광고 = `검토를 위해 전송 준비 완료`).
- 2026-12-16 **v1.0.30을 versionCode 32로 재빌드해 프로덕션 트랙에 임시 저장**:
  - Play 콘솔 검증 오류 `Play 결제 라이브러리 7.1.1 → 8.0.0 이상 필요` 때문에 `com.android.billingclient:billing`을 **8.3.0**으로 올리고,
    `MainActivity.kt`의 `queryProductDetailsAsync` 콜백만 `queryResult.productDetailsList`(Billing 8 `QueryProductDetailsResult`)로 수정. 웹 v119는 그대로.
  - 31은 앞서 실패한 번들이라 Play 번들 라이브러리에 남아 재사용 불가 → **versionCode 32 · versionName 1.0.30** (`32 (1.0.30)`).
  - 빌드 `downloads/easypipe-v1.0.30.aab` 7,315,516 B · `downloads/easypipe-v1.0.30.apk` 9,646,447 B (MD5 `2436175101736b382990c5d63a1d7b11`, 서명 인증서 SHA-256 동일).
  - 버전 검토: 오류 0 · 경고 2(신규 설치 크기 6.94MB ← 3.43MB = AdMob·Billing 라이브러리, 가독화 파일 없음). 저장 완료 → 게시 개요에 `32 (1.0.30) 전체 출시 시작` + `광고 선언 업데이트` 2건 대기.
  - **남은 차단 1개**: `계정 세부정보 업데이트` — 대한민국 개발자 추가 정보 3칸(사업자 등록 번호 `168-35-00818` · 전자상거래 라이선스 번호=통신판매업 신고번호 · 발급 기관)이 비어 있어 `검토를 위해 변경사항 전송`이 막혀 있다. 번호·기관이 확인되면 채워 저장하고 2건을 전송한다.

- 2026-12-16 **v1.0.31(versionCode 33) 광고 전용(구독 제외) — 프로덕션 저장, 심사 제출은 계정 차단으로 보류**:
  - 사용자 결정("통신판매업 나중에 할래 우선 광고넣자"): 구독 상품 비활성화 → 광고(AdMob 보상형)만 남긴 빌드.
  - Play Console 수익 창출 → 정기 결제: `easypipe_ad_free_monthly` 기본 요금제 `monthly` **비활성** (요금제 페이지 "비활성 · monthly", 구독 목록 "앱에 아직 구독이 없습니다.").
  - 프로덕션 트랙: `33 (1.0.31)` 업로드·출시 노트(ko-KR, 구독·월정액 언급 없음)·검증 오류 0·경고 1(가독화 파일 없음)·저장. 기존 `32 (1.0.30)`은 "다른 버전으로 대체됨". 상태 `아직 검토를 위해 전송되지 않음`.
  - 빌드 `downloads/easypipe-v1.0.31.aab` 7,021,025 B · `.apk` 9,351,687 B (MD5 `8fd8286081512a374a00b838498b74ad`, v2 서명 SHA-256 `89519bca…0f86`, versionCode 33/1.0.31, `BILLING` 권한·billingclient 클래스 없음, RewardedAd·AdMob ID 유지).
  - **차단 유지**: 게시 개요 `문제 1개 보기` → `계정 세부정보 업데이트 — 대한민국에 거주하는 모든 개발자는 대한민국 법 준수를 위해 Google Play에 추가 정보를 제공해야 합니다`(계정 세부정보 → 한국 개발자의 경우 추가 정보 필요: 사업자 등록 번호·전자상거래 라이선스 번호·전자상거래 라이선스 대행사 3칸 공백·저장 비활성). 구독 비활성화와 BILLING 없는 AAB로도 풀리지 않음 → `검토를 위해 변경사항 2개 제출` 비활성.
  - 결제 프로필: Play Console에 연결 해제 메뉴 없음. Google 결제 센터(`payments.google.com`)의 결제 프로필 `스마일산업`(`8797-2604-1177`)은 "결제 프로필 삭제"만 있고 본인 인증이 필요함 — 계정을 망가뜨릴 수 있어 실행하지 않음. Google 고객센터상 이 3칸은 "유료 앱이나 인앱 구매가 포함된 앱을 배포하는 대한민국 업체" 요건이며, 커뮤니티에서는 광고 수익도 상업 활동으로 보아 요구된다는 답변이 있음 — AdMob 광고만 있어도 또는 이미 연결된 판매자/결제 프로필 때문에 요구되는 것으로 보이나, 구독 없는 광고 전용 앱에서 차단이 해소되는지는 미확인.
  - 스크린샷: `../browser/easypipe-v1031-vc33-review-2026-12-16-2026-12-16-181420.png`(버전 검토), `../browser/easypipe-publishing-blocked-v1031-2026-12-16-2026-12-16-181509.png`(차단 문제), `../browser/easypipe-account-details-kr-fields-2026-12-16-2026-12-16-181744.png`(3칸 공백), `../browser/easypipe-baseplan-monthly-inactive-2026-12-16-2026-12-16-181910.png`(요금제 비활성), `../browser/easypipe-payments-profile-smileindustry-2026-12-16-2026-12-16-181830.png`(결제 프로필).

## 검증 스크립트

| 스크립트 | 내용 |
| --- | --- |
| `../tools/verify-v157.py` | **65/65 PASS**(파일 21 + 실브라우저 44) — 웹 v157: 390×844 모바일 상단 바 넘침 0 · ☰ 서랍 맨 위 `🧮 오프셋 계산기` → 하단 시트(폭 390·아래 끝 844·가로 넘침 0) · 기본 45° 탭·100A·LR·20구경 · 45° 세로 600 → 중심 848.5·엘보 63.5·절단 721.5(현장 722) · 갭 2 → 717.5 · 가로 800+세로 600 → 남는 직관 200.0 · 200A R 304.8·테이크오프 127.0 · SR 1.0D 전환 · 각도 800×600 → 빗변 1000.0·36.9°(약 37°)·엘보 50.8(37° 기준 51.0)·절단 898.4 · 클립보드 복사·`✓ 복사됨` · 80×80·50mm 절단≤0 경고·빨간 도해 · 0/음수/빈칸/갭 음수 안내 · ✕·배경·ESC·뒤로가기 닫기 & 3D 장면·선택·카메라 불변 · SVG 글자 잘림 0 · 예시 도면 회귀 · 1280 데스크톱 상단 버튼·가운데 모달 · 1024 사이드바 버튼 · 콘솔 0 · 프리뷰 `preview-v157-calc45.png`·`preview-v157-angle.png`·`preview-v157-desktop.png`·`preview-v157-drawer.png` |
| `../tools/verify-v157-live.py` | **20/20 PASS** — 라이브(GitHub Pages, `686710b`) 확인 — #appVer v157 · ?v=157 13곳/구버전 0 · offset-calc.js?v=157 · 모바일 ☰→계산기 하단 시트 → 45° 600 → 721.5 · 800×600 → 남는 직관 200.0 · 각도 800×600 → 898.4 · 클립보드 복사 · 80×80 경고 · ESC · 데스크톱 1280 상단 버튼·모달 · version.json 1.0.68/70/v157 · download.html v1.0.68 · APK/AAB/easypipe.apk 200 · 콘솔 0 |
| `../tools/verify-v152.py` | **44/44 PASS**(파일 21 + 실브라우저 23) — 웹 v152: v150·v151 롤백(v149 직교 스냅 복원) — 390×844 실브라우저 · 내 시점 기준 카메라 15°·25° 틀어짐(방위 15/25/105/115°)에서 플랜지·배관 끝 `50a 오른 100` → 가장 가까운 90° X·Z 축으로 스냅(곧게 0.100m·화면 오른쪽과 15°·25° 차이) · 불필요한 작은 엘보 0 · 시작점 0.000m · `45도 위 500`·45° 수평 대각선·`오프셋 500` → 45° 엘보 1개·양끝 0.000m · `앞 500`·조이스틱 → 90° 엘보 1개·양끝 0.000m · 프리뷰(`preview-v152-rollback-ortho.png`) · 예시 도면 · 콘솔 0 |
| `../tools/verify-v152-live.py` | **19/19 PASS** — 웹 v152 라이브(GitHub Pages) 확인 — #appVer v152 · ?v=152 12곳↑/구버전 0 · viewBasis 스냅·cornerJoin v149 복원·v150/151 코드 0 · 25°·15° 틀어진 시점 `50a 오른 100` → +X 스냅·엘보 0 · 45° 경사·45° 수평 대각선 → 45° 엘보 1개 · `앞 500` → 90° 엘보 1개 · v149 🎯·🔗 회귀 · 예시 도면 · version.json/download.html/APK/AAB 200 |
| `../tools/verify-v153.py` | **47/47 PASS**(실브라우저) + 파일 검사 — 웹 v153: 390×844 실브라우저 · 수직 체크밸브(양쪽 물림) 좌·우 45° 제자리 회전·접합면 0.000m·pitch/가로 yaw 막힘 안내 · 복제 화면 오른쪽·같은 반경 우회·크기 비례 간격(밸브 0.159·펌프 0.387·탱크 0.400) · 맞춤 3종 0.0mm·ΔY/ΔZ 토스트·초록 가이드 `#4ade80`·Undo·취소 · 50mm 한계 토스트(clamp 20mm만 이동·blocked) · 80A 배관 끝↔TE-122 티 분기 직선 [A,B] 1순위(충돌 0·엘보 0·확정) + 가로막히면 직선 후보 유지·우회 1순위 · 티↔엘보 0.000m·엘보 단면 28각·짧은 다리 엘보 생략 · 프리뷰 `preview-v153-align-rotate.png`·`preview-v153-tee-elbow.png` · 콘솔 0 |
| `../tools/verify-v153-live.py` | **14/14 PASS** — 웹 v153 라이브(GitHub Pages, `c161e05`) — #appVer v153 · ?v=153 12곳/구버전 0 · v153 표식 · 수직 체크밸브 우 45°(yaw 45·접합면 0.000m) · 맞춤 3종 → 전체 일직선(y 1.2·z 0·ΔY +200mm·ΔZ −300mm·초록 `#4ade80`) · 80A 배관 끝↔TE-122 티 분기 직선 [A,B] 1순위(0엘보·충돌 0) · 티↔엘보 0.000m·단면 28각 · 예시 도면 · 콘솔 0 · version.json 1.0.64/66/v153 · download.html v1.0.64 · APK/AAB/easypipe.apk 200 |
| `../tools/verify-v154.py` | **38/38 PASS**(파일 15 + 실브라우저 23) — 웹 v154: 390×844 실브라우저 · `linkObstacles`·`routeCollision` 상자 여유 패딩 0.002m(배관·장비 · 종전 0.05) · 근접 3배관(표면 여유 20/25/30mm · 50mm 마진 안쪽) → 충돌 0 · 직선 [A,B] 0엘보 1순위 · `피함`·`우회` 표시 없음 · 확정 0.000m · PL-160 실제 관통 → 우회로(4엘보) 1순위 · `↪ PL-160 가로막는 배관 피함` + 토스트 `🚧 … 걸려 우회 — 직선은 🔀 다른 길` · 🔀 1회 직선 후보(idx 1) 선택·`⚠ 장애물 1곳 겹침` · 한 바퀴 순환 · 프리뷰 `preview-v154-near-straight.png`·`preview-v154-real-detour.png` · 예시 도면 · 콘솔 0 |
| `../tools/verify-v154-live.py` | **15/15 PASS** — 웹 v154 라이브(GitHub Pages, `f33f4ed`) — #appVer v154 · ?v=154 12곳/구버전 0 · `margin = 0.002` ×2 · `res.avoidOf`·`피함`·직선 2번째·최단 유지 · 상자 패딩 0.002m · 근접 통과 → 직선 1순위 충돌 0 · PL-160 관통 → 우회 + `↪ PL-160 가로막는 배관 피함` + 토스트 · 🔀 1회 직선 후보 · 예시 도면 · 콘솔 0 · version.json 1.0.65/67/v154 · download.html v1.0.65 · APK/AAB/easypipe.apk 200 |
| `../tools/verify-v156.py` | **39/39 PASS**(파일 16 + 실브라우저 23 · 실제 터치 CDP) — 웹 v156: 390×844 · 먼 배관(원점에서 -20m, 허공 중심 21.2m)에서 탭 없이 두 손가락 핀치 → 둘째 손가락에 중심이 밸브 표면으로(0.101m) 150ms 보간 · 카메라 고정 · 시선 회전 7.9° · 핀치 18걸음에 카메라→밸브 19.1m → 1.3m(막힘 0) · 핀치 직후 늦게 떨어진 손가락 바닥 탭 차단(`새 시작점으로` 0) · 300ms 해제 후 정상 탭 · 300ms 안 한 손가락 탭 무시 · 두 손가락 팬 · 노즐 탭 뒤 핀치 확대 정상 · 프리뷰 `preview-v156-pinch.png`·`preview-v156-pinch-mid.png` · 콘솔 0 |
| `../tools/verify-v156-live.py` | **13/13 PASS** — 라이브(GitHub Pages, `ac16f39`) 확인 — #appVer v156 · ?v=156 12곳/구버전 0 · v156 표식(pinchPivotTarget·multiTouchTapBlocked·pinchGuardActive) · 라이브 핀치 시작 → 밸브 0.101m · 시선 7.9° · 핀치 18걸음 → 1.34m · 오탭 0 · 핀치 직후 탭 무시·340ms 뒤 정상 · version.json 1.0.67/69/v156 · download.html v1.0.67 · APK/AAB/easypipe.apk 200 |
| `../tools/verify-v155.py` | **39/39 PASS**(파일 15 + 실브라우저 24) — 웹 v155: 390×844 실브라우저 · 재현(수평 흑관 위 티 분기관 ↔ EL-192 90° 엘보 입구 −X 가로 포트): `↔️ 좌우 맞춤` → 티 X −0.400 → 0.436(ΔX +836mm) · Y·Z 유지 · 중심=입구 수직선상 0.0mm · 토스트 `ΔX +836mm` · Undo → 이미 맞음 `좌우(X)·앞뒤(Z) 맞음` · 얹힌 배관 축만 맞고 Z +60mm 차이 → 안 움직임 + `얹힌 배관(X축) 위라 그 축으로만 이동합니다` · 배관 중심선 대상 ΔZ −300mm 유지 · 얹힌 배관 없는 밸브 X·Z 둘 다 · 높이 맞춤·전체 일직선 회귀 · 프리뷰 `preview-v155-align-xz.png` · 예시 도면 · 콘솔 0 |
| `../tools/verify-v155-live.py` | **16/16 PASS** — 웹 v155 라이브(GitHub Pages, `91a10ad`) — #appVer v155 · ?v=155 12곳/구버전 0 · v155 표식(`xzBlocked`·`anchorX`) · 티 분기관 ↔ EL-192 엘보 입구 `↔️ 좌우 맞춤` → ΔX +836mm · 0.0mm · 이미 맞음 `좌우(X)·앞뒤(Z)` 안내 · 배관 중심선 ΔZ −300mm · 예시 도면 · 콘솔 0 · version.json 1.0.66/68/v155 · download.html v1.0.66 · APK/AAB/easypipe.apk 200 |
| `../tools/verify-v147.py` | 웹 v147: 외벽 용접 소켓·니쁠·유니온 1:1 — 390×844 실브라우저 · 끼워넣기 목록(union 없음) · 꽂기 모달(위치·분기 관경·방향) · 미절단·외벽 0.0mm·용접 비드 3겹/HAZ 2겹·암나사 7줄 · 소켓 끝에서 25A 배관 이어그리기 · 외벽 니쁠 공전 45°·되돌리기 · 150A 유니온 endR 0.0826 · 2D/P&ID/DXF/BOM · v146 회귀 · 프리뷰 |
| `../tools/verify-v147-live.py` | 웹 v147 라이브(GitHub Pages) 확인 — #appVer v147 · 끼워넣기 목록(union 없음) · 용접 소켓(y=0.883·미절단·비드 3/HAZ 2·접속구) · 외벽 니쁠(공전 45°·undo) · 유니온 150A endR 0.0826 · 예시 도면 · version.json/download.html/APK/AAB 200 (18항목) |
| `../tools/verify-v150.py` | **46/46 PASS**(파일 19 + 실브라우저 27) — 웹 v150: 내 시점 기준 진짜 화면 방향 그리기 — 390×844 실브라우저 · 등각 시점 `50a 오른 500` = 카메라 실제 screenRight(dot ≥ 0.999·0.50m) · `앞 500` = screenFwd + 90° 엘보 1개·양끝 0.0mm · `도면 축 기준` = +X/+Z · 안내 문구 · 영상 34854 재현(45° 엘보 끝 → 90° 엘보 1개·0.0mm) · 방위 20° 임의 각도(≈70°) 회전 엘보·0.0mm · 조이스틱 tapDir/padDraw · v149 엘보 조준·직선 🔗 연결 회귀 · 사각 경로 프리뷰(`preview-v150-screen-dir.png`) · 예시 도면 · 콘솔 0 |
| `../tools/verify-v150-live.py` | **18/18 PASS** — 웹 v150 라이브(GitHub Pages) 확인 — #appVer v150 · ?v=150 · viewVectors/dirToWorldVec/bendDeg 코드 · 등각 `50a 오른 500`→screenRight · `앞 500`→screenFwd+90° 엘보 0.0mm · `도면 축 기준` +X · 예시 도면 · version.json/download.html/APK/AAB 200 |
| `../tools/verify-v151.py` | **37/37 PASS**(파일 17 + 실브라우저 20) — 웹 v151: 미세 각도 배관 명령 시 불필요한 엘보 차단 — 390×844 실브라우저 · 90° 엘보 출구 + 카메라 10°·18° 어긋 `50a 오른 100` → 엘보 추가 0 · 배관 1개 0.100m · 화면 실제 오른쪽(dot ≥ 0.999) · 시작점 0.000m · 연속 2회도 엘보 0 · 직관 끝 15° 어긋 `오른 500` → 엘보 0 · 0.500m · 큰 꺾임 90°·70°(bend 70)·45°(elbow45) 엘보 1개씩 0.000m · v150 핵심 회귀(등각 오른/앞 500 · 45° 엘보 대각선 출구 재현) · 프리뷰(`preview-v151-no-extra-elbow.png`) · 예시 도면 · 콘솔 0 |
| `../tools/verify-v151-live.py` | **21/21 PASS** — 웹 v151 라이브(GitHub Pages) 확인 — #appVer v151 · ?v=151 · `bend < 25` 코드 · 엘보 출구 10° 어긋 `50a 오른 100` → 엘보 0 · 직관 0.100m · 큰 꺾임 70° 엘보 1개 · version.json/download.html/APK/AAB 200 |
| `../tools/verify-v149.py` | **25/25 PASS**(브라우저) + 파일 검사 — 웹 v149: 엘보 자동조준 제거 · 🎯 이쪽 보게 돌리기(엘보) · 직선 🔗 연결 1순위. 390×844 실브라우저 · 90° 엘보 속성창에 `data-act="aim"`·'자동 조준' 0 · `🎯 이쪽 보게 돌리기` 노출 · 수직 50A 배관 위 90° 엘보 → 대각선 티 분기(30cm 아래) 톡 → 꺾임 90° 그대로 · 입구 접합면 0.000m · 출구 수평 투영 내적 ≥ 0.999 · Undo 1회 복원 · 🔗 연결 1순위 [A, B] 직선(점 2개·엘보 0개·straight, cos 0.9693 완화 조건) → 확정 새 배관 1개·엘보 추가 0·양끝 0.0mm · 45° 엘보(elbow45) 조준 45° 그대로 · 티·외벽 소켓 회귀 · 예시 도면 · 콘솔 0 · `preview-v149-elbow-aim.png` |
| `../tools/verify-v149-live.py` | **15/15 PASS** 웹 v149 라이브(GitHub Pages) 확인 — #appVer v149 · ?v=149 · turnElbowTo/straight 코드 · 엘보 조준(90° 유지·0.0mm·내적 ≥ 0.999) · 직선 🔗 연결(0엘보 0.0mm) · 티 aim 회귀 · version.json/download.html/APK/AAB 200 |
| `../tools/verify-v148.py` | **46/46 PASS** 웹 v148: 🎯 이쪽 보게 돌리기·대각선 🔗 연결·➡️ 늘리기 길이 수정·속성창 스크롤 고정 — 390×844 실브라우저 · 대각 30° 티 roll 90(분기→엘보 내적 0.99998)·undo · 외벽 소켓 공전([0,0,1]·0.0826)·undo · 대각 직선 0엘보 연결 0.0mm · 65° 회전 엘보 연결 0.0mm · 200mm+210mm 티 push 성공·trim 거절·undo·1000mm trim 회귀 · propBody 스크롤 후 ←·→ 5회 클릭 Δ0px · v147 소켓·v146 직선 맞춤/가상 연장선·예시 도면 회귀 · 콘솔 0 · 프리뷰 2장 |
| `../tools/verify-v148-live.py` | **16/16 PASS** 웹 v148 라이브(GitHub Pages) 확인 — #appVer v148 · ?v=148 · pickaim/대각 후보/keepScroll 코드 · 티 aim(roll 90) · 대각 연결 · 200mm push · 스크롤 · 예시 도면 · version.json/download.html/APK/AAB 200 |
| `../tools/verify-v146.py` | 웹 v146: 🎯 직선 맞춤·📏 가상 연장선 — 390×844 모바일 실브라우저 · 사진 시나리오(티 X 0.000m·Y/Z 유지)·가상선 ±6m/초록 강조·되돌리기·보폭/드래그 실시간·배관↔배관·부속↔부속·2D/P&ID/v145 회귀·프리뷰(41항목) |
| `../tools/verify-v145.py` | 웹 v145: 니쁠·유니온·스팀트랩·MOV 밸브 — 끼워넣기 chips·trim/push 접합면 틈 0.000m·플랜지/나사(단조)·다이어프램/전동·구동기 색·관경별 표준 치수·2D/P&ID 기호·DXF·BOM·프리뷰(36항목) |
| `../tools/verify-v109-cam.py` | 웹 v110: 6m 배관 끝점 탭 — 카메라가 배관 가운데로 가지 않음 · 이미 보이면 이동 0px · 시트 위로 올림 (10항목) |
| `../tools/verify-v109-elbow.py` | 웹 v110: 엘보 아래·위 출구에 레듀샤·볼밸브·티·니쁠 방향(12항목) |
| `../tools/verify-v109-cut.py` | 웹 v110: 직관 절단 길이 직접 수정 — 물린 쪽 고정·안 물린 쪽으로(10항목) |
| `../tools/verify-v109-2d-elbow.py` | 웹 v110: 2D·P&ID 엘보 이음 — 접합면에 붙고 코너 관통 없음(7항목) |
| `../tools/verify-v109-diag.py` | 웹 v110: 모든 뷰에서 치수선마다 숫자가 있다(11항목) |
| `../tools/verify-v109-dim-merge.py` | 웹 v110: 일직선 배관 총 기장 1개 · 부속/꺾임/관경 다르면 구간별(7항목) |
| `../tools/verify-v109.py` | 웹 v110: 엘보가 중간 부속을 밟지 않음(재현·니쁠·플랜지·밸브·유니온) · P&ID 표준 기호(레듀샤 삼각형·밸브·플랜지/캡·PI/TI/FI) · 2D 평면 회귀 (28항목, 장면 `_scene-pid-sym.js`) · `smoke-v109.py` 큰 장면 5보기·DXF |
| `../tools/verify-v108.py` | 웹 v108: 2D 평면 티·엘보·인라인 부속 이중선 — 접합면 벽 끝 일치·심볼 틈 메움·배관 끝 틈 12cm (4항목, 장면 `_scene-2d-fit.js`) |
| `../tools/verify-v106-pid.py` | 웹 v106: P&ID 끊김 0 · 펌프 방향=2D/3D · 바깥 치수 · 보기 5종 · 하단 바/방향키 (15항목) |
| `../tools/verify-v105-pid.py` | 웹 v105: P&ID 단선+기호 자리 일치 · 엘보·티 이음 · DXF (16항목, `EASYPIPE_VER=106`) |
| `../tools/verify-v99.py` | 웹 v99: 캡 규격·밀착, 단조 티 형상·회전, 티 탭 → 설정창 (34항목) |
| `../tools/verify-v98.py` | v98 회귀: mpump·명령·계기 공전·티 연결 (39항목) |
| `../tools/verify-download.py` | download.html·APK 링크·문구 (로컬+라이브) |
| `android-app/tools/test_native_bridge.py` | MainActivity JS shim ↔ 웹앱 저장·인쇄·음성 호출 |

```bash
LD_LIBRARY_PATH=/workspace/projects/smile-piping-3d/.pwlibs:/workspace/.libs/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \
  python3 tools/verify-v99.py
```

## 버전 올려 다시 올릴 때

1. `app/build.gradle.kts`의 `versionCode`를 +1, `versionName`을 새 값으로.
2. 웹 `?v=` 캐시 버스터를 한 단계 올리고(`index.html`, `js/*.js`) 웹 검증을 통과시킨다.
3. `bundleRelease`(스토어) + `assembleRelease`(저장소 배포). 같은 키로 서명되어 기존 앱 위에 설치된다.
4. `download.html`·`version.json`·`downloads/`·이 문서·`docs/version-log.md`를 갱신하고 커밋·푸시한다.

## 런처 아이콘

확정 시안은 `../play-store-assets/icon-opt-3.png`(512×512, 다크 + 골드·스틸 플랜지 엘보)이고,
`../play-store-assets/icon-512.png`가 스토어 등록용 원본이다.

- `mipmap-*/ic_launcher.png` — 둥근사각 배경(adaptive 미지원 런처용)
- `mipmap-*/ic_launcher_round.png` — 원형
- `mipmap-*/ic_launcher_foreground.png` — adaptive 전경 108dp
- `mipmap-*/ic_launcher_monochrome.png` — 테마 아이콘용 단색 글리프
- `mipmap-anydpi-v26/ic_launcher.xml` · `ic_launcher_round.xml` — 배경 `@color/ic_launcher_background`(#0D1014)

## 스토어 자료 (`store/`)

- `icon-512.png`, `feature-graphic-1024x500.png`, `screenshots/01~05-*.png`(1080×1920)
- `play-store-checklist.md` — 등록 절차·문구·데이터 보안 답변
- 개인정보처리방침: 저장소 루트 `../privacy.html` → https://bks1029-ops.github.io/smile-piping-3d/privacy.html
