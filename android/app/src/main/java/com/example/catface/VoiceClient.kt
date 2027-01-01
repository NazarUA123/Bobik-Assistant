package com.example.catface

import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.media.AudioFormat
import android.media.AudioManager
import android.media.AudioRecord
import android.media.AudioTrack
import android.media.MediaRecorder
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import androidx.core.content.ContextCompat
import org.java_websocket.client.WebSocketClient
import org.java_websocket.drafts.Draft_6455
import org.java_websocket.handshake.ServerHandshake
import org.json.JSONObject
import java.net.URI
import java.nio.ByteBuffer
import java.util.UUID
import kotlin.concurrent.thread
import kotlin.math.sqrt

/** El teléfono intercambia PCM solo con el PC. No conoce la clave de Gemini. */
class VoiceClient(
    private val context: Context,
    private val status: (String) -> Unit,
    private val caption: (String, Int, Boolean) -> Unit,
    private val face: (String, Float) -> Unit
) {
    private val ui = Handler(Looper.getMainLooper())
    private val prefs = context.getSharedPreferences("bobik", Context.MODE_PRIVATE)
    private val server2 = Server2Client(context, status, caption, face)
    var onAction: (JSONObject) -> String?
        get() = server2.onAction
        set(value) { server2.onAction = value }
    fun setLiveMode(mode: String) = server2.setLiveMode(mode)
    fun getLiveMode(): String = server2.getLiveMode()
    fun newConversation() = server2.newConversation()
    private var usingServer2 = true
    fun sendText(text: String) { if (usingServer2 && !prefs.getBoolean("do_not_disturb", false)) server2.sendText(text) }
    fun startTurn() { if (usingServer2 && !prefs.getBoolean("do_not_disturb", false)) server2.startRecording() }
    fun stopTurn() { if (usingServer2) server2.stopRecording() }
    fun cancelTurn() { if (usingServer2) server2.cancelTurn() }
    fun setHandsFreeEnabled(enabled: Boolean) { server2.setHandsFreeEnabled(enabled && !prefs.getBoolean("legacy_voice", false) && !prefs.getBoolean("do_not_disturb", false)) }
    fun startHandsFree() { if (usingServer2 && !prefs.getBoolean("do_not_disturb", false)) server2.startHandsFree() }
    fun stopHandsFree() { server2.stopHandsFree() }
    fun isHandsFreeRunning(): Boolean = usingServer2 && server2.isHandsFreeRunning()
    fun isReadyForTurn(): Boolean = usingServer2 && server2.isReadyForTurn()
    fun calibrationStatus(done: (Result<JSONObject>) -> Unit) = server2.calibrationStatus(done)
    fun uploadCalibration(kind: String, audio: ByteArray, done: (Result<JSONObject>) -> Unit) = server2.uploadCalibration(kind, audio, done)
    fun trainCalibration(done: (Result<JSONObject>) -> Unit) = server2.trainCalibration(done)
    private val id = prefs.getString("device", null) ?: UUID.randomUUID().toString().also {
        prefs.edit().putString("device", it).apply()
    }
    private var connection: WebSocketClient? = null
    private var retry = 0
    private var active = false
    private var allowed = false
    private var recording = false
    private var fromPanel = false
    private var thinkGeneration = 0
    private var thinkWatchdog: Runnable? = null
    private var words = ""
    private var starts = IntArray(0)

    private fun clearWords() {
        words = ""
        starts = IntArray(0)
        caption("", -1, false)
    }
    private val audioLock = Any()
    @Volatile private var mode = ""
    @Volatile private var generation = 0

    private fun cancelThinkWatchdog() {
        thinkWatchdog?.let { ui.removeCallbacks(it) }
        thinkWatchdog = null
    }

    private fun beginThink(panel: Boolean) {
        thinkGeneration = ++generation
        recording = false
        fromPanel = panel
        setMode("pensar")
        status("Pensando")
        startThinkWatchdog()
    }

    /** Si el PC deja de responder, invalidar el turno y negociar de nuevo el permiso. */
    private fun startThinkWatchdog() {
        cancelThinkWatchdog()
        val task = Runnable {
            if (mode == "pensar" && generation == thinkGeneration) {
                generation++
                fromPanel = false
                setMode("")
                status("Sin respuesta del PC")
                connection?.close()
            }
        }
        thinkWatchdog = task
        ui.postDelayed(task, 48_000L)
    }

    private fun setMode(value: String) {
        if (value != "pensar") cancelThinkWatchdog()
        mode = value
        if (value.isEmpty()) clearWords()
        face(value, 0f)
    }

    fun connect() {
        if (prefs.getBoolean("do_not_disturb", false)) return
        usingServer2 = !prefs.getBoolean("legacy_voice", false)
        if (usingServer2) {
            server2.setHandsFreeEnabled(prefs.getBoolean("server2_hands_free", false) && prefs.getBoolean("mic", false))
            server2.connect()
            return
        }
        if (connection != null) return
        active = true
        val ip = prefs.getString("pc", BuildConfig.PC_IP)
        allowed = prefs.getBoolean("mic", false)
        status("Conectando")
        val url = URI("ws://$ip:${BuildConfig.PC_PORT}/ws/bobik")
        val ws = object : WebSocketClient(url, Draft_6455(), null, 6000) {
            override fun onOpen(handshake: ServerHandshake) {
                runCatching { send(id) }.onFailure { close() }
            }
            override fun onMessage(text: String) {
                val msg = runCatching { JSONObject(text) }.getOrNull() ?: return
                ui.post {
                    if (this@VoiceClient.connection !== this) return@post
                    retry = 0
                    when (msg.optString("type")) {
                        "hello" -> {
                            status("PC conectado")
                            runCatching {
                                send("captions")
                                send(if (allowed) "allow" else "deny")
                                send("panel_audio")
                            }.onFailure { close() }
                        }
                        "start" -> if (allowed && !recording && mode.isEmpty()) startRecording(this)
                        "stop" -> { generation++; recording=false; fromPanel=false; cancelThinkWatchdog(); setMode(""); status("PC conectado") }
                        "panel_think" -> if (!recording && mode.isEmpty()) beginThink(panel = true)
                        "listen" -> if (recording) { setMode("escuchar"); status("Escuchando") }
                        "heard" -> if (recording && mode == "escuchar") {
                            caption(msg.optString("text").take(2000), -1, true)
                        }
                        "words" -> if (mode == "pensar" && generation == thinkGeneration) {
                            val times = msg.optJSONArray("starts") ?: return@post
                            if (times.length() !in 1..2000) return@post
                            val marks = IntArray(times.length()) { times.optInt(it, -1) }
                            if (marks.indices.any { marks[it] !in 0..30000 || it > 0 && marks[it] < marks[it-1] }) return@post
                            starts = marks
                            words = msg.optString("text").take(8000)
                            caption(words, -1, false)
                        }
                        "think" -> if (recording) beginThink(panel = false)
                        "idle" -> if (recording) { setMode(""); status("Micrófono activo") }
                        // El STT puede fallar antes de recibir think. En reposo solo start abre el micro.
                        "resume" -> if (allowed && !fromPanel &&
                            (recording || (mode == "pensar" && generation == thinkGeneration))) {
                            resumeCapture(this)
                            val message=msg.optString("error").take(85)
                            ui.postDelayed({ if(this@VoiceClient.connection===this && recording && mode.isEmpty()) status("Mic · $message") }, 400)
                        }
                    }
                }
            }
            override fun onMessage(bytes: ByteBuffer) {
                if (bytes.remaining() !in 2..1440000 || bytes.remaining() % 2 != 0) return
                val pcm = ByteArray(bytes.remaining())
                bytes.get(pcm)
                ui.post {
                    if (this@VoiceClient.connection !== this) return@post
                    if (mode != "pensar" || generation != thinkGeneration) return@post
                    play(this, pcm)
                }
            }
            override fun onError(ex: Exception) { /* onClose programa el reintento */ }
            override fun onClose(code: Int, reason: String, remote: Boolean) {
                ui.post {
                    if (this@VoiceClient.connection !== this) return@post
                    this@VoiceClient.connection = null
                    generation++
                    recording=false
                    fromPanel=false
                    cancelThinkWatchdog()
                    status("Sin conexión")
                    setMode("")
                    if (active) ui.postDelayed({ if (active) this@VoiceClient.connect() }, 1000L shl (retry++).coerceAtMost(4))
                }
            }
        }
        ws.connectionLostTimeout = 15
        connection = ws
        ws.connect()
        ui.postDelayed({ if (connection===ws && !ws.isOpen) ws.close() }, 9000)
    }

    private fun resumeCapture(ws: WebSocketClient) {
        setMode("")
        runCatching { ws.send("ready") }.onSuccess { startRecording(ws) }.onFailure { ws.close() }
    }

    // RMS sobre PCM16 little-endian. Un máximo de unas 17 actualizaciones/s.
    private fun volume(bytes: ByteArray, start: Int, size: Int): Float {
        val end = (start + size).coerceAtMost(bytes.size)
        var energy = 0.0
        var i = start
        while (i + 1 < end) {
            val sample = (bytes[i].toInt() and 255) or (bytes[i + 1].toInt() shl 8)
            energy += sample.toDouble() * sample
            i += 2
        }
        return (sqrt(energy / maxOf(1, (end - start) / 2)) / 4800).toFloat().coerceIn(0f, 1f)
    }

    private fun startRecording(ws: WebSocketClient) {
        if (!allowed || !active || connection!==ws || !ws.isOpen) return
        recording=true
        val session = ++generation
        thread(name = "Bobik-Mic") {
          synchronized(audioLock) {
            var mic: AudioRecord? = null
            try {
                val mono = AudioFormat.CHANNEL_IN_MONO
                val format = AudioFormat.ENCODING_PCM_16BIT
                val min = AudioRecord.getMinBufferSize(16000, mono, format)
                check(min > 0)
                if (ContextCompat.checkSelfPermission(context, Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED)
                    throw SecurityException("Permiso de audio denegado")
                mic = AudioRecord(MediaRecorder.AudioSource.MIC, 16000, mono, format, maxOf(min * 2, 5760))
                check(mic.state == AudioRecord.STATE_INITIALIZED)
                if (generation != session) return@thread
                mic.startRecording()
                check(mic.recordingState == AudioRecord.RECORDSTATE_RECORDING)
                ws.send("recording")
                android.util.Log.i("Bobik", "AudioRecord activo: 16000 Hz mono PCM16")
                ui.post { if(session==generation) status("Micrófono activo") }
                var tick = 0
                val block = ByteArray(960) // 30 ms a 16 kHz
                while (generation == session && ws.isOpen) {
                    var offset = 0
                    while (offset < block.size) {
                        val n = mic.read(block, offset, block.size - offset)
                        check(n > 0)
                        offset += n
                    }
                    if (generation != session) break
                    if (!ws.hasBufferedData()) ws.send(block.copyOf())
                    if (mode == "escuchar" && tick++ % 2 == 0) {
                        val level = volume(block, 0, block.size)
                        ui.post { if (session == generation && mode == "escuchar") face(mode, level) }
                    }
                }
            } catch (e: Exception) {
                if (session == generation) {
                    runCatching { ws.send("mic_error") }
                    ui.post { if(session==generation) { recording=false; setMode(""); status("Error de micrófono") } }
                }
            } finally {
                runCatching { mic?.stop() }
                mic?.release()
                android.util.Log.i("Bobik", "Micrófono liberado")
            }
          }
        }
    }

    @Suppress("DEPRECATION")
    private fun play(ws: WebSocketClient, data: ByteArray) {
        val session = ++generation
        cancelThinkWatchdog()
        val times = starts
        val line = words
        if (line.isEmpty()) clearWords()
        setMode("hablar")
        status("Hablando")
        thread(name = "Bobik-Speaker") {
          synchronized(audioLock) {
            var player: AudioTrack? = null
            try {
                player = AudioTrack(AudioManager.STREAM_MUSIC, 24000, AudioFormat.CHANNEL_OUT_MONO,
                    AudioFormat.ENCODING_PCM_16BIT, data.size, AudioTrack.MODE_STATIC)
                check(player.write(data, 0, data.size) == data.size)
                if (session != generation) return@thread
                player.play()
                android.util.Log.i("Bobik", "AudioTrack activo: 24000 Hz")
                val until = SystemClock.elapsedRealtime() + data.size / 48 + 1200
                var index = -1
                var tick = 0
                while (generation == session && SystemClock.elapsedRealtime() < until) {
                    val pos = player.playbackHeadPosition * 2
                    if (pos >= data.size || player.playState != AudioTrack.PLAYSTATE_PLAYING) break
                    val level = volume(data, pos, 2400)
                    // El cabezal mide muestras reproducidas, incluso si el altavoz tarda en abrir.
                    val previous = index
                    while (index+1 < times.size && times[index+1] <= pos/48) index++
                    val changed = if (index != previous) index else -1
                    ui.post {
                        if (session != generation) return@post
                        face("hablar", level)
                        if (changed >= 0) caption(line, changed, false)
                    }
                    if (session == generation && ws.isOpen) runCatching {
                        if (changed >= 0) ws.send("word:$changed")
                        if (tick++ % 2 == 0 && !ws.hasBufferedData()) ws.send("level:${(level*100).toInt()}")
                    }
                    Thread.sleep(55)
                }
            } catch (e: Exception) {
                runCatching { ws.send("speaker_error") }
                android.util.Log.w("Bobik", "No se pudo reproducir la respuesta", e)
            } finally {
                runCatching { player?.stop() }
                player?.release()
                ui.postDelayed({
                    if (session != generation || connection !== ws) return@postDelayed
                    if (fromPanel) {
                        // Una consulta escrita nunca autoriza la captura de sonido.
                        fromPanel = false
                        setMode("")
                        status("PC conectado")
                        runCatching { ws.send("panel_done") }.onFailure { ws.close() }
                    } else resumeCapture(ws)
                }, 250)
            }
          }
        }
    }

    fun disconnect() {
        server2.disconnect()
        active = false
        recording = false
        fromPanel = false
        cancelThinkWatchdog()
        ui.removeCallbacksAndMessages(null)
        generation++
        mode = ""
        clearWords()
        val old = connection
        connection = null
        old?.close()
    }
}
