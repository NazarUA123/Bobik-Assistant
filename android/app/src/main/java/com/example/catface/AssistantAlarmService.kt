package com.example.catface

import android.app.NotificationManager
import android.app.Service
import android.content.Intent
import android.media.AudioAttributes
import android.media.AudioManager
import android.media.MediaPlayer
import android.media.RingtoneManager
import android.os.Handler
import android.os.IBinder
import android.os.Looper
import android.os.PowerManager
import androidx.core.app.NotificationCompat

/** Only plays Android's configured alarm tone; no network or generated audio. */
class AssistantAlarmService : Service() {
    private var player: MediaPlayer? = null
    private var wakeLock: PowerManager.WakeLock? = null
    private val handler = Handler(Looper.getMainLooper())
    private var audio: AudioManager? = null
    private val focus = AudioManager.OnAudioFocusChangeListener { }
    private val timeout = Runnable {
        // Bound an unattended continuous alarm to ten minutes, while keeping its notification.
        player?.runCatching { stop() }
        stopSelf()
    }

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        if (getSharedPreferences("bobik", MODE_PRIVATE).getBoolean("do_not_disturb", false)) {
            stopSelf(); return START_NOT_STICKY
        }
        val active = AssistantSchedule.events(this).filter { it.state == "ringing" && it.kind != "reminder" }
        if (active.isEmpty()) { stopSelf(); return START_NOT_STICKY }
        AssistantSchedule.channels(this)
        val summary = NotificationCompat.Builder(this, AssistantSchedule.SERVICE_CHANNEL)
            .setSmallIcon(R.drawable.ic_assistant_alarm).setContentTitle("BOBIK · aviso sonando")
            .setContentText("${active.size} aviso(s) activo(s)")
            .setContentIntent(AssistantSchedule.screen(this, active.last().id))
            .setOngoing(true).setPriority(NotificationCompat.PRIORITY_LOW).setOnlyAlertOnce(true).build()
        try {
            startForeground(AssistantSchedule.SERVICE_ID, summary)
            val manager = getSystemService(NOTIFICATION_SERVICE) as NotificationManager
            active.forEach { event -> manager.notify(event.id, AssistantSchedule.NOTIFICATION_ID, AssistantSchedule.notification(this, event)) }
            if (player == null) startTone()
            else wakeLock?.acquire(10 * 60_000L + 5_000L)
        } catch (error: Exception) {
            android.util.Log.e("BobikAssistant", "No se pudo iniciar el sonido continuo", error)
            val manager = getSystemService(NOTIFICATION_SERVICE) as NotificationManager
            active.forEach { event ->
                try { manager.notify(event.id, AssistantSchedule.NOTIFICATION_ID, AssistantSchedule.notification(this, event, true)) }
                catch (_: SecurityException) { }
            }
            stopSelf()
            return START_NOT_STICKY
        }
        handler.removeCallbacks(timeout)
        handler.postDelayed(timeout, 10 * 60_000L)
        return START_STICKY
    }

    @Suppress("DEPRECATION")
    private fun startTone() {
        wakeLock = (getSystemService(POWER_SERVICE) as PowerManager).newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "BOBIK:AssistantAlarm").apply {
            setReferenceCounted(false)
            acquire(10 * 60_000L + 5_000L)
        }
        audio = getSystemService(AUDIO_SERVICE) as AudioManager
        audio?.requestAudioFocus(focus, AudioManager.STREAM_ALARM, AudioManager.AUDIOFOCUS_GAIN_TRANSIENT)
        val tone = RingtoneManager.getDefaultUri(RingtoneManager.TYPE_ALARM)
            ?: RingtoneManager.getDefaultUri(RingtoneManager.TYPE_NOTIFICATION)
            ?: throw IllegalStateException("El móvil no tiene sonido de alarma configurado")
        val next = MediaPlayer()
        try {
            next.setAudioAttributes(AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_ALARM).setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION).build())
            next.setDataSource(this, tone)
            next.isLooping = true
            next.prepare()
            next.start()
            player = next
        } catch (error: Exception) { next.release(); throw error }
    }

    @Suppress("DEPRECATION")
    override fun onDestroy() {
        handler.removeCallbacksAndMessages(null)
        player?.let { current ->
            try { current.stop() } catch (_: Exception) { }
            current.release()
        }
        player = null
        audio?.abandonAudioFocus(focus)
        wakeLock?.let { if (it.isHeld) it.release() }
        wakeLock = null
        stopForeground(true)
        super.onDestroy()
    }
}
