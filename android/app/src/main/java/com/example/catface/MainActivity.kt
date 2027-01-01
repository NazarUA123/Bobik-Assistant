package com.example.catface

import android.Manifest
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
import android.widget.FrameLayout
import android.graphics.Color
import android.graphics.drawable.GradientDrawable
import android.provider.Settings
import android.widget.Button
import android.widget.CheckBox
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import androidx.appcompat.app.AlertDialog
import android.view.WindowManager
import androidx.appcompat.app.AppCompatActivity

/** Muestra la cara de gato a pantalla completa y se comunica con el servidor BOBIK PC. */
class MainActivity : AppCompatActivity() {
    // HOME y LAUNCHER pueden pertenecer a tareas distintas incluso con singleTask.
    companion object {
        private var previous = java.lang.ref.WeakReference<MainActivity>(null)
        internal const val EXTRA_LISTEN = "com.example.catface.LISTEN"
        internal const val EXTRA_HOME = "com.example.catface.HOME"
        internal const val EXTRA_DND = "com.example.catface.NO_MOLESTAR"
    }

    private lateinit var face: CatFaceView
    private lateinit var gyroManager: GyroSensorManager
    private lateinit var faces: FaceWatcher
    private lateinit var voice: VoiceClient
    private lateinit var assistantActions: AssistantActions
    private var asleep = false
    private val car = CarLink() // Mantiene compatibilidad (envía a ESP32 si hay WiFi del coche)

    private val batteryReceiver = object : BroadcastReceiver() {
        override fun onReceive(context: Context, intent: Intent) = showBattery(intent)
    }
    private val networkReceiver = object : BroadcastReceiver() {
        override fun onReceive(context:Context, intent:Intent) {
            if (!resumed || isInitialStickyBroadcast) return
            car.halt()
            reconnect()
        }
    }
    private fun reconnect() {
        if (doNotDisturb) { voice.disconnect(); showDoNotDisturb(); return }
        cancelPendingListen()
        calibration?.dismiss()
        voice.disconnect()
        voiceMode=""
        screenPolicy()
        face.setMode(baseMode)
        face.level = 0f
        if(resumed) voice.connect()
    }
    private var resumed = false
    private var returnAfterScreenOff = false
    private val screenReceiver = object : BroadcastReceiver() {
        override fun onReceive(context: Context, intent: Intent) {
            if(intent.action==Intent.ACTION_SCREEN_OFF) {
                returnAfterScreenOff=true
                listenGeneration++
                listenOnConnect=false; listenAfterPermission=false
                tapHandler.removeCallbacks(listenTimeout)
                voice.stopHandsFree()
                voice.cancelTurn()
                car.halt()
            }
        }
    }

    private var baseMode = "normal"
    private var voiceMode = ""
    private val prefs by lazy { getSharedPreferences("bobik", MODE_PRIVATE) }
    private val doNotDisturb get() = prefs.getBoolean("do_not_disturb", false)
    private lateinit var overlay: FaceOverlay
    private lateinit var physicalHints: PhysicalButtonHints
    private val volumePresses = mutableSetOf<Int>()
    private var volumeEscapeHandled = false
    private var volumeChordHandled = false
    private val volumeListen = Runnable {
        if (resumed && !doNotDisturb && !volumeChordHandled) {
            calibration?.dismiss(); calibration = null
            dialog?.dismiss()
            listenFromButton()
        }
    }
    private val volumeEscape = Runnable {
        if (resumed && !doNotDisturb && !volumeChordHandled && volumePresses.contains(KeyEvent.KEYCODE_VOLUME_DOWN)) {
            volumeEscapeHandled = true
            returnHome()
            showLink("Inicio · Vol + para hablar · mantén Vol − para volver")
            voice.startHandsFree()
        }
    }
    private var listenOnConnect = false
    private var listenAfterPermission = false
    private var listenGeneration = 0
    private var link = "Conectando"
    private var dialog: android.app.Dialog? = null
    private var chatOutput: TextView? = null
    private var calibration: CalibrationDialog? = null
    private var settingsTaps = 0
    private var lastSettingsTap = 0L
    private var tapX = 0f
    private var tapY = 0f
    private var tapEligible = false
    private var tapToast: android.widget.Toast? = null
    private val tapHandler=android.os.Handler(android.os.Looper.getMainLooper())
    private val listenTimeout = Runnable {
        if (listenOnConnect) {
            listenOnConnect=false
            showLink("Conecta el PC y pulsa Vol + para hablar")
        }
    }
    private val openSettingsAfterTaps=Runnable {
        if(resumed && dialog==null && calibration==null && settingsTaps>=10) settingsMenu()
    }
    private fun resetSettingsTaps() {
        tapHandler.removeCallbacks(openSettingsAfterTaps)
        settingsTaps=0; lastSettingsTap=0; tapEligible=false
        tapToast?.cancel(); tapToast=null
    }
    private fun cancelPendingListen() {
        listenGeneration++
        listenOnConnect=false
        listenAfterPermission=false
        tapHandler.removeCallbacks(listenTimeout)
    }
    private fun returnHome(cancelVoice: Boolean = true) {
        if (doNotDisturb) { showDoNotDisturb(); return }
        resetSettingsTaps()
        listenGeneration++
        listenOnConnect=false; listenAfterPermission=false
        tapHandler.removeCallbacks(listenTimeout)
        calibration?.dismiss()
        if (!cancelVoice) chatOutput = null
        dialog?.dismiss()
        if (::assistantActions.isInitialized) assistantActions.closePanel()
        if (cancelVoice) voice.cancelTurn()
        car.halt()
        voiceMode=""; baseMode="normal"; asleep=false
        gyroManager.wake()
        face.setMode("normal"); face.level=0f
        overlay.caption(face,"",-1,false,resumed)
        screenPolicy()
    }
    private fun homeMenu(cancelVoice: Boolean = true) {
        if (doNotDisturb) { showDoNotDisturb(); return }
        returnHome(cancelVoice)
        val handsFree = prefs.getBoolean("server2_hands_free", false)
        val box=AlertDialog.Builder(this).setCustomTitle(sectionHeader("Menú principal", "BOBIK"))
            .setItems(arrayOf("Conversar", if(handsFree) "Desactivar manos libres" else "Activar manos libres · di BOBIK", "Modo Live", "Temporizadores, alarmas y recordatorios", "Mis recetas", "Lista de la compra", "Ajustes", "Vistas locales", "Ayuda sin tocar la pantalla", "Volver al inicio")) { _,i ->
                when(i) {
                    0 -> { dialog=null; boxlessChat() }
                    1 -> setHandsFree(!handsFree)
                    2 -> liveSettings()
                    3 -> assistantActions.execute(org.json.JSONObject().put("type", "agenda"))
                    4 -> assistantActions.execute(org.json.JSONObject().put("type", "recipes"))
                    5 -> assistantActions.execute(org.json.JSONObject().put("type", "shopping_list"))
                    6 -> { dialog=null; settingsMenu() }
                    7 -> startActivity(Intent(this,ShowcaseActivity::class.java))
                    8 -> touchlessHelp()
                    else -> returnHome()
                }
            }.setNegativeButton("Volver",null).create()
        dialog=box
        routeVolumeKeys(box)
        box.setOnDismissListener { if(dialog===box) dialog=null }
        box.show()
    }

    /** This is called inside the active voice turn: keep it alive for its spoken confirmation. */
    private fun navigateAssistant(destination: String): String? = when (destination) {
        "home" -> { returnHome(false); "Ya estás en el inicio." }
        "back" -> {
            when {
                calibration != null -> { calibration?.dismiss(); calibration = null }
                dialog?.isShowing == true -> { chatOutput = null; dialog?.dismiss() }
                assistantActions.closePanel() -> Unit
                else -> returnHome(false)
            }
            "He vuelto atrás."
        }
        "menu" -> { homeMenu(false); "Menú abierto. Puedes pedirme una opción por voz o mantener volumen menos para volver." }
        "help" -> { touchlessHelp(); "Pulsa volumen más para hablar. Mantén volumen menos para volver al inicio. Puedes decir salir, atrás, mis recetas o busca en internet." }
        "recipes", "agenda", "shopping_list" -> {
            returnHome(false)
            assistantActions.execute(org.json.JSONObject().put("type", if(destination == "recipes") "recipes" else destination))
        }
        "settings", "voice_settings", "connection_settings", "display_settings", "system_settings" -> {
            returnHome(false)
            val folder = when(destination) {
                "voice_settings" -> "Voz"
                "connection_settings" -> "Conexión"
                "display_settings" -> "Pantalla"
                "system_settings" -> "Sistema"
                else -> null
            }
            settingsMenu(folder)
            "${if(folder == null) "Ajustes de BOBIK abiertos" else "Ajustes de ${folder.lowercase()} abiertos"}. Puedes decir salir, volver al inicio o abrir otra sección."
        }
        "button_settings" -> {
            returnHome(false)
            val editor=PhysicalButtonsDialog(this).show()
            dialog=editor
            routeVolumeKeys(editor)
            editor.setOnDismissListener { if(dialog===editor) dialog=null }
            "Indicaciones de botones abiertas. Mantén volumen menos para volver al inicio."
        }
        "live_settings" -> {
            returnHome(false)
            liveSettings()
            "Ajustes de Live abiertos. Di modo Live seguimiento, modo Live automático o desactiva Live."
        }
        "chat" -> {
            returnHome(false)
            boxlessChat()
            "Conversación abierta. Pulsa volumen más para hablar o di salir para volver al inicio."
        }
        "hands_free_on", "hands_free_off" -> {
            returnHome(false)
            setHandsFree(destination == "hands_free_on")
        }
        "screen_awake_on", "screen_awake_off" -> {
            returnHome(false)
            val enabled = destination == "screen_awake_on"
            prefs.edit().putBoolean("awake", enabled).apply()
            screenPolicy()
            if(enabled) "Pantalla siempre encendida activada mientras BOBIK esté abierto."
            else "Pantalla siempre encendida desactivada. BOBIK seguirá manteniéndola activa cuando haga falta para escuchar o responder."
        }
        "create_recipe" -> {
            returnHome(false)
            tapHandler.post { listenFromButton() }
            "Dime qué receta quieres crear y para cuántas personas."
        }
        else -> "No conozco esa pantalla. Di inicio, atrás, ajustes, mis recetas o lista de la compra."
    }

    private fun touchlessHelp() {
        dialog?.dismiss()
        val box = AlertDialog.Builder(this).setCustomTitle(sectionHeader("Ayuda", "BOBIK sin tocar la pantalla"))
            .setMessage("Vol +: hablar desde cualquier menú.\nVol −: detener la respuesta.\nMantener Vol −: cerrar menús y volver a la cara.\nVol + y Vol − juntos: No molestar; micro apagado y gato morado dormido. Repite ambos para despertar.\n\nDi «salir», «atrás», «inicio», «abre ajustes», «abre ajustes de voz», «abre modo Live», «activa manos libres», «mis recetas», «crea una receta de…» o «busca en internet…».\n\nDi «lista de la compra», «añade leche a la lista de la compra» o «quita leche de la lista de la compra».\n\nEncendido conserva su función de Android.")
            .setNegativeButton("Volver", null).create()
        dialog = box
        routeVolumeKeys(box)
        box.setOnDismissListener { if (dialog === box) dialog = null }
        box.show()
    }
    private fun liveSettings() {
        val modes = arrayOf("follow_up", "auto", "off")
        val labels = arrayOf("Esperar 8 segundos tras responder", "Auto · escucha continua con BOBIK abierto", "Desactivado · pedir BOBIK cada vez")
        val box = AlertDialog.Builder(this).setCustomTitle(sectionHeader("Ajustes · Live", "Modo Live"))
            .setSingleChoiceItems(labels, modes.indexOf(voice.getLiveMode()).coerceAtLeast(0)) { box, index ->
                voice.setLiveMode(modes[index])
                box.dismiss()
            }.setNegativeButton("Volver", null).create()
        dialog = box
        routeVolumeKeys(box)
        box.setOnDismissListener { if (dialog === box) dialog = null }
        box.show()
    }
    private fun dp(n:Int) = (n*resources.displayMetrics.density).toInt()

    private fun sectionHeader(section: String, title: String) = LinearLayout(this).apply {
        orientation = LinearLayout.VERTICAL
        setPadding(dp(20), dp(12), dp(20), dp(8))
        addView(SectionIndicator(this@MainActivity, section), LinearLayout.LayoutParams(-2, -2))
        addView(TextView(this@MainActivity).apply {
            text = title; textSize = 18f; setTextColor(Color.rgb(236,246,255))
            typeface = android.graphics.Typeface.create("sans-serif-medium", android.graphics.Typeface.NORMAL)
            setPadding(0, dp(5), 0, 0)
        })
    }

    private fun showLink(value:String) {
        link=if(doNotDisturb) "No molestar · + y − juntos para despertar" else value
        overlay.show(link, asleep)
        if (listenOnConnect && resumed && voice.isReadyForTurn()) {
            listenOnConnect=false
            tapHandler.removeCallbacks(listenTimeout)
            val generation=listenGeneration
            tapHandler.post {
                if (generation==listenGeneration && resumed && calibration==null) listenFromButton()
            }
        }
    }

    private fun listenFromButton() {
        if (!resumed || calibration!=null || doNotDisturb) return
        resetSettingsTaps()
        gyroManager.wake()
        car.halt()
        if (prefs.getBoolean("legacy_voice",false)) {
            showLink("Selecciona Server 2 en Ajustes para hablar con Vol +")
            return
        }
        // Pulsar Escuchar habilita la captura manual, sin activar escucha continua.
        prefs.edit().putBoolean("mic",true).apply {
            if (!prefs.contains("server2_speak")) putBoolean("server2_speak",true)
        }.apply()
        if (!canRecordAudio() && Build.VERSION.SDK_INT >= 23) {
            if (listenAfterPermission) return
            listenAfterPermission=true
            requestPermissions(arrayOf(Manifest.permission.RECORD_AUDIO),4)
            return
        }
        if (!voice.isReadyForTurn()) {
            listenOnConnect=true
            tapHandler.removeCallbacks(listenTimeout)
            tapHandler.postDelayed(listenTimeout,12000L)
            showLink("Conectando con el PC para escuchar…")
            return
        }
        listenOnConnect=false
        tapHandler.removeCallbacks(listenTimeout)
        voice.startTurn()
    }

    private fun routeVolumeKeys(box: android.app.Dialog, allowVoice: Boolean = false) {
        box.setOnKeyListener { _,_,event -> handleVolumeKey(event,allowVoice) }
    }

    private fun showDoNotDisturb() {
        voiceMode = ""; baseMode = "no_molestar"; asleep = true
        face.setMode("no_molestar"); face.level = 0f; face.clearTarget()
        showLink("No molestar · + y − juntos para despertar")
        screenPolicy()
    }

    private fun setDoNotDisturb(enabled: Boolean) {
        cancelPendingListen()
        tapHandler.removeCallbacks(volumeListen)
        tapHandler.removeCallbacks(volumeEscape)
        val old = doNotDisturb
        val edit = prefs.edit().putBoolean("do_not_disturb", enabled)
        if (enabled) {
            if (!old) edit.putBoolean("dnd_restore_mic", prefs.getBoolean("mic", false))
            edit.putBoolean("mic", false)
        } else edit.putBoolean("mic", prefs.getBoolean("dnd_restore_mic", false))
        edit.commit()
        chatOutput = null; dialog?.dismiss(); calibration?.dismiss(); calibration = null
        assistantActions.closePanel()
        voice.disconnect(); car.halt()
        if (enabled) {
            stopService(Intent(this, AssistantAlarmService::class.java))
            val notifications = getSystemService(Context.NOTIFICATION_SERVICE) as android.app.NotificationManager
            AssistantSchedule.events(this).filter { it.state == "ringing" }.forEach { event ->
                notifications.cancel(event.id, AssistantSchedule.NOTIFICATION_ID)
            }
            gyroManager.stop(); faces.stop(); showDoNotDisturb()
        } else {
            asleep = false; baseMode = "normal"; voiceMode = ""
            face.setMode("normal"); gyroManager.start(); startFaces()
            voice.connect(); screenPolicy(); showLink("No molestar desactivado · Vol + para hablar")
        }
        android.util.Log.i("BobikDnd", if (enabled) "No molestar activo; micro apagado" else "No molestar desactivado")
    }

    private fun handleVolumeKey(event: KeyEvent, allowVoice: Boolean = true): Boolean {
        val code=event.keyCode
        if (code!=KeyEvent.KEYCODE_VOLUME_UP && code!=KeyEvent.KEYCODE_VOLUME_DOWN) return false
        when (event.action) {
            KeyEvent.ACTION_DOWN -> if (event.repeatCount==0 && volumePresses.add(code)) {
                physicalHints.press(code)
                if (volumePresses.contains(KeyEvent.KEYCODE_VOLUME_UP) && volumePresses.contains(KeyEvent.KEYCODE_VOLUME_DOWN)) {
                    if (!volumeChordHandled) {
                        volumeChordHandled = true
                        tapHandler.removeCallbacks(volumeListen)
                        tapHandler.removeCallbacks(volumeEscape)
                        setDoNotDisturb(!doNotDisturb)
                    }
                    return true
                }
                if (volumeChordHandled || doNotDisturb) return true
                if (code == KeyEvent.KEYCODE_VOLUME_DOWN) {
                    volumeEscapeHandled = false
                    tapHandler.removeCallbacks(volumeEscape)
                    tapHandler.postDelayed(volumeEscape, 650L)
                }
                if (resumed) {
                    listenGeneration++
                    if (code==KeyEvent.KEYCODE_VOLUME_UP) {
                        // A broken touchscreen must never trap the user in a dialog.
                        // Small chord window: two keys must never start a voice turn.
                        tapHandler.removeCallbacks(volumeListen)
                        tapHandler.postDelayed(volumeListen, 180L)
                    }
                    else {
                        listenOnConnect=false; listenAfterPermission=false
                        tapHandler.removeCallbacks(listenTimeout)
                        voice.cancelTurn()
                    }
                }
            }
            KeyEvent.ACTION_UP -> {
                if (code == KeyEvent.KEYCODE_VOLUME_DOWN) {
                    tapHandler.removeCallbacks(volumeEscape)
                    // Some devices deliver a down/up pair without repeat events.
                    if (!event.isCanceled && !doNotDisturb && !volumeChordHandled && !volumeEscapeHandled && event.eventTime - event.downTime >= 650L && volumePresses.contains(code)) {
                        volumeEscape.run()
                    }
                }
                volumePresses.remove(code)
                if (volumePresses.isEmpty()) volumeChordHandled = false
                physicalHints.release(code)
            }
        }
        // Consumir también repeticiones y eventos huérfanos: Android no cambia el volumen.
        return true
    }

    private fun screenPolicy() {
        if (doNotDisturb) { window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON); return }
        val handsFree = prefs.getBoolean("server2_hands_free", false) && prefs.getBoolean("mic", false) && !prefs.getBoolean("legacy_voice", false)
        if (prefs.getBoolean("awake", false) || handsFree || !asleep || voiceMode.isNotEmpty())
            window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        else window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
    }

    private fun setHandsFree(enabled: Boolean): String {
        if (doNotDisturb) return "No molestar está activo. Pulsa + y − juntos para despertar."
        if(enabled && prefs.getBoolean("legacy_voice", false)) {
            android.widget.Toast.makeText(this,"Selecciona Server 2 en Ajustes para usar manos libres",android.widget.Toast.LENGTH_LONG).show()
            return "Selecciona Server 2 en los ajustes de conexión para usar manos libres."
        }
        prefs.edit().putBoolean("server2_hands_free",enabled).apply()
        if(enabled) prefs.edit().putBoolean("mic",true).putBoolean("server2_speak",true).apply()
        voice.setHandsFreeEnabled(enabled)
        screenPolicy()
        if(enabled && !canRecordAudio() && Build.VERSION.SDK_INT >= 23)
            requestPermissions(arrayOf(Manifest.permission.RECORD_AUDIO),3)
        else if(enabled && resumed) voice.startHandsFree()
        else if(!enabled) showLink("Manos libres desactivado")
        return when {
            !enabled -> "Manos libres desactivado. Puedes seguir hablando con volumen más."
            !canRecordAudio() -> "Manos libres activado, pero falta conceder el permiso de micrófono de Android."
            else -> "Manos libres activado. Di BOBIK y espera al aviso de escucha."
        }
    }

    private fun privateIp(s:String):Boolean {
        val n=s.split('.')
        if(n.size!=4 || !n.all { it.toIntOrNull() in 0..255 && it.toInt().toString()==it }) return false
        return n.last().toInt() in 1..254 && (n[0]=="10" || n[0]=="192" && n[1]=="168" || n[0]=="172" && n[1].toInt() in 16..31)
    }

    private fun settingsMenu(initialFolder: String? = null) {
        if(dialog!=null || calibration!=null) return
        cancelPendingListen()
        resetSettingsTaps()
        car.halt()
        gyroManager.wake()
        val grid=LinearLayout(this).apply {
            orientation=LinearLayout.VERTICAL
            setPadding(dp(16),0,dp(16),dp(8))
        }
        val back=Button(this).apply { text="‹  Todas las carpetas"; isAllCaps=false; minHeight=dp(48) }
        grid.addView(back)
        val folderTitle=TextView(this).apply {
            textSize=16f; setTextColor(Color.rgb(148,218,250)); setPadding(dp(4),dp(6),dp(4),dp(10))
        }
        grid.addView(folderTitle)
        fun section()=LinearLayout(this).apply {
            orientation=LinearLayout.VERTICAL
            grid.addView(this,LinearLayout.LayoutParams(-1,-2))
        }
        val landing=section()
        val connection=section()
        val voiceSettings=section()
        val displaySettings=section()
        val systemSettings=section()
        val sections=mapOf("Conexión" to connection,"Voz" to voiceSettings,"Pantalla" to displaySettings,"Sistema" to systemSettings)
        val scroll=ScrollView(this).apply { addView(grid) }
        val locationIndicator = SectionIndicator(this, "Ajustes")
        var selectedFolder:String?=null
        fun showFolder(name:String?) {
            currentFocus?.clearFocus()
            (getSystemService(Context.INPUT_METHOD_SERVICE) as android.view.inputmethod.InputMethodManager)
                .hideSoftInputFromWindow(grid.windowToken,0)
            selectedFolder=name
            locationIndicator.showSection(if (name == null) "Ajustes" else "Ajustes · $name")
            landing.visibility=if(name==null) View.VISIBLE else View.GONE
            sections.forEach { (title,view) -> view.visibility=if(title==name) View.VISIBLE else View.GONE }
            back.visibility=if(name==null) View.GONE else View.VISIBLE
            folderTitle.text=name ?: "Elige una carpeta de ajustes"
            scroll.post { scroll.scrollTo(0,0) }
        }
        back.setOnClickListener { showFolder(null) }
        fun landingAction(title:String, summary:String, action:()->Unit) {
            landing.addView(Button(this).apply {
                text="$title   ›\n$summary"; isAllCaps=false; textSize=15f
                gravity=android.view.Gravity.START or android.view.Gravity.CENTER_VERTICAL
                setPadding(dp(16),dp(10),dp(16),dp(10)); minHeight=dp(66)
                setOnClickListener { action() }
            },LinearLayout.LayoutParams(-1,-2).apply { bottomMargin=dp(4) })
        }
        landingAction("Conexión","PC, ESP32, WiFi y credenciales") { showFolder("Conexión") }
        landingAction("Voz","Micrófono, respuestas y calibración") { showFolder("Voz") }
        landingAction("Pantalla","Mantener la pantalla encendida") { showFolder("Pantalla") }
        landingAction("Sistema","Demostración y ajustes de Android") { showFolder("Sistema") }
        landingAction("Botones físicos","Ubicar botones y sus indicaciones") {
            dialog?.dismiss()
            val editor=PhysicalButtonsDialog(this).show()
            routeVolumeKeys(editor)
            dialog=editor
            editor.setOnDismissListener { if(dialog===editor) dialog=null }
        }
        landingAction("Conversar","Abrir conversación con Server 2") { boxlessChat() }
        landingAction("Vistas locales","Explorar las vistas de BOBIK") {
            dialog?.dismiss()
            startActivity(Intent(this,ShowcaseActivity::class.java))
        }
        fun field(title:String, key:String, fallback:String): EditText {
            val id = View.generateViewId()
            connection.addView(TextView(this).apply {
                text=title; textSize=13f; labelFor=id; setTextColor(Color.rgb(148,218,250))
            })
            return EditText(this).apply {
                this.id=id
                setText(prefs.getString(key,fallback)); setSingleLine(); minHeight=dp(48); textSize=17f
                inputType=android.text.InputType.TYPE_CLASS_PHONE
                setSelectAllOnFocus(true); connection.addView(this)
            }
        }
        fun toggle(parentView:LinearLayout,key:String, title:String) = CheckBox(this).apply {
            text=title; textSize=14f; isChecked=prefs.getBoolean(key,false); minHeight=dp(48); parentView.addView(this)
        }
        val pc=field("PC antiguo   /   IPv4  ·  ${BuildConfig.PC_PORT}","pc",BuildConfig.PC_IP)
        val esp=field("ESP32   /   IPv4 en casa","esp",BuildConfig.CAR_IP)
        val legacy=toggle(connection,"legacy_voice","Servidor antiguo (WebSocket)")
        val wifi=toggle(connection,"server2_wifi","Server 2 por WiFi HTTPS (sin marcar: USB)")
        val url=field("Server 2 WiFi · https://IP:9443","server2_url","").apply { inputType=android.text.InputType.TYPE_CLASS_TEXT or android.text.InputType.TYPE_TEXT_VARIATION_URI }
        val pin=field("Huella SHA256 del certificado PC","server2_pin","").apply { inputType=android.text.InputType.TYPE_CLASS_TEXT; textSize=12f }
        val token=field("Token del dispositivo · vacío conserva el guardado","unused_token","").apply {
            inputType=android.text.InputType.TYPE_CLASS_TEXT or android.text.InputType.TYPE_TEXT_VARIATION_PASSWORD
            if (Build.VERSION.SDK_INT >= 26) importantForAutofill=View.IMPORTANT_FOR_AUTOFILL_NO_EXCLUDE_DESCENDANTS
        }
        val mic=toggle(voiceSettings,"mic","Permitir micrófono del móvil al PC")
        val speak=toggle(voiceSettings,"server2_speak","Leer respuestas con voz del PC")
        val handsFree=toggle(voiceSettings,"server2_hands_free","Manos libres · activar al decir BOBIK")
        voiceSettings.addView(Button(this).apply {
            text="Modo Live · continuar después de responder"; isAllCaps=false
            setOnClickListener { liveSettings() }
        })
        handsFree.setOnCheckedChangeListener { _, enabled ->
            if(enabled) { mic.isChecked=true; speak.isChecked=true }
        }
        mic.setOnCheckedChangeListener { _, enabled -> if(!enabled) handsFree.isChecked=false }
        speak.setOnCheckedChangeListener { _, enabled -> if(!enabled) handsFree.isChecked=false }
        voiceSettings.addView(TextView(this).apply {
            text="Con BOBIK abierto, el micrófono escucha la activación. Di «BOBIK», espera a «Escuchando» y haz tu pregunta. El PC reconoce tu voz y genera la respuesta; el móvil la reproduce. Al salir o apagar la pantalla se detiene."
            textSize=13f; setPadding(dp(4),dp(4),dp(4),dp(10))
        })
        voiceSettings.addView(Button(this).apply {
            text="Conversar con Server 2"; isAllCaps=false
            setOnClickListener { boxlessChat() }
        })
        connection.addView(TextView(this).apply {
            setText(R.string.private_network); textSize=12f
            setTextColor(Color.rgb(164,185,205)); setPadding(dp(4),0,0,dp(6))
        })
        voiceSettings.addView(Button(this).apply {
            text="Calibrar BOBIK con este móvil"; isAllCaps=false
            setOnClickListener {
                val changed = pc.text.toString().trim() != prefs.getString("pc",BuildConfig.PC_IP) ||
                    esp.text.toString().trim() != prefs.getString("esp",BuildConfig.CAR_IP) ||
                    legacy.isChecked != prefs.getBoolean("legacy_voice",false) ||
                    wifi.isChecked != prefs.getBoolean("server2_wifi",false) ||
                    mic.isChecked != prefs.getBoolean("mic",false) ||
                    speak.isChecked != prefs.getBoolean("server2_speak",false) ||
                    handsFree.isChecked != prefs.getBoolean("server2_hands_free",false) ||
                    url.text.toString().trim().trimEnd('/') != prefs.getString("server2_url","") ||
                    pin.text.toString().replace(":", "").trim().lowercase() != prefs.getString("server2_pin","") ||
                    token.text.toString().isNotBlank()
                when {
                    changed -> android.widget.Toast.makeText(this@MainActivity,"Pulsa Guardar y vuelve a abrir Calibrar para usar estos ajustes",android.widget.Toast.LENGTH_LONG).show()
                    legacy.isChecked -> android.widget.Toast.makeText(this@MainActivity,"Desmarca Servidor antiguo y guarda para calibrar con Server 2",android.widget.Toast.LENGTH_LONG).show()
                    else -> openCalibration()
                }
            }
        })
        val awake=toggle(displaySettings,"awake","Pantalla siempre encendida")
        fun shortcut(title:String, target:Intent) {
            systemSettings.addView(Button(this).apply {
                text=title; isAllCaps=false; minHeight=dp(50)
                textSize=14f
                setTextColor(Color.rgb(211,237,255))
                backgroundTintList=android.content.res.ColorStateList.valueOf(Color.rgb(27,53,72))
                setOnHoverListener { view,e -> view.alpha=if(e.action==MotionEvent.ACTION_HOVER_EXIT) 1f else .77f; false }
                setOnClickListener {
                    dialog?.dismiss()
                    runCatching { startActivity(target) }.onFailure { startActivity(Intent(Settings.ACTION_SETTINGS)) }
                }
            })
        }
        shortcut(getString(R.string.demo_open),Intent(this,DemoActivity::class.java))
        shortcut("Pantalla de inicio",Intent(Settings.ACTION_HOME_SETTINGS))
        shortcut("Ajustes de Android",Intent(Settings.ACTION_SETTINGS))
        showFolder(initialFolder?.takeIf { it in sections })
        val header=LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(20), dp(12), dp(20), dp(8))
            addView(locationIndicator, LinearLayout.LayoutParams(-2, -2))
            addView(TextView(this@MainActivity).apply {
                text=getString(R.string.settings_title,link); textSize=18f; setTextColor(Color.rgb(236,246,255))
                typeface=android.graphics.Typeface.create("sans-serif-medium",android.graphics.Typeface.NORMAL)
                setPadding(0,dp(5),0,0)
            })
        }
        val box=AlertDialog.Builder(this).setCustomTitle(header)
            .setView(scroll)
            .setNegativeButton("Volver",null).setPositiveButton("Guardar",null).create()
        dialog=box
        routeVolumeKeys(box)
        box.setOnDismissListener { if(dialog===box) dialog=null }
        box.show()
        box.getButton(AlertDialog.BUTTON_NEGATIVE).setOnClickListener {
            if(selectedFolder!=null) showFolder(null) else box.dismiss()
        }
        box.setOnKeyListener { _,keyCode,event ->
            if (handleVolumeKey(event,false)) true
            else if(keyCode==android.view.KeyEvent.KEYCODE_BACK && selectedFolder!=null) {
                if(event.action==android.view.KeyEvent.ACTION_UP) showFolder(null)
                true
            } else false
        }
        box.window?.setBackgroundDrawable(GradientDrawable().apply {
            cornerRadius=dp(20).toFloat(); setColor(Color.rgb(12,22,33)); setStroke(dp(1),Color.rgb(40,63,81))
        })
        for (which in listOf(AlertDialog.BUTTON_NEGATIVE, AlertDialog.BUTTON_POSITIVE)) {
            box.getButton(which).apply {
                isAllCaps=false; minHeight=dp(48); minWidth=dp(90)
                setTextColor(if (which==AlertDialog.BUTTON_POSITIVE) Color.rgb(117,228,196) else Color.rgb(191,213,233))
            }
        }
        box.window?.setLayout(minOf(dp(680),resources.displayMetrics.widthPixels-dp(36)), -2)
        box.window?.setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_STATE_ALWAYS_HIDDEN or WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE)
        fun connectionError(input:EditText,message:String) {
            showFolder("Conexión")
            input.error=message
            input.requestFocus()
            input.post { scroll.smoothScrollTo(0,(connection.top+input.top-dp(32)).coerceAtLeast(0)) }
        }
        box.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener {
            if(handsFree.isChecked && legacy.isChecked) {
                showFolder("Conexión")
                android.widget.Toast.makeText(this,"Desmarca Servidor antiguo para usar manos libres con Server 2",android.widget.Toast.LENGTH_LONG).show()
                return@setOnClickListener
            }
            val server=pc.text.toString().trim(); val address=esp.text.toString().trim()
            val invalid=listOf(pc,esp).firstOrNull { !privateIp(it.text.toString().trim()) }
            if(invalid!=null) { connectionError(invalid,"Usa una IPv4 privada válida"); return@setOnClickListener }
            val endpoint=url.text.toString().trim().trimEnd('/')
            val fingerprint=pin.text.toString().replace(":", "").trim().lowercase()
            if(wifi.isChecked && !legacy.isChecked) {
                val parsed=runCatching { java.net.URI(endpoint) }.getOrNull()
                if(parsed==null || parsed.scheme!="https" || parsed.host.isNullOrBlank() || !parsed.path.isNullOrEmpty() || parsed.rawUserInfo!=null || parsed.query!=null || parsed.fragment!=null) {
                    connectionError(url,"Usa https://IP-del-PC:9443 sin ruta"); return@setOnClickListener
                }
                if(!fingerprint.matches(Regex("[a-f0-9]{64}"))) { connectionError(pin,"Copia la huella SHA256 de 64 caracteres del PC"); return@setOnClickListener }
            }
            val secret=token.text.toString().trim()
            try {
                if(secret.isNotEmpty()) MobileCredential.save(this,secret)
                if(wifi.isChecked && !legacy.isChecked && MobileCredential.read(this).isEmpty()) {
                    connectionError(token,"Introduce el token creado en el PC"); return@setOnClickListener
                }
            } catch(e:Exception) { connectionError(token,"Android no pudo proteger el token; vuelve a introducirlo"); return@setOnClickListener }
            prefs.edit().putString("pc",server).putString("esp",address).putBoolean("mic",mic.isChecked).putBoolean("awake",awake.isChecked)
                .putBoolean("legacy_voice",legacy.isChecked).putBoolean("server2_wifi",wifi.isChecked)
                .putBoolean("server2_speak",speak.isChecked).putString("server2_url",endpoint).putString("server2_pin",fingerprint).apply()
            prefs.edit().putBoolean("server2_hands_free",handsFree.isChecked).apply()
            car.setAddress(address)
            box.dismiss()
            reconnect()
            if(handsFree.isChecked && !canRecordAudio() && Build.VERSION.SDK_INT >= 23)
                requestPermissions(arrayOf(Manifest.permission.RECORD_AUDIO),3)
        }
    }

    private fun openCalibration() {
        cancelPendingListen()
        dialog?.dismiss()
        calibration?.dismiss()
        car.halt()
        voice.stopHandsFree()
        voice.cancelTurn()
        calibration = CalibrationDialog(this, voice, {
            if (Build.VERSION.SDK_INT >= 23 && !canRecordAudio())
                requestPermissions(arrayOf(Manifest.permission.RECORD_AUDIO), 2)
        }, { calibration = null; if(resumed) voice.startHandsFree() }).also { routeVolumeKeys(it.show()) }
    }

    private fun boxlessChat() {
        dialog?.dismiss()
        if(prefs.getBoolean("legacy_voice",false)) { showLink("Desmarca Servidor antiguo y guarda para usar Server 2"); return }
        car.halt()
        val body=LinearLayout(this).apply { orientation=LinearLayout.VERTICAL; setPadding(dp(20),dp(8),dp(20),dp(8)) }
        val output=TextView(this).apply { text="Escribe o graba un turno. El audio se procesa en el PC."; textSize=16f }
        chatOutput=output
        val compact = resources.configuration.screenHeightDp < 400
        body.addView(ScrollView(this).apply { addView(output) }, LinearLayout.LayoutParams(-1,dp(if(compact) 44 else 110)))
        val input=EditText(this).apply { hint="Mensaje para BOBIK"; maxLines=3; textSize=17f }
        body.addView(input)
        val buttons=LinearLayout(this)
        body.addView(buttons)
        fun action(label:String, run:()->Unit) {
            buttons.addView(Button(this).apply { text=label; isAllCaps=false; setOnClickListener { run() } }, LinearLayout.LayoutParams(0,dp(52),1f))
        }
        action("Enviar") { val text=input.text.toString(); if(text.isNotBlank()) { voice.sendText(text); input.setText("") } }
        action("Grabar") { voice.startTurn() }
        action("Terminar") { voice.stopTurn() }
        action("Detener") { cancelPendingListen(); voice.cancelTurn() }
        val content=ScrollView(this).apply { addView(body) }
        val box=AlertDialog.Builder(this).setCustomTitle(sectionHeader("Conversación", "Conversación · Server 2")).setView(content)
            .setPositiveButton("Cerrar",null).setNeutralButton("Reconectar") { _,_-> reconnect() }.create()
        dialog=box
        routeVolumeKeys(box,true)
        box.setOnDismissListener {
            if(chatOutput===output) { cancelPendingListen(); voice.cancelTurn(); chatOutput=null }
            if(dialog===box) dialog=null
        }
        box.show()
        box.window?.setLayout(minOf(dp(680),resources.displayMetrics.widthPixels-dp(24)),-2)
    }
    private val devices = object : InputManager.InputDeviceListener {
        override fun onInputDeviceAdded(id: Int) {}
        override fun onInputDeviceChanged(id: Int) = car.halt()
        override fun onInputDeviceRemoved(id: Int) {
            car.halt()
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        previous.get()?.finish()
        previous=java.lang.ref.WeakReference(this)

        // Solo se descarta el bloqueo no seguro en Android antiguo.
        @Suppress("DEPRECATION")
        window.addFlags(WindowManager.LayoutParams.FLAG_DISMISS_KEYGUARD)
        screenPolicy()

        val root = FrameLayout(this).apply {
            background=GradientDrawable().apply {
                gradientType=GradientDrawable.RADIAL_GRADIENT
                gradientRadius=resources.displayMetrics.heightPixels * .83f
                setColors(intArrayOf(Color.rgb(15,43,73), Color.rgb(7,12,19)))
            }
        }
        face = layoutInflater.inflate(R.layout.activity_main, root, false) as CatFaceView
        car.setAddress(prefs.getString("esp",BuildConfig.CAR_IP)!!)

        // VoiceClient: WebSocket al servidor PC + grabación/reproducción de audio
        voice = VoiceClient(this, ::showLink, { text, word, heard ->
            overlay.caption(face, text, word, heard, resumed)
            chatOutput?.text=(if(heard) "Tú: " else "BOBIK: ")+text
        }) { mode, level ->
            if (!resumed || doNotDisturb) return@VoiceClient
            if (mode != voiceMode) {
                voiceMode = mode
                if (mode.isNotEmpty()) gyroManager.wake()
                screenPolicy()
                face.setMode(mode.ifEmpty { baseMode })
            }
            face.level = level
        }

        gyroManager = GyroSensorManager(this) { modo ->
            if (doNotDisturb) return@GyroSensorManager
            baseMode = modo
            if (voiceMode.isEmpty())
                face.setMode(modo)
            asleep = modo == "dormido"
            overlay.show(link, asleep)
            screenPolicy()
            if (asleep) {
                faces.stop()
                face.clearTarget()
            } else {
                startFaces()
            }
        }

        faces = FaceWatcher({ x, y ->
            if (!doNotDisturb) { gyroManager.keepAwake(); face.lookAt(x, y) }
        }, {
            face.clearTarget()
        })

        val input = getSystemService(Context.INPUT_SERVICE) as InputManager
        input.registerInputDeviceListener(devices, null)

        if (Build.VERSION.SDK_INT >= 23 && (!canUseCamera() || !canRecordAudio())) {
            requestPermissions(arrayOf(Manifest.permission.CAMERA, Manifest.permission.RECORD_AUDIO), 1)
        }

        root.addView(face)
        overlay=FaceOverlay(this).apply { openMenu={ homeMenu() } }
        showLink(link)
        root.addView(overlay)
        physicalHints=PhysicalButtonHints(this) { listOf("escuchar", "detener · mantener: inicio", "sistema") }
        root.addView(physicalHints,FrameLayout.LayoutParams(-1,-1))
        assistantActions = AssistantActions(this, root, ::showLink)
        assistantActions.onNavigate = ::navigateAssistant
        voice.onAction = { action ->
            if (action.optString("type") in setOf("weather", "agenda", "list_schedules", "recipe", "recipes", "list_recipes", "recipe_open", "recipe_step", "search_results", "help", "shopping_list", "shopping_add", "shopping_remove", "shopping_check", "shopping_clear")) {
                // Move from chat to the requested panel without cancelling its spoken answer.
                chatOutput = null
                dialog?.dismiss()
            }
            assistantActions.execute(action)
        }
        setContentView(root)
        onBackPressedDispatcher.addCallback(this, object : androidx.activity.OnBackPressedCallback(true) {
            override fun handleOnBackPressed() { homeMenu() }
        })
        androidx.core.content.ContextCompat.registerReceiver(this,screenReceiver,
            IntentFilter(Intent.ACTION_SCREEN_OFF),androidx.core.content.ContextCompat.RECEIVER_NOT_EXPORTED)
    }

    override fun dispatchTouchEvent(ev:MotionEvent):Boolean {
        if (doNotDisturb) return true
        if (resumed && dialog==null && calibration==null) {
            val slop=android.view.ViewConfiguration.get(this).scaledTouchSlop
            when(ev.actionMasked) {
                MotionEvent.ACTION_DOWN -> {
                    tapHandler.removeCallbacks(openSettingsAfterTaps)
                    gyroManager.wake()
                    if(ev.eventTime-lastSettingsTap>2000L) resetSettingsTaps()
                    tapX=ev.x; tapY=ev.y; tapEligible=true
                }
                MotionEvent.ACTION_MOVE -> if(kotlin.math.abs(ev.x-tapX)>slop || kotlin.math.abs(ev.y-tapY)>slop) resetSettingsTaps()
                MotionEvent.ACTION_POINTER_DOWN, MotionEvent.ACTION_CANCEL -> resetSettingsTaps()
                MotionEvent.ACTION_UP -> {
                    if(tapEligible && ev.eventTime-ev.downTime<500L) {
                        lastSettingsTap=ev.eventTime
                        settingsTaps++
                        if(settingsTaps>=10) {
                            tapToast?.cancel()
                            tapToast=android.widget.Toast.makeText(this,"Deja de tocar para abrir el menú BOBIK",android.widget.Toast.LENGTH_SHORT)
                            tapToast?.show()
                            tapHandler.postDelayed(openSettingsAfterTaps,850L)
                        } else if(settingsTaps>=5) {
                            tapToast?.cancel()
                            tapToast=android.widget.Toast.makeText(this,"Quedan ${10-settingsTaps} toques para abrir Ajustes",android.widget.Toast.LENGTH_SHORT)
                            tapToast?.show()
                        }
                    } else resetSettingsTaps()
                    tapEligible=false
                }
            }
        }
        return super.dispatchTouchEvent(ev)
    }

    override fun onResume() {
        super.onResume()
        resumed = true
        if (intent.getBooleanExtra(EXTRA_DND, false)) {
            intent.removeExtra(EXTRA_DND)
            setDoNotDisturb(true)
        }
        if (intent.getBooleanExtra(EXTRA_HOME,false)) {
            intent.removeExtra(EXTRA_HOME)
            returnHome()
        }
        if (intent.getBooleanExtra(EXTRA_LISTEN,false)) {
            intent.removeExtra(EXTRA_LISTEN)
            listenGeneration++
            listenOnConnect=true
        }
        if (listenOnConnect) {
            tapHandler.removeCallbacks(listenTimeout)
            tapHandler.postDelayed(listenTimeout,12000L)
        }
        face.start()
        face.level = 0f
        if (!doNotDisturb) voice.connect()
        car.start()
        showBattery(registerReceiver(batteryReceiver, IntentFilter(Intent.ACTION_BATTERY_CHANGED)))
        androidx.core.content.ContextCompat.registerReceiver(this,networkReceiver,
            IntentFilter(android.net.ConnectivityManager.CONNECTIVITY_ACTION),androidx.core.content.ContextCompat.RECEIVER_NOT_EXPORTED)
        if (doNotDisturb) showDoNotDisturb() else gyroManager.start()
        physicalHints.invalidate()
        if(returnAfterScreenOff && !doNotDisturb) {
            returnAfterScreenOff=false
            homeMenu()
        }
    }

    override fun onPause() {
        resetSettingsTaps()
        tapHandler.removeCallbacks(volumeListen)
        tapHandler.removeCallbacks(volumeEscape)
        volumePresses.clear()
        physicalHints.clearPresses()
        if (!listenAfterPermission) {
            listenOnConnect=false
            listenGeneration++
        }
        tapHandler.removeCallbacks(listenTimeout)
        resumed = false
        calibration?.dismiss()
        voiceMode = ""
        voice.disconnect()
        car.stop()
        unregisterReceiver(batteryReceiver)
        unregisterReceiver(networkReceiver)
        faces.stop()
        face.clearTarget()
        gyroManager.stop()
        face.stop()
        super.onPause()
    }

    // El control del coche sigue funcionando sin servidor de voz.
    override fun dispatchGenericMotionEvent(event: MotionEvent): Boolean {
        if (doNotDisturb) { car.halt(); return true }
        if (Gamepad.isJoystick(event) && event.action == MotionEvent.ACTION_MOVE) {
            if (!resumed || !hasWindowFocus() || dialog!=null || calibration!=null) { car.halt(); return true }
            Gamepad.drive(event, car)
            if (car.left != 0 || car.right != 0) gyroManager.wake()
            return true
        }
        return super.dispatchGenericMotionEvent(event)
    }

    override fun dispatchKeyEvent(event: KeyEvent): Boolean {
        if (handleVolumeKey(event,dialog==null && calibration==null)) return true
        if(event.keyCode==KeyEvent.KEYCODE_MENU || event.keyCode==KeyEvent.KEYCODE_BUTTON_START) {
            if(event.action==KeyEvent.ACTION_UP && !event.isCanceled) homeMenu()
            return true
        }
        if (KeyEvent.isGamepadButton(event.keyCode) ||
            event.source and InputDevice.SOURCE_GAMEPAD == InputDevice.SOURCE_GAMEPAD) {
            return true
        }
        return super.dispatchKeyEvent(event)
    }


    private fun showBattery(intent: Intent?) {
        val level = intent?.getIntExtra(BatteryManager.EXTRA_LEVEL, -1) ?: -1
        val scale = intent?.getIntExtra(BatteryManager.EXTRA_SCALE, -1) ?: -1
        if (level >= 0 && scale > 0) {
            val pct = level * 100 / scale
            face.setBattery(pct)
            overlay.battery(pct, intent?.getIntExtra(BatteryManager.EXTRA_STATUS,-1)==BatteryManager.BATTERY_STATUS_CHARGING)
        }
    }

    private fun canUseCamera() = Build.VERSION.SDK_INT < 23 ||
        checkSelfPermission(Manifest.permission.CAMERA) == PackageManager.PERMISSION_GRANTED

    private fun canRecordAudio() = Build.VERSION.SDK_INT < 23 ||
        checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED

    private fun startFaces() {
        if (!resumed || asleep || doNotDisturb || !canUseCamera()) return
        faces.start(when (windowManager.defaultDisplay.rotation) {
            Surface.ROTATION_90 -> 90
            Surface.ROTATION_180 -> 180
            Surface.ROTATION_270 -> 270
            else -> 0
        })
    }

    override fun onRequestPermissionsResult(code: Int, permissions: Array<out String>, results: IntArray) {
        super.onRequestPermissionsResult(code, permissions, results)
        if (code == AssistantActions.NOTIFICATION_PERMISSION_REQUEST) {
            showLink(if (results.isNotEmpty() && results[0] == PackageManager.PERMISSION_GRANTED)
                "Notificaciones permitidas · repite el aviso que quieres crear"
                else "Concede las notificaciones para crear avisos")
            return
        }
        startFaces()
        if (code==4) {
            val requested=listenAfterPermission
            listenAfterPermission=false
            if (requested && canRecordAudio()) {
                listenOnConnect=true
                if (resumed) listenFromButton()
            } else if (requested) {
                listenOnConnect=false
                showLink("Concede el permiso de micrófono y pulsa Vol +")
            }
        }
        if(resumed && calibration==null && canRecordAudio() && prefs.getBoolean("server2_hands_free",false)) voice.startHandsFree()
    }

    override fun onWindowFocusChanged(hasFocus: Boolean) {
        super.onWindowFocusChanged(hasFocus)
        if (!hasFocus) {
            car.halt()
            tapHandler.removeCallbacks(volumeListen)
            tapHandler.removeCallbacks(volumeEscape)
            volumePresses.clear()
            volumeChordHandled = false
            if (::physicalHints.isInitialized) physicalHints.clearPresses()
        }
        if (hasFocus) {
            face.systemUiVisibility = (View.SYSTEM_UI_FLAG_FULLSCREEN
                or View.SYSTEM_UI_FLAG_HIDE_NAVIGATION
                or View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY)
        }
    }

    override fun onDestroy() {
        resetSettingsTaps()
        tapHandler.removeCallbacks(volumeListen)
        tapHandler.removeCallbacks(volumeEscape)
        tapHandler.removeCallbacks(listenTimeout)
        unregisterReceiver(screenReceiver)
        calibration?.dismiss()
        dialog?.dismiss()
        (getSystemService(Context.INPUT_SERVICE) as InputManager).unregisterInputDeviceListener(devices)
        voice.disconnect()
        if (::assistantActions.isInitialized) assistantActions.destroy()
        face.stop()
        super.onDestroy()
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        if (resumed && intent.getBooleanExtra(EXTRA_DND, false)) {
            intent.removeExtra(EXTRA_DND)
            setDoNotDisturb(true)
            return
        }
        if (resumed && intent.getBooleanExtra(EXTRA_HOME,false)) {
            intent.removeExtra(EXTRA_HOME)
            returnHome()
            voice.startHandsFree()
        }
        if (resumed && intent.getBooleanExtra(EXTRA_LISTEN,false)) {
            intent.removeExtra(EXTRA_LISTEN)
            listenGeneration++
            dialog?.dismiss()
            listenFromButton()
        }
    }
}
