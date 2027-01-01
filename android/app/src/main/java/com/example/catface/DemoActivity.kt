package com.example.catface

import android.app.Activity
import android.content.Intent
import android.content.res.ColorStateList
import android.graphics.Color
import android.os.Bundle
import android.os.SystemClock
import android.view.Gravity
import android.view.KeyEvent
import android.view.View
import android.widget.Button
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import kotlin.math.sin

/** La actividad principal ya se ha pausado: aquí solo se dibuja con datos simulados. */
class DemoActivity : Activity() {
    private val modes = listOf("normal", "mirar", "escuchar", "pensar", "hablar", "feliz",
        "triste", "enfadado", "sorprendido", "dormido", "amor")
    private val labels by lazy { resources.getStringArray(R.array.expressions) }
    private val cells = mutableListOf<Button>()
    private val charge = intArrayOf(100, 25, 15)
    private var battery = 0
    private var index = 0
    private var auto = false
    private lateinit var face: CatFaceView
    private lateinit var title: TextView
    private lateinit var play: Button
    private lateinit var power: Button
    private lateinit var physicalHints: PhysicalButtonHints
    private val volumePresses = mutableSetOf<Int>()
    private var volumeEscapeHandled = false
    private val volumeEscape = Runnable {
        if (volumePresses.contains(KeyEvent.KEYCODE_VOLUME_DOWN)) {
            volumeEscapeHandled = true
            returnToAssistant(false)
        }
    }
    private fun returnToAssistant(listen: Boolean) {
        face.removeCallbacks(volumeEscape)
        startActivity(Intent(this,MainActivity::class.java)
            .addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP or Intent.FLAG_ACTIVITY_SINGLE_TOP)
            .putExtra(if (listen) MainActivity.EXTRA_LISTEN else MainActivity.EXTRA_HOME,true))
        finish()
    }
    private fun dp(n: Int) = (n * resources.displayMetrics.density).toInt()
    private val next = Runnable { show((index + 1) % modes.size, true) }
    private val pulse = object : Runnable {
        override fun run() {
            val t = SystemClock.uptimeMillis() / 1000.0
            face.level = (.48 + .38 * sin(t * 13) + .2 * sin(t * 23)).toFloat().coerceIn(0f, 1f)
            face.postDelayed(this, 60)
        }
    }

    private fun show(selected: Int, cycle: Boolean) {
        face.removeCallbacks(next)
        face.removeCallbacks(pulse)
        index = selected
        auto = cycle
        title.text = getString(R.string.demo_title, index + 1, modes.size, labels[index])
        cells.forEachIndexed { i, cell -> cell.isSelected = index == i }
        play.setText(if (auto) R.string.demo_pause else R.string.demo_play)
        face.setMode(modes[index])
        if (modes[index] == "hablar" || modes[index] == "escuchar") pulse.run()
        if (auto) face.postDelayed(next, 3000)
    }

    private fun setBattery(i: Int) {
        battery = i
        face.setBattery(charge[i])
        power.text = getString(R.string.demo_battery, charge[i])
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        index = savedInstanceState?.getInt("mode") ?: 0
        val root = LinearLayout(this).apply { setBackgroundColor(Color.rgb(7, 12, 19)) }
        face = CatFaceView(this)
        val stage = object : FrameLayout(this) {
            override fun onMeasure(w: Int, h: Int) {
                super.onMeasure(w, h)
                // El lienzo gira automáticamente en vertical. Mantenerlo apaisado en esta columna.
                face.measure(MeasureSpec.makeMeasureSpec(measuredWidth, MeasureSpec.EXACTLY),
                    MeasureSpec.makeMeasureSpec(minOf(measuredWidth, measuredHeight), MeasureSpec.EXACTLY))
            }
        }
        stage.addView(face, FrameLayout.LayoutParams(-1, -1, Gravity.CENTER))
        root.addView(stage, LinearLayout.LayoutParams(0, -1, 1f))
        val panel = LinearLayout(this).apply {
            orientation=LinearLayout.VERTICAL
            setPadding(dp(8),dp(8),dp(10),dp(8))
        }
        val scroll = ScrollView(this).apply { addView(panel); setBackgroundColor(Color.rgb(14,23,34)) }
        root.addView(scroll, LinearLayout.LayoutParams(0, -1, 1.05f))
        title = TextView(this).apply {
            textSize=19f; setTextColor(Color.rgb(230,244,255)); setPadding(dp(5),0,0,0)
            accessibilityLiveRegion=View.ACCESSIBILITY_LIVE_REGION_POLITE
        }
        panel.addView(title)
        panel.addView(TextView(this).apply {
            setText(R.string.demo_hint); textSize=12f; setTextColor(Color.rgb(164,185,205))
            setPadding(dp(5),dp(2),0,dp(7))
        })
        val rows = List(5) { LinearLayout(this).also { panel.addView(it) } }
        val foreground = ColorStateList(arrayOf(intArrayOf(android.R.attr.state_selected), intArrayOf()),
            intArrayOf(Color.rgb(7,12,19), Color.rgb(227,243,255)))
        val tint = ColorStateList(arrayOf(intArrayOf(android.R.attr.state_selected),
            intArrayOf(android.R.attr.state_hovered), intArrayOf(android.R.attr.state_focused), intArrayOf()),
            intArrayOf(Color.rgb(148,218,250), Color.rgb(42,78,100), Color.rgb(42,78,100), Color.rgb(25,45,63)))
        fun button(row: Int, action: () -> Unit) = Button(this).apply {
            isAllCaps=false; textSize=13f; letterSpacing=0f; setPadding(dp(3),0,dp(3),0)
            setTextColor(foreground); backgroundTintList=tint; minHeight=dp(49)
            setOnClickListener { action() }
            rows[row].addView(this, LinearLayout.LayoutParams(0,-2,1f))
        }
        modes.indices.forEach { i -> cells += button(i/3) { show(i,false) }.apply { text=labels[i] } }
        play = button(3) { show(index,!auto) }.apply { setTextColor(Color.rgb(117,228,196)) }
        power = button(4) { setBattery((battery+1) % charge.size) }
        setBattery(savedInstanceState?.getInt("battery") ?: 0)
        button(4) { finish() }.setText(R.string.demo_back)
        physicalHints=PhysicalButtonHints(this) { listOf("escuchar", "mantener: inicio", "sistema") }
        setContentView(FrameLayout(this).apply {
            addView(root,FrameLayout.LayoutParams(-1,-1))
            addView(physicalHints,FrameLayout.LayoutParams(-1,-1))
        })
    }

    override fun onResume() {
        super.onResume()
        window.decorView.systemUiVisibility = View.SYSTEM_UI_FLAG_FULLSCREEN or
            View.SYSTEM_UI_FLAG_HIDE_NAVIGATION or View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY
        face.start()
        show(index, false)
    }

    override fun onPause() {
        face.removeCallbacks(volumeEscape)
        volumePresses.clear()
        physicalHints.clearPresses()
        face.removeCallbacks(next)
        face.removeCallbacks(pulse)
        face.stop()
        super.onPause()
    }

    override fun dispatchKeyEvent(event: KeyEvent): Boolean {
        val code=event.keyCode
        if (code!=KeyEvent.KEYCODE_VOLUME_UP && code!=KeyEvent.KEYCODE_VOLUME_DOWN)
            return super.dispatchKeyEvent(event)
        when(event.action) {
            KeyEvent.ACTION_DOWN -> if (event.repeatCount==0 && volumePresses.add(code)) {
                physicalHints.press(code)
                if (code == KeyEvent.KEYCODE_VOLUME_DOWN) {
                    volumeEscapeHandled = false
                    face.removeCallbacks(volumeEscape)
                    face.postDelayed(volumeEscape,650L)
                }
            }
            KeyEvent.ACTION_UP -> {
                if (code == KeyEvent.KEYCODE_VOLUME_DOWN) {
                    face.removeCallbacks(volumeEscape)
                    if (!event.isCanceled && !volumeEscapeHandled && event.eventTime-event.downTime >= 650L) volumeEscape.run()
                }
                physicalHints.release(code)
                if (volumePresses.remove(code) && !event.isCanceled && code==KeyEvent.KEYCODE_VOLUME_UP) {
                    returnToAssistant(true)
                }
            }
        }
        return true
    }

    override fun onWindowFocusChanged(hasFocus: Boolean) {
        super.onWindowFocusChanged(hasFocus)
        if (!hasFocus && ::physicalHints.isInitialized) {
            face.removeCallbacks(volumeEscape)
            volumePresses.clear()
            physicalHints.clearPresses()
        }
    }

    override fun onSaveInstanceState(outState: Bundle) {
        outState.putInt("mode",index)
        outState.putInt("battery",battery)
        super.onSaveInstanceState(outState)
    }
}
