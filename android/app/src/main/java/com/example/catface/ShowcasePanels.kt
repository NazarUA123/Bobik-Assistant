package com.example.catface

import android.animation.ValueAnimator
import android.content.Context
import android.graphics.Canvas
import android.graphics.LinearGradient
import android.graphics.Paint
import android.graphics.Path
import android.graphics.PathMeasure
import android.graphics.RectF
import android.graphics.Shader
import android.graphics.Typeface
import android.provider.Settings
import android.view.MotionEvent
import android.view.View
import android.view.animation.DecelerateInterpolator
import android.view.animation.LinearInterpolator
import org.json.JSONObject
import java.util.Locale
import kotlin.math.abs
import kotlin.math.floor
import kotlin.math.roundToInt

/** Demo panels; the weather renderer also accepts real assistant data. */
class ShowcasePanels(context: Context) : View(context) {
    private fun rgb(value: Int) = value or -0x1000000
    private val bg = rgb(0x101216)
    private val card = rgb(0x1C2027)
    private val track = rgb(0x323943)
    private val white = rgb(0xF6F8FB)
    private val soft = rgb(0xB2BECC)
    private val blue = rgb(0x94DAFA)
    private val mint = rgb(0x75E4C4)
    private val gold = rgb(0xFFCA73)
    private val coral = rgb(0xFF8892)
    private val regular = Typeface.create("sans-serif", Typeface.NORMAL)
    private val bold = Typeface.create("sans-serif", Typeface.BOLD)
    private val ink = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        strokeCap = Paint.Cap.ROUND
        strokeJoin = Paint.Join.ROUND
    }
    private val shape = Path()
    private var panel = ""
    private var unit = 1f
    private var leftInset = 0f
    private var topInset = 0f

    // Un solo reloj para la entrada. ValueAnimator aplica la escala del sistema, también en API 22.
    private var progress = 1f
    private var pendingEntry = false
    private val entry = ValueAnimator.ofFloat(0f, 1f).apply {
        duration = 600L
        interpolator = LinearInterpolator()
        addUpdateListener {
            progress = it.animatedFraction
            invalidate()
        }
    }

    private fun reveal(index: Int = 0, delay: Float = .06f, span: Float = .64f): Float {
        if (progress >= 1f) return 1f
        val t = ((progress - index * delay) / span).coerceIn(0f, 1f)
        return t * (2f - t)
    }

    private class Target(val bounds: RectF, val tap: () -> Unit)
    private val targets = mutableListOf<Target>()
    private var pressedTarget: Target? = null
    private var registerTargets = false
    private var weatherSwipeStartX = 0f
    private var weatherSwipeStartY = 0f
    private var weatherSwipeTracking = false

    init { isSoundEffectsEnabled = false }

    fun display(id: String) {
        entry.cancel()
        weatherChange.cancel()
        panel = id
        weatherEntering = id == "tiempo"
        weatherTemperature = forecast[selectedHour].temperature.toFloat()
        weatherSwipeTracking = false
        pressedTarget = null
        targets.clear()
        registerTargets = true
        pendingEntry = when (id) {
            "cuidados", "marcador", "ruta", "musica", "tiempo", "lista", "alarma" -> true
            else -> false
        }
        progress = 1f
        if (isAttachedToWindow) startEntry()
        invalidate()
    }

    private fun startEntry() {
        if (!pendingEntry) return
        pendingEntry = false
        if (!animationsEnabled()) {
            finishEntry()
            return
        }
        entry.start()
    }

    // Leer una vez al iniciar, nunca por fotograma. Disponible desde API 17.
    private fun animationsEnabled(): Boolean = try {
        Settings.Global.getFloat(context.contentResolver, Settings.Global.ANIMATOR_DURATION_SCALE, 1f) > 0f
    } catch (_: SecurityException) {
        true // ValueAnimator sigue aplicando la escala del sistema si no se puede consultar.
    }

    override fun onAttachedToWindow() {
        super.onAttachedToWindow()
        startEntry()
    }

    override fun onDetachedFromWindow() {
        finishEntry()
        pressedTarget = null
        super.onDetachedFromWindow()
    }

    internal fun finishEntry() {
        entry.cancel()
        weatherChange.cancel()
        pendingEntry = false
        progress = 1f
        weatherEntering = false
        weatherSwipeTracking = false
        weatherTemperature = forecast[selectedHour].temperature.toFloat()
        invalidate()
    }

    override fun onDraw(canvas: Canvas) {
        super.onDraw(canvas)
        canvas.drawColor(bg)
        unit = minOf(width / 640f, height / 292f)
        if (unit <= 0f) return
        leftInset = (width - 640 * unit) / 2
        topInset = (height - 292 * unit) / 2
        with(canvas) {
            save()
            translate(leftInset, topInset)
            scale(unit, unit)
            clipRect(0, 0, 640, 292)
            when (panel) {
                "cuidados" -> care()
                "marcador" -> score()
                "ruta" -> route()
                "musica" -> music()
                "tiempo" -> weather()
                "lista" -> shopping()
                "alarma" -> alarm()
                else -> Unit
            }
            restore()
        }
        registerTargets = false
    }

    private fun target(x: Int, y: Int, w: Int, h: Int, tap: () -> Unit) {
        targets.add(Target(RectF(x.toFloat(), y.toFloat(), (x + w).toFloat(), (y + h).toFloat()), tap))
    }

    override fun onTouchEvent(event: MotionEvent): Boolean {
        if (unit <= 0f) return false
        val x = (event.x - leftInset) / unit
        val y = (event.y - topInset) / unit
        when (event.actionMasked) {
            MotionEvent.ACTION_DOWN -> {
                weatherSwipeStartX = x
                weatherSwipeStartY = y
                weatherSwipeTracking = panel == "tiempo" && forecast.size > 7 && y in 152f..288f
                pressedTarget = targets.firstOrNull { it.bounds.contains(x, y) }
                return pressedTarget != null || weatherSwipeTracking
            }
            MotionEvent.ACTION_MOVE -> {
                if (weatherSwipeTracking && abs(x - weatherSwipeStartX) > 12f) {
                    pressedTarget = null
                    parent?.requestDisallowInterceptTouchEvent(true)
                } else if (pressedTarget?.bounds?.contains(x, y) != true) pressedTarget = null
            }
            MotionEvent.ACTION_CANCEL, MotionEvent.ACTION_POINTER_DOWN -> {
                pressedTarget = null
                weatherSwipeTracking = false
            }
            MotionEvent.ACTION_UP -> {
                val dx = x - weatherSwipeStartX
                if (weatherSwipeTracking && abs(dx) > 40f && abs(dx) > abs(y - weatherSwipeStartY)) {
                    weatherOffset = (weatherOffset + if (dx < 0f) 6 else -6).coerceIn(0, (forecast.size - 7).coerceAtLeast(0))
                    targets.clear()
                    registerTargets = true
                    invalidate()
                } else if (pressedTarget?.bounds?.contains(x, y) == true) performClick()
                pressedTarget = null
                weatherSwipeTracking = false
            }
        }
        return true
    }

    override fun performClick(): Boolean {
        val action = pressedTarget?.tap ?: return super.performClick()
        pressedTarget = null
        action()
        invalidate()
        super.performClick()
        return true
    }

    // Aplicar la opacidad directamente a Paint evita capas temporales de Canvas.saveLayerAlpha.
    private var opacity = 1f
    private inline fun Canvas.appear(fraction: Float, body: () -> Unit) {
        if (fraction <= 0f) return
        if (fraction < 1f) {
            save()
            translate(0f, 9f * (1f - fraction))
            opacity = fraction
        }
        body()
        if (fraction < 1f) {
            opacity = 1f
            restore()
        }
    }

    private fun paint(color: Int, stroke: Float = 0f): Paint {
        ink.color = color
        if (opacity < 1f) ink.alpha = (ink.alpha * opacity).roundToInt()
        ink.style = if (stroke == 0f) Paint.Style.FILL else Paint.Style.STROKE
        ink.strokeWidth = stroke
        return ink
    }

    private fun Canvas.text(s: String, x: Int, y: Int, size: Int, color: Int = white,
                            heavy: Boolean = false, align: Paint.Align = Paint.Align.LEFT) {
        ink.typeface = if (heavy) bold else regular
        ink.textSize = size.toFloat()
        ink.textAlign = align
        drawText(s, x.toFloat(), y.toFloat(), paint(color))
    }

    private fun Canvas.middle(s: String, x: Int, y: Int, size: Int, color: Int = white, heavy: Boolean = false) =
        text(s, x, y, size, color, heavy, Paint.Align.CENTER)

    private fun Canvas.end(s: String, x: Int, y: Int, size: Int, color: Int = white, heavy: Boolean = false) =
        text(s, x, y, size, color, heavy, Paint.Align.RIGHT)

    private fun Canvas.box(x: Int, y: Int, w: Int, h: Int, r: Int, color: Int, stroke: Float = 0f) =
        drawRoundRect(x.toFloat(), y.toFloat(), (x + w).toFloat(), (y + h).toFloat(),
            r.toFloat(), r.toFloat(), paint(color, stroke))

    private fun Canvas.dot(x: Int, y: Int, r: Int, color: Int, stroke: Float = 0f) =
        drawCircle(x.toFloat(), y.toFloat(), r.toFloat(), paint(color, stroke))

    private fun Canvas.line(x: Int, y: Int, x2: Int, y2: Int, color: Int, stroke: Float = 2f) =
        drawLine(x.toFloat(), y.toFloat(), x2.toFloat(), y2.toFloat(), paint(color, stroke))

    private inline fun Canvas.figure(color: Int, stroke: Float = 0f, build: Path.() -> Unit) {
        shape.rewind()
        shape.build()
        drawPath(shape, paint(color, stroke))
    }

    private inline fun gradient(shader: Shader, draw: () -> Unit) {
        ink.shader = shader
        draw()
        ink.shader = null
    }

    private val cleaned = BooleanArray(2)
    private val emptied = BooleanArray(2)
    private val history = arrayOf(intArrayOf(5, 7, 6, 4, 5, 3, 4), intArrayOf(2, 4, 1, 6, 4, 5, 2))
    private val totals = Array(2) { "${history[it].sum()} en total" }
    private val weekdays = arrayOf("L", "M", "X", "J", "V", "S", "D")

    private fun Canvas.care() {
        text("Areneros", 18, 31, 24, white, true)
        dot(520, 23, 4, mint)
        end("2 conectados", 622, 28, 14, soft)
        for (i in 0..1) {
            val x = 16 + 310 * i
            val accent = if (i == 0) blue else mint
            val level = if (emptied[i]) 0 else if (i == 0) 26 else 18
            box(x, 45, 298, 238, 14, card)
            text(if (i == 0) "Estudio" else "Dormitorio", x + 15, 70, 17, white, true)
            end(if (cleaned[i]) "Recién limpio" else "Listo", x + 282, 69, 13, mint, true)
            text(if (level == 0) "0 %" else if (i == 0) "26 %" else "18 %", x + 14, 108, 35, white, true)
            end(if (emptied[i]) "Depósito vacío" else "Depósito usado", x + 282, 105, 14, soft)
            box(x + 15, 118, 268, 5, 3, track)
            val fill = (268 * level / 100 * reveal(i, .08f, .85f)).roundToInt()
            if (fill > 0) box(x + 15, 118, fill, 5, 3, accent)
            text("Usos esta semana", x + 15, 147, 14, soft)
            end(totals[i], x + 282, 147, 14, white, true)
            history[i].forEachIndexed { day, count ->
                val cx = x + 35 + day * 38
                middle(weekdays[day], cx, 222, 12, if (day == 6) accent else soft, true)
                val bar = (count * 6 * reveal(day)).roundToInt()
                if (bar > 0) box(cx - 15, 202 - bar, 30, bar, 3, if (day == 6) accent else rgb(0x515E70))
            }
            for (j in 0..1) {
                val bx = x + 12 + j * 140
                val done = if (j == 0) cleaned[i] else emptied[i]
                val label = if (j == 0) (if (done) "Limpio" else "Limpiar") else (if (done) "Vacío" else "Vaciar")
                box(bx, 233, 134, 39, 12, if (done) mint else track)
                middle(label, bx + 67, 258, 15, if (done) bg else white, true)
                if (registerTargets) target(bx, 229, 134, 49) {
                    if (j == 0) cleaned[i] = !cleaned[i] else emptied[i] = !emptied[i]
                }
            }
        }
    }

    private fun Canvas.crest(x: Int, letter: String, color: Int) {
        save()
        translate(x.toFloat(), 77f)
        figure(color) {
            moveTo(-19f, -19f); lineTo(0f, -23f); lineTo(19f, -19f)
            lineTo(17f, 3f); quadTo(16f, 14f, 0f, 23f); quadTo(-16f, 14f, -17f, 3f); close()
        }
        middle(letter, 0, 7, 25, bg, true)
        restore()
    }

    private fun Canvas.score() {
        text("Liga del Sol", 18, 27, 19, white, true)
        text("Jornada 12", 140, 27, 14, soft)
        box(514, 5, 108, 28, 14, rgb(0x48262E))
        dot(529, 19, 4, coral)
        text("EN JUEGO", 541, 24, 13, coral, true)
        box(16, 41, 608, 72, 12, card)
        box(16, 41, 200, 72, 12, rgb(0x78293E))
        box(424, 41, 200, 72, 12, rgb(0x17466E))
        crest(50, "A", rgb(0xFFC2BB))
        crest(590, "F", blue)
        text("Aurora FC", 82, 76, 21, white, true)
        text("Local", 82, 96, 14, white)
        end("Faro Sur", 558, 76, 21, white, true)
        end("Visitante", 558, 96, 14, white)
        middle("2", 250, 95, 51, white, true)
        middle("1", 390, 95, 51, white, true)
        middle("74′", 320, 77, 23, mint, true)
        middle("2.ª parte", 320, 96, 13, soft)

        box(16, 123, 608, 105, 11, card)
        text("Último gol", 33, 150, 14, soft)
        text("63′  Vega", 32, 181, 24, white, true)
        text("Aurora FC", 33, 207, 16, coral, true)
        val chalk = rgb(0xA3DBBC)
        box(193, 132, 421, 87, 6, rgb(0x18503E))
        for (i in 0..4) box(203 + i * 80, 138, 40, 75, 0, rgb(0x21634A))
        box(203, 138, 400, 75, 0, chalk, 1f)
        line(403, 138, 403, 213, chalk, 1f)
        dot(403, 176, 20, chalk, 1f)
        dot(403, 176, 2, chalk)
        box(203, 151, 48, 49, 0, chalk, 1f)
        box(555, 151, 48, 49, 0, chalk, 1f)
        box(203, 163, 15, 25, 0, chalk, 1f)
        box(588, 163, 15, 25, 0, chalk, 1f)
        line(491, 195, 535, 168, gold, 2f)
        line(535, 168, 601, 180, gold, 2f)
        dot(535, 168, 8, white)
        dot(535, 168, 4, rgb(0xB72945))
        dot(601, 180, 5, gold)
        text("58 %", 20, 254, 17, coral, true)
        middle("Posesión", 320, 254, 15, soft)
        end("42 %", 620, 254, 17, blue, true)
        val fill = reveal(span = 1f)
        val home = (346 * fill).roundToInt()
        val away = (250 * fill).roundToInt()
        if (home > 0) box(20, 264, home, 8, 4, coral)
        if (away > 0) box(620 - away, 264, away, 8, 4, blue)
    }

    private val mapFade = LinearGradient(0f, 0f, 295f, 0f, intArrayOf(bg, bg, bg, 0x00101216), null, Shader.TileMode.CLAMP)
    private val blocks by lazy(LazyThreadSafetyMode.NONE) {
        // Agrupar manzanas por color en vez de emitir cientos de rectángulos en cada fotograma.
        val paths = Array(3) { Path() }
        for (i in 2..10) for (j in -2..10) {
            val k = when {
                i == 6 && j in 0..2 || i == 9 && j in 8..10 -> 0
                (i + j) % 3 == 0 -> 1
                else -> 2
            }
            val x = i * 65f
            val y = j * 35f
            paths[k].addRoundRect(x, y, x + 60, y + 30, 3f, 3f, Path.Direction.CW)
        }
        paths
    }
    private val routePath = Path().apply {
        moveTo(304f, 234f); lineTo(345f, 217f); lineTo(418f, 195f)
        lineTo(538f, 146f); lineTo(578f, 118f); lineTo(562f, 80f)
    }
    private val routeMeasure = PathMeasure(routePath, false)
    private val routeLength = routeMeasure.length
    private val routeSegment = Path()

    private fun Canvas.route() {
        drawColor(rgb(0x202A36))
        save()
        rotate(-23f, 411f, 145f)
        drawPath(blocks[0], paint(rgb(0x24483F)))
        drawPath(blocks[1], paint(rgb(0x2E3946)))
        drawPath(blocks[2], paint(rgb(0x293340)))
        for (i in -2..6) line(i * 130 - 3, -80, i * 130 - 3, 450, rgb(0x485563), 2f)
        for (i in -2..6) line(-100, i * 70 - 3, 810, i * 70 - 3, rgb(0x485563), 2f)
        restore()
        figure(rgb(0x164663), 32f) {
            moveTo(467f, -25f); cubicTo(440f, 97f, 576f, 95f, 508f, 180f)
            cubicTo(437f, 262f, 492f, 273f, 465f, 324f)
        }
        for (edge in 0..1) {
            val color = if (edge == 0) rgb(0x1B2633) else rgb(0x627080)
            val w = if (edge == 0) 9f else 4f
            figure(color, w) {
                moveTo(222f, 270f); lineTo(345f, 217f); lineTo(418f, 195f)
                lineTo(538f, 146f); lineTo(578f, 118f); lineTo(654f, 104f)
            }
            figure(color, w) {
                moveTo(286f, -12f); lineTo(331f, 103f); lineTo(418f, 195f); lineTo(536f, 306f)
            }
            line(281, 136, 629, -12, color, w)
        }
        middle("El Prado", 381, 42, 14, mint, true)
        middle("CENTRO", 396, 145, 17, soft, true)
        middle("La Ribera", 560, 247, 15, soft)
        val distance = routeLength * progress * progress * (3f - 2f * progress)
        val visiblePath = if (progress >= 1f) routePath else {
            routeSegment.rewind()
            routeMeasure.getSegment(0f, distance, routeSegment, true)
            routeSegment
        }
        drawPath(visiblePath, paint(rgb(0x0D2443), 12f))
        drawPath(visiblePath, paint(blue, 6f))
        // El tramo con tráfico se revela al pasar por él, entre las distancias 145 y 186.
        if (distance > 145f) {
            val traffic = ((distance - 145f) / 41f).coerceAtMost(1f)
            drawLine(441f, 186f, 441f + 38 * traffic, 186f - 16 * traffic, paint(gold, 6f))
        }
        dot(304, 234, 22, 0x3388CBFF)
        dot(304, 234, 11, white)
        dot(304, 234, 8, rgb(0x3888F0))
        figure(coral) { moveTo(550f, 65f); lineTo(562f, 82f); lineTo(574f, 65f); close() }
        dot(562, 58, 14, coral)
        dot(562, 58, 6, bg)
        middle("Estación", 562, 32, 15, white, true)
        gradient(mapFade) { box(0, 0, 295, 292, 0, white) }
        box(14, 13, 242, 266, 16, rgb(0x191E26))
        text("Estación del Norte", 30, 49, 22, white, true)
        text("Plaza del Reloj, 4", 31, 73, 15, soft)
        text("25 min", 28, 123, 41, mint, true)
        text("9,4 km", 31, 150, 19, white)
        line(31, 165, 237, 165, track, 1f)
        text("Llegada prevista", 31, 189, 15, soft)
        text("17:58", 29, 229, 37, blue, true)
        dot(36, 253, 4, gold)
        text("Tráfico moderado", 49, 258, 15, white)
    }

    private val albumSky = LinearGradient(15f, 0f, 200f, 214f,
        intArrayOf(rgb(0x392A71), rgb(0xD46987), rgb(0xFFC58A)), null, Shader.TileMode.CLAMP)
    private val albumSun = LinearGradient(0f, 44f, 0f, 143f, rgb(0xFFF4C7), rgb(0xFFAE73), Shader.TileMode.CLAMP)
    private val waves by lazy(LazyThreadSafetyMode.NONE) {
        val paths = Array(2) { Path() }
        for (i in 0..19) {
            val y = 121f + i * 6
            val path = paths[if (i < 9) 0 else 1]
            path.moveTo(0f, y)
            path.cubicTo(96f, y + 4, 116f, y + 93 - i * 4, 250f, y + 20)
        }
        paths
    }

    private fun Canvas.music() {
        // Portada vectorial original, sin fuentes de audio ni temporizador.
        save()
        translate(22f, 21f)
        shape.rewind()
        shape.addRoundRect(0f, 0f, 250f, 250f, 14f, 14f, Path.Direction.CW)
        clipPath(shape)
        gradient(albumSky) {
            box(0, 0, 250, 250, 0, white)
        }
        dot(152, 99, 66, 0x55FFE1B6, 1f)
        dot(152, 99, 76, 0x55FFE1B6, 1f)
        gradient(albumSun) { dot(152, 99, 54, white) }
        figure(rgb(0x754879)) {
            moveTo(0f, 86f); cubicTo(70f, 94f, 130f, 186f, 250f, 100f)
            lineTo(250f, 250f); lineTo(0f, 250f); close()
        }
        figure(rgb(0x302E61)) {
            moveTo(0f, 170f); cubicTo(80f, 196f, 135f, 115f, 250f, 121f)
            lineTo(250f, 250f); lineTo(0f, 250f); close()
        }
        drawPath(waves[0], paint(rgb(0xFFC3A8), 1.3f))
        drawPath(waves[1], paint(blue, 1.3f))
        text("M A R E A", 17, 31, 13, white, true)
        restore()
        box(299, 26, 92, 26, 13, rgb(0x22343F))
        middle("EN PAUSA", 345, 44, 12, blue, true)
        text("Luz de sal", 298, 93, 36, white, true)
        text("Vera Azul  ·  Marea", 300, 121, 19, soft)
        box(301, 146, 311, 4, 2, track)
        val fill = 105f * reveal(span = 1f)
        drawRoundRect(301f, 146f, 301f + fill, 150f, 2f, 2f, paint(blue))
        drawCircle(301f + fill, 148f, 6f, paint(blue))
        text("1:12", 301, 172, 14, soft)
        end("3:34", 612, 172, 14, soft)
        dot(457, 223, 34, white)
        for (step in -1..1) {
            save()
            translate(457f + step * 99, 223f)
            if (step < 0) scale(-1f, 1f)
            if (step != 0) {
                scale(.75f, .75f)
                line(17, -13, 17, 13, white, 5f)
            }
            figure(if (step == 0) bg else white) {
                moveTo(-8f, -14f); lineTo(14f, 0f); lineTo(-8f, 14f); close()
            }
            restore()
        }
    }

    private val cloud = LinearGradient(0f, -30f, 0f, 29f, white, rgb(0xADC7DE), Shader.TileMode.CLAMP)
    private class Hour(val label: String, val temperature: Int, val sky: String, wind: Int?, humidity: Int?,
                       val icon: String = sky, val daylight: Boolean = true, val date: String = "") {
        val details = listOfNotNull(wind?.let { "$it km/h" }, humidity?.let { "Humedad $it %" })
            .joinToString("   ·   ").ifEmpty { "Viento —   ·   Humedad —" }
    }
    private var forecast = listOf(
        Hour("Ahora", 22, "Nubes y claros", 12, 56), Hour("14:00", 24, "Soleado", 10, 47),
        Hour("15:00", 25, "Soleado", 10, 43), Hour("16:00", 24, "Nubes y claros", 14, 53),
        Hour("17:00", 22, "Nublado", 16, 61), Hour("18:00", 20, "Lluvia", 18, 76),
        Hour("19:00", 19, "Lluvia", 15, 80)
    )
    private var realWeather = false
    private var weatherLocation = "Madrid"
    private var weatherDaily = emptyMap<String, Pair<Int, Int>>()
    private var weatherOffset = 0
    private var weatherDigitCount = 2
    private var weatherSigned = false

    /** Uses exactly the demo's drawing, hit targets and digit animations with real data. */
    fun displayWeather(action: JSONObject): Boolean {
        val current = action.optJSONObject("current") ?: return false
        fun finite(data: JSONObject, name: String, minimum: Double, maximum: Double): Double? =
            data.optDouble(name, Double.NaN).takeIf { it.isFinite() && it in minimum..maximum }
        fun hour(data: JSONObject, label: String): Hour? {
            val temperature = finite(data, "temperature", -999.0, 999.0) ?: return null
            val condition = data.optString("condition").trim().take(100).ifEmpty { "Sin descripción" }
            val code = data.optInt("weather_code", -1)
            val icon = when (code) {
                0, 1 -> "Soleado"
                2 -> "Nubes y claros"
                45, 48 -> "Niebla"
                71, 73, 75, 77, 85, 86 -> "Nieve"
                95, 96, 99 -> "Tormenta"
                in 51..67, in 80..82 -> "Lluvia"
                else -> "Nublado"
            }
            return Hour(label, temperature.roundToInt(), condition.replaceFirstChar { it.titlecase(Locale.getDefault()) },
                finite(data, "wind_speed", 0.0, 1000.0)?.roundToInt(),
                finite(data, "humidity", 0.0, 100.0)?.roundToInt(), icon,
                when (val daylight = data.opt("is_day")) {
                    is Boolean -> daylight
                    is Number -> daylight.toInt() != 0
                    else -> true
                }, data.optString("time").take(10))
        }
        val now = hour(current, "Ahora") ?: return false
        val timePattern = Regex("^\\d{4}-\\d{2}-\\d{2}T\\d{2}:\\d{2}")
        val currentTime = current.optString("time").take(16)
        val hours = mutableListOf(now)
        val seen = mutableSetOf<String>()
        val hourly = action.optJSONArray("hourly")
        if (hourly != null) for (i in 0 until minOf(hourly.length(), 96)) {
            val data = hourly.optJSONObject(i) ?: continue
            val time = data.optString("time")
            if (!timePattern.containsMatchIn(time)) continue
            val stamp = time.take(16)
            // The API includes the current clock hour; do not repeat it beside Ahora.
            if ((currentTime.length == 16 && stamp <= currentTime) || !seen.add(stamp)) continue
            hour(data, time.substring(11, 16))?.let { hours.add(it) }
            if (hours.size >= 49) break
        }
        val daily = mutableMapOf<String, Pair<Int, Int>>()
        val days = action.optJSONArray("daily")
        if (days != null) for (i in 0 until minOf(days.length(), 8)) {
            val day = days.optJSONObject(i) ?: continue
            val date = day.optString("date").ifEmpty { day.optString("time") }.take(10)
            val high = finite(day, "temperature_max", -999.0, 999.0)
            val low = finite(day, "temperature_min", -999.0, 999.0)
            if (date.length == 10 && high != null && low != null && high >= low) daily[date] = high.roundToInt() to low.roundToInt()
        }
        forecast = hours
        selectedHour = 0
        weatherOffset = 0
        realWeather = true
        weatherLocation = action.optString("location").trim().take(80).ifEmpty { "Tu ubicación" }
        weatherDaily = daily
        weatherDigitCount = hours.maxOf { abs(it.temperature).toString().length }.coerceIn(1, 3)
        weatherSigned = hours.any { it.temperature < 0 }
        importantForAccessibility = IMPORTANT_FOR_ACCESSIBILITY_YES
        isFocusable = true
        updateWeatherDescription()
        display("tiempo")
        return true
    }

    private fun updateWeatherDescription() {
        if (!realWeather) return
        val hour = forecast[selectedHour]
        contentDescription = "$weatherLocation. ${hour.label}, ${hour.date}. ${hour.temperature} grados, ${hour.sky}. ${hour.details}." +
            if (forecast.size > 7) " Desliza las horas a izquierda o derecha para ver más previsión." else ""
    }
    private var selectedHour = 0
    private var weatherEntering = false
    private var weatherTemperature = forecast[0].temperature.toFloat()
    private val weatherChange = ValueAnimator.ofFloat(weatherTemperature, weatherTemperature).apply {
        interpolator = DecelerateInterpolator()
        addUpdateListener {
            weatherTemperature = it.animatedValue as Float
            invalidate()
        }
    }

    private fun shownWeatherTemperature(): Float = if (weatherEntering) {
        forecast[selectedHour].temperature * reveal(span = .94f)
    } else weatherTemperature

    private fun selectWeatherHour(index: Int) {
        if (index == selectedHour) return
        // Partir de la posición visible, incluso si otra selección o la entrada siguen en marcha.
        val from = shownWeatherTemperature()
        weatherChange.cancel()
        weatherEntering = false
        selectedHour = index
        updateWeatherDescription()
        val to = forecast[index].temperature.toFloat()
        weatherTemperature = from
        if (!isAttachedToWindow || from == to || !animationsEnabled()) {
            weatherTemperature = to
            return
        }
        weatherChange.setFloatValues(from, to)
        weatherChange.duration = (260L + (abs(to - from) * 36f).toLong()).coerceAtMost(600L)
        weatherChange.start()
    }

    private class TemperatureType(size: Float, typeface: Typeface) {
        val textSize = size
        val digitWidth: Float
        val degreeWidth: Float
        val signWidth: Float
        val top: Float
        val bottom: Float
        init {
            val measure = Paint(Paint.ANTI_ALIAS_FLAG).also {
                it.typeface = typeface
                it.textSize = size
            }
            digitWidth = measure.measureText("0")
            degreeWidth = measure.measureText("°")
            signWidth = measure.measureText("−")
            top = measure.ascent()
            bottom = measure.descent()
        }
    }
    private val largeTemperature = TemperatureType(93f, bold)
    private val smallTemperature = TemperatureType(23f, bold)
    private val temperatureDigits = Array(10) { it.toString() }
    private val temperaturePlaces = intArrayOf(100, 10, 1)

    private fun Canvas.rollingDegrees(value: Float, x: Int, y: Int, type: TemperatureType,
                                      centered: Boolean = false) {
        // The demo keeps two drums. Real data may need a sign and a third drum.
        val count = weatherDigitCount
        val signWidth = if (weatherSigned) type.signWidth else 0f
        val span = signWidth + type.digitWidth * count + type.degreeWidth
        val fit = minOf(1f, (if (centered) 78f else 184f) / span)
        save()
        translate(x.toFloat(), y.toFloat())
        scale(fit, fit)
        val left = if (centered) -span / 2f else 0f
        val digitLeft = left + signWidth
        val step = type.bottom - type.top
        ink.typeface = bold
        ink.textSize = type.textSize
        ink.textAlign = Paint.Align.LEFT
        val digitPaint = paint(white)
        if (weatherSigned && value < 0f) drawText("−", left, 0f, digitPaint)
        save()
        clipRect(digitLeft - 1f, type.top, digitLeft + type.digitWidth * count + 1f, type.bottom)
        val magnitude = abs(value)
        for (column in 0 until count) {
            val place = temperaturePlaces[3 - count + column]
            val whole = floor(magnitude / place).toInt()
            // La decena solo gira durante el acarreo (19→20 / 20→19), como un contador.
            val position = whole + (magnitude - whole * place - (place - 1)).coerceIn(0f, 1f)
            val lower = floor(position).toInt()
            val fraction = position - lower
            val digitX = digitLeft + column * type.digitWidth
            drawText(temperatureDigits[lower % 10], digitX, -fraction * step, digitPaint)
            if (fraction > 0f) {
                drawText(temperatureDigits[(lower + 1) % 10], digitX, (1f - fraction) * step, digitPaint)
            }
        }
        restore()
        drawText("°", digitLeft + type.digitWidth * count, 0f, digitPaint)
        restore()
    }

    private fun Canvas.sky(x: Int, y: Int, factor: Float, condition: String, daylight: Boolean = true) {
        save()
        translate(x.toFloat(), y.toFloat())
        scale(factor, factor)
        if (condition == "Soleado" || condition == "Nubes y claros") {
            save()
            if (condition != "Soleado") translate(21f, -18f)
            if (daylight) {
                dot(0, 0, 24, gold)
                repeat(8) {
                    line(0, -34, 0, -43, gold, 6f)
                    rotate(45f)
                }
            } else {
                figure(gold) {
                    moveTo(13f, -27f)
                    cubicTo(-27f, -35f, -40f, 17f, -3f, 29f)
                    cubicTo(10f, 34f, 25f, 27f, 31f, 17f)
                    cubicTo(1f, 24f, -11f, -8f, 13f, -27f)
                    close()
                }
            }
            restore()
        }
        if (condition != "Soleado") {
            if (condition == "Lluvia") translate(0f, -12f)
            if (condition == "Nubes y claros") translate(-5f, 8f)
            gradient(cloud) {
                dot(-28, 8, 20, white)
                dot(-6, -4, 28, white)
                dot(23, 5, 23, white)
                box(-28, 4, 51, 24, 0, white)
            }
            if (condition == "Lluvia") for (dx in -1..1) line(dx * 23, 40, dx * 23 - 6, 53, blue, 7f)
            if (condition == "Nieve") for (dx in -1..1) {
                line(dx * 23 - 5, 43, dx * 23 + 5, 53, white, 3f)
                line(dx * 23 - 5, 53, dx * 23 + 5, 43, white, 3f)
            }
            if (condition == "Tormenta") figure(gold) {
                moveTo(3f, 31f); lineTo(-12f, 52f); lineTo(0f, 51f)
                lineTo(-5f, 69f); lineTo(19f, 43f); lineTo(6f, 44f); close()
            }
            if (condition == "Niebla") {
                line(-38, 39, 38, 39, soft, 4f)
                line(-28, 51, 28, 51, soft, 4f)
            }
        }
        restore()
    }

    private fun Canvas.weather() {
        val current = forecast[selectedHour]
        sky(84, 85, 1.06f, current.icon, current.daylight)
        rollingDegrees(shownWeatherTemperature(), 167, 112, largeTemperature)
        weatherText(weatherLocation, 42, 25, white, true)
        weatherText(current.sky, 72, 21, blue, true)
        val range = if (!realWeather) "Máx. 25°    Mín. 14°" else weatherDaily[current.date]
            ?.let { "Máx. ${it.first}°    Mín. ${it.second}°" } ?: "Máx. —    Mín. —"
        weatherText(range, 100, 16, white, false)
        weatherText(current.details, 126, 15, soft, false)
        line(18, 146, 622, 146, track, 1f)
        for (column in 0 until minOf(7, forecast.size - weatherOffset)) {
            val i = weatherOffset + column
            val hour = forecast[i]
            val x = 56 + column * 88
            val active = i == selectedHour
            appear(reveal(column)) {
                if (active) {
                    box(x - 39, 156, 78, 126, 14, rgb(0x203340))
                    box(x - 39, 156, 78, 126, 14, blue, 1.5f)
                }
                middle(hour.label, x, 181, 15, if (active) blue else soft, true)
                sky(x, 221, .44f, hour.icon, hour.daylight)
                rollingDegrees(hour.temperature * reveal(column), x, 268, smallTemperature, centered = true)
            }
            if (registerTargets) target(x - 43, 152, 86, 136) { selectWeatherHour(i) }
        }
    }

    private fun Canvas.weatherText(value: String, y: Int, size: Int, color: Int, heavy: Boolean) {
        ink.typeface = if (heavy) bold else regular
        ink.textSize = size.toFloat()
        val measured = ink.measureText(value)
        val fit = if (measured > 257f) 257f / measured else 1f
        save()
        translate(365f, y.toFloat())
        scale(fit, 1f)
        text(value, 0, 0, size, color, heavy)
        restore()
    }

    private val groups = listOf("Fruta y verdura", "Panadería", "Lácteos y huevos", "Despensa")
    private val items = listOf("Aguacates", "Tomates cherry", "Pan integral", "Panecillos",
        "Mozzarella fresca", "Huevos", "Aceite de oliva", "Café molido")
    private val checked = BooleanArray(items.size).apply { this[3] = true }
    private val groupColors = intArrayOf(mint, gold, blue, coral)
    private val counts = Array(items.size + 1) { if (it == 0) "¡Todo listo!" else "Faltan $it de ${items.size}" }

    private fun Canvas.shopping() {
        line(19, 13, 24, 13, gold)
        line(24, 13, 28, 29, gold)
        line(28, 29, 43, 29, gold)
        line(43, 29, 47, 18, gold)
        line(47, 18, 26, 18, gold)
        dot(30, 35, 2, gold); dot(42, 35, 2, gold)
        text("Lista de la compra", 60, 34, 24, white, true)
        val remaining = checked.count { !it }
        end(counts[remaining], 619, 32, 16, mint, true)
        for (group in groups.indices) {
            val x = 15 + (group / 2) * 310
            val y = 50 + (group % 2) * 120
            box(x, y, 300, 112, 13, card)
            dot(x + 20, y + 18, 4, groupColors[group])
            text(groups[group], x + 34, y + 23, 14, groupColors[group], true)
            for (row in 0..1) {
                val i = 2 * group + row
                val cy = y + 50 + row * 40
                appear(reveal(group % 2 * 2 + row, .12f)) {
                    if (checked[i]) {
                        dot(x + 24, cy, 10, mint)
                        line(x + 19, cy, x + 23, cy + 4, bg, 2.5f)
                        line(x + 23, cy + 4, x + 29, cy - 4, bg, 2.5f)
                    } else dot(x + 24, cy, 9, soft, 1.6f)
                    text(items[i], x + 46, cy + 6, 18, if (checked[i]) soft else white)
                    if (checked[i]) line(x + 46, cy, x + 46 + ink.measureText(items[i]).toInt(), cy, soft)
                }
                if (registerTargets) target(x, cy - 20, 300, 40) { checked[i] = !checked[i] }
            }
        }
    }

    private var alarmOn = true
    private val days = BooleanArray(7) { it < 5 }
    private fun ticks(major: Boolean): FloatArray {
        val points = FloatArray(if (major) 12 * 4 else 48 * 4)
        var k = 0
        for (i in 0 until 60) {
            if ((i % 5 == 0) != major) continue
            val angle = i * Math.PI / 30
            val x = kotlin.math.sin(angle).toFloat()
            val y = -kotlin.math.cos(angle).toFloat()
            val inner = if (major) 101 else 106
            points[k++] = 150 + x * 109
            points[k++] = 146 + y * 109
            points[k++] = 150 + x * inner
            points[k++] = 146 + y * inner
        }
        return points
    }
    private val hours = ticks(true)
    private val minutes = ticks(false)

    private fun Canvas.alarm() {
        val accent = if (alarmOn) blue else soft
        dot(150, 146, 123, card)
        dot(150, 146, 123, if (alarmOn) blue else track, 7f)
        drawLines(hours, paint(accent, 2.5f))
        drawLines(minutes, paint(rgb(0x5B6879), 1.4f))
        middle("ALARMA", 150, 106, 14, accent, true)
        middle("07:30", 150, 166, 60, white, true)
        middle(if (alarmOn) "Activada" else "Desactivada", 150, 198, 16, if (alarmOn) mint else soft)
        text("Despertar", 311, 84, 30, white, true)
        box(547, 52, 70, 38, 19, if (alarmOn) mint else track)
        dot(if (alarmOn) 598 else 566, 71, 14, if (alarmOn) bg else white)
        if (registerTargets) target(531, 42, 100, 58) { alarmOn = !alarmOn }
        line(312, 113, 616, 113, track, 1f)
        val repeatLabel = when {
            days.all { it } -> "Todos los días"
            days.none { it } -> "Una sola vez"
            days.indices.all { days[it] == (it < 5) } -> "De lunes a viernes"
            days.indices.all { days[it] == (it >= 5) } -> "Fin de semana"
            else -> "Días seleccionados"
        }
        text(repeatLabel, 312, 150, 18, soft)
        days.forEachIndexed { i, active ->
            val x = 330 + 45 * i
            appear(reveal(i)) {
                dot(x, 196, 19, if (active) accent else track)
                middle(weekdays[i], x, 202, 17, if (active) bg else white, true)
            }
            if (registerTargets) target(x - 22, 171, 44, 50) { days[i] = !days[i] }
        }
    }
}
