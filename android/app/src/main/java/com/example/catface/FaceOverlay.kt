package com.example.catface

import android.content.Context
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.text.TextUtils
import android.text.Spannable
import android.text.style.BackgroundColorSpan
import android.text.style.ForegroundColorSpan
import android.view.Gravity
import android.view.View
import android.widget.FrameLayout
import android.widget.ImageButton
import android.widget.LinearLayout
import android.widget.TextClock
import android.widget.TextView
import androidx.appcompat.content.res.AppCompatResources

/** Las palabras tienen el mismo ancho durante toda la lectura. Actualizar solo el color. */
internal class ReadingLine(private val view: TextView, val source: String) {
    private val words = Regex("\\S+").findAll(source).map { it.range }.toList()
    private val bg = BackgroundColorSpan(Color.rgb(117,228,196))
    private val fg = ForegroundColorSpan(Color.rgb(6,28,38))
    private var last = -1
    init { view.setText(source, TextView.BufferType.SPANNABLE) }

    fun highlight(index: Int, follow: Boolean = false) {
        if (index == last) return
        last = index
        val text = view.text as? Spannable ?: return
        text.removeSpan(bg); text.removeSpan(fg)
        val range = words.getOrNull(index) ?: return
        text.setSpan(bg,range.first,range.last+1,Spannable.SPAN_EXCLUSIVE_EXCLUSIVE)
        text.setSpan(fg,range.first,range.last+1,Spannable.SPAN_EXCLUSIVE_EXCLUSIVE)
        if (follow) view.post {
            if (view.text !== text || index != last) return@post
            val layout = view.layout ?: return@post
            val line = layout.getLineForOffset(range.first)
            val top = layout.getLineTop(line)
            if (top < view.scrollY || layout.getLineBottom(line) > view.scrollY + view.height) {
                view.scrollTo(0,layout.getLineTop(maxOf(0,line-1)))
            }
        }
    }
}

/** Información periférica. Solo cambia con el reloj, la batería o un evento de voz. */
class FaceOverlay(context: Context) : FrameLayout(context) {
    var openMenu: (() -> Unit)? = null
    private fun dp(n: Int) = (n * resources.displayMetrics.density + .5f).toInt()
    private val ice = Color.rgb(148, 218, 250)
    private val mint = Color.rgb(117, 228, 196)
    private val amber = Color.rgb(255, 202, 128)
    private val muted = Color.rgb(164, 185, 205)
    private val medium = Typeface.create("sans-serif-medium", Typeface.NORMAL)
    private val subtitles = TextView(context).apply {
        textSize = 24f
        typeface = medium
        gravity = Gravity.START or Gravity.CENTER_VERTICAL
        includeFontPadding = false
        setLineSpacing(dp(4).toFloat(),1f)
        visibility = GONE
    }
    private var line: ReadingLine? = null
    private var captionShown = false
    private var captionRevision = 0
    private fun motionEnabled() = android.provider.Settings.Global.getFloat(context.contentResolver,
        android.provider.Settings.Global.ANIMATOR_DURATION_SCALE, 1f) > 0f
    private val dot = GradientDrawable().apply { shape = GradientDrawable.OVAL }
    private val connection = label()
    private val battery = label()
    private val activity = label().apply {
        typeface = medium
        textSize = 14f
        accessibilityLiveRegion = ACCESSIBILITY_LIVE_REGION_POLITE
    }

    private fun label() = TextView(context).apply {
        textSize = 13f
        setTextColor(muted)
        gravity = Gravity.CENTER_VERTICAL
        setSingleLine()
        ellipsize = TextUtils.TruncateAt.END
        includeFontPadding = false
    }

    init {
        val clock = LinearLayout(context).apply {
            gravity = Gravity.CENTER_VERTICAL
            addView(TextClock(context).apply {
                format12Hour = "h:mm a"
                format24Hour = "HH:mm"
                textSize = 24f
                typeface = medium
                setTextColor(Color.rgb(236, 246, 255))
            })
            addView(TextClock(context).apply {
                format12Hour = "EEE d MMM"
                format24Hour = format12Hour
                textSize = 12f
                setTextColor(muted)
                setPadding(dp(10), 0, 0, 0)
            })
        }
        addView(clock, LayoutParams(-2, dp(48), Gravity.TOP or Gravity.START).apply {
            marginStart = dp(20); topMargin = dp(6)
        })
        val footer = LinearLayout(context).apply {
            gravity = Gravity.CENTER_VERTICAL
            setPadding(dp(20), 0, dp(20), 0)
            val left = LinearLayout(context).apply {
                gravity = Gravity.CENTER_VERTICAL
                addView(View(context).apply { background = dot }, dp(7), dp(7))
                connection.setPadding(dp(8), 0, 0, 0)
                addView(connection)
            }
            addView(left, LinearLayout.LayoutParams(0, -2, 1f))
            activity.gravity = Gravity.CENTER
            addView(activity, LinearLayout.LayoutParams(0, -2, 1f))
            battery.gravity = Gravity.CENTER_VERTICAL or Gravity.END
            battery.compoundDrawablePadding = dp(7)
            addView(battery, LinearLayout.LayoutParams(0, -2, 1f))
        }
        addView(footer, LayoutParams(-1, dp(44), Gravity.BOTTOM))
        addView(subtitles, LayoutParams(-1, -1).apply {
            setMargins((resources.displayMetrics.widthPixels*.421f).toInt(),dp(62),dp(26),dp(54))
        })
    }

    fun caption(face: View, text: String, index: Int, heard: Boolean, animate: Boolean) {
        val show = text.isNotBlank()
        val motion = animate && motionEnabled()
        if (show != captionShown || !motion) {
            captionShown = show
            val revision = ++captionRevision
            face.animate().cancel()
            val x = if (show) -face.width*.287f else 0f
            val scale = if (show) .69f else 1f
            if (motion) face.animate().translationX(x).scaleX(scale).scaleY(scale)
                .setStartDelay(0).setInterpolator(android.view.animation.DecelerateInterpolator(1.6f)).setDuration(290).start()
            else { face.translationX=x; face.scaleX=scale; face.scaleY=scale }
            subtitles.animate().cancel()
            if (!motion) {
                subtitles.visibility = if (show) VISIBLE else GONE
                subtitles.alpha = 1f
            } else if (show) {
                if (subtitles.visibility != VISIBLE) subtitles.alpha = 0f
                subtitles.visibility = VISIBLE
                subtitles.animate().alpha(1f).setStartDelay(90).setDuration(180).start()
            } else {
                subtitles.animate().alpha(0f).setStartDelay(0).setDuration(140).withEndAction {
                    if (captionRevision == revision && !captionShown) {
                        subtitles.visibility = GONE
                        subtitles.text = ""
                        subtitles.alpha = 1f
                    }
                }.start()
            }
        }
        if (!show) {
            line = null
            if (!motion) {
                subtitles.text = ""
                face.animate().cancel(); face.translationX=0f; face.scaleX=1f; face.scaleY=1f
            }
            return
        }
        subtitles.setTextColor(if (heard) mint else Color.WHITE)
        if (line?.source != text) {
            subtitles.scrollTo(0,0)
            line = ReadingLine(subtitles,text)
            if (heard) subtitles.post {
                val layout = subtitles.layout ?: return@post
                if (line?.source == text) subtitles.scrollTo(0,maxOf(0,layout.height-subtitles.height))
            }
        }
        line?.highlight(index,true)
    }

    fun show(link: String, asleep: Boolean) {
        val dnd = link.startsWith("No molestar ·")
        val warning = link.startsWith("Sin") || link.startsWith("Error") || link.startsWith("Mic ·") ||
            listOf("sin conexión", "error de", "falta ", "no disponible", "denegado", "reintento").any { link.contains(it, ignoreCase=true) }
        val online = !warning && !link.startsWith("Conectando")
        connection.text = if (dnd) "Micro apagado" else if (online) context.getString(R.string.connected) else link
        connection.setTextColor(if (warning) amber else muted)
        dot.setColor(if (online) mint else if (warning) amber else ice)
        val phase = when {
            dnd -> link
            link.startsWith("Live") -> link
            link.startsWith("Micrófono activo · di BOBIK") -> "Mic activo · di BOBIK"
            link.startsWith("BOBIK detectado") || link.startsWith("Escuchando") -> "Escuchando"
            link.startsWith("Pensando") -> "Pensando"
            link.startsWith("Transcribiendo") -> "Transcribiendo"
            link.startsWith("Preparando voz") -> "Preparando voz"
            link == "Hablando" || link == "Micrófono activo" -> link
            link.startsWith("Manos libres") || link.startsWith("Di BOBIK") -> link
            else -> if (asleep) context.getString(R.string.resting) else ""
        }
        if (activity.text.toString() == phase) return
        activity.setTextColor(when (phase) {
            "Pensando" -> Color.rgb(188, 173, 255)
            "Escuchando", "Micrófono activo" -> mint
            "Hablando" -> ice
            else -> muted
        })
        activity.text = phase
        activity.animate().cancel()
        if (!motionEnabled()) {
            activity.alpha = 1f
            activity.translationY = 0f
            return
        }
        activity.alpha = .6f
        activity.translationY = dp(3).toFloat()
        activity.animate().translationY(0f).alpha(1f).setStartDelay(0).setDuration(170).start()
    }

    override fun onDetachedFromWindow() {
        ++captionRevision
        subtitles.animate().cancel()
        activity.animate().cancel()
        subtitles.visibility = if (captionShown) VISIBLE else GONE
        subtitles.alpha = 1f
        activity.alpha = 1f
        activity.translationY = 0f
        super.onDetachedFromWindow()
    }

    fun battery(percent: Int, charging: Boolean) {
        val color = when {
            percent < 20 -> amber
            charging -> mint
            else -> muted
        }
        battery.setTextColor(color)
        battery.text = context.getString(R.string.charge_level, percent)
        battery.contentDescription = context.getString(if (charging) R.string.charging else R.string.battery, percent)
        val icon = AppCompatResources.getDrawable(context, if (charging) R.drawable.ic_charging else R.drawable.ic_battery)?.mutate()
        icon?.setTint(color)
        battery.setCompoundDrawablesRelativeWithIntrinsicBounds(null, null, icon, null)
    }
}
