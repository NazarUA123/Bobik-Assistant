package com.example.catface

import android.app.Activity
import android.app.Dialog
import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Path
import android.graphics.RectF
import android.graphics.drawable.ColorDrawable
import android.graphics.drawable.GradientDrawable
import android.os.SystemClock
import android.provider.Settings
import android.view.Gravity
import android.view.KeyEvent
import android.view.MotionEvent
import android.view.View
import android.view.Window
import android.view.WindowManager
import android.widget.Button
import android.widget.CheckBox
import android.widget.LinearLayout
import android.widget.FrameLayout
import android.widget.TextView
import kotlin.math.abs

/** Positions describe the phone in the landscape orientation used by the examples. */
internal object PhysicalButtonPositions {
    data class Position(val edge: Int, val fraction: Float)
    val names = listOf("Vol +", "Vol −", "Encendido")
    private val defaults = listOf(Position(0, .27f), Position(0, .52f), Position(0, .70f))
    fun defaults() = defaults.toMutableList()
    /** Preserve the calibrated span while keeping +, − and power in left-to-right order. */
    fun normalize(positions: List<Position>, edge: Int? = null, minimumGap: Float = .14f): MutableList<Position> {
        val horizontalEdge = when (edge) {
            0 -> 0
            2 -> 2
            else -> if (positions.count { it.edge == 2 } > positions.count { it.edge == 0 }) 2 else 0
        }
        val fractions = defaults.mapIndexed { i, fallback ->
            val fraction = positions.getOrNull(i)?.fraction ?: fallback.fraction
            if (fraction.isNaN() || fraction.isInfinite()) fallback.fraction else fraction.coerceIn(.08f, .92f)
        }.sorted()
        val gap = minimumGap.coerceIn(.14f, .28f)
        val middle = fractions[1].coerceIn(.08f+gap, .92f-gap)
        return mutableListOf(
            Position(horizontalEdge, fractions[0].coerceIn(.08f, maxOf(.08f, middle-gap))),
            Position(horizontalEdge, middle),
            Position(horizontalEdge, fractions[2].coerceIn(minOf(.92f, middle+gap), .92f)))
    }
    fun read(context: Context): MutableList<Position> {
        val prefs = context.getSharedPreferences("bobik", Context.MODE_PRIVATE)
        return normalize(defaults.mapIndexed { i, fallback ->
            val fraction = prefs.getFloat("physical_button_${i}_position", fallback.fraction)
            Position(prefs.getInt("physical_button_${i}_edge", fallback.edge).coerceIn(0, 3),
                if (fraction.isNaN() || fraction.isInfinite()) fallback.fraction else fraction.coerceIn(.08f, .92f))
        })
    }
    fun visible(context: Context) = context.getSharedPreferences("bobik", Context.MODE_PRIVATE)
        .getBoolean("physical_button_hints", true)
    fun save(context: Context, positions: List<Position>, visible: Boolean) {
        val editor = context.getSharedPreferences("bobik", Context.MODE_PRIVATE).edit()
            .putBoolean("physical_button_hints", visible)
        normalize(positions).forEachIndexed { i, p ->
            editor.putInt("physical_button_${i}_edge", p.edge)
                .putFloat("physical_button_${i}_position", p.fraction)
        }
        editor.apply()
    }
}

/** Transparent editing layer over the real activity. Only the tick commits changes. */
class PhysicalButtonsDialog(private val activity: Activity) {
    fun show(): Dialog {
        val density = activity.resources.displayMetrics.density
        fun dp(value: Int) = (value * density + .5f).toInt()
        val dialog=Dialog(activity, android.R.style.Theme_Translucent_NoTitleBar_Fullscreen)
        dialog.requestWindowFeature(Window.FEATURE_NO_TITLE)
        val content=FrameLayout(activity)
        val editor = PhysicalButtonEditor(activity)
        content.addView(editor,FrameLayout.LayoutParams(-1,-1))
        content.addView(TextView(activity).apply {
            text="Vol + · Vol − · Encendido, de izquierda a derecha\nArrastra para ajustar; sube o baja el conjunto"
            textSize=14f; setTextColor(Color.WHITE); gravity=Gravity.CENTER
            setPadding(dp(12),dp(5),dp(12),dp(5))
            background=ColorDrawable(0xB308111C.toInt())
        },FrameLayout.LayoutParams(-2,-2,Gravity.TOP or Gravity.CENTER_HORIZONTAL).apply { topMargin=dp(36) })
        val controls=LinearLayout(activity).apply {
            orientation=LinearLayout.HORIZONTAL; gravity=Gravity.CENTER
            setPadding(dp(6),dp(3),dp(6),dp(3))
            background=GradientDrawable().apply { setColor(0xE00C1621.toInt()); cornerRadius=dp(22).toFloat() }
        }
        val visible = CheckBox(activity).apply {
            text = "Indicaciones"; textSize=12f; setTextColor(Color.WHITE)
            isChecked = PhysicalButtonPositions.visible(activity)
        }
        fun control(label:String, description:String, action:()->Unit) {
            controls.addView(Button(activity).apply {
                text=label; contentDescription=description; isAllCaps=false; textSize=22f
                minWidth=dp(52); minimumWidth=dp(52); minHeight=dp(48)
                setPadding(dp(8),0,dp(8),0); setTextColor(Color.rgb(117,228,196))
                setOnClickListener { action() }
            },LinearLayout.LayoutParams(dp(56),dp(48)))
        }
        control("×","Cancelar cambios") { dialog.dismiss() }
        control("↺","Restablecer posiciones") { editor.reset() }
        controls.addView(visible)
        control("✓","Guardar posición de los botones") {
            PhysicalButtonPositions.save(activity,editor.positions,visible.isChecked)
            dialog.dismiss()
        }
        content.addView(controls,FrameLayout.LayoutParams(-2,-2,Gravity.BOTTOM or Gravity.CENTER_HORIZONTAL).apply {
            bottomMargin=dp(38)
        })
        dialog.setContentView(content)
        dialog.setCanceledOnTouchOutside(false)
        dialog.window?.apply {
            setBackgroundDrawable(ColorDrawable(Color.TRANSPARENT))
            decorView.setPadding(0,0,0,0)
            clearFlags(WindowManager.LayoutParams.FLAG_DIM_BEHIND)
            addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
            decorView.systemUiVisibility=View.SYSTEM_UI_FLAG_FULLSCREEN or
                View.SYSTEM_UI_FLAG_HIDE_NAVIGATION or View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY
        }
        dialog.setOnShowListener {
            dialog.window?.apply {
                setLayout(WindowManager.LayoutParams.MATCH_PARENT,WindowManager.LayoutParams.MATCH_PARENT)
                decorView.systemUiVisibility=View.SYSTEM_UI_FLAG_FULLSCREEN or
                    View.SYSTEM_UI_FLAG_HIDE_NAVIGATION or View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY
            }
        }
        dialog.show()
        return dialog
    }
}

private class PhysicalButtonEditor(context: Context) : View(context) {
    var positions = PhysicalButtonPositions.read(context)
        private set
    private val density = resources.displayMetrics.density
    private val pen = Paint(Paint.ANTI_ALIAS_FLAG)
    private val phone = RectF()
    private val targets = Array(3) { RectF() }
    private var selected = -1
    init {
        contentDescription = "Vol + · Vol − · Encendido, de izquierda a derecha. Arrastra cada marca para ajustar su posición; sube o baja el conjunto para cambiar de borde."
        isFocusable = true
    }
    fun reset() {
        positions = PhysicalButtonPositions.normalize(PhysicalButtonPositions.defaults(), minimumGap = minimumGap())
        invalidate()
    }
    private fun minimumGap() = (83f*density/width.coerceAtLeast(1)).coerceIn(.14f, .28f)
    override fun onSizeChanged(w: Int, h: Int, oldw: Int, oldh: Int) {
        super.onSizeChanged(w, h, oldw, oldh)
        positions = PhysicalButtonPositions.normalize(positions, minimumGap = minimumGap())
    }
    override fun onDraw(canvas: Canvas) {
        super.onDraw(canvas)
        phone.set(0f,0f,width.toFloat(),height.toFloat())
        pen.style = Paint.Style.FILL; pen.textAlign = Paint.Align.CENTER
        positions.forEachIndexed { i, p ->
            val x = when (p.edge) { 1 -> phone.right; 3 -> phone.left; else -> phone.left + p.fraction*phone.width() }
            val y = when (p.edge) { 0 -> phone.top; 2 -> phone.bottom; else -> phone.top + p.fraction*phone.height() }
            val halfWidth = (if (i == 2) 44 else 31)*density
            val cx = x.coerceIn(halfWidth, width-halfWidth)
            val cy = y.coerceIn(17f*density,height-17f*density)
            targets[i].set(cx-halfWidth, cy-17f*density, cx+halfWidth, cy+17f*density)
            pen.color = if (selected == i) Color.rgb(37, 108, 155) else Color.rgb(47, 67, 84)
            canvas.drawRoundRect(targets[i], 9f*density, 9f*density, pen)
            PhysicalButtonIcons.draw(canvas, cx, cy, density, i,
                if (i == 0) "escuchar" else "detener · mantener: inicio", Color.WHITE)
        }
    }
    override fun onTouchEvent(event: MotionEvent): Boolean {
        when (event.actionMasked) {
            MotionEvent.ACTION_DOWN -> {
                selected = targets.indices.reversed().firstOrNull {
                    val hit = RectF(targets[it]); hit.inset(-8f*density, -8f*density); hit.contains(event.x, event.y)
                } ?: -1
                if (selected < 0) return false
                parent?.requestDisallowInterceptTouchEvent(true)
                invalidate(); return true
            }
            MotionEvent.ACTION_MOVE -> {
                if (selected < 0) return false
                val edge = if (event.y < phone.centerY()) 0 else 2
                val gap = minimumGap()
                val left = if (selected == 0) .08f else positions[selected-1].fraction+gap
                val right = if (selected == positions.lastIndex) .92f else positions[selected+1].fraction-gap
                val fraction = ((event.x-phone.left)/phone.width().coerceAtLeast(1f)).coerceIn(left, maxOf(left, right))
                positions = positions.mapIndexed { i, p ->
                    PhysicalButtonPositions.Position(edge, if (i == selected) fraction else p.fraction)
                }.toMutableList()
                invalidate(); return true
            }
            MotionEvent.ACTION_UP, MotionEvent.ACTION_CANCEL -> {
                if (selected < 0) return false
                selected = -1; parent?.requestDisallowInterceptTouchEvent(false)
                if (event.actionMasked == MotionEvent.ACTION_UP) performClick()
                invalidate(); return true
            }
        }
        return false
    }
    override fun performClick(): Boolean { super.performClick(); return true }
}

/** Small vector symbols; no font glyphs or visible labels are needed. */
private object PhysicalButtonIcons {
    private val pen = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        strokeCap = Paint.Cap.ROUND
        strokeJoin = Paint.Join.ROUND
    }
    private val box = RectF()
    private val path = Path()

    fun draw(canvas: Canvas, x: Float, y: Float, unit: Float, index: Int, action: String,
        color: Int, alpha: Int = 255) {
        canvas.save()
        canvas.translate(x, y)
        canvas.scale(unit, unit)
        pen.color = color; pen.alpha = alpha
        pen.style = Paint.Style.STROKE; pen.strokeWidth = 1.6f
        if (index == 2) {
            box.set(-6f, -6f, 6f, 6f)
            canvas.drawArc(box, -45f, 270f, false, pen)
            canvas.drawLine(0f, -8f, 0f, -1f, pen)
        } else {
            // A tiny hardware +/− badge stays beside the action symbol.
            pen.alpha = (alpha * .72f).toInt(); pen.strokeWidth = 1.1f
            canvas.drawCircle(-17f, 0f, 4.5f, pen)
            canvas.drawLine(-19.1f, 0f, -14.9f, 0f, pen)
            if (index == 0) canvas.drawLine(-17f, -2.1f, -17f, 2.1f, pen)
            pen.alpha = alpha; pen.strokeWidth = 1.6f
            when {
                action.contains("siguiente") -> arrow(canvas, false)
                action.contains("anterior") -> arrow(canvas, true)
                action.contains("+5") -> {
                    canvas.drawCircle(0f, 0f, 6.5f, pen)
                    canvas.drawLine(0f, 0f, 0f, -3.5f, pen)
                    canvas.drawLine(0f, 0f, 3f, 1.5f, pen)
                    canvas.drawLine(5f, -7f, 9f, -7f, pen)
                    canvas.drawLine(7f, -9f, 7f, -5f, pen)
                }
                action.contains("detener") -> {
                    pen.style = Paint.Style.FILL
                    box.set(-5f, -5f, 5f, 5f)
                    canvas.drawRoundRect(box, 1.6f, 1.6f, pen)
                }
                index == 1 -> home(canvas)
                else -> {
                    box.set(-2.8f, -7.5f, 2.8f, 1.8f)
                    canvas.drawRoundRect(box, 2.8f, 2.8f, pen)
                    box.set(-5.5f, -4f, 5.5f, 5f)
                    canvas.drawArc(box, 0f, 180f, false, pen)
                    canvas.drawLine(0f, 5f, 0f, 8f, pen)
                    canvas.drawLine(-3f, 8f, 3f, 8f, pen)
                }
            }
            if (index == 1 && (action.contains("mantener") || action.contains("inicio"))) {
                canvas.save(); canvas.translate(15f, 1f); canvas.scale(.58f, .58f)
                pen.style = Paint.Style.STROKE; pen.strokeWidth = 1.8f
                pen.alpha = (alpha * .72f).toInt()
                home(canvas)
                canvas.restore()
            }
        }
        pen.alpha = 255
        canvas.restore()
    }

    private fun arrow(canvas: Canvas, previous: Boolean) {
        val direction = if (previous) -1f else 1f
        path.reset(); path.moveTo(-3f * direction, -6f); path.lineTo(3f * direction, 0f)
        path.lineTo(-3f * direction, 6f)
        canvas.drawPath(path, pen)
    }

    private fun home(canvas: Canvas) {
        path.reset(); path.moveTo(-7f, -1f); path.lineTo(0f, -7f); path.lineTo(7f, -1f)
        path.moveTo(-5f, -2f); path.lineTo(-5f, 6f); path.lineTo(-1.7f, 6f)
        path.lineTo(-1.7f, 1.5f); path.lineTo(1.7f, 1.5f); path.lineTo(1.7f, 6f)
        path.lineTo(5f, 6f); path.lineTo(5f, -2f)
        canvas.drawPath(path, pen)
    }
}

/** Non-interactive hints live in the gutter around the example canvas. */
internal class PhysicalButtonHints(context: Context, private val actions: () -> List<String>) : View(context) {
    private val pen = Paint(Paint.ANTI_ALIAS_FLAG)
    private val density = resources.displayMetrics.density
    private val pill = RectF()
    private class PressState {
        var held = false
        var pressedAt = 0L
        var releasedAt = -1L
        var releaseStrength = 1f
    }
    private val presses = Array(2) { PressState() }
    private var animateEffects = true
    private var framePending = false
    private val nextFrame = Runnable {
        framePending = false
        invalidate()
    }
    init {
        importantForAccessibility = IMPORTANT_FOR_ACCESSIBILITY_NO
        isClickable = false
        isLongClickable = false
        isFocusable = false
    }

    private fun buttonIndex(keyCode: Int) = when (keyCode) {
        KeyEvent.KEYCODE_VOLUME_UP -> 0
        KeyEvent.KEYCODE_VOLUME_DOWN -> 1
        else -> -1
    }

    private fun readMotionPreference() {
        animateEffects = Settings.Global.getFloat(context.contentResolver,
            Settings.Global.ANIMATOR_DURATION_SCALE, 1f) > 0f
        if (!animateEffects) {
            presses.forEach { it.releasedAt = -1L }
            removeCallbacks(nextFrame)
            framePending = false
        }
    }

    /** Hardware key repeats keep the existing held effect instead of restarting it. */
    fun press(keyCode: Int) {
        val index = buttonIndex(keyCode)
        if (index < 0 || presses[index].held) return
        readMotionPreference()
        presses[index].apply {
            held = true
            pressedAt = SystemClock.uptimeMillis()
            releasedAt = -1L
        }
        invalidate()
    }

    fun release(keyCode: Int) {
        val index = buttonIndex(keyCode)
        if (index < 0 || !presses[index].held) return
        readMotionPreference()
        val now = SystemClock.uptimeMillis()
        presses[index].apply {
            // Una pulsación muy corta también debe dejar una confirmación legible.
            releaseStrength = 1f
            held = false
            releasedAt = if (animateEffects) now else -1L
        }
        invalidate()
    }

    fun clearPresses() {
        presses.forEach { it.held = false; it.releasedAt = -1L }
        removeCallbacks(nextFrame)
        framePending = false
        invalidate()
    }

    override fun onDetachedFromWindow() {
        clearPresses()
        super.onDetachedFromWindow()
    }

    override fun onTouchEvent(event: MotionEvent) = false

    private fun pressStrength(state: PressState, now: Long): Float {
        if (!animateEffects) return 1f
        val progress = ((now-state.pressedAt)/140f).coerceIn(0f, 1f)
        return .45f + .55f*(1f-(1f-progress)*(1f-progress))
    }

    private fun availableHalfWidth(positions: List<PhysicalButtonPositions.Position>, index: Int, length: Float): Float {
        val position = positions[index]
        val center = position.fraction*length
        var halfWidth = minOf(center, length-center)
        positions.forEachIndexed { i, other ->
            if (i != index && other.edge == position.edge)
                halfWidth = minOf(halfWidth, abs(other.fraction-position.fraction)*length/2f)
        }
        return halfWidth.coerceAtLeast(density)
    }

    override fun onDraw(canvas: Canvas) {
        super.onDraw(canvas)
        val now = SystemClock.uptimeMillis()
        presses.forEach {
            if (!it.held && it.releasedAt >= 0L && now-it.releasedAt >= 700L) it.releasedAt = -1L
        }
        val showHints = PhysicalButtonPositions.visible(context)
        if (!showHints && presses.none { it.held || it.releasedAt >= 0L }) return
        val positions = PhysicalButtonPositions.read(context)
        val texts = actions()
        if (showHints) positions.forEachIndexed { i, p ->
            // The active pill already shows this action's symbol.
            val state = presses.getOrNull(i)
            if (state != null && (state.held || state.releasedAt >= 0L)) return@forEachIndexed
            val horizontal = p.edge == 0 || p.edge == 2
            val length = if (horizontal) width.toFloat() else height.toFloat()
            val slot = 50f*density
            // Preserve the exact calibrated location, even when markers share an edge.
            val center = p.fraction*length
            canvas.save()
            when (p.edge) {
                0 -> canvas.translate(center, 11f*density)
                1 -> { canvas.translate(width-11f*density, center); canvas.rotate(90f) }
                2 -> canvas.translate(center, height-11f*density)
                else -> { canvas.translate(11f*density, center); canvas.rotate(-90f) }
            }
            pen.style = Paint.Style.FILL
            val available = minOf(slot,2f*availableHalfWidth(positions,i,length)-4f*density).coerceAtLeast(1f)
            val fit = (available/slot).coerceAtMost(1f)
            canvas.scale(fit, fit)
            pen.color = Color.rgb(18, 31, 42); pen.alpha = 210
            val half = if (i == 2) 13f else 24f
            pill.set(-half*density,-10f*density,half*density,10f*density)
            canvas.drawRoundRect(pill,10f*density,10f*density,pen)
            pen.alpha = 255
            PhysicalButtonIcons.draw(canvas, 0f, 0f, .82f*density, i,
                texts.getOrElse(i) { "" }, Color.rgb(163, 199, 219))
            canvas.restore()
        }
        var animating = false
        presses.forEachIndexed { i, state ->
            if (!state.held && state.releasedAt < 0L) return@forEachIndexed
            val release = if (state.held) 0f else ((now-state.releasedAt)/700f).coerceIn(0f, 1f)
            val fade = if (state.held) 0f else ((now-state.releasedAt-120L)/580f).coerceIn(0f, 1f)
            val strength = if (state.held) pressStrength(state, now)
                else state.releaseStrength*(1f-fade)*(1f-fade)
            val position = positions[i]
            val length = if (position.edge == 0 || position.edge == 2) width.toFloat() else height.toFloat()
            drawPress(canvas, position, i, texts.getOrElse(i) { "volumen" }, strength, release,
                availableHalfWidth(positions,i,length))
            if (animateEffects && (!state.held || now-state.pressedAt < 140L)) animating = true
        }
        if (animating && !framePending && isAttachedToWindow) {
            framePending = true
            postOnAnimation(nextFrame)
        }
    }

    private fun drawPress(canvas: Canvas, position: PhysicalButtonPositions.Position,
        index: Int, action: String, strength: Float, release: Float, halfSlot: Float) {
        val horizontal = position.edge == 0 || position.edge == 2
        val length = if (horizontal) width.toFloat() else height.toFloat()
        val center = position.fraction*length
        val halfWidth = minOf(34f*density,
            halfSlot-3f*density).coerceAtLeast(1f*density)
        val halfHeight = 14f*density
        val tint = if (index == 0) Color.rgb(117, 228, 196) else Color.rgb(132, 195, 255)
        canvas.save()
        when (position.edge) {
            0 -> canvas.translate(center, 23f*density)
            1 -> { canvas.translate(width-23f*density, center); canvas.rotate(90f) }
            2 -> canvas.translate(center, height-23f*density)
            else -> { canvas.translate(23f*density, center); canvas.rotate(-90f) }
        }
        // Layered translucent shapes give a soft glow without blur filters or extra layers.
        pen.style = Paint.Style.FILL
        pen.color = tint
        for (layer in 2 downTo 1) {
            val spread = layer*4f*density
            pill.set(-halfWidth-spread, -halfHeight-spread, halfWidth+spread, halfHeight+spread)
            pen.alpha = ((if (layer == 2) 16 else 31)*strength).toInt()
            canvas.drawRoundRect(pill, halfHeight+spread, halfHeight+spread, pen)
        }
        pill.set(-halfWidth, -halfHeight, halfWidth, halfHeight)
        pen.color = Color.rgb(9, 25, 36); pen.alpha = (238f*strength).toInt()
        canvas.drawRoundRect(pill, halfHeight, halfHeight, pen)
        pen.color = tint; pen.alpha = (44f*strength).toInt()
        canvas.drawRoundRect(pill, halfHeight, halfHeight, pen)
        pen.style = Paint.Style.STROKE; pen.strokeWidth = density
        pen.alpha = (205f*strength).toInt()
        canvas.drawRoundRect(pill, halfHeight, halfHeight, pen)
        if (release > 0f) {
            val expansion = (1f-(1f-release)*(1f-release))*29f*density
            pill.inset(-expansion, -expansion)
            pen.alpha = (145f*(1f-release)*(1f-release)).toInt()
            pen.strokeWidth = (1.6f-.6f*release)*density
            canvas.drawRoundRect(pill, halfHeight+expansion, halfHeight+expansion, pen)
        }
        pen.style = Paint.Style.FILL
        pen.color = tint; pen.alpha = (245f*strength).toInt()
        val railHalf = minOf(22f*density, halfWidth)
        val railY = (if (position.edge == 2) 19f else -19f)*density
        pill.set(-railHalf, railY-1.5f*density, railHalf, railY+1.5f*density)
        canvas.drawRoundRect(pill, 1.5f*density, 1.5f*density, pen)
        pen.color = Color.WHITE; pen.alpha = (255f*strength).toInt()
        val fit = ((halfWidth*2f-8f*density).coerceAtLeast(1f)/(52f*density)).coerceAtMost(1f)
        canvas.scale(fit, fit)
        PhysicalButtonIcons.draw(canvas, 0f, 0f, 1.05f*density, index, action,
            Color.WHITE, (255f*strength).toInt())
        pen.alpha = 255
        canvas.restore()
    }
}
