package com.example.catface

import android.Manifest
import android.annotation.SuppressLint
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.content.pm.PackageManager
import android.hardware.input.InputManager
import android.os.BatteryManager
import android.os.Build
import android.os.Bundle
import android.view.InputDevice
import android.view.KeyEvent
import android.view.MotionEvent
import android.view.Surface
import android.view.View
import android.view.WindowManager
import android.webkit.WebView
import android.webkit.WebViewClient
import androidx.appcompat.app.AppCompatActivity

/** Muestra la cara de gato a pantalla completa y se comunica con el servidor BOBIK PC. */
class MainActivity : AppCompatActivity() {

    private lateinit var webView: WebView
    private lateinit var gyroManager: GyroSensorManager
    private lateinit var faces: FaceWatcher
    private lateinit var voice: VoiceClient
    private var asleep = false
    private val car = CarLink() // Mantiene compatibilidad (envía a ESP32 si hay WiFi del coche)

    private val batteryReceiver = object : BroadcastReceiver() {
        override fun onReceive(context: Context, intent: Intent) = showBattery(intent)
    }
    private var loaded = false
    private var resumed = false

    // IP del servidor PC (ajustar según la red local)
    private val PC_IP = "192.168.0.42"

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        // La pantalla no se apaga
        @Suppress("DEPRECATION")
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON
            or WindowManager.LayoutParams.FLAG_SHOW_WHEN_LOCKED
            or WindowManager.LayoutParams.FLAG_DISMISS_KEYGUARD
            or WindowManager.LayoutParams.FLAG_TURN_SCREEN_ON)

        webView = WebView(this)
        webView.settings.javaScriptEnabled = true

        // VoiceClient: WebSocket al servidor PC + grabación/reproducción de audio
        voice = VoiceClient({ estado ->
            webView.post {
                webView.loadUrl("javascript:setEstado('$estado')")
            }
        })
        voice.setPcIp(PC_IP)
        voice.connect()

        gyroManager = GyroSensorManager(this) { modo ->
            webView.loadUrl("javascript:setModo('$modo')")
            asleep = modo == "dormido"
            if (asleep) {
                faces.stop()
                webView.loadUrl("javascript:mirarA()")
            } else {
                startFaces()
            }
            voice.sendState(modo)
        }

        faces = FaceWatcher({ x, y ->
            gyroManager.keepAwake()
            webView.loadUrl("javascript:mirarA($x,$y)")
            voice.sendFace(x, y)
        }, {
            webView.loadUrl("javascript:mirarA()")
        })

        val input = getSystemService(Context.INPUT_SERVICE) as InputManager
        input.registerInputDeviceListener(object : InputManager.InputDeviceListener {
            override fun onInputDeviceAdded(id: Int) {}
            override fun onInputDeviceChanged(id: Int) = car.halt()
            override fun onInputDeviceRemoved(id: Int) = car.halt()
        }, null)

        // Permisos: cámara y micrófono
        val perms = arrayOf(Manifest.permission.CAMERA, Manifest.permission.RECORD_AUDIO)
        if (Build.VERSION.SDK_INT >= 23 && (!canUseCamera() || !canRecordAudio())) {
            requestPermissions(perms, 1)
        }

        webView.setWebViewClient(object : WebViewClient() {
            override fun onPageFinished(view: WebView, url: String) {
                if (!loaded) {
                    loaded = true
                    showBattery(registerReceiver(null, IntentFilter(Intent.ACTION_BATTERY_CHANGED)))
                    if (resumed) gyroManager.start()
                    voice.sendState("IDLE")
                }
            }
        })
        webView.loadUrl("file:///android_asset/cara_combinada.html")
        setContentView(webView)
    }

    override fun onResume() {
        super.onResume()
        resumed = true
        car.start()
        registerReceiver(batteryReceiver, IntentFilter(Intent.ACTION_BATTERY_CHANGED))
        if (loaded) gyroManager.start()
    }

    override fun onPause() {
        resumed = false
        car.stop()
        unregisterReceiver(batteryReceiver)
        faces.stop()
        webView.loadUrl("javascript:mirarA()")
        gyroManager.stop()
        super.onPause()
    }

    // El mando se atiende aquí: envía al PC por WebSocket y a ESP32 por UDP
    override fun dispatchGenericMotionEvent(event: MotionEvent): Boolean {
        if (Gamepad.isJoystick(event) && event.action == MotionEvent.ACTION_MOVE) {
            Gamepad.drive(event, car)
            voice.sendDrive(car.left, car.right)
            if (car.left != 0 || car.right != 0) gyroManager.keepAwake()
            return true
        }
        return super.dispatchGenericMotionEvent(event)
    }

    // Los botones del mando no hacen nada
    override fun dispatchKeyEvent(event: KeyEvent): Boolean {
        if (KeyEvent.isGamepadButton(event.keyCode) ||
            event.source and InputDevice.SOURCE_GAMEPAD == InputDevice.SOURCE_GAMEPAD) {
            return true
        }
        return super.dispatchKeyEvent(event)
    }

    private fun showBattery(intent: Intent?) {
        val level = intent?.getIntExtra(BatteryManager.EXTRA_LEVEL, -1) ?: -1
        val scale = intent?.getIntExtra(BatteryManager.EXTRA_SCALE, -1) ?: -1
        if (loaded && level >= 0 && scale > 0) {
            val pct = level * 100 / scale
            webView.loadUrl("javascript:setBateria($pct)")
            voice.sendBattery(pct)
        }
    }

    private fun canUseCamera() = Build.VERSION.SDK_INT < 23 ||
        checkSelfPermission(Manifest.permission.CAMERA) == PackageManager.PERMISSION_GRANTED

    private fun canRecordAudio() = Build.VERSION.SDK_INT < 23 ||
        checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED

    private fun startFaces() {
        if (!resumed || asleep || !canUseCamera()) return
        faces.start(when (windowManager.defaultDisplay.rotation) {
            Surface.ROTATION_90 -> 90
            Surface.ROTATION_180 -> 180
            Surface.ROTATION_270 -> 270
            else -> 0
        })
    }

    override fun onRequestPermissionsResult(code: Int, permissions: Array<out String>, results: IntArray) {
        super.onRequestPermissionsResult(code, permissions, results)
        startFaces()
    }

    override fun onWindowFocusChanged(hasFocus: Boolean) {
        super.onWindowFocusChanged(hasFocus)
        if (!hasFocus) car.halt()
        if (hasFocus) {
            webView.systemUiVisibility = (View.SYSTEM_UI_FLAG_FULLSCREEN
                or View.SYSTEM_UI_FLAG_HIDE_NAVIGATION
                or View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY)
        }
    }

    override fun onDestroy() {
        voice.release()
        webView.destroy()
        super.onDestroy()
    }
}
