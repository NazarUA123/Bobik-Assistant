package com.example.catface

import android.app.NotificationManager
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.os.Build

/** AlarmManager targets this explicit receiver, including when the app process is absent. */
class AssistantAlarmReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        try {
            when (intent.action) {
                Intent.ACTION_BOOT_COMPLETED -> AssistantSchedule.restore(context, afterBoot = true)
                Intent.ACTION_TIME_CHANGED,
                Intent.ACTION_MY_PACKAGE_REPLACED,
                "android.app.action.SCHEDULE_EXACT_ALARM_PERMISSION_STATE_CHANGED" -> AssistantSchedule.restore(context)
                AssistantSchedule.STOP -> intent.getStringExtra(AssistantSchedule.EXTRA_ID)?.let { AssistantSchedule.dismiss(context, it) }
                AssistantSchedule.SNOOZE -> intent.getStringExtra(AssistantSchedule.EXTRA_ID)?.let { AssistantSchedule.snooze(context, it) }
                AssistantSchedule.FIRE -> fire(context, intent.getStringExtra(AssistantSchedule.EXTRA_ID) ?: return, intent.getLongExtra("scheduled_due_at", 0L))
            }
        } catch (error: Exception) {
            android.util.Log.e("BobikAssistant", "No se pudo entregar el aviso", error)
        }
    }

    private fun fire(context: Context, id: String, scheduledDueAt: Long) {
        val stored = AssistantSchedule.find(context, id) ?: return
        // STOP/SNOOZE racing a stale delivery must not resurrect a cancelled event.
        if (stored.state != "scheduled" && stored.state != "pending") return
        if (scheduledDueAt != stored.dueAt) return
        val event = stored.copy(state = "ringing")
        AssistantSchedule.save(context, event)
        // Keep the overdue event in the agenda; never wake or sound in app DND.
        if (context.getSharedPreferences("bobik", Context.MODE_PRIVATE).getBoolean("do_not_disturb", false)) return
        val notifications = context.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
        if (event.kind == "reminder") {
            try { notifications.notify(id, AssistantSchedule.NOTIFICATION_ID, AssistantSchedule.notification(context, event, true)) }
            catch (_: SecurityException) { /* Notification permission may have been revoked since creation. */ }
            return
        }
        try {
            // An exact user-requested alarm is an Android 12+ foreground-service exemption.
            val service = Intent(context, AssistantAlarmService::class.java).putExtra(AssistantSchedule.EXTRA_ID, id)
            if (Build.VERSION.SDK_INT >= 26) context.startForegroundService(service) else context.startService(service)
        } catch (error: Exception) {
            // Inexact fallback can be delivered while Android disallows a background service.
            android.util.Log.w("BobikAssistant", "Android ha limitado el aviso continuo", error)
            try { notifications.notify(id, AssistantSchedule.NOTIFICATION_ID, AssistantSchedule.notification(context, event, true)) }
            catch (_: SecurityException) { }
        }
    }
}
