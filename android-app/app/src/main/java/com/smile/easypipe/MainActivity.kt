package com.smile.easypipe

import android.Manifest
import android.annotation.SuppressLint
import android.content.ContentValues
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.Color
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.Environment
import android.print.PrintAttributes
import android.print.PrintManager
import android.provider.MediaStore
import android.speech.RecognizerIntent
import android.util.Base64
import android.util.Log
import android.webkit.JavascriptInterface
import android.webkit.PermissionRequest
import android.webkit.ValueCallback
import android.webkit.WebChromeClient
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebSettings
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.FrameLayout
import android.widget.Toast
import androidx.activity.OnBackPressedCallback
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AlertDialog
import androidx.appcompat.app.AppCompatActivity
import androidx.core.content.ContextCompat
import androidx.core.content.FileProvider
import androidx.core.view.ViewCompat
import androidx.core.view.WindowInsetsCompat
import androidx.webkit.WebViewAssetLoader
import com.android.billingclient.api.AcknowledgePurchaseParams
import com.android.billingclient.api.BillingClient
import com.android.billingclient.api.BillingClientStateListener
import com.android.billingclient.api.BillingFlowParams
import com.android.billingclient.api.BillingResult
import com.android.billingclient.api.PendingPurchasesParams
import com.android.billingclient.api.ProductDetails
import com.android.billingclient.api.Purchase
import com.android.billingclient.api.PurchasesUpdatedListener
import com.android.billingclient.api.QueryProductDetailsParams
import com.android.billingclient.api.QueryPurchasesParams
import com.google.android.gms.ads.AdError
import com.google.android.gms.ads.AdRequest
import com.google.android.gms.ads.FullScreenContentCallback
import com.google.android.gms.ads.LoadAdError
import com.google.android.gms.ads.MobileAds
import com.google.android.gms.ads.rewarded.RewardedAd
import com.google.android.gms.ads.rewarded.RewardedAdLoadCallback
import org.json.JSONObject
import java.io.File
import java.io.FileOutputStream

/**
 * 이지배관 — 3D 배관 웹앱(projects/smile-piping-3d)을 앱 안에서 그대로 띄운다.
 *
 * · 로컬 애셋: https://appassets.androidplatform.net/assets/index.html (WebViewAssetLoader)
 *   — ES 모듈(importmap)·localStorage·Three.js 가 http(s) 출처에서 정상 동작한다.
 * · 사진첩: <input type="file" accept="image/…"> 는 Android Photo Picker 로 바로 연다.
 * · 인쇄: 웹의 window.print() 를 PrintManager 인쇄/PDF 저장 창으로 연결한다.
 * · 저장: PNG·JSON·Fusion(.py/.obj) 내려받기를 기기 Downloads 폴더에 저장하고 공유 시트로 넘긴다.
 * · 마이크: 음성 명령(RECORD_AUDIO) 권한을 요청·허용한다.
 * · 수익화(v1.0.25): AdMob 보상형 광고(광고 보고 30분 무료 이용) + Google Play Billing
 *   광고 제거 월정액(월 4,900원, `easypipe_ad_free_monthly`).
 */
class MainActivity : AppCompatActivity() {

    private lateinit var container: FrameLayout
    private lateinit var webView: WebView
    private lateinit var assetLoader: WebViewAssetLoader

    private var filePathCallback: ValueCallback<Array<Uri>>? = null
    private var audioRequest: PermissionRequest? = null
    private var pendingSave: PendingSave? = null
    private var pendingVoiceAfterPermission = false

    // ── 광고·구독 (v1.0.25) ─────────────────────────────────────────────
    /** 광고 제거 구독 상태 — 마지막으로 확인한 값을 저장해 두고, 시작할 때 Play 에 다시 물어본다. */
    private var subscribed = false
    /** 보상형 광고를 보고 열린 무료 이용 만료 시각(ms). 0 이면 무료 이용 없음. */
    private var adFreeUntil = 0L
    private var rewardedAd: RewardedAd? = null
    private var rewardedLoading = false
    private var rewardCallbackId: String? = null
    private var purchaseCallbackId: String? = null
    private var billingClient: BillingClient? = null
    private var billingReady = false

    private val adsPrefs by lazy { getSharedPreferences(PREFS_ADS, Context.MODE_PRIVATE) }

    private val purchasesUpdatedListener = PurchasesUpdatedListener { result, purchases ->
        val callbackId = purchaseCallbackId
        purchaseCallbackId = null
        when (result.responseCode) {
            BillingClient.BillingResponseCode.OK -> {
                val purchase = purchases?.firstOrNull { it.products.contains(SUBS_PRODUCT_ID) }
                when {
                    purchase == null -> replyPurchase(callbackId, false, "구독 상품 정보를 받지 못했습니다. 잠시 후 다시 시도해 주세요.")
                    purchase.purchaseState == Purchase.PurchaseState.PURCHASED -> {
                        acknowledgeIfNeeded(purchase)
                        setSubscribed(true)
                        replyPurchase(callbackId, true, "광고 제거 구독이 시작되었습니다.")
                    }
                    else -> replyPurchase(callbackId, false, "결제가 승인 대기 중입니다. 승인되면 광고 없이 쓸 수 있습니다.")
                }
            }
            BillingClient.BillingResponseCode.USER_CANCELED ->
                replyPurchase(callbackId, false, "결제를 취소했습니다.")
            BillingClient.BillingResponseCode.ITEM_ALREADY_OWNED -> {
                refreshSubscription()
                replyPurchase(callbackId, true, "이미 광고 제거 구독 중입니다.")
            }
            else -> replyPurchase(callbackId, false, "결제를 마치지 못했습니다. 잠시 후 다시 시도해 주세요.(${result.responseCode})")
        }
    }

    private data class PendingSave(val name: String, val mime: String, val bytes: ByteArray)

    // ── 사진첩(Android Photo Picker) ─────────────────────────────
    private val pickSingleImage = registerForActivityResult(ActivityResultContracts.PickVisualMedia()) { uri ->
        deliverPicked(if (uri == null) null else listOf(uri))
    }
    private val pickMultipleImages =
        registerForActivityResult(ActivityResultContracts.PickMultipleVisualMedia(MAX_PICK_IMAGES)) { uris ->
            deliverPicked(uris)
        }
    private val pickDocument =
        registerForActivityResult(ActivityResultContracts.StartActivityForResult()) { result ->
            deliverPicked(WebChromeClient.FileChooserParams.parseResult(result.resultCode, result.data)?.toList())
        }

    // ── 음성 명령 — 안드로이드 음성 인식(ko-KR) 결과를 웹앱 명령창으로 넘긴다 ──
    private val speechRecognizer =
        registerForActivityResult(ActivityResultContracts.StartActivityForResult()) { result ->
            val text = result.data?.getStringArrayListExtra(RecognizerIntent.EXTRA_RESULTS)?.firstOrNull()
            if (result.resultCode == android.app.Activity.RESULT_OK && !text.isNullOrBlank()) {
                runVoiceCommand(text)
            } else if (result.resultCode == android.app.Activity.RESULT_OK) {
                showToast("말씀이 잘 들리지 않았습니다 — 🎤를 다시 눌러 주세요")
            }
        }

    // ── 권한 ────────────────────────────────────────────────────
    private val micPermission = registerForActivityResult(ActivityResultContracts.RequestPermission()) { granted ->
        val request = audioRequest
        audioRequest = null
        val forVoice = pendingVoiceAfterPermission
        pendingVoiceAfterPermission = false
        if (granted) {
            request?.grant(arrayOf(PermissionRequest.RESOURCE_AUDIO_CAPTURE))
            if (forVoice) launchVoiceRecognizer()
        } else {
            request?.deny()
            showToast("마이크 권한을 허용해야 음성 명령을 쓸 수 있습니다")
        }
    }

    private val storagePermission = registerForActivityResult(ActivityResultContracts.RequestPermission()) { granted ->
        val save = pendingSave
        pendingSave = null
        if (save == null) return@registerForActivityResult
        if (!granted) {
            showToast("저장 권한이 없어 파일을 저장하지 못했습니다")
            return@registerForActivityResult
        }
        afterSave(writeToDownloads(save), save.name, save.mime)
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)
        container = findViewById(R.id.web_container)
        setupInsets()
        setupWebView()
        webView.loadUrl(ENTRY_URL)

        // 저장해 둔 구독·무료 이용 상태를 먼저 읽고, Play 에 실제 구독이 있는지 다시 확인한다.
        subscribed = adsPrefs.getBoolean(KEY_SUBSCRIBED, false)
        adFreeUntil = adsPrefs.getLong(KEY_AD_FREE_UNTIL, 0L)
        initAds()
        initBilling()

        // 휴대폰 뒤로가기 — 웹앱의 창 닫기(popstate)를 먼저 쓰고, 더 갈 곳이 없으면 앱을 닫는다.
        onBackPressedDispatcher.addCallback(this, object : OnBackPressedCallback(true) {
            override fun handleOnBackPressed() {
                if (webView.canGoBack()) {
                    webView.goBack()
                } else {
                    isEnabled = false
                    onBackPressedDispatcher.onBackPressed()
                }
            }
        })
    }

    /** Android 15+ 는 edge-to-edge 가 강제된다 — 상태바·내비게이션바·키보드 높이만큼 여백을 준다. */
    private fun setupInsets() {
        ViewCompat.setOnApplyWindowInsetsListener(container) { view, insets ->
            val bars = insets.getInsets(
                WindowInsetsCompat.Type.systemBars() or WindowInsetsCompat.Type.displayCutout()
            )
            val ime = insets.getInsets(WindowInsetsCompat.Type.ime())
            view.setPadding(bars.left, bars.top, bars.right, maxOf(bars.bottom, ime.bottom))
            WindowInsetsCompat.CONSUMED
        }
    }

    @SuppressLint("SetJavaScriptEnabled")
    private fun setupWebView() {
        webView = WebView(this)
        webView.setBackgroundColor(Color.parseColor("#0e1116"))
        container.addView(
            webView,
            FrameLayout.LayoutParams(FrameLayout.LayoutParams.MATCH_PARENT, FrameLayout.LayoutParams.MATCH_PARENT)
        )
        if (BuildConfig.DEBUG) WebView.setWebContentsDebuggingEnabled(true)

        assetLoader = WebViewAssetLoader.Builder()
            .addPathHandler("/assets/", WebViewAssetLoader.AssetsPathHandler(this))
            .build()

        webView.settings.apply {
            javaScriptEnabled = true
            domStorageEnabled = true          // localStorage — 도면 자동 저장에 필수
            databaseEnabled = true
            allowFileAccess = false
            allowContentAccess = true
            javaScriptCanOpenWindowsAutomatically = false
            mediaPlaybackRequiresUserGesture = false
            setSupportZoom(false)             // 3D 화면은 앱이 직접 손가락을 다룬다
            builtInZoomControls = false
            displayZoomControls = false
            textZoom = 100                    // 기기 글자 크기로 레이아웃이 깨지지 않게
            cacheMode = WebSettings.LOAD_DEFAULT
            mixedContentMode = WebSettings.MIXED_CONTENT_NEVER_ALLOW
        }

        webView.webViewClient = object : WebViewClient() {
            override fun shouldInterceptRequest(view: WebView, request: WebResourceRequest): WebResourceResponse? {
                return assetLoader.shouldInterceptRequest(request.url)
            }

            override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest): Boolean {
                val url = request.url
                if (url.host == "appassets.androidplatform.net") return false
                // 앱 밖 링크는 브라우저로 — 앱 화면이 다른 사이트로 바뀌지 않게 한다.
                return try {
                    startActivity(Intent(Intent.ACTION_VIEW, url))
                    true
                } catch (e: Exception) {
                    true
                }
            }

            override fun onPageFinished(view: WebView, url: String) {
                injectNativeShim()
            }
        }

        webView.webChromeClient = object : WebChromeClient() {
            override fun onShowFileChooser(
                webView: WebView?,
                filePathCallback: ValueCallback<Array<Uri>>?,
                fileChooserParams: FileChooserParams?
            ): Boolean {
                this@MainActivity.filePathCallback?.onReceiveValue(null)
                this@MainActivity.filePathCallback = filePathCallback

                val accept = fileChooserParams?.acceptTypes
                    ?.map { it.trim().lowercase() }
                    ?.filter { it.isNotEmpty() }
                    ?: emptyList()
                // accept="image/*" — 내 파일 탐색기 대신 사진첩(포토 피커)을 바로 연다.
                val imagesOnly = accept.isNotEmpty() && accept.all { it.startsWith("image/") }
                val multiple = fileChooserParams?.mode == FileChooserParams.MODE_OPEN_MULTIPLE

                if (imagesOnly) {
                    return try {
                        val request = PickVisualMediaRequest(ActivityResultContracts.PickVisualMedia.ImageOnly)
                        if (multiple) pickMultipleImages.launch(request) else pickSingleImage.launch(request)
                        true
                    } catch (e: Exception) {
                        Log.w(TAG, "포토 피커를 열지 못했습니다", e)
                        launchDocumentPicker(accept, multiple)
                    }
                }
                // .json 도면 불러오기 등 이미지가 아닌 입력은 일반 파일 선택기
                return launchDocumentPicker(accept, multiple)
            }

            override fun onPermissionRequest(request: PermissionRequest?) {
                if (request == null) return
                runOnUiThread {
                    if (request.resources.contains(PermissionRequest.RESOURCE_AUDIO_CAPTURE)) {
                        if (hasPermission(Manifest.permission.RECORD_AUDIO)) {
                            request.grant(arrayOf(PermissionRequest.RESOURCE_AUDIO_CAPTURE))
                        } else {
                            audioRequest = request
                            micPermission.launch(Manifest.permission.RECORD_AUDIO)
                        }
                    } else {
                        request.deny()
                    }
                }
            }

            override fun onConsoleMessage(message: android.webkit.ConsoleMessage?): Boolean {
                message?.let { Log.d(TAG, "[web] ${it.message()}") }
                return true
            }
        }

        // http(s) 파일은 시스템 브라우저로 (blob:/data: 는 아래 JS 브리지가 받는다)
        webView.setDownloadListener { url, _, _, _, _ ->
            if (url.startsWith("http")) {
                try {
                    startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url)))
                } catch (e: Exception) {
                    showToast("파일을 열 수 없습니다")
                }
            }
        }

        webView.addJavascriptInterface(NativeBridge(), BRIDGE_NAME)
    }

    private fun launchDocumentPicker(accept: List<String>, multiple: Boolean): Boolean {
        val mimes = accept.filter { it.contains("/") }
        val intent = Intent(Intent.ACTION_OPEN_DOCUMENT).apply {
            addCategory(Intent.CATEGORY_OPENABLE)
            type = if (mimes.size == 1) mimes[0] else "*/*"
            if (mimes.isNotEmpty()) putExtra(Intent.EXTRA_MIME_TYPES, mimes.toTypedArray())
            if (multiple) putExtra(Intent.EXTRA_ALLOW_MULTIPLE, true)
        }
        return try {
            pickDocument.launch(Intent.createChooser(intent, "도면 파일 선택"))
            true
        } catch (e: Exception) {
            Log.w(TAG, "파일 선택기를 열지 못했습니다", e)
            failChooser()
        }
    }

    private fun failChooser(): Boolean {
        filePathCallback?.onReceiveValue(null)
        filePathCallback = null
        showToast("파일 선택 창을 열 수 없습니다")
        return false
    }

    private fun deliverPicked(uris: List<Uri>?) {
        val callback = filePathCallback ?: return
        filePathCallback = null
        callback.onReceiveValue(if (uris.isNullOrEmpty()) null else uris.toTypedArray())
    }

    // ── 웹 ↔ 네이티브 다리 ───────────────────────────────────────
    inner class NativeBridge {
        /** blob:/data: 로 내려받는 PNG·JSON·.py·.obj 를 기기 Downloads 폴더에 저장한다. */
        @JavascriptInterface
        fun saveBase64(name: String?, base64: String?, mime: String?) {
            if (base64.isNullOrEmpty()) return
            val bytes = try {
                Base64.decode(base64, Base64.DEFAULT)
            } catch (e: Exception) {
                return
            }
            val safeName = safeFileName(name)
            val safeMime = if (mime.isNullOrBlank()) guessMime(safeName) else mime
            val save = PendingSave(safeName, safeMime, bytes)
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q ||
                hasPermission(Manifest.permission.WRITE_EXTERNAL_STORAGE)
            ) {
                val uri = writeToDownloads(save)
                runOnUiThread { afterSave(uri, safeName, safeMime) }
            } else {
                pendingSave = save
                runOnUiThread { storagePermission.launch(Manifest.permission.WRITE_EXTERNAL_STORAGE) }
            }
        }

        /** 웹의 window.print() — 안드로이드 인쇄/PDF 저장 창을 띄운다. */
        @JavascriptInterface
        fun printPage(landscape: Boolean) {
            runOnUiThread { doPrint(landscape) }
        }

        /** 🎤 음성 명령 — 마이크 권한을 요청하고, 허용되면 안드로이드 음성 인식을 연다. */
        @JavascriptInterface
        fun startVoice() {
            runOnUiThread {
                if (hasPermission(Manifest.permission.RECORD_AUDIO)) {
                    launchVoiceRecognizer()
                } else {
                    pendingVoiceAfterPermission = true
                    micPermission.launch(Manifest.permission.RECORD_AUDIO)
                }
            }
        }

        @JavascriptInterface
        fun requestMic() {
            runOnUiThread {
                if (hasPermission(Manifest.permission.RECORD_AUDIO)) {
                    showToast("마이크 준비됨 — 🎤 버튼을 누르고 말하세요")
                } else {
                    micPermission.launch(Manifest.permission.RECORD_AUDIO)
                }
            }
        }

        @JavascriptInterface
        fun toast(message: String?) {
            if (!message.isNullOrBlank()) runOnUiThread { showToast(message) }
        }

        // ── 광고·구독 (v1.0.25) — 웹 게이트(js/monetize.js)가 부른다 ──
        /** 구독·무료 이용 상태를 JSON 한 줄로 돌려준다(동기 호출). */
        @JavascriptInterface
        fun getAdsState(): String = adsStateJson()

        /** 보상형 광고를 띄운다. 끝까지 보면 onReward(id, true), 아니면 onReward(id, false, 이유). */
        @JavascriptInterface
        fun showRewarded(callbackId: String?) {
            if (callbackId.isNullOrBlank()) return
            runOnUiThread { showRewardedInternal(callbackId) }
        }

        /** 광고 제거 월정액 결제 창을 연다. 결과는 onPurchase(id, 성공, 안내문). */
        @JavascriptInterface
        fun purchaseAdFree(callbackId: String?) {
            if (callbackId.isNullOrBlank()) return
            runOnUiThread { startSubscriptionPurchase(callbackId) }
        }

        /** 구독 복원 — Play 계정의 구독 내역을 다시 확인한다. onRestore(id, 성공, 안내문). */
        @JavascriptInterface
        fun restorePurchase(callbackId: String?) {
            if (callbackId.isNullOrBlank()) return
            runOnUiThread { restoreSubscription(callbackId) }
        }

        /** Play 스토어 구독 관리 화면을 연다(해지·결제수단 변경). */
        @JavascriptInterface
        fun manageSubscription() {
            runOnUiThread {
                try {
                    val url = "https://play.google.com/store/account/subscriptions" +
                        "?sku=" + SUBS_PRODUCT_ID + "&package=" + packageName
                    startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url)))
                } catch (e: Exception) {
                    Log.w(TAG, "구독 관리 화면을 열지 못했습니다", e)
                    showToast("Play 스토어를 열지 못했습니다")
                }
            }
        }
    }

    /** 웹앱의 window.print() 와 내려받기(a[download])를 네이티브로 넘기는 얇은 JS 조각. */
    private fun injectNativeShim() {
        val js = """
            (function(){
              if (window.__easyPipeNative) return;
              var B = window.EasyPipe;
              if (!B) return;
              window.__easyPipeNative = true;
              window.print = function(){
                var o = document.getElementById('ppOrient');
                B.printPage(!o || o.value !== 'portrait');
              };
              function send(blob, name){
                var fr = new FileReader();
                fr.onload = function(){
                  var s = String(fr.result || '');
                  var i = s.indexOf(',');
                  if (i < 0) { B.toast('파일을 저장하지 못했습니다'); return; }
                  B.saveBase64(name, s.slice(i + 1), blob.type || 'application/octet-stream');
                };
                fr.onerror = function(){ B.toast('파일을 저장하지 못했습니다'); };
                fr.readAsDataURL(blob);
              }
              document.addEventListener('click', function(e){
                var t = e.target;
                var a = (t && t.closest) ? t.closest('a[download]') : null;
                if (!a) return;
                var href = a.getAttribute('href') || '';
                if (!/^(blob:|data:)/.test(href)) return;
                e.preventDefault();
                e.stopPropagation();
                var name = a.getAttribute('download') || 'easypipe-file';
                fetch(href).then(function(r){ return r.blob(); })
                  .then(function(b){ send(b, name); })
                  .catch(function(){ B.toast('파일을 저장하지 못했습니다'); });
              }, true);
              document.addEventListener('click', function(e){
                var t = e.target;
                if (!t || !t.closest || !t.closest('#cmdMic')) return;
                // 웹앱은 WebView 에서 음성 인식을 지원하지 않는다 — 네이티브 인식으로 넘긴다.
                e.preventDefault();
                e.stopPropagation();
                B.startVoice();
              }, true);
            })();
        """.trimIndent()
        webView.evaluateJavascript(js, null)
    }

    // ── 인쇄 ─────────────────────────────────────────────────────
    private fun launchVoiceRecognizer() {
        val intent = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH).apply {
            putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
            putExtra(RecognizerIntent.EXTRA_LANGUAGE, "ko-KR")
            putExtra(RecognizerIntent.EXTRA_MAX_RESULTS, 1)
            putExtra(RecognizerIntent.EXTRA_PROMPT, "배관 명령을 말하세요 (예: 50에이 오른쪽 1000)")
        }
        try {
            speechRecognizer.launch(intent)
        } catch (e: Exception) {
            Log.w(TAG, "음성 인식을 열지 못했습니다", e)
            showToast("음성 인식을 사용할 수 없습니다 — 기기의 음성 인식 앱을 확인해 주세요")
        }
    }

    private fun runVoiceCommand(text: String) {
        val js = "(function(){try{window.__app && window.__app.runCommandLine(" +
            JSONObject.quote(text) + ");}catch(e){}})()"
        webView.evaluateJavascript(js, null)
        showToast("🎤 $text")
    }

    private fun doPrint(landscape: Boolean) {
        try {
            val manager = getSystemService(Context.PRINT_SERVICE) as PrintManager
            val jobName = "이지배관_도면"
            val attrs = PrintAttributes.Builder()
                .setMediaSize(
                    if (landscape) PrintAttributes.MediaSize.ISO_A4.asLandscape()
                    else PrintAttributes.MediaSize.ISO_A4.asPortrait()
                )
                .build()
            manager.print(jobName, webView.createPrintDocumentAdapter(jobName), attrs)
        } catch (e: Exception) {
            Log.w(TAG, "인쇄 창을 열지 못했습니다", e)
            showToast("인쇄 창을 열지 못했습니다")
        }
    }

    // ── 파일 저장 ────────────────────────────────────────────────
    private fun writeToDownloads(save: PendingSave): Uri? {
        return try {
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
                val values = ContentValues().apply {
                    put(MediaStore.MediaColumns.DISPLAY_NAME, save.name)
                    put(MediaStore.MediaColumns.MIME_TYPE, save.mime)
                    put(MediaStore.MediaColumns.RELATIVE_PATH, Environment.DIRECTORY_DOWNLOADS)
                    put(MediaStore.MediaColumns.IS_PENDING, 1)
                }
                val resolver = applicationContext.contentResolver
                val uri = resolver.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, values)
                    ?: return null
                resolver.openOutputStream(uri)?.use { it.write(save.bytes) } ?: return null
                values.clear()
                values.put(MediaStore.MediaColumns.IS_PENDING, 0)
                resolver.update(uri, values, null, null)
                uri
            } else {
                @Suppress("DEPRECATION")
                val dir = Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_DOWNLOADS)
                if (!dir.exists()) dir.mkdirs()
                val file = File(dir, save.name)
                FileOutputStream(file).use { it.write(save.bytes) }
                Uri.fromFile(file)
            }
        } catch (e: Exception) {
            Log.w(TAG, "파일을 저장하지 못했습니다", e)
            null
        }
    }

    private fun afterSave(uri: Uri?, name: String, mime: String) {
        if (isFinishing || isDestroyed) return
        if (uri == null) {
            showToast("파일을 저장하지 못했습니다 — 저장 공간을 확인해 주세요")
            return
        }
        showToast("Downloads/$name 저장했습니다")
        if (mime.startsWith("image/")) return      // PNG 컷은 여러 장 저장하므로 창을 띄우지 않는다
        try {
            AlertDialog.Builder(this)
                .setTitle("저장 완료")
                .setMessage("Downloads/$name\n\n카카오톡·메일로 바로 보낼까요?")
                .setPositiveButton("공유") { _, _ -> shareUri(uri, name, mime) }
                .setNegativeButton("닫기", null)
                .show()
        } catch (e: Exception) {
            Log.w(TAG, "저장 완료 창을 열지 못했습니다", e)
        }
    }

    private fun shareUri(uri: Uri, name: String, mime: String) {
        try {
            val shareable = if (uri.scheme == "file") {
                FileProvider.getUriForFile(this, "$packageName.fileprovider", File(uri.path!!))
            } else {
                uri
            }
            val send = Intent(Intent.ACTION_SEND).apply {
                type = mime
                putExtra(Intent.EXTRA_STREAM, shareable)
                addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
            }
            startActivity(Intent.createChooser(send, name))
        } catch (e: Exception) {
            Log.w(TAG, "공유 시트를 열지 못했습니다", e)
            showToast("공유할 앱을 찾지 못했습니다")
        }
    }

    // ── 광고 (AdMob 보상형) ──────────────────────────────────────
    /** 광고를 보고 열리는 무료 이용 시간 — 한 번의 작업 세션(여러 장 인쇄·저장)를 덮는다. */
    private fun initAds() {
        MobileAds.initialize(this) { loadRewarded() }
    }

    private fun rewardedUnitId(): String =
        if (BuildConfig.DEBUG) ADMOB_TEST_REWARDED_UNIT else ADMOB_REWARDED_UNIT

    private fun loadRewarded() {
        if (rewardedAd != null || rewardedLoading) return
        rewardedLoading = true
        RewardedAd.load(
            this,
            rewardedUnitId(),
            AdRequest.Builder().build(),
            object : RewardedAdLoadCallback() {
                override fun onAdLoaded(ad: RewardedAd) {
                    rewardedLoading = false
                    rewardedAd = ad
                }

                override fun onAdFailedToLoad(error: LoadAdError) {
                    rewardedLoading = false
                    rewardedAd = null
                    Log.w(TAG, "보상형 광고를 불러오지 못했습니다: ${error.code} ${error.message}")
                    // 광고 재고·네트워크가 잠시 비었을 수 있다 — 30초 뒤 한 번 더 준비한다.
                    if (!isFinishing && !isDestroyed) container.postDelayed({ loadRewarded() }, 30_000L)
                }
            }
        )
    }

    private fun showRewardedInternal(callbackId: String) {
        val ad = rewardedAd
        if (ad == null) {
            loadRewarded()
            replyReward(callbackId, false, "지금은 광고가 준비되지 않았습니다. 잠시 후 다시 시도해 주세요.")
            return
        }
        rewardCallbackId = callbackId
        var earned = false
        ad.fullScreenContentCallback = object : FullScreenContentCallback() {
            override fun onAdDismissedFullScreenContent() {
                rewardedAd = null
                loadRewarded()
                if (!earned) {
                    replyReward(callbackId, false, "광고를 끝까지 보지 않아 무료 이용이 열리지 않았습니다.")
                }
            }

            override fun onAdFailedToShowFullScreenContent(error: AdError) {
                rewardedAd = null
                loadRewarded()
                replyReward(callbackId, false, "광고를 띄우지 못했습니다. 잠시 후 다시 시도해 주세요.")
            }
        }
        ad.show(this) {
            // 보상 획득 — 이 시점부터 30분 동안 인쇄·저장·공유가 광고 없이 열린다.
            earned = true
            adFreeUntil = System.currentTimeMillis() + FREE_PASS_MS
            adsPrefs.edit().putLong(KEY_AD_FREE_UNTIL, adFreeUntil).apply()
            replyReward(callbackId, true, "광고 시청 완료 — 30분 동안 광고 없이 이용할 수 있습니다.")
        }
    }

    private fun replyReward(callbackId: String?, ok: Boolean, message: String) {
        if (callbackId == null) return
        if (rewardCallbackId == callbackId) rewardCallbackId = null
        callJs("onReward", callbackId, ok, message)
    }

    // ── 구독 (Google Play Billing) ───────────────────────────────
    private fun initBilling() {
        val client = BillingClient.newBuilder(this)
            .setListener(purchasesUpdatedListener)
            .enablePendingPurchases(PendingPurchasesParams.newBuilder().enableOneTimeProducts().build())
            .build()
        billingClient = client
        client.startConnection(object : BillingClientStateListener {
            override fun onBillingSetupFinished(result: BillingResult) {
                billingReady = result.responseCode == BillingClient.BillingResponseCode.OK
                if (billingReady) refreshSubscription()
                else Log.w(TAG, "Play 결제 연결 실패: ${result.responseCode} ${result.debugMessage}")
            }

            override fun onBillingServiceDisconnected() {
                billingReady = false
            }
        })
    }

    /** Play 계정의 구독 상태를 다시 확인해 저장한다. */
    private fun refreshSubscription(onDone: ((Boolean) -> Unit)? = null) {
        val client = billingClient
        if (client == null || !billingReady) {
            onDone?.invoke(subscribed)
            return
        }
        val params = QueryPurchasesParams.newBuilder()
            .setProductType(BillingClient.ProductType.SUBS)
            .build()
        client.queryPurchasesAsync(params) { result, purchases ->
            val active = result.responseCode == BillingClient.BillingResponseCode.OK && purchases.any {
                it.products.contains(SUBS_PRODUCT_ID) && it.purchaseState == Purchase.PurchaseState.PURCHASED
            }
            purchases.forEach { acknowledgeIfNeeded(it) }
            setSubscribed(active)
            onDone?.invoke(active)
        }
    }

    private fun setSubscribed(value: Boolean) {
        subscribed = value
        adsPrefs.edit().putBoolean(KEY_SUBSCRIBED, value).apply()
    }

    /** 정기결제는 3일 안에 확인(acknowledge)해야 자동 갱신이 이어진다. */
    private fun acknowledgeIfNeeded(purchase: Purchase) {
        if (purchase.purchaseState != Purchase.PurchaseState.PURCHASED || purchase.isAcknowledged) return
        val params = AcknowledgePurchaseParams.newBuilder()
            .setPurchaseToken(purchase.purchaseToken)
            .build()
        billingClient?.acknowledgePurchase(params) { result ->
            if (result.responseCode != BillingClient.BillingResponseCode.OK) {
                Log.w(TAG, "구독 확인 실패: ${result.responseCode} ${result.debugMessage}")
            }
        }
    }

    private fun startSubscriptionPurchase(callbackId: String) {
        val client = billingClient
        if (client == null || !billingReady) {
            initBilling()
            replyPurchase(callbackId, false, "Google Play 결제에 연결하지 못했습니다. 잠시 후 다시 시도해 주세요.")
            return
        }
        purchaseCallbackId = callbackId
        val product = QueryProductDetailsParams.Product.newBuilder()
            .setProductId(SUBS_PRODUCT_ID)
            .setProductType(BillingClient.ProductType.SUBS)
            .build()
        val params = QueryProductDetailsParams.newBuilder().setProductList(listOf(product)).build()
        client.queryProductDetailsAsync(params) { result, queryResult ->
            // Billing 8.x: 콜백 결과가 List<ProductDetails> → QueryProductDetailsResult(productDetailsList)
            val productDetails: ProductDetails? =
                if (result.responseCode == BillingClient.BillingResponseCode.OK)
                    queryResult.productDetailsList.firstOrNull { it.productId == SUBS_PRODUCT_ID }
                else null
            val offer = productDetails?.subscriptionOfferDetails?.firstOrNull()
            if (productDetails == null || offer == null) {
                purchaseCallbackId = null
                replyPurchase(
                    callbackId, false,
                    "구독 상품을 찾지 못했습니다. Play Console에 상품이 등록되고 앱이 게시된 뒤 사용할 수 있습니다."
                )
                return@queryProductDetailsAsync
            }
            val flowParams = BillingFlowParams.newBuilder()
                .setProductDetailsParamsList(
                    listOf(
                        BillingFlowParams.ProductDetailsParams.newBuilder()
                            .setProductDetails(productDetails)
                            .setOfferToken(offer.offerToken)
                            .build()
                    )
                )
                .build()
            runOnUiThread {
                val launched = client.launchBillingFlow(this, flowParams)
                if (launched.responseCode != BillingClient.BillingResponseCode.OK) {
                    purchaseCallbackId = null
                    replyPurchase(callbackId, false, "결제 창을 열지 못했습니다. 잠시 후 다시 시도해 주세요.")
                }
            }
        }
    }

    private fun restoreSubscription(callbackId: String) {
        if (billingClient == null || !billingReady) {
            initBilling()
            replyRestore(callbackId, false, "Google Play에 연결하지 못했습니다. 잠시 후 다시 시도해 주세요.")
            return
        }
        refreshSubscription { active ->
            replyRestore(
                callbackId, active,
                if (active) "광고 제거 구독을 확인했습니다."
                else "이 계정에는 광고 제거 구독 내역이 없습니다."
            )
        }
    }

    private fun replyPurchase(callbackId: String?, ok: Boolean, message: String) {
        if (callbackId == null) return
        if (purchaseCallbackId == callbackId) purchaseCallbackId = null
        callJs("onPurchase", callbackId, ok, message)
    }

    private fun replyRestore(callbackId: String?, ok: Boolean, message: String) {
        if (callbackId == null) return
        callJs("onRestore", callbackId, ok, message)
    }

    /** 웹의 window.EasyPipeAds.on* 콜백을 부른다. */
    private fun callJs(fn: String, callbackId: String, ok: Boolean, message: String) {
        val js = "(function(){try{var A=window.EasyPipeAds;" +
            "if(A&&typeof A.$fn==='function')A.$fn(" + JSONObject.quote(callbackId) + "," + ok +
            "," + JSONObject.quote(message) + ");}catch(e){}})()"
        webView.post { webView.evaluateJavascript(js, null) }
    }

    /** 웹 게이트가 읽는 상태 JSON — 구독 여부·무료 이용 만료 시각·가격·테스트 모드. */
    private fun adsStateJson(): String = JSONObject().apply {
        put("native", true)
        put("subscribed", subscribed)
        put("adFreeUntil", adFreeUntil)
        put("priceLabel", PRICE_LABEL)
        put("productId", SUBS_PRODUCT_ID)
        put("testMode", BuildConfig.DEBUG)
        put("adReady", rewardedAd != null)
    }.toString()

    // ── 도우미 ───────────────────────────────────────────────────
    private fun hasPermission(permission: String): Boolean =
        ContextCompat.checkSelfPermission(this, permission) == PackageManager.PERMISSION_GRANTED

    private fun showToast(message: String) {
        Toast.makeText(this, message, Toast.LENGTH_LONG).show()
    }

    private fun safeFileName(name: String?): String {
        val base = (name ?: "").trim().ifEmpty { "easypipe-file" }
        val cleaned = base.replace(Regex("[\\\\/:*?\"<>|\\u0000-\\u001f]"), "_").take(120)
        return if (cleaned.contains('.')) cleaned else "$cleaned.bin"
    }

    private fun guessMime(name: String): String = when (name.substringAfterLast('.', "").lowercase()) {
        "png" -> "image/png"
        "jpg", "jpeg" -> "image/jpeg"
        "json" -> "application/json"
        "py" -> "text/x-python"
        "obj" -> "text/plain"
        "pdf" -> "application/pdf"
        else -> "application/octet-stream"
    }

    override fun onPause() {
        super.onPause()
        // 앱을 내리기 직전에 웹앱의 대기 중 저장(도면)을 바로 기록한다.
        webView.evaluateJavascript(
            "(function(){try{window.__app&&window.__app.flushPendingSave&&window.__app.flushPendingSave();}catch(e){}})()",
            null
        )
    }

    override fun onResume() {
        super.onResume()
        // Play 결제는 앱 밖(스토어)에서 끝날 수 있다 — 돌아왔을 때 구독 상태를 다시 본다.
        if (billingReady) refreshSubscription()
    }

    override fun onDestroy() {
        try {
            billingClient?.endConnection()
            container.removeView(webView)
            webView.destroy()
        } catch (e: Exception) {
            Log.w(TAG, "웹뷰를 정리하지 못했습니다", e)
        }
        super.onDestroy()
    }

    companion object {
        private const val TAG = "EasyPipe"
        private const val ENTRY_URL = "https://appassets.androidplatform.net/assets/index.html"
        private const val BRIDGE_NAME = "EasyPipe"
        private const val MAX_PICK_IMAGES = 10

        // ── 수익화 (v1.0.25) ──
        /** 이지배관 AdMob 보상형 광고 단위 — `이지배관_보상형_출력무료` (pub-9123903300166101). */
        const val ADMOB_REWARDED_UNIT = "ca-app-pub-9123903300166101/3970598117"
        /** Google 공식 테스트 보상형 단위 — debug 빌드에서만 쓴다(무효 트래픽 방지). */
        const val ADMOB_TEST_REWARDED_UNIT = "ca-app-pub-3940256099942544/5224354917"
        /** 광고 제거 월정액 상품 ID — Play Console 에 같은 ID로 구독 상품을 만들어야 한다. */
        const val SUBS_PRODUCT_ID = "easypipe_ad_free_monthly"
        const val PRICE_LABEL = "월 4,900원"
        private const val PREFS_ADS = "easypipe_ads"
        private const val KEY_SUBSCRIBED = "subscribed"
        private const val KEY_AD_FREE_UNTIL = "ad_free_until"
        /** 보상형 광고 1편으로 열리는 무료 이용 시간 — 30분. */
        private const val FREE_PASS_MS = 30 * 60 * 1000L
    }
}
