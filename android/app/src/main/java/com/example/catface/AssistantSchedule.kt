package com.example.catface

import android.app.AlarmManager
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.media.AudioAttributes
import android.media.RingtoneManager
import android.net.Uri
import android.os.Build
import android.os.SystemClock
import android.provider.Settings
import androidx.core.app.NotificationCompat
import org.json.JSONArray
import org.json.JSONObject

/** Separate preferences: scheduling never replaces BOBIK's settings. */
internal data class AssistantEvent(
    val id: String,
    val kind: String,
    val dueAt: Long,
    val title: String,
    val durationMs: Long = 0L,
    val state: String = "scheduled",
    val approximate: Boolean = false,
    val elapsedDueAt: Long = 0L,
    val armedElapsedAt: Long = 0L,
    val bootCount: Int = -1
) {
    fun json() = JSONObject().put("id", id).put("kind", kind).put("due_at_ms", dueAt)
        .put("title", title).put("duration_ms", durationMs).put("state", state)
        .put("approximate", approximate).put("elapsed_due_at", elapsedDueAt)
        .put("armed_elapsed_at", armedElapsedAt).put("boot_count", bootCount)

    companion object {
        fun read(json: JSONObject) = AssistantEvent(
            json.getString("id"), json.getString("kind"), json.getLong("due_at_ms"),
            json.getString("title"), json.optLong("duration_ms"),
            json.optString("state", "scheduled"), json.optBoolean("approximate"),
            json.optLong("elapsed_due_at"), json.optLong("armed_elapsed_at"), json.optInt("boot_count", -1)
        )
    }
}

internal object AssistantSchedule {
    const val FIRE = "com.example.catface.assistant.FIRE"
    const val STOP = "com.example.catface.assistant.STOP"
    const val SNOOZE = "com.example.catface.assistant.SNOOZE"
    const val CHANGED = "com.example.catface.assistant.CHANGED"
    const val EXTRA_ID = "event_id"
    const val NOTIFICATION_ID = 6501
    const val SERVICE_ID = 6502
    const val ALARM_CHANNEL = "bobik_assistant_alarm_v1"
    const val FALLBACK_CHANNEL = "bobik_assistant_alarm_fallback_v1"
    const val SERVICE_CHANNEL = "bobik_assistant_service_v1"
    private const val PREFS = "bobik_assistant_events_v1"

    @Synchronized fun events(context: Context): List<AssistantEvent> {
        val raw = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getString("events", "[]") ?: "[]"
        return try {
            val array = JSONArray(raw)
            (0 until array.length()).mapNotNull { index ->
                try { AssistantEvent.read(array.getJSONObject(index)) } catch (_: Exception) { null }
            }
        } catch (_: Exception) { emptyList() }
    }

    @Synchronized fun find(context: Context, id: String) = events(context).firstOrNull { it.id == id }

    @Synchronized fun save(context: Context, event: AssistantEvent) {
        val records = events(context).toMutableList()
        val index = records.indexOfFirst { it.id == event.id }
        if (index >= 0) records[index] = event else records.add(event)
        val json = JSONArray()
        records.forEach { json.put(it.json()) }
        check(context.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit().putString("events", json.toString()).commit()) {
            "No se pudo guardar la agenda en el móvil."
        }
        context.sendBroadcast(Intent(CHANGED).setPackage(context.packageName))
    }

    fun intent(context: Context, action: String, id: String) = Intent(context, AssistantAlarmReceiver::class.java)
        .setAction(action).setData(Uri.parse("bobik-assistant://event/$id/$action"))
        .putExtra(EXTRA_ID, id)

    fun pending(context: Context, action: String, id: String, dueAt: Long = 0L): PendingIntent = PendingIntent.getBroadcast(
        context, 0, intent(context, action, id).putExtra("scheduled_due_at", dueAt), PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
    )

    /** Returns the actual scheduling mode. setAndAllowWhileIdle is deliberately described as approximate. */
    fun arm(context: Context, event: AssistantEvent, afterBoot: Boolean = false): AssistantEvent {
        val alarms = context.getSystemService(Context.ALARM_SERVICE) as AlarmManager
        val now = System.currentTimeMillis()
        val elapsed = SystemClock.elapsedRealtime()
        // BOOT_COUNT is absent on old phones; BOOT_COMPLETED still resets those deadlines.
        val boot = try { Settings.Global.getInt(context.contentResolver, "boot_count", -1) } catch (_: SecurityException) { -1 }
        // Relative timers keep ticking if the user adjusts the wall clock while they run.
        val timer = event.kind == "timer"
        val sameBoot = !afterBoot && event.elapsedDueAt > 0L && elapsed >= event.armedElapsedAt &&
            ((boot >= 0 && boot == event.bootCount) || (boot < 0 && event.bootCount < 0))
        val dueAt = if (timer && sameBoot) now + (event.elapsedDueAt - elapsed) else event.dueAt
        val delay = maxOf(500L, if (timer && sameBoot) event.elapsedDueAt - elapsed else dueAt - now)
        val target = if (timer) elapsed + delay else now + delay
        val alarmType = if (timer) AlarmManager.ELAPSED_REALTIME_WAKEUP else AlarmManager.RTC_WAKEUP
        val operation = pending(context, FIRE, event.id, dueAt)
        var approximate = Build.VERSION.SDK_INT >= 31 && !alarms.canScheduleExactAlarms()
        if (!approximate) {
            try {
                if (Build.VERSION.SDK_INT >= 23) alarms.setExactAndAllowWhileIdle(alarmType, target, operation)
                else alarms.setExact(alarmType, target, operation)
            } catch (_: SecurityException) { approximate = true }
        }
        if (approximate) {
            if (Build.VERSION.SDK_INT >= 23) alarms.setAndAllowWhileIdle(alarmType, target, operation)
            else alarms.set(alarmType, target, operation)
        }
        return event.copy(dueAt = dueAt, state = "scheduled", approximate = approximate,
            elapsedDueAt = if (timer) target else 0L, armedElapsedAt = elapsed, bootCount = boot)
    }

    fun cancelAlarm(context: Context, id: String) {
        (context.getSystemService(Context.ALARM_SERVICE) as AlarmManager).cancel(pending(context, FIRE, id))
    }

    fun dismiss(context: Context, id: String, cancelled: Boolean = false) {
        val record = find(context, id) ?: return
        cancelAlarm(context, id)
        save(context, record.copy(state = if (cancelled) "cancelled" else "done"))
        (context.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager).cancel(id, NOTIFICATION_ID)
        if (events(context).none { it.state == "ringing" && it.kind != "reminder" }) context.stopService(Intent(context, AssistantAlarmService::class.java))
    }

    fun snooze(context: Context, id: String): AssistantEvent? {
        val record = find(context, id) ?: return null
        if (record.state != "ringing") return null
        val next = arm(context, record.copy(dueAt = System.currentTimeMillis() + 5 * 60_000L, elapsedDueAt = 0L))
        try { save(context, next) }
        catch (error: Exception) { cancelAlarm(context, id); throw error }
        (context.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager).cancel(id, NOTIFICATION_ID)
        if (events(context).none { it.state == "ringing" && it.kind != "reminder" }) context.stopService(Intent(context, AssistantAlarmService::class.java))
        return next
    }

    fun restore(context: Context, afterBoot: Boolean = false) {
        events(context).filter { it.state in setOf("scheduled", "pending") || (afterBoot && it.state == "ringing") }.forEach { record ->
            try { save(context, arm(context, record, afterBoot)) }
            catch (error: Exception) { android.util.Log.e("BobikAssistant", "No se pudo restaurar un aviso", error) }
        }
    }

    fun label(kind: String) = when (kind) {
        "timer" -> "Temporizador"
        "alarm" -> "Alarma"
        else -> "Recordatorio"
    }

    fun channels(context: Context) {
        if (Build.VERSION.SDK_INT < 26) return
        val manager = context.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
        manager.createNotificationChannel(NotificationChannel(ALARM_CHANNEL, "Alarmas y recordatorios de BOBIK", NotificationManager.IMPORTANCE_HIGH).apply {
            description = "Avisos programados; el servicio reproduce el sonido de alarma."
            setSound(null, null)
            enableVibration(true)
            lockscreenVisibility = android.app.Notification.VISIBILITY_PUBLIC
        })
        manager.createNotificationChannel(NotificationChannel(FALLBACK_CHANNEL, "Avisos cuando Android limita BOBIK", NotificationManager.IMPORTANCE_HIGH).apply {
            description = "Sonido del sistema si Android no permite mantener el aviso sonando."
            setSound(RingtoneManager.getDefaultUri(RingtoneManager.TYPE_ALARM), AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_ALARM).build())
            enableVibration(true)
        })
        manager.createNotificationChannel(NotificationChannel(SERVICE_CHANNEL, "Aviso activo de BOBIK", NotificationManager.IMPORTANCE_LOW).apply {
            setSound(null, null)
        })
    }

    fun screen(context: Context, id: String) = PendingIntent.getActivity(context, 0,
        Intent(context, AssistantAlarmActivity::class.java).setData(Uri.parse("bobik-assistant://screen/$id"))
            .putExtra(EXTRA_ID, id).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TOP),
        PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE)

    fun notification(context: Context, event: AssistantEvent, fallback: Boolean = false): android.app.Notification {
        channels(context)
        return NotificationCompat.Builder(context, if (fallback) FALLBACK_CHANNEL else ALARM_CHANNEL)
            .setSmallIcon(R.drawable.ic_assistant_alarm)
            .setContentTitle("${label(event.kind)} · ${event.title}")
            .setContentText(if (event.kind == "reminder") "Toca para ver o posponer el recordatorio" else if (fallback) "Toca para detener o posponer. Android ha limitado el sonido continuo." else "Toca para detener o posponer 5 minutos")
            .setStyle(NotificationCompat.BigTextStyle().bigText(event.title))
            .setCategory(NotificationCompat.CATEGORY_ALARM).setPriority(NotificationCompat.PRIORITY_MAX)
            .setVisibility(NotificationCompat.VISIBILITY_PUBLIC).setOngoing(true).setAutoCancel(false).setOnlyAlertOnce(true)
            .setContentIntent(screen(context, event.id))
            .addAction(0, "Detener", pending(context, STOP, event.id))
            .addAction(0, "Posponer 5 min", pending(context, SNOOZE, event.id))
            .apply {
                if (event.kind != "reminder") setFullScreenIntent(screen(context, event.id), true)
                if (Build.VERSION.SDK_INT < 26) {
                    setVibrate(longArrayOf(0, 450, 250, 450))
                    if (fallback) setSound(RingtoneManager.getDefaultUri(RingtoneManager.TYPE_ALARM), android.media.AudioManager.STREAM_ALARM)
                    else setSound(null)
                }
            }.build()
    }
}
