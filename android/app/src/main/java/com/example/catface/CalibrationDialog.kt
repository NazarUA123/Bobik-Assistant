package com.example.catface

import android.Manifest
import android.app.Activity
import android.content.pm.PackageManager
import android.media.AudioFormat
import android.media.AudioRecord
import android.media.MediaRecorder
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import android.os.Build
import java.util.concurrent.atomic.AtomicBoolean
import android.widget.Button
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import androidx.appcompat.app.AlertDialog
import androidx.core.content.ContextCompat
import org.json.JSONObject
import java.io.ByteArrayOutputStream
import java.nio.ByteBuffer
import java.nio.ByteOrder
import kotlin.concurrent.thread

/** Each sample requires a press and an explicit save. Nothing is sent to STT or an LLM. */
class CalibrationDialog(
    private val activity: Activity,
    private val voice: VoiceClient,
    private val requestPermission: () -> Unit,
    private val closed: () -> Unit
) {
    private companion object { val recorderBusy = AtomicBoolean(false) }
    private val recorderLock = Any()
    private var activeRecorder: AudioRecord? = null
    private val ui = Handler(Looper.getMainLooper())
    private val counts = TextView(activity)
    private val message = TextView(activity)
    private val positive = Button(activity)
    private val negative = Button(activity)
    private val save = Button(activity)
    private val discard = Button(activity)
    private val train = Button(activity)
    private var box: AlertDialog? = null
    private var open = false
    private var generation = 0
    @Volatile private var capturing = false
    @Volatile private var captureGeneration = 0
    private var working = false
    private var uploading = false
    private var saveWhenStopped = false
    private var pending: ByteArray? = null
    private var kind = "positive"
    private var state: JSONObject? = null
    private val poll = object : Runnable {
        override fun run() {
            if (!open) return
            if (!working && !capturing && pending == null) refresh()
            ui.postDelayed(this, 3000)
        }
    }

    fun show(): AlertDialog {
        val body = LinearLayout(activity).apply {
            orientation = LinearLayout.VERTICAL
            val pad = (16 * resources.displayMetrics.density).toInt()
            setPadding(pad, pad, pad, pad)
        }
        body.addView(TextView(activity).apply {
            text = "Entrena con el micrófono de este teléfono. BOBIK: di la palabra una vez. SIN BOBIK: habla sin decirla o graba ruido habitual. Varía distancia y tono. Cada muestra dura 0,4–4 s. Se guarda solo en tu PC para entrenar openWakeWord."
        })
        body.addView(counts)
        body.addView(message)
        fun button(view: Button, label: String, action: () -> Unit) {
            view.text = label
            view.isAllCaps = false
            view.setOnClickListener { action() }
            body.addView(view)
        }
        button(positive, "Grabar BOBIK") { record("positive") }
        button(negative, "Grabar SIN BOBIK") { record("negative") }
        button(save, "Terminar y guardar en PC") {
            if (capturing) { saveWhenStopped = true; stopCapture(); update() }
            else upload()
        }
        button(discard, "Cancelar / descartar muestra") { cancelSample(); message.text = "Muestra descartada" }
        button(train, "Entrenar candidato (mínimo 20 de cada clase)") {
            working = true
            update()
            val ticket = generation
            voice.trainCalibration { result -> receive(ticket, result) }
        }
        val dialog = AlertDialog.Builder(activity).setTitle("Calibrar BOBIK · teléfono")
            .setView(ScrollView(activity).apply { addView(body) })
            .setPositiveButton("Cerrar", null).create()
        box = dialog
        open = true
        dialog.setOnDismissListener {
            open = false
            cancelSample()
            ui.removeCallbacksAndMessages(null)
            box = null
            closed()
        }
        dialog.show()
        update()
        poll.run()
        return dialog
    }

    fun dismiss() { box?.dismiss() }

    private fun update() {
        val data = state
        val training = data?.optJSONObject("training")
        val running = training?.optString("state") == "running"
        counts.text = if (data == null) "Consultando muestras…" else
            "BOBIK: ${data.optInt("positive")} · SIN BOBIK: ${data.optInt("negative")}\n" +
            "Entrenamiento: ${training?.optString("state", "idle")}\n" +
            training?.optString("detail", "").orEmpty() +
            if (data.optBoolean("candidate_ready")) "\nCandidato disponible; su activación requiere revisión en el PC." else ""
        val idle = !working && !capturing && !recorderBusy.get() && pending == null && !running
        positive.isEnabled = idle && data != null && data.optInt("positive") < 200
        negative.isEnabled = idle && data != null && data.optInt("negative") < 200
        save.isEnabled = !uploading && (capturing || pending != null)
        discard.isEnabled = capturing || pending != null || saveWhenStopped
        train.isEnabled = idle && data != null &&
            minOf(data.optInt("positive"), data.optInt("negative")) >= data.optInt("minimum_per_class", 20)
    }

    private fun refresh() {
        working = true
        update()
        val ticket = generation
        voice.calibrationStatus { result -> receive(ticket, result) }
    }

    private fun receive(ticket: Int, result: Result<JSONObject>) {
        if (!open || ticket != generation) return
        working = false
        uploading = false
        result.onSuccess { state = it }.onFailure { message.text = (it.message ?: "Error de conexión").take(180) }
        update()
    }

    private fun stopCapture() {
        capturing = false
        synchronized(recorderLock) { runCatching { activeRecorder?.stop() } }
    }

    private fun cancelSample() {
        generation++
        captureGeneration++
        stopCapture()
        saveWhenStopped = false
        pending = null
        working = false
        uploading = false
        update()
    }

    private fun record(label: String) {
        if (ContextCompat.checkSelfPermission(activity, Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
            message.text = "Autoriza el micrófono en Android y vuelve a pulsar Grabar."
            requestPermission()
            return
        }
        if (!open || working || capturing || pending != null || !recorderBusy.compareAndSet(false, true)) return
        kind = label
        pending = null
        saveWhenStopped = false
        capturing = true
        working = true
        val ticket = ++captureGeneration
        message.text = if (label == "positive") "Grabando: di BOBIK · máximo 4 s" else "Grabando: habla SIN BOBIK o graba ambiente · máximo 4 s"
        update()
        ui.postDelayed({ if (open && ticket == captureGeneration && capturing) stopCapture() }, 4000)
        thread(name = "Bobik-Calibration-Mic") {
            val result = runCatching {
              synchronized(PhoneMicrophone.lock) {
                if (ticket != captureGeneration || !capturing) return@synchronized ByteArray(0)
                val pcm = ByteArrayOutputStream(128000)
                var mic: AudioRecord? = null
                try {
                    val min = AudioRecord.getMinBufferSize(16000, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT)
                    check(min > 0) { "Micrófono no compatible con 16 kHz" }
                    mic = AudioRecord(MediaRecorder.AudioSource.MIC, 16000, AudioFormat.CHANNEL_IN_MONO,
                        AudioFormat.ENCODING_PCM_16BIT, maxOf(min * 2, 4096))
                    check(mic.state == AudioRecord.STATE_INITIALIZED) { "No se pudo abrir el micrófono" }
                    synchronized(recorderLock) {
                        if (ticket != captureGeneration || !capturing) return@runCatching ByteArray(0)
                        activeRecorder = mic
                        mic.startRecording()
                    }
                    check(mic.recordingState == AudioRecord.RECORDSTATE_RECORDING) { "No se pudo iniciar la grabación" }
                    val block = ByteArray(2048)
                    val deadline = SystemClock.elapsedRealtime() + 4000
                    while (capturing && ticket == captureGeneration && pcm.size() < 128000 && SystemClock.elapsedRealtime() < deadline) {
                        val size = minOf(block.size, 128000 - pcm.size())
                        val n = if (Build.VERSION.SDK_INT >= 23) mic.read(block, 0, size, AudioRecord.READ_NON_BLOCKING) else mic.read(block, 0, size)
                        if (!capturing || ticket != captureGeneration) break
                        if (n == 0) { Thread.sleep(10); continue }
                        check(n > 0 && n % 2 == 0) { "Error al grabar audio" }
                        pcm.write(block, 0, n)
                    }
                } finally {
                    synchronized(recorderLock) {
                        activeRecorder = null
                        runCatching { mic?.stop() }
                        mic?.release()
                    }
                    recorderBusy.set(false)
                }
                check(pcm.size() >= 12800) { "Muestra demasiado corta; graba al menos 0,4 s" }
                val raw = pcm.toByteArray()
                ByteBuffer.allocate(44 + raw.size).order(ByteOrder.LITTLE_ENDIAN).apply {
                    put("RIFF".toByteArray()).putInt(36 + raw.size).put("WAVEfmt ".toByteArray())
                    putInt(16).putShort(1).putShort(1).putInt(16000).putInt(32000).putShort(2).putShort(16)
                    put("data".toByteArray()).putInt(raw.size).put(raw)
                }.array()
              }
            }
            ui.post {
                if (!open) return@post
                if (ticket != captureGeneration) { update(); return@post }
                capturing = false
                working = false
                result.onSuccess {
                    pending = it
                    message.text = "Muestra lista (${(it.size - 44) / 32} ms). Guarda en el PC o descarta."
                    if (saveWhenStopped) upload()
                }.onFailure { message.text = (it.message ?: "Error de micrófono").take(180) }
                saveWhenStopped = false
                update()
            }
        }
    }

    private fun upload() {
        val audio = pending ?: return
        pending = null
        working = true
        uploading = true
        message.text = "Guardando muestra en el PC…"
        update()
        val ticket = generation
        voice.uploadCalibration(kind, audio) { result ->
            if (!open || ticket != generation) return@uploadCalibration
            message.text = if (result.isSuccess) "Muestra guardada en el PC" else "No se confirmó el guardado. Consulta el contador antes de volver a grabar."
            receive(ticket, result)
        }
    }
}
