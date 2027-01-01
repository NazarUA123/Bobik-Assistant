package com.example.catface

import android.annotation.SuppressLint
import android.os.Bundle
import android.webkit.JavascriptInterface
import android.webkit.WebSettings
import android.webkit.WebView
import android.webkit.WebViewClient
import androidx.appcompat.app.AppCompatActivity

/**
 * Actividad principal. Muestra el HTML de la cara de gato dentro de un WebView.
 *
 * POR AHORA: el usuario elige el modo con los botones del HTML (barra inferior).
 * DESPUÉS: se quitan los botones del HTML y se usa el giroscopio para decidir
 * si el gato está dormido o despierto (inyectando JavaScript desde esta clase).
 */
class MainActivity : AppCompatActivity() {

    private lateinit var webView: WebView
    private lateinit var gyroManager: GyroSensorManager

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        webView = WebView(this)

        val settings: WebSettings = webView.settings
        settings.javaScriptEnabled = true
        settings.domStorageEnabled = true
        settings.cacheMode = WebSettings.LOAD_NO_CACHE
        settings.allowFileAccessFromFileURLs = true
        settings.allowUniversalAccessFromFileURLs = true

        // Expone la API de Android al JavaScript del HTML (puede llamarse desde el HTML)
        webView.addJavascriptInterface(
            CatFaceApi(webView),
            "CatFace"
        )

        webView.webViewClient = object : WebViewClient() {
            override fun shouldOverrideUrlLoading(view: WebView, url: String): Boolean {
                return false
            }

            override fun onPageFinished(view: WebView, url: String) {
                super.onPageFinished(view, url)
                // Cuando termine de cargar, inicializamos el sensor de giroscopio
                gyroManager = GyroSensorManager(this@MainActivity) { nuevoModo ->
                    // Cuando el giroscopio detecte cambio (dormido/despierto),
                    // inyectamos JavaScript para cambiar el modo en el HTML
                    webView.post {
                        webView.loadUrl("javascript:setModo('$nuevoModo')")
                    }
                }
                gyroManager.start()
            }
        }

        webView.loadUrl("file:///android_asset/cara_combinada.html")

        setContentView(webView)
    }

    override fun onDestroy() {
        gyroManager.stop()
        webView.destroy()
        super.onDestroy()
    }

    /**
     * API expuesta al JavaScript del HTML.
     * Permite que el HTML llame a código nativo de Android si es necesario.
     */
    class CatFaceApi(private val webView: WebView) {

        @JavascriptInterface
        fun setModo(modo: String) {
            webView.post {
                webView.loadUrl("javascript:setModo('$modo')")
            }
        }

        @JavascriptInterface
        fun getModoActual(): String {
            // Podría leerse desde SharedPreferences o estado interno
            return "normal"
        }
    }
}
