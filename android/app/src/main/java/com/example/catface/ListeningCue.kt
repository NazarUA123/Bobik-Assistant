package com.example.catface

import android.media.AudioManager
import android.media.AudioFormat
import android.media.AudioTrack
import android.os.SystemClock
import android.util.Log
import kotlin.concurrent.thread
import kotlin.math.PI
import kotlin.math.exp
import kotlin.math.sin

/** Original rounded readiness sound. Uses the user's media volume and Android audio policy. */
internal class ListeningCue {
    @Volatile private var generation = 0
    @Volatile private var captureSuppressedUntil = 0L

    @Synchronized fun play() {
        val token = ++generation
        // Reserve the guard before scheduling playback, so a delayed worker cannot leak the cue.
        captureSuppressedUntil = Long.MAX_VALUE
        thread(name = "Bobik-Listening-Cue") {
            var track: AudioTrack? = null
            var played = false
            try {
                if (generation != token) return@thread
                val pcm = samples()
                @Suppress("DEPRECATION")
                val current = AudioTrack(AudioManager.STREAM_MUSIC, SAMPLE_RATE,
                    AudioFormat.CHANNEL_OUT_MONO, AudioFormat.ENCODING_PCM_16BIT,
                    pcm.size * 2, AudioTrack.MODE_STATIC)
                track = current
                check(current.state == AudioTrack.STATE_INITIALIZED) { "Salida de audio no disponible" }
                check(current.write(pcm, 0, pcm.size) == pcm.size) { "Aviso incompleto" }
                if (generation != token) return@thread
                current.play()
                played = true
                val deadline = SystemClock.elapsedRealtime() + DURATION_MS + 400L
                while (generation == token && current.playbackHeadPosition < pcm.size &&
                    SystemClock.elapsedRealtime() < deadline) SystemClock.sleep(10L)
                Log.i("BobikListeningCue", "Aviso de escucha reproducido")
            } catch (error: RuntimeException) {
                Log.w("BobikListeningCue", "Aviso de escucha no disponible", error)
            } finally {
                track?.let { current ->
                    runCatching { current.stop() }
                    runCatching { current.release() }
                }
                synchronized(this@ListeningCue) {
                    if (generation == token) {
                        captureSuppressedUntil = SystemClock.elapsedRealtime() + if (played) TAIL_MS else 0L
                    }
                }
            }
        }
    }

    fun suppressesCapture(): Boolean = SystemClock.elapsedRealtime() < captureSuppressedUntil

    @Synchronized fun stop() {
        ++generation
        // The owner worker stops/releases within its next 10 ms tick, without blocking the UI.
        captureSuppressedUntil = SystemClock.elapsedRealtime() + TAIL_MS + 10L
    }

    private fun samples(): ShortArray = ShortArray(SAMPLE_RATE * DURATION_MS / 1000) { index ->
        val t = index.toDouble() / SAMPLE_RATE
        val sweep = minOf(t, 0.130)
        val cycles = 660.0 * sweep + 0.5 * (220.0 / 0.130) * sweep * sweep +
            880.0 * maxOf(0.0, t - 0.130)
        val phase = 2.0 * PI * cycles
        val attack = sin(minOf(t / 0.008, 1.0) * PI / 2.0).let { it * it }
        val release = ((0.180 - t) / 0.040).coerceIn(0.0, 1.0).let { it * it }
        val envelope = attack * exp(-t / 0.065) * release
        ((0.42 * sin(phase) + 0.08 * sin(2.0 * phase)) * envelope * Short.MAX_VALUE).toInt().toShort()
    }

    private companion object {
        const val SAMPLE_RATE = 16000
        const val DURATION_MS = 180
        const val TAIL_MS = 120L
    }
}
