# 이지배관 — 안드로이드 앱 (AAB · APK)

`projects/smile-piping-3d/` 의 웹앱을 그대로 안에 담아 띄우는 안드로이드 앱입니다.
별도 서버 없이 앱 안의 애셋으로 돌아가고, 사진첩·인쇄·파일 저장·음성 명령만 네이티브로 연결했습니다.

| 항목 | 값 |
| --- | --- |
| 앱 이름 | 이지배관 |
| 패키지(applicationId) | `com.smile.easypipe` |
| 버전 | versionCode `24` · versionName `1.0.23` |
| SDK | minSdk 26 · targetSdk 36 · compileSdk 36 |
| 진입 화면 | `https://appassets.androidplatform.net/assets/index.html` (WebViewAssetLoader) |
| 결과물 | `downloads/easypipe-v1.0.23.apk` · `downloads/easypipe-v1.0.23.aab` |
| 아이콘 | 확정 시안 3안(골드·스틸 플랜지 엘보) — `python3 tools/make_icons_opt3.py` 로 생성 |

## 빌드

```bash
export JAVA_HOME=/workspace/.cache/android-build/jdk-17.0.21.1+2
export ANDROID_HOME=/workspace/.cache/android-build/sdk
export GRADLE_USER_HOME=/workspace/.cache/android-build/gradle-home
cd projects/smile-piping-3d/android-app
/workspace/.cache/android-build/gradle-8.4/bin/gradle bundleRelease assembleRelease --no-daemon
```

- 산출물: `app/build/outputs/bundle/release/app-release.aab`, `app/build/outputs/apk/release/app-release.apk`
- `preBuild` 단계에서 `syncWebAssets` 가 `projects/smile-piping-3d/` 의 `index.html · favicon.svg · css/ · js/ · vendor/` 를
  `app/src/main/assets/` 로 복사합니다. **웹앱을 고치고 다시 빌드하면 앱에도 그대로 반영**됩니다(따로 복사할 필요 없음).

## 서명 키 (잃어버리면 업데이트 불가)

- 키스토어: `android-app/.signing/easypipe-release.jks` (PKCS12, 별칭 `easypipe-release`, 유효 2054-04-17까지)
- 비밀번호·경로: `android-app/keystore.properties` (권한 600, `.gitignore` 로 git 에서 제외)
- 인증서 SHA-256: `89:51:9B:CA:62:28:86:FD:2F:F2:93:46:DF:5B:25:FB:16:A7:25:EC:7E:6A:70:D6:B0:19:93:2E:3C:25:0F:86`
- **이 두 파일(.signing/easypipe-release.jks, keystore.properties)은 반드시 따로 백업하세요.** 잃어버리면 같은 앱으로는
  다시 업데이트를 올릴 수 없습니다(Play 앱 서명을 쓰는 경우 업로드 키만 잃어도 콘솔에서 재설정이 가능하지만, 로컬 키 백업이 가장 안전).

## 네이티브 연동 (`app/src/main/java/com/smile/easypipe/MainActivity.kt`)

1. **사진첩 바로 열기** — `<input type="file" accept="image/*">` 를 감지해 Android Photo Picker
   (`PickVisualMedia` / `PickMultipleVisualMedia`, 최대 10장)를 바로 엽니다. `.json` 등 나머지는 `ACTION_OPEN_DOCUMENT` 로 분기.
2. **인쇄 / PDF 저장** — 웹앱의 `window.print()` 를 가로채 `PrintManager` + `createPrintDocumentAdapter("이지배관_도면")` 로
   안드로이드 인쇄 창을 띄웁니다. 용지 방향(#ppOrient)에 맞춰 A4 가로/세로를 지정합니다.
3. **파일 저장** — 웹앱이 `a[download]`(blob:/data:)로 내리는 PNG·JSON·`.py`·`.obj` 를 JS 브리지가 base64 로 받아
   `Downloads` 폴더에 저장합니다(Android 10+ MediaStore, 9 이하 저장소 권한). PNG 는 토스트만, 문서는 “공유” 창을 함께 띄웁니다.
4. **음성 명령** — 🎤 버튼을 누르면 웹앱의 “지원하지 않습니다” 안내를 막고 `RECORD_AUDIO` 권한을 요청한 뒤
   안드로이드 음성 인식(ko-KR)을 열어, 인식된 문장을 웹앱 명령창(`runCommandLine`)으로 실행합니다.
5. 그 밖에: 뒤로가기 = 웹앱 창 닫기 → 앱 종료, 화면 회전 시 WebView 재생성 방지(`configChanges`),
   edge-to-edge(Android 15+) 상태바·내비바·키보드 여백 처리, 앱 전환 시 도면 즉시 저장(`flushPendingSave`).

## 검증

| 스크립트 | 내용 |
| --- | --- |
| `tools/test_native_bridge.py` | MainActivity 의 JS shim 을 실제 웹앱에 물려 저장·인쇄·음성 호출이 맞는지 (11항목) |
| `../tools/verify-v89.py` | 웹앱: 첫 실행 업체명 팝업·사용 방법·브랜드·저장 호환·모바일 레이아웃 (35항목) |
| `../tools/verify-v86.py` | 웹앱 회귀: 45° 엘보·사용 방법 팝업 (32항목) |

```bash
LD_LIBRARY_PATH=/workspace/.libs/x86_64-linux-gnu:/workspace/.libs/usr/lib/x86_64-linux-gnu \
  python3 android-app/tools/test_native_bridge.py
```

## 버전 올려 다시 올릴 때

1. `app/build.gradle.kts` 의 `versionCode` 를 +1, `versionName` 을 새 값으로.
2. `bundleRelease` 로 새 AAB 생성 → Play Console 에 업로드.
3. 저장소 앱은 `assembleRelease` APK 를 그대로 배포해도 됩니다(같은 키로 서명되어 기존 앱 위에 설치됨).

## 런처 아이콘

확정 시안은 `../play-store-assets/icon-opt-3.png`(512×512, 다크 + 골드·스틸 플랜지 엘보)이고,
`../play-store-assets/icon-512.png` 가 스토어 등록용 원본입니다.

```bash
python3 tools/make_icons_opt3.py     # mipmap-*/ic_launcher*.png + store/icon-512.png 재생성
```

- `mipmap-*/ic_launcher.png` — 둥근사각 배경(adaptive 미지원 런처용)
- `mipmap-*/ic_launcher_round.png` — 원형
- `mipmap-*/ic_launcher_foreground.png` — adaptive 전경 108dp. 피사체가 100dp 마스크 원(반지름 50dp) 안에 들어가게 앉힘
- `mipmap-*/ic_launcher_monochrome.png` — 테마 아이콘용 단색 글리프(엘보 + 플랜지 판)
- `mipmap-anydpi-v26/ic_launcher.xml` · `ic_launcher_round.xml` — 배경 `@color/ic_launcher_background`(#0D1014) + 전경 + monochrome

## 스토어 자료 (`store/`)

- `icon-512.png` — Play 앱 아이콘 512×512 (`../play-store-assets/icon-512.png` 와 같은 그림)
- `feature-graphic-1024x500.png` — 그래픽 이미지
- `screenshots/01~05-*.png` — 휴대폰 스크린샷 1080×1920 (9:16)
- `play-store-checklist.md` — 등록 절차·문구·데이터 보안 답변
- 개인정보처리방침: 저장소 루트 `../privacy.html` → https://bks1029-ops.github.io/smile-piping-3d/privacy.html
