import java.io.FileInputStream
import java.util.Properties

plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

// 이지배관 릴리스 서명 키 — keystore.properties 는 .gitignore 로 저장소에 올라가지 않는다.
val keystorePropsFile = rootProject.file("keystore.properties")
val keystoreProps = Properties().apply {
    if (keystorePropsFile.exists()) FileInputStream(keystorePropsFile).use { load(it) }
}
val hasReleaseKeystore = keystorePropsFile.exists() &&
    !(keystoreProps.getProperty("storeFile") ?: "").isBlank()

android {
    namespace = "com.smile.easypipe"
    compileSdk = 36

    defaultConfig {
        applicationId = "com.smile.easypipe"
        minSdk = 26
        // Play 스토어: 2026-08-31 부터 신규 앱은 API 36(Android 16) 이상이어야 제출된다.
        targetSdk = 36
        versionCode = 32
        versionName = "1.0.30"
        // v1.0.25: AdMob 앱 ID — 매니페스트의 APPLICATION_ID 는 placeholder 로 받는다.
        //   debug 빌드는 Google 공식 테스트 앱 ID, release 빌드는 이지배관 실제 앱 ID.
        manifestPlaceholders["admobAppId"] = "ca-app-pub-9123903300166101~1214628170"
    }

    signingConfigs {
        if (hasReleaseKeystore) {
            create("release") {
                storeFile = rootProject.file(keystoreProps.getProperty("storeFile"))
                storePassword = keystoreProps.getProperty("storePassword")
                keyAlias = keystoreProps.getProperty("keyAlias")
                keyPassword = keystoreProps.getProperty("keyPassword")
                storeType = keystoreProps.getProperty("storeType") ?: "JKS"
            }
        }
    }

    buildTypes {
        debug {
            // v1.0.25: 개발 빌드는 테스트 광고(무효 트래픽 방지)
            manifestPlaceholders["admobAppId"] = "ca-app-pub-3940256099942544~3347511713"
        }
        release {
            isMinifyEnabled = false          // WebView 브리지(@JavascriptInterface) 보존이 우선
            if (hasReleaseKeystore) signingConfig = signingConfigs.getByName("release")
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions {
        jvmTarget = "17"
    }
    buildFeatures {
        buildConfig = true
    }

    // PNG·JSON·Fusion 파일은 이미 압축돼 있어 다시 압축하지 않는다(빌드 속도·용량).
    androidResources {
        noCompress += listOf("html", "js", "css", "svg", "json", "py", "obj")
    }
}

// ── 웹앱을 앱 assets 으로 동기화 ──────────────────────────────────────────
// projects/smile-piping-3d 의 실행 파일만 골라 app/src/main/assets 로 복사한다.
// 빌드할 때마다 자동 실행되므로 웹앱을 고치고 빌드만 하면 앱에도 반영된다.
val webRootDir = rootProject.file("..")
val syncWebAssets = tasks.register<Sync>("syncWebAssets") {
    from(webRootDir) {
        include("index.html", "favicon.svg")
        include("css/**", "js/**", "vendor/**")
        exclude("**/*.map", "**/.DS_Store")
    }
    into(layout.projectDirectory.dir("src/main/assets"))
}

tasks.named("preBuild") { dependsOn(syncWebAssets) }

dependencies {
    implementation("androidx.core:core-ktx:1.13.1")
    implementation("androidx.appcompat:appcompat:1.7.0")
    // 사진첩(Android Photo Picker) — PickVisualMedia
    implementation("androidx.activity:activity-ktx:1.9.3")
    // 로컬 웹앱을 https://appassets.androidplatform.net 으로 안전하게 띄우는 WebViewAssetLoader
    implementation("androidx.webkit:webkit:1.11.0")
    // v1.0.25: 보상형 광고 (Google AdMob) — 출력·내보내기·공유를 광고 보고 무료로 연다
    implementation("com.google.android.gms:play-services-ads:23.6.0")
    // v1.0.25: 광고 제거 월정액 (Google Play Billing — 정기결제)
    // Play Console 검증: Play 결제 라이브러리 8.0.0 이상 필수(2026-12-16 v1.0.30 스토어 제출 때 7.1.1 → 8.3.0)
    implementation("com.android.billingclient:billing:8.3.0")
}
