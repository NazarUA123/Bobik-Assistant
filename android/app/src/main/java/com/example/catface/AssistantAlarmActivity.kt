package com.example.catface

import android.app.Activity
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.os.Build
import android.os.Bundle
import android.view.Gravity
import android.view.KeyEvent
import android.view.ViewGroup
import android.view.WindowManager
import android.widget.Button
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast
import java.text.DateFormat
import java.util.Date
import kotlin.math.roundToInt

/** Separate only for a fired alarm, so weather/agenda never pauses MainActivity's voice pipeline. */
class AssistantAlarmActivity : Activity() {
    private var eventId = ""
    private val volumeKeys = mutableSetOf<Int>()
    private var chordHandled = false
    private val changes = object : BroadcastReceiver() {
        override fun onReceive(context: Context, intent: Intent) {
            if (AssistantSchedule.find(this@AssistantAlarmActivity, eventId)?.state != "ringing") finish()
        }
    }

    @Suppress("DEPRECATION")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON or WindowManager.LayoutParams.FLAG_SHOW_WHEN_LOCKED or WindowManager.LayoutParams.FLAG_TURN_SCREEN_ON)
        if (Build.VERSION.SDK_INT >= 27) { setShowWhenLocked(true); setTurnScreenOn(true) }
        androidx.core.content.ContextCompat.registerReceiver(this, changes,
            IntentFilter(AssistantSchedule.CHANGED), androidx.core.content.ContextCompat.RECEIVER_NOT_EXPORTED)
        render(intent)
    }

    override fun onNewIntent(intent: Intent) { super.onNewIntent(intent); setIntent(intent); render(intent) }

    private fun render(intent: Intent) {
        if (getSharedPreferences("bobik", MODE_PRIVATE).getBoolean("do_not_disturb", false)) {
            startActivity(Intent(this, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP or Intent.FLAG_ACTIVITY_SINGLE_TOP))
            finish(); return
        }
        eventId = intent.getStringExtra(AssistantSchedule.EXTRA_ID) ?: ""
        val event = AssistantSchedule.find(this, eventId)
        if (event == null || event.state != "ringing") { finish(); return }
        val layout = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL; gravity = Gravity.CENTER
            setPadding(dp(28), dp(18), dp(28), dp(18))
            background = GradientDrawable(GradientDrawable.Orientation.TL_BR, intArrayOf(0xFF142A3B.toInt(), 0xFF10141C.toInt()))
        }
        fun label(value: String, size: Float, color: Int) = TextView(this).apply {
            text = value; textSize = size; setTextColor(color); gravity = Gravity.CENTER
            typeface = Typeface.create("sans-serif", Typeface.BOLD)
        }
        layout.addView(label("BOBIK · ${AssistantSchedule.label(event.kind).uppercase()}", 13f, 0xFF75E4C4.toInt()))
        layout.addView(label(DateFormat.getTimeInstance(DateFormat.SHORT).format(Date(event.dueAt)), 45f, Color.WHITE))
        layout.addView(label(event.title, 24f, Color.WHITE))
        val buttons = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL; gravity = Gravity.CENTER; setPadding(0, dp(20), 0, 0) }
        fun action(title: String, filled: Boolean, click: () -> Unit) = Button(this).apply {
            text = title; isAllCaps = false; textSize = 16f
            setTextColor(if (filled) 0xFF10202B.toInt() else Color.WHITE)
            background = GradientDrawable().apply { setColor(if (filled) 0xFF94DAFA.toInt() else 0xFF2B3949.toInt()); cornerRadius = dp(18).toFloat() }
            isSoundEffectsEnabled = false; setOnClickListener { click() }
        }
        buttons.addView(action("Posponer 5 min", false) {
            try {
                val next = AssistantSchedule.snooze(this, eventId)
                if (next != null) Toast.makeText(this, if (next.approximate) "Pospuesto 5 minutos; Android puede retrasarlo" else "Pospuesto 5 minutos", Toast.LENGTH_LONG).show()
                finish()
            } catch (_: Exception) { Toast.makeText(this, "No se ha podido posponer. El aviso sigue activo.", Toast.LENGTH_LONG).show() }
        }, LinearLayout.LayoutParams(dp(200), dp(55)).apply { rightMargin = dp(14) })
        buttons.addView(action("Detener", true) {
            try { AssistantSchedule.dismiss(this, eventId); finish() }
            catch (_: Exception) { Toast.makeText(this, "No se ha podido detener el aviso.", Toast.LENGTH_LONG).show() }
        }, LinearLayout.LayoutParams(dp(180), dp(55)))
        layout.addView(buttons, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT))
        setContentView(layout)
    }

    override fun dispatchKeyEvent(event: KeyEvent): Boolean {
        val code = event.keyCode
        if (code != KeyEvent.KEYCODE_VOLUME_UP && code != KeyEvent.KEYCODE_VOLUME_DOWN)
            return super.dispatchKeyEvent(event)
        if (event.action == KeyEvent.ACTION_DOWN && event.repeatCount == 0) {
            volumeKeys.add(code)
            if (volumeKeys.size == 2 && !chordHandled) {
                chordHandled = true
                startActivity(Intent(this, MainActivity::class.java)
                    .addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP or Intent.FLAG_ACTIVITY_SINGLE_TOP)
                    .putExtra(MainActivity.EXTRA_DND, true))
                finish()
            }
        } else if (event.action == KeyEvent.ACTION_UP) {
            volumeKeys.remove(code)
            if (volumeKeys.isEmpty()) chordHandled = false
        }
        return true
    }

    override fun onDestroy() {
        try { unregisterReceiver(changes) } catch (_: IllegalArgumentException) { }
        super.onDestroy()
    }
    private fun dp(value: Int) = (value * resources.displayMetrics.density).roundToInt()
}
