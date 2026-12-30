package com.example.catface

import android.media.AudioFormat
import android.media.AudioRecord
import android.media.AudioTrack
import android.media.MediaRecorder
import android.util.Log
import org.java_websocket.client.WebSocketClient
import org.java_websocket.handshake.ServerHandshake
import java.net.URI
import java.nio.ByteBuffer

/**
 * Cliente WebSocket para comunicación con el servidor BOBIK PC.
 * Usa Java-WebSocket (compatible con Android 5.1 API 21).
 */
class VoiceClient(private val onStateChange: (estado: String) -> Unit) {

    companion object {
        const val TAG = "CatFaceVoice"
        const val SAMPLE_RATE = 16000
    }

    private var webSocket: WebSocketClient? = null
    private var pcIp = "192.168.0.42"

    // Audio de entrada (grabación)
    private var audioRecord: AudioRecord? = null
    private var isRecording = false
    private var recordThread: Thread? = null

    // Audio de salida (reproducción)
    private var audioTrack: AudioTrack? = null

    // Estado
    private var estado = "IDLE"

    fun setPcIp(ip: String) {
        pcIp = ip
    }

    fun connect() {
        val url = "ws://$pcIp:8765/ws/voice"
        Log.i(TAG, "Conectando a WebSocket: $url")
        val self = this // capturar referencia a VoiceClient para el objeto anónimo
        try {
            val uri = URI(url)
            val client = object : WebSocketClient(uri) {
                override fun onOpen(handshake: ServerHandshake) {
                    Log.i(TAG, "WebSocket abierto")
                    self.webSocket = this
                    self.estado = "CONECTADO"
                    self.onStateChange(self.estado)
                    send("{\"type\":\"hello\",\"client_id\":\"android_${java.util.UUID.randomUUID()}\"}")
                }

                override fun onMessage(message: String) {
                    self.onWebSocketText(message)
                }

                override fun onMessage(bytes: ByteBuffer) {
                    // Audio de respuesta (TTS) - reproducir
                    val arr = ByteArray(bytes.remaining())
                    bytes.get(arr)
                    self.playAudio(arr)
                }

                override fun onClose(code: Int, reason: String, remote: Boolean) {
                    Log.i(TAG, "WebSocket cerrado: $code $reason")
                    self.webSocket = null
                    self.estado = "DESCONECTADO"
                    self.onStateChange(self.estado)
                }

                override fun onError(ex: Exception) {
                    Log.e(TAG, "WebSocket error", ex)
                    self.estado = "ERROR"
                    self.onStateChange(self.estado)
                }
            }
            client.connect()
        } catch (e: Exception) {
            Log.e(TAG, "Error creando WebSocket", e)
            estado = "ERROR"
            onStateChange(estado)
        }
    }

    fun disconnect() {
        stopRecording()
        webSocket?.close()
        webSocket = null
        estado = "DESCONECTADO"
        onStateChange(estado)
    }

    private fun onWebSocketText(text: String) {
        try {
            val json = org.json.JSONObject(text)
            val type = json.getString("type")
            when (type) {
                "connected" -> {
                    estado = "IDLE"
                    onStateChange(estado)
                }
                "transcription" -> {
                    val texto = json.optString("text", "")
                    Log.i(TAG, "Transcripción: $texto")
                    estado = "PROCESANDO"
                    onStateChange(estado)
                }
                "ai_response" -> {
                    val texto = json.optString("text", "")
                    Log.i(TAG, "Respuesta IA: $texto")
                    estado = "RECIBIENDO_RESPUESTA"
                    onStateChange(estado)
                }
                "audio_ready" -> {
                    estado = "REPRODUCIENDO"
                    onStateChange(estado)
                }
                "error" -> {
                    Log.e(TAG, "Error servidor: $text")
                    estado = "ERROR"
                    onStateChange(estado)
                }
                "pong" -> {
                    // heartbeat OK
                }
                else -> Log.d(TAG, "Mensaje WebSocket: $text")
            }
        } catch (e: Exception) {
            Log.e(TAG, "Error parseando WebSocket", e)
        }
    }

    // --- Grabación de audio ---
    fun startRecording() {
        if (isRecording) return
        isRecording = true
        estado = "GRABANDO"
        onStateChange(estado)

        recordThread = Thread {
            val bufferSize = AudioRecord.getMinBufferSize(SAMPLE_RATE,
                AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT)
            audioRecord = AudioRecord(
                MediaRecorder.AudioSource.MIC,
                SAMPLE_RATE,
                AudioFormat.CHANNEL_IN_MONO,
                AudioFormat.ENCODING_PCM_16BIT,
                bufferSize * 2
            )
            audioRecord?.startRecording()

            val buffer = ByteArray(bufferSize)
            while (isRecording) {
                val read = audioRecord?.read(buffer, 0, buffer.size) ?: 0
                if (read > 0) {
                    val pcm = buffer.copyOfRange(0, read)
                    // Enviar por WebSocket (binario)
                    webSocket?.send(ByteBuffer.wrap(pcm))
                    Thread.sleep(20)
                }
            }
            audioRecord?.stop()
            audioRecord?.release()
            audioRecord = null
        }
        recordThread?.start()
    }

    fun stopRecording() {
        isRecording = false
        recordThread?.join(2000)
        recordThread = null
        estado = "ENVIANDO"
        onStateChange(estado)
    }

    // --- Reproducción de audio ---
    private fun playAudio(pcmData: ByteArray) {
        estado = "REPRODUCIENDO"
        onStateChange(estado)

        Thread {
            try {
                val track = AudioTrack(
                    android.media.AudioManager.STREAM_MUSIC,
                    SAMPLE_RATE,
                    AudioFormat.CHANNEL_OUT_MONO,
                    AudioFormat.ENCODING_PCM_16BIT,
                    pcmData.size,
                    AudioTrack.MODE_STATIC
                )
                track.write(pcmData, 0, pcmData.size)
                track.play()
                // Calcular duración aproximada: bytes / (2 bytes por muestra * 16000 Hz) segundos
                val durationMs = (pcmData.size.toFloat() / 2.0f / SAMPLE_RATE * 1000).toLong() + 200
                Thread.sleep(durationMs.coerceAtLeast(500))
                track.stop()
                track.release()
            } catch (e: Exception) {
                Log.e(TAG, "Error reproduciendo audio", e)
            } finally {
                estado = "IDLE"
                onStateChange(estado)
            }
        }.start()
    }

    // --- Mensajes de control ---
    fun sendDrive(left: Int, right: Int) {
        webSocket?.send("{\"type\":\"drive\",\"left\":$left,\"right\":$right}")
    }

    fun sendStop() {
        webSocket?.send("{\"type\":\"stop\"}")
    }

    fun sendBattery(level: Int) {
        webSocket?.send("{\"type\":\"battery\",\"level\":$level}")
    }

    fun sendState(state: String) {
        webSocket?.send("{\"type\":\"state\",\"state\":\"$state\"}")
    }

    fun sendFace(x: Float, y: Float) {
        webSocket?.send("{\"type\":\"face\",\"x\":$x,\"y\":$y}")
    }

    fun isConnected(): Boolean = webSocket != null

    fun release() {
        disconnect()
    }
}
