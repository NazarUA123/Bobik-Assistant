package com.example.catface

import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Path
import android.graphics.Typeface
import android.os.SystemClock
import android.util.AttributeSet
import android.view.View
import kotlin.math.abs
import kotlin.math.exp
import kotlin.math.min
import kotlin.math.sin
import kotlin.random.Random

/** Versión Canvas de cara_combinada.html. Misma escala, geometría y tiempos, sin WebView. */
class CatFaceView(context: Context, attrs: AttributeSet? = null) : View(context, attrs) {
    private class Pose(
        var pupil: Float, var open: Float, var brow: Float, var laugh: Float,
        var smile: Float, var mouth: Float, var ears: Float, color: Int
    ) {
        var red = Color.red(color).toFloat()
        var green = Color.green(color).toFloat()
        var blue = Color.blue(color).toFloat()
    }

    private fun normal() = Pose(.35f, 1f, 0f, 0f, .5f, 0f, 0f, 0x2382ff)
    private val poses = mapOf(
        "normal" to normal(),
        "mirar" to Pose(.55f, 1.1f, 0f, 0f, .4f, 0f, -.3f, 0x2382ff),
        "escuchar" to Pose(.8f, 1.2f, 0f, 0f, .2f, 0f, -.8f, 0x00c8ff),
        "hablar" to Pose(.45f, 1f, 0f, 0f, .4f, 1f, 0f, 0x2382ff),
        "pensar" to Pose(.3f, .7f, .2f, 0f, -.1f, 0f, .2f, 0x7864ff),
        "feliz" to Pose(.7f, 1f, 0f, 1f, 1f, .4f, -.4f, 0x3ccdff),
        "triste" to Pose(.8f, .8f, -1f, 0f, -.9f, 0f, 1f, 0x1e3caa),
        "enfadado" to Pose(.1f, .85f, 1f, 0f, -.8f, 0f, .6f, 0xff1e28),
        "sorprendido" to Pose(.2f, 1.4f, 0f, 0f, 0f, .8f, -.7f, 0x96d7ff),
        "dormido" to Pose(.3f, .05f, 0f, 0f, .3f, 0f, .6f, 0x194696),
        "no_molestar" to Pose(.3f, .05f, 0f, 0f, .3f, 0f, .6f, 0x9d5de5),
        "amor" to Pose(.8f, 1f, 0f, 0f, .9f, 0f, -.2f, 0xff50a0)
    )
    private val pose = normal()
    private val paint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        strokeCap = Paint.Cap.ROUND
        strokeJoin = Paint.Join.ROUND
        typeface = Typeface.DEFAULT_BOLD
        textSize = 60f
    }
    private val path = Path()
    private val sides = intArrayOf(-1, 1)
    // Mantener cada Path sin mutaciones permite a HWUI reutilizarlo durante la respiración.
    private val earPaths = Array(2) { Path() }
    private val earX = FloatArray(2) { Float.NaN }
    private val earY = FloatArray(2) { Float.NaN }
    private val whiskers = Array(6) { Path() }
    private val mouthPaths = Array(2) { Path() }
    private var cachedSmile = Float.NaN
    private val nextFrame = Runnable { if (running) invalidate() }
    private var mode = "normal"
    private var running = false
    private var last = 0L
    private var time = 0f
    private var tired = 0
    private var lid = 0f
    private var blinkIn = 2f
    private var blink = 1f
    private var reactionStart = -1000L
    private var reaction = 1f
    private var accent = 0f
    private var wakeUp = false
    private var transitions = true

    private fun refreshMotion() {
        transitions = android.provider.Settings.Global.getFloat(context.contentResolver,
            android.provider.Settings.Global.ANIMATOR_DURATION_SCALE, 1f) > 0f
    }

    private fun smoothing(dt: Float, rate: Float) = if (transitions) 1f - exp(-dt * rate) else 1f
    private var gazeIn = 0f
    private var target = false
    private var gx = 0f
    private var gy = 0f
    private var ox = 0f
    private var oy = 0f
    private var listen = 0f
    private var think = 0f
    private var speak = 0f
    private var volume = 0f
    var level = 0f

    // La boca sigue cada muestra; el resto de la cara acentúa grupos de sílabas.
    private var beatAge = 0f
    private var quiet = 0f
    private var valley = 0f
    private var peak = 0f
    private var gesture = -1
    private var speechNod = 0f
    private var tilt = 0f
    private var alert = 0f
    private var grin = 0f

    fun start() {
        refreshMotion()
        if (running) return
        running = true
        last = SystemClock.uptimeMillis()
        invalidate()
    }

    fun stop() { running = false; removeCallbacks(nextFrame) }

    override fun onDetachedFromWindow() {
        stop()
        super.onDetachedFromWindow()
    }

    override fun onWindowVisibilityChanged(visibility: Int) {
        super.onWindowVisibilityChanged(visibility)
        removeCallbacks(nextFrame)
        if (visibility == VISIBLE && running) {
            refreshMotion()
            last = SystemClock.uptimeMillis()
            postInvalidateOnAnimation()
        }
    }

    fun setMode(value: String) {
        if (value != mode && value in poses) {
            wakeUp = mode in setOf("dormido", "no_molestar")
            reactionStart = if (transitions) SystemClock.uptimeMillis() else -1000L
            if (transitions) blinkIn = maxOf(blinkIn, 1.25f)
            mode = value
            level = 0f
            if (mode == "hablar") {
                gesture = -1
                beatAge = 1.5f
                quiet = 0f
                valley = 0f
            }
            if (running) invalidate()
        }
    }

    fun setBattery(percent: Int) { tired = if (percent < 20) 2 else if (percent < 30) 1 else 0 }
    fun lookAt(x: Float, y: Float) {
        target = true
        gx = x.coerceIn(-1f, 1f)
        gy = y.coerceIn(-1f, 1f) * .7f
    }
    fun clearTarget() { target = false; gazeIn = 0f }

    private fun easeGesture(value: Float, goal: Float, speed: Float): Float {
        val next = value + (goal - value) * speed
        return if (abs(next - goal) < .001f) goal else next
    }

    private fun updateSpeech(dt: Float, energy: Float) {
        if (!transitions) return
        val speaking = mode == "hablar"
        if (!speaking && speechNod == 0f && tilt == 0f && alert == 0f && grin == 0f) return

        val sample = if (speaking) level.coerceIn(0f, 1f) else 0f
        beatAge = min(1.5f, beatAge + dt)
        if (beatAge > .55f) valley = min(valley, sample)
        if (sample < .1f) {
            quiet = min(1f, quiet + dt)
        } else {
            // Tras una pausa se puede responder antes. Con voz sostenida, espaciar los gestos.
            if ((quiet >= .22f && beatAge >= .55f) ||
                (beatAge >= .84f && (sample - valley >= .14f || beatAge >= 1.35f))) {
                gesture = (gesture + 1) % 4
                beatAge = 0f
                valley = 1f
                peak = sample
            }
            quiet = 0f
        }
        if (beatAge < .18f) peak = maxOf(peak, sample)
        val force = if (speaking && quiet < .15f) (.3f + .7f * peak) * energy else 0f
        val curious = gesture == 0 || gesture == 3
        val side = if (gesture == 0 || gesture == 2) 1f else -1f
        val speed = smoothing(dt, 10f)
        val nod = when {
            beatAge < .15f -> 1f
            beatAge < .31f -> -.35f
            else -> 0f
        }
        speechNod = easeGesture(speechNod, nod * force, speed)
        val lean = if (beatAge < .52f) side * force * (if (curious) 1f else .55f) else 0f
        tilt = easeGesture(tilt, lean, speed * .75f)
        alert = easeGesture(alert, if (beatAge < .36f) force else 0f, speed)
        val happy = gesture == 1 && tired == 0 && beatAge >= .15f && beatAge < .54f
        val smile = if (!happy || force == 0f) 0f else if (peak >= .28f) 1f else force
        val step = dt * 5.5f
        grin += (smile - grin).coerceIn(-step, step)
    }

    private fun update(dt: Float) {
        time = if (transitions) (time + dt) % 3600f else 0f
        val speed = smoothing(dt, 7f)
        fun mix(a: Float, b: Float) = a + (b - a) * speed
        listen = mix(listen, if (mode == "escuchar") 1f else 0f)
        speak = mix(speak, if (mode == "hablar") 1f else 0f)
        think = mix(think, if (mode == "pensar") 1f else 0f)
        volume += (level.coerceIn(0f, 1f) - volume) * smoothing(dt, if (level > volume) 27f else 14f)
        if (!transitions) { speechNod = 0f; tilt = 0f; alert = 0f; grin = 0f }
        val low = if (mode in setOf("dormido", "no_molestar")) 0 else tired
        val dim = when (low) { 2 -> .55f; 1 -> .75f; else -> 1f }
        updateSpeech(dt, dim)
        val yawn = transitions && low == 2 && time % 10 < 2.5f && (mode == "normal" || mode == "mirar")
        val m = poses.getValue(mode)
        val attention = if (mode == "hablar") alert else 0f
        with(pose) {
            pupil = mix(pupil, m.pupil + attention * .27f)
            val opening = (m.open + attention * .2f) * when (low) { 2 -> .85f; 1 -> .95f; else -> 1f }
            open = mix(open, if (yawn) .25f else opening)
            brow = mix(brow, m.brow)
            laugh = mix(laugh, m.laugh)
            smile = mix(smile, when (low) { 2 -> -.35f; 1 -> .05f; else -> m.smile })
            mouth = mix(mouth, if (yawn) .9f else m.mouth)
            ears = mix(ears, if (mode == "escuchar") m.ears else when (low) { 2 -> 1.3f; 1 -> .7f; else -> m.ears })
            red = mix(red, m.red * dim)
            green = mix(green, m.green * dim)
            blue = mix(blue, m.blue * dim)
        }
        val droop = when (low) { 2 -> .68f; 1 -> .45f; else -> 0f }
        lid += (droop - lid) * smoothing(dt, 3f)
        gazeIn -= dt
        if (!target && gazeIn < 0) {
            gx = if (transitions) Random.nextFloat() * 2 - 1 else 0f
            gy = if (transitions) Random.nextFloat() - .5f else 0f
            gazeIn = .8f + Random.nextFloat() * 1.5f
        }
        val gaze = (if (target || mode == "mirar") 1f else .2f) * (1 - listen * .94f)
        val glanceX = if (!target && mode == "hablar") tilt * .56f else 0f
        val glanceY = if (!target) -attention * .35f else 0f
        ox = mix(ox, if (mode == "pensar") .24f + sin(time * 2) * .22f else gx * gaze + glanceX)
        oy = mix(oy, if (mode == "pensar") -.84f + sin(time * 3) * .09f else gy * gaze + glanceY)
        val duration = when (low) { 2 -> .9f; 1 -> .5f; else -> .18f }
        blinkIn -= dt
        if (blinkIn < 0) blinkIn = 2 + Random.nextFloat() * (if (low > 0) 2 else 4)
        blink = min(1f, abs(blinkIn * 2 / duration - 1))
        if (!transitions) blink = 1f
    }

    private fun fill(color: Int, alpha: Float = 1f) {
        paint.style = Paint.Style.FILL
        paint.color = color
        paint.alpha = (255 * alpha).toInt().coerceIn(0, 255)
    }

    private fun line(color: Int, size: Float, alpha: Float = 1f) {
        fill(color, alpha)
        paint.style = Paint.Style.STROKE
        paint.strokeWidth = size
    }

    private fun Path.setCurve(x: Float, y: Float, cx: Float, cy: Float, endX: Float, endY: Float) {
        rewind()
        moveTo(x, y)
        quadTo(cx, cy, endX, endY)
    }

    private fun Canvas.curve(x: Float, y: Float, cx: Float, cy: Float, endX: Float, endY: Float) {
        path.setCurve(x, y, cx, cy, endX, endY)
        drawPath(path, paint)
    }

    private fun updateSmilePaths() {
        if (cachedSmile == pose.smile) return
        cachedSmile = pose.smile
        for (index in sides.indices) {
            val side = sides[index]
            for (i in -1..1) {
                val y = 82f+i*24
                whiskers[index*3+i+1].setCurve(side*95f, y, side*160f, y-10, side*215f, 80+i*36-pose.smile*10)
            }
            mouthPaths[index].setCurve(0f,85f,side*25f,107f,side*58f,93-pose.smile*18)
        }
    }

    private fun Canvas.heart(x: Float, y: Float, s: Float) {
        path.rewind()
        path.moveTo(x, y + s)
        path.cubicTo(x - 1.8f*s, y - .1f*s, x - .8f*s, y - 1.3f*s, x, y - .4f*s)
        path.cubicTo(x + .8f*s, y - 1.3f*s, x + 1.8f*s, y - .1f*s, x, y + s)
        drawPath(path, paint)
    }

    private fun Canvas.eye(side: Int, color: Int) {
        val x = side * 100f
        val baseY = -45f
        val y = baseY - 24f * grin
        // El cierre anticipa el cambio de atención. El segundo ojo abre un fotograma después.
        val beat = if (wakeUp || mode in setOf("dormido", "no_molestar") || reaction >= .46f) 1f else {
            val u = (reaction - if (side > 0) .045f else 0f).coerceAtLeast(0f)
            if (u < .135f) 1f-u/.135f else ((u-.16f)/.25f).coerceIn(0f,1f)
        }
        val r = 68 * pose.open * min(blink, beat) * (1f - grin)
        // Al reír se estrecha el ojo antes de quedar el mismo arco de la pose feliz.
        val arch = ((grin - .62f) / .24f).coerceIn(0f, 1f)
        if (r < 9 || pose.laugh > .5f) {
            line(Color.BLACK, 13f)
            val bend = if (pose.laugh > .5f) -65f else 40f - 105f * arch
            curve(x-58, baseY+10, x, baseY+bend, x+58, baseY+10)
            return
        }
        val px = x + ox * 24
        val py = y + oy * 20
        val pupil = pose.pupil * 44 + 9
        val h = r * 1.1f
        // La caja de pupila y reflejos debe caber incluso en las esquinas, con margen para AA.
        val dx = maxOf(0f, abs(px-x) + maxOf(pupil, 29f) - (62.56f-48f))
        val dy = maxOf(0f, abs(py-y) + maxOf(r*.82f, 34f) - (h-48f))
        val clip = mode == "amor" || abs(pose.brow) > .05f || lid > .02f ||
            h < 48f || dx*dx + dy*dy > 47f*47f
        fill(Color.WHITE)
        if (clip) {
            save()
            path.rewind()
            path.addRoundRect(x-62.56f, y-h, x+62.56f, y+h, 48f, 48f, Path.Direction.CW)
            drawPath(path, paint)
            clipPath(path)
        } else {
            drawRoundRect(x-62.56f, y-h, x+62.56f, y+h, 48f, 48f, paint)
        }
        fill(Color.BLACK)
        if (mode == "amor") heart(px, py, 36 + sin(time * 7) * 4)
        else drawOval(px-pupil, py-r*.82f, px+pupil, py+r*.82f, paint)
        fill(0xe8f6ff)
        drawCircle(px-17, py-22, 12f, paint)
        drawCircle(px+15, py+18, 5f, paint)
        if (abs(pose.brow) > .05f) {
            val d = pose.brow * 50 * side
            val top = y - r + abs(pose.brow) * r * .6f
            fill(color)
            path.rewind(); path.moveTo(x-90, y-200); path.lineTo(x+90, y-200)
            path.lineTo(x+90, top-d); path.lineTo(x-90, top+d); path.close()
            drawPath(path, paint)
        }
        if (lid > .02f) {
            val top = y - r*1.1f + r*2.2f*lid*.85f
            fill(color)
            drawRect(x-90, y-200, x+90, top, paint)
            line(Color.BLACK, 8f)
            curve(x-90, top, x, top+12, x+90, top)
        }
        if (clip) restore()
        if (arch > 0f) {
            line(Color.BLACK, 13f, arch)
            curve(x-58, baseY+10, x, baseY-65, x+58, baseY+10)
        }
        if (tired > 0 && mode !in setOf("dormido", "no_molestar")) {
            line(Color.BLACK, if (tired == 2) 10f else 6f, .45f)
            val bottom = y + r*1.1f
            curve(x-48, bottom+10, x, bottom+30, x+48, bottom+10)
        }
    }

    private fun Canvas.effects(color: Int) {
        if (think > .02f) for (i in 0..2) {
            fill(color, think * (.55f + .42f*sin(time*5-i)))
            drawCircle(245f+i*40, -160f-i*35+sin(time*5-i)*9, 9f+i*5, paint)
        }
        if (listen > .02f) for (i in 0..1) {
            val wave = if (transitions) .5f + .5f*sin(time*3.5f-i*1.4f) else .5f
            val r = 268f + i*24 + volume*29 + wave*7
            line(color, 4+volume*8, listen*(.3f+wave*.12f+volume*.58f))
            drawArc(-r, -r, r, r, -14.32f, 28.65f, false, paint)
            drawArc(-r, -r, r, r, 165.59f, 28.65f, false, paint)
        }
        when (mode) {
            "dormido", "no_molestar" -> for (i in 0..2) {
                val f = (time*.4f + i/3f) % 1f
                fill(0xd6f0ff, 1-f)
                drawText("z", 220+f*90, -140-f*130, paint)
            }
            "triste" -> { fill(0x50b4ff); drawCircle(-130f, 45+(time*.75f%1)*130, 13f, paint) }
            "enfadado" -> {
                line(0xff1e28, 14f)
                save(); translate(275f, -215f)
                repeat(4) { curve(12f,38f,12f,12f,38f,12f); rotate(90f) }
                restore()
            }
            "amor" -> for (i in 0..2) {
                val f = (time*.35f + i/3f) % 1f
                fill(0xff2864, 1-f)
                heart(if (i%2 == 1) -300f else 300f, 100-f*300, 22f)
            }
        }
        if (tired == 2 && mode !in setOf("dormido", "no_molestar")) {
            val y = -150 + (time*.35f%1)*60
            fill(0xd6f0ff)
            path.rewind(); path.moveTo(205f,y-28)
            path.quadTo(232f,y+14,205f,y+14); path.quadTo(178f,y+14,205f,y-28)
            drawPath(path, paint)
        }
    }

    override fun onDraw(canvas: Canvas) {
        val now = SystemClock.uptimeMillis()
        reaction = if (transitions) ((now-reactionStart)/540f).coerceIn(0f,1f) else 1f
        accent = if (reaction>=1f) 0f else sin(reaction*6.283185f)*(1-reaction)
        update(((now-last)/1000f).coerceIn(0f, .15f))
        last = now
        val color = Color.rgb(pose.red.toInt(), pose.green.toInt(), pose.blue.toInt())
        with(canvas) {
            save()
            translate(width/2f, height/2f)
            val portrait = height > width
            if (portrait) rotate(90f)
            val s = min(maxOf(width,height)/760f, minOf(width,height)/680f)
            scale(s, s)
            val nod = if (wakeUp || mode=="escuchar") -8f else 10f
            translate(if (mode == "enfadado") sin(time*45)*4 else 0f,
                15 + accent*nod + speechNod*19 + if (mode == "feliz") -abs(sin(time*6))*20 else sin(time*1.8f)*6)
            if (tilt != 0f) rotate(tilt * 5f)
            line(color, 36f)
            paint.style = Paint.Style.FILL_AND_STROKE
            for (index in sides.indices) {
                val side = sides[index]
                val lift = pose.ears*55*(1-listen) + listen*(-38-volume*18+sin(time*6+side)*4) +
                    think*sin(time*4+side)*6 - accent*(6+side*4) - alert*14 + side*tilt*19
                val x = side*(195+pose.ears*55)
                val y = -262+lift
                val ear = earPaths[index]
                if (earX[index] != x || earY[index] != y) {
                    earX[index] = x
                    earY[index] = y
                    ear.rewind(); ear.moveTo(side*230f,-70f)
                    ear.lineTo(x,y); ear.lineTo(side*65f,-208f); ear.close()
                }
                drawPath(ear, paint)
            }
            fill(color)
            drawOval(-260f, -232f, 260f, 232f, paint)
            for (side in sides) eye(side, color)
            fill(Color.BLACK)
            drawOval(-20f, 39f, 20f, 65f, paint)
            line(Color.BLACK, 5f)
            updateSmilePaths()
            for (whisker in whiskers) drawPath(whisker, paint)
            line(Color.BLACK, 8f)
            drawLine(0f, 62f, 0f, 85f, paint)
            val open = if (mode == "hablar") volume else pose.mouth*(1-speak)
            if (open > .08f) {
                fill(Color.BLACK)
                drawOval(-24-open*12, 103-open*38, 24+open*12, 103+open*38, paint)
            } else for (mouth in mouthPaths) drawPath(mouth, paint)
            effects(color)
            restore()
        }
        // Una invalidación externa o de cambio de modo no debe duplicar el reloj de dibujo.
        removeCallbacks(nextFrame)
        val interval = if (!transitions) 120L else if (reaction<1f) 32L else when (mode) {
            "dormido", "no_molestar" -> 120L
            "normal" -> if (!target && tired == 0 && blinkIn > .3f && gazeIn > .1f &&
                abs(ox - gx*.2f) < .01f && abs(oy - gy*.2f) < .01f) 72L else 48L
            "mirar" -> 48L
            else -> 31L
        }
        if (running && windowVisibility == VISIBLE && isShown) {
            // Restar el tiempo de dibujo evita sumar su coste a cada intervalo.
            // El callback entra en el siguiente pulso de pantalla, sin bucles duplicados.
            val delay = (interval - (SystemClock.uptimeMillis() - now) - 16L).coerceAtLeast(0L)
            postOnAnimationDelayed(nextFrame, delay)
        }
    }
}
