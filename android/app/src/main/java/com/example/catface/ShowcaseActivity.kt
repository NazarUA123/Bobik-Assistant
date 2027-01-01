package com.example.catface

import android.app.Activity
import android.app.AlertDialog
import android.app.TimePickerDialog
import android.content.Intent
import android.media.AudioManager
import android.media.ToneGenerator
import android.content.res.ColorStateList
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.graphics.drawable.RippleDrawable
import android.graphics.drawable.StateListDrawable
import android.os.Bundle
import android.os.SystemClock
import android.view.Gravity
import android.view.KeyEvent
import android.view.View
import android.view.animation.Interpolator
import android.view.animation.PathInterpolator
import android.view.WindowManager
import android.widget.Button
import android.widget.FrameLayout
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.TextClock
import android.widget.TextView
import java.util.Locale
import java.util.Calendar
import kotlin.math.sin

/** Recorrido local por ejemplos. MainActivity se pausa antes de mostrar esta actividad. */
class ShowcaseActivity : Activity() {
    private val pages = listOf("inicio", "escucha", "respuesta", "fotos", "receta", "mensajes",
        "cuidados", "marcador", "ruta", "musica", "noticias", "tiempo", "temporizador", "lista", "alarma")
    private val labels by lazy { resources.getStringArray(R.array.showcase_names) }
    private val ice = Color.rgb(148,218,250)
    private val muted = Color.rgb(174,186,201)
    private val medium = Typeface.create("sans-serif-medium", Typeface.NORMAL)
    private val density get() = resources.displayMetrics.density
    private fun dp(value: Int) = (value*density+.5f).toInt()
    private lateinit var stage: FrameLayout
    private lateinit var selector: Button
    private lateinit var cycle: Button
    private lateinit var physicalHints: PhysicalButtonHints
    private var cat: CatFaceView? = null
    private var current = 0
    private var auto = false
    private var running = false
    private var recipeStep = 0
    private val volumePresses = mutableMapOf<Int, String>()
    private var volumeEscapeHandled = false
    private val volumeEscape = Runnable {
        if (running && volumePresses.containsKey(KeyEvent.KEYCODE_VOLUME_DOWN)) {
            volumeEscapeHandled = true
            returnToAssistant(false)
        }
    }
    private fun returnToAssistant(listen: Boolean) {
        stage.removeCallbacks(volumeEscape)
        startActivity(Intent(this,MainActivity::class.java)
            .addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP or Intent.FLAG_ACTIVITY_SINGLE_TOP)
            .putExtra(if (listen) MainActivity.EXTRA_LISTEN else MainActivity.EXTRA_HOME,true))
        finish()
    }
    private var alarmAt = 0L
    private var alarmRinging = false
    private var alarmTone: ToneGenerator? = null
    private var alarmStatus: TextView? = null
    private val alarmTick = object : Runnable {
        override fun run() {
            if (!running) return
            if (alarmAt > 0L && System.currentTimeMillis() >= alarmAt) {
                alarmAt = 0L
                alarmRinging = true
                setAuto(false)
            }
            if (alarmRinging) {
                if (alarmTone == null) alarmTone = try {
                    ToneGenerator(AudioManager.STREAM_ALARM, 80)
                } catch (_: RuntimeException) { null }
                alarmTone?.startTone(ToneGenerator.TONE_CDMA_ALERT_CALL_GUARD, 650)
            }
            updateAlarmStatus()
            if (alarmAt > 0L || alarmRinging) stage.postDelayed(this, 1000)
        }
    }
    private val ease = PathInterpolator(.2f,.82f,.25f,1f)
    private val quick = PathInterpolator(.22f,.7f,.32f,1f)
    private fun motionEnabled() = android.provider.Settings.Global.getFloat(contentResolver,
        android.provider.Settings.Global.ANIMATOR_DURATION_SCALE, 1f) > 0f
    private class Destination(val alpha: Float, val x: Float, val y: Float,
                              val scaleX: Float, val scaleY: Float, val rotation: Float) {
        fun apply(view: View) {
            view.alpha=alpha; view.translationX=x; view.translationY=y
            view.scaleX=scaleX; view.scaleY=scaleY; view.rotation=rotation
        }
    }
    private val transitions = mutableMapOf<View,Destination>()

    private fun transition(view: View, delay: Long, duration: Long, interpolator: Interpolator = quick,
                           alpha: Float = view.alpha, x: Float = view.translationX,
                           y: Float = view.translationY, scaleX: Float = view.scaleX,
                           scaleY: Float = view.scaleY, rotation: Float = view.rotation) {
        view.animate().cancel()
        transitions.remove(view)
        val destination=Destination(alpha,x,y,scaleX,scaleY,rotation)
        if (!motionEnabled()) { destination.apply(view); return }
        transitions[view]=destination
        view.animate().alpha(alpha).translationX(x).translationY(y).scaleX(scaleX).scaleY(scaleY)
            .rotation(rotation).setStartDelay(delay).setDuration(duration).setInterpolator(interpolator)
            .withEndAction { if (transitions[view] === destination) transitions.remove(view) }.start()
    }
    private val question = "¿Cuánto tarda en llegar la luz del Sol?"
    private val answer = "La luz del Sol tarda unos 8 minutos y 20 segundos en llegar a la Tierra."
    private val questions = question.split(' ').let { words -> words.indices.map { words.take(it+1).joinToString(" ") } }
    private var transcript: TextView? = null
    private var reading: ReadingLine? = null
    private var started = 0L
    private val next = Runnable { if (auto && running) display(current+1) }
    private val pulse = object : Runnable {
        override fun run() {
            val ms = SystemClock.uptimeMillis()-started
            val t = ms/1000.0
            val phase = (ms%4000).toInt()
            val active = phase in 420..3690
            cat?.level = if (active) (.5+.3*sin(12*t)+.18*sin(27*t)).toFloat() else 0f
            reading?.highlight(if (active) (phase-420)/205 else -1)
            if (ms >= 600) transcript?.let { label ->
                val text = questions[minOf(questions.lastIndex,((ms-600)/260).toInt())]
                if (label.text != text) label.text = text
            }
            stage.postDelayed(this,60)
        }
    }

    private fun button(label: String, action: () -> Unit) = Button(this).apply {
        text=label; isAllCaps=false; textSize=14f; letterSpacing=0f
        minWidth=0; minHeight=dp(48); setPadding(dp(4),0,dp(4),0)
        setTextColor(ice)
        backgroundTintList=ColorStateList(arrayOf(intArrayOf(android.R.attr.state_hovered),
            intArrayOf(android.R.attr.state_focused), intArrayOf()),
            intArrayOf(Color.rgb(39,69,91),Color.rgb(39,69,91),Color.rgb(26,34,44)))
        setOnClickListener { action() }
    }

    override fun onCreate(state: Bundle?) {
        super.onCreate(state)
        current = state?.getInt("page") ?: 0
        if (state != null) {
            seconds=state.getInt("seconds",720)
            totalSeconds=state.getInt("totalSeconds",720).coerceAtLeast(1)
            deadline=state.getLong("deadline")
            counting=state.getBoolean("counting")
            recipeStep=state.getInt("recipeStep",0).coerceIn(0,2)
            alarmAt=state.getLong("alarmAt",0L)
        }
        val root=LinearLayout(this).apply {
            orientation=LinearLayout.VERTICAL
            setBackgroundColor(Color.rgb(16,18,22))
        }
        // Mantener las proporciones del lienzo 640 × 292 en otros tamaños de pantalla.
        stage=FrameLayout(this).apply { pivotX=0f; pivotY=0f }
        val holder=FrameLayout(this).apply {
            addView(stage,dp(640),dp(292))
            addOnLayoutChangeListener { _,l,t,r,b,_,_,_,_ ->
                val gutter=if (PhysicalButtonPositions.visible(this@ShowcaseActivity)) dp(20) else 0
                val scale=minOf(((r-l)-gutter*2).coerceAtLeast(1)/dp(640).toFloat(),
                    ((b-t)-gutter*2).coerceAtLeast(1)/dp(292).toFloat())
                stage.scaleX=scale; stage.scaleY=scale
                stage.translationX=((r-l)-dp(640)*scale)/2
                stage.translationY=((b-t)-dp(292)*scale)/2
            }
        }
        physicalHints=PhysicalButtonHints(this) {
            when(volumeContext()) {
                "recipe" -> listOf("siguiente", "anterior · mantener: inicio", "sistema")
                "timer" -> listOf("detener", "detener · mantener: inicio", "sistema")
                "alarm" -> listOf("detener", "+5 min · mantener: inicio", "sistema")
                else -> listOf("escuchar", "mantener: inicio", "sistema")
            }
        }
        root.addView(holder,LinearLayout.LayoutParams(-1,0,1f))
        val nav=LinearLayout(this).apply {
            gravity=Gravity.CENTER_VERTICAL; setPadding(dp(10),0,dp(10),0)
            setBackgroundColor(Color.rgb(10,13,18))
        }
        fun navButton(b: Button, weight: Float) = nav.addView(b,LinearLayout.LayoutParams(0,dp(52),weight))
        navButton(button("‹") { manual(current-1) }.apply {
            textSize=27f; contentDescription=getString(R.string.showcase_previous)
        },1f)
        selector=button("") {
            setAuto(false)
            AlertDialog.Builder(this).setTitle(R.string.showcase_open)
                .setSingleChoiceItems(labels,current) { dialog,i -> dialog.dismiss(); manual(i) }
                .create().also { box ->
                    box.setOnKeyListener { _,_,event -> consumeVolumeKey(event,false) }
                    box.show()
                }
        }.apply {
            setTextColor(Color.rgb(117,228,196)); textSize=12f
            accessibilityLiveRegion=View.ACCESSIBILITY_LIVE_REGION_POLITE
        }
        navButton(selector,4.4f)
        navButton(button("›") { manual(current+1) }.apply {
            textSize=27f; contentDescription=getString(R.string.showcase_next)
        },1f)
        cycle=button(getString(R.string.demo_play)) { setAuto(!auto) }.apply { setTextColor(Color.rgb(117,228,196)) }
        navButton(cycle,1.8f)
        navButton(button(getString(R.string.showcase_exit)) { finish() },1.2f)
        root.addView(nav,-1,dp(60))
        setContentView(FrameLayout(this).apply {
            addView(root,FrameLayout.LayoutParams(-1,-1))
            addView(physicalHints,FrameLayout.LayoutParams(-1,-1))
        })
        display(current)
    }

    private fun setAuto(enabled: Boolean) {
        stage.removeCallbacks(next)
        auto=enabled
        if (auto) window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        else window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        cycle.setText(if (auto) R.string.demo_pause else R.string.demo_play)
        if (auto && running) stage.postDelayed(next,4000)
    }

    private fun manual(i: Int) { setAuto(false); display(i) }

    private fun volumeContext(): String? = when {
        alarmRinging -> "alarm"
        pages[current] == "receta" -> "recipe"
        pages[current] == "temporizador" && counting -> "timer"
        pages[current] == "alarma" && alarmAt > 0L -> "alarm"
        else -> null
    }

    override fun dispatchKeyEvent(event: KeyEvent): Boolean {
        if (consumeVolumeKey(event)) return true
        return super.dispatchKeyEvent(event)
    }

    private fun consumeVolumeKey(event: KeyEvent, allowActions: Boolean = true): Boolean {
        val code = event.keyCode
        if (code != KeyEvent.KEYCODE_VOLUME_UP && code != KeyEvent.KEYCODE_VOLUME_DOWN)
            return false
        if (event.action == KeyEvent.ACTION_DOWN) {
            if (volumePresses.containsKey(code)) return true
            if (event.repeatCount > 0) return true
            volumePresses[code] = if (allowActions) volumeContext() ?: "assistant" else "dialog"
            physicalHints.press(code)
            if (code == KeyEvent.KEYCODE_VOLUME_DOWN) {
                volumeEscapeHandled = false
                stage.removeCallbacks(volumeEscape)
                stage.postDelayed(volumeEscape,650L)
            }
            return true
        }
        if (event.action == KeyEvent.ACTION_UP) {
            if (code == KeyEvent.KEYCODE_VOLUME_DOWN) {
                stage.removeCallbacks(volumeEscape)
                if (!event.isCanceled && !volumeEscapeHandled && event.eventTime - event.downTime >= 650L) volumeEscape.run()
            }
            physicalHints.release(code)
            val context = volumePresses.remove(code) ?: return true
            if (volumeEscapeHandled && code == KeyEvent.KEYCODE_VOLUME_DOWN) return true
            if (context == "dialog" && code == KeyEvent.KEYCODE_VOLUME_UP && !event.isCanceled) {
                returnToAssistant(true)
                return true
            }
            if (allowActions && !event.isCanceled && context == (volumeContext() ?: "assistant")) {
                setAuto(false)
                when (context) {
                    "recipe" -> recipe((recipeStep + if (code == KeyEvent.KEYCODE_VOLUME_UP) 1 else -1).coerceIn(0,2))
                    "timer" -> { counting=false; seconds=0; updateTimer() }
                    "alarm" -> if (code == KeyEvent.KEYCODE_VOLUME_DOWN) snoozeAlarm() else stopAlarm()
                    "assistant" -> if (code == KeyEvent.KEYCODE_VOLUME_UP) {
                        returnToAssistant(true)
                    }
                }
            }
            return true
        }
        return true
    }

    override fun onKeyDown(keyCode: Int, event: KeyEvent): Boolean {
        when (keyCode) {
            KeyEvent.KEYCODE_DPAD_LEFT -> manual(current-1)
            KeyEvent.KEYCODE_DPAD_RIGHT -> manual(current+1)
            else -> return super.onKeyDown(keyCode,event)
        }
        return true
    }

    private fun place(v: View, x: Int, y: Int, w: Int, h: Int) {
        stage.addView(v,FrameLayout.LayoutParams(dp(w),dp(h)).apply { leftMargin=dp(x); topMargin=dp(y) })
    }

    private fun label(value:String, size:Int, x:Int, y:Int, w:Int, h:Int,
                      color:Int=Color.WHITE, bold:Boolean=false, center:Boolean=false): TextView {
        val view=TextView(this).apply {
            text=value; textSize=size.toFloat(); setTextColor(color); includeFontPadding=false
            if (bold) typeface=medium
            gravity=if(center) Gravity.CENTER else Gravity.CENTER_VERTICAL
        }
        place(view,x,y,w,h)
        return view
    }

    private fun reveal(view: View, delay: Long) {
        view.alpha=0f
        view.translationY=dp(11).toFloat()
        transition(view,delay,240,alpha=1f,y=0f)
    }

    private fun picture(asset:String, x:Int, y:Int, w:Int, h:Int) {
        val bitmap=assets.open(asset).use { BitmapFactory.decodeStream(it,null,BitmapFactory.Options().apply {
            inPreferredConfig=Bitmap.Config.RGB_565
        }) }
        place(ImageView(this).apply {
            scaleType=ImageView.ScaleType.CENTER_CROP; setImageBitmap(bitmap)
            if (w==640) {
                scaleX=1.055f; scaleY=1.055f
                transition(this,0,1150,scaleX=1f,scaleY=1f)
            }
        },x,y,w,h)
    }

    private fun display(i: Int) {
        stopAnimation()
        transcript=null; reading=null
        alarmStatus=null
        for (n in 0 until stage.childCount) stage.getChildAt(n).animate().cancel()
        stage.removeAllViews()
        current=(i+pages.size)%pages.size
        if (pages[current] !in listOf("inicio", "escucha", "respuesta", "mensajes")) cat=null
        updateLocationIndicator()
        when(val id=pages[current]) {
            "inicio", "escucha", "respuesta", "mensajes" -> assistant(id)
            "fotos" -> photos(false)
            "receta" -> recipe(recipeStep)
            "noticias" -> news()
            "temporizador" -> timer()
            "alarma" -> alarm()
            else -> place(ShowcasePanels(this).apply { display(id) },0,0,640,292)
        }
        if (cat==null) {
            for (n in 0 until stage.childCount) {
                val child=stage.getChildAt(n)
                if (child is TextView) reveal(child, minOf(220L,35L*n))
            }
        }
        if (running) startAnimation()
        setAuto(auto)
        physicalHints.invalidate()
    }

    private fun assistant(id:String) {
        val split=id=="respuesta" || id=="mensajes"
        // Un solo gato entre escucha y respuesta. Conservar su posición si se interrumpe el viaje.
        val face=cat ?: CatFaceView(this)
        val moving=cat!=null
        cat=face
        face.setMode(when(id) { "escucha"->"escuchar"; "respuesta"->"hablar"; "mensajes"->"mirar"; else->"normal" })
        if (split) face.lookAt(.78f,-.1f) else face.clearTarget()
        place(face,135,4,370,255)
        val dx=if(split) -dp(202).toFloat() else 0f
        val dy=if(split) dp(30).toFloat() else 0f
        val size=if(split) .72f else 1f
        if (!moving) {
            face.translationX=dx;face.translationY=dy+dp(10);face.scaleX=size*.93f;face.scaleY=size*.93f
        }
        transition(face,if(moving) 105L else 0L,345,ease,x=dx,y=dy,scaleX=size,scaleY=size)
        place(TextClock(this).apply {
            format12Hour="h:mm a"; format24Hour="HH:mm"; typeface=medium
            textSize=22f; setTextColor(Color.WHITE)
        },22,12,119,36)
        place(TextClock(this).apply {
            format12Hour="EEE d MMM"; format24Hour=format12Hour; textSize=12f; setTextColor(muted)
        },22,45,126,24)
        when(id) {
            "inicio" -> {
                label("Hola, soy Bobik",17,120,243,400,42,ice,true,true)
                place(button("Escuchar") { manual(1) },516,228,110,52)
            }
            "escucha" -> {
                val glow=View(this).apply {
                    background=GradientDrawable(GradientDrawable.Orientation.BOTTOM_TOP,
                        intArrayOf(0x553985cf, Color.TRANSPARENT))
                }
                place(glow,0,232,640,60)
                reveal(glow,0)
                transcript=label("Escuchando…   ·   Voz simulada",16,100,245,440,42,ice,true,true).also { reveal(it,70) }
            }
            "respuesta" -> {
                reveal(label(question,16,240,28,370,50,muted),275)
                val text=label(answer,28,240,80,370,152,Color.WHITE,true)
                reading=ReadingLine(text,answer)
                reveal(text,360)
                reveal(label("RESPUESTA DE EJEMPLO",12,240,245,370,26,ice,true),475)
            }
            else -> {
                label("MENSAJES   /   FAMILIA",13,242,22,370,32,ice,true)
                fun bubble(value:String, fromMe:Boolean, y:Int) {
                    val item=label(value,16,if(fromMe) 300 else 238,y,312,50).apply {
                        setPadding(dp(14),0,dp(14),0)
                        background=GradientDrawable().apply {
                            setColor(if(fromMe) Color.rgb(24,62,85) else Color.rgb(36,40,48)); cornerRadius=dp(14).toFloat()
                        }
                    }
                    reveal(item,(y-32)*4L)
                }
                bubble("¿Qué falta para la cena?",true,63)
                bubble("Tomates, pasta y un poco de queso.",false,121)
                bubble("Lo apunto en la lista.",true,179)
                reveal(label("Ejemplo · No se envían mensajes",13,240,241,370,26,muted),820)
            }
        }
    }

    private fun photos(food:Boolean) {
        stage.removeAllViews()
        picture(if(food) "comida.jpg" else "paisaje.jpg",0,0,640,292)
        place(View(this).apply { background=GradientDrawable(GradientDrawable.Orientation.TOP_BOTTOM,
            intArrayOf(Color.TRANSPARENT,0xe0091018.toInt())) },0,118,640,174)
        label(if(food) "Pasta al pomodoro" else "Refugio en el lago",30,24,198,425,44,Color.WHITE,true)
        label(if(food) "COCINA   /   2 DE 2" else "PAISAJES   /   1 DE 2",13,26,243,360,30,Color.WHITE,true)
        place(button("Otra foto") { setAuto(false); photos(!food) },486,215,130,54)
    }

    private fun recipe(step:Int) {
        recipeStep=step.coerceIn(0,2)
        updateLocationIndicator()
        stage.removeAllViews()
        val steps=listOf("Calienta el aceite y añade el ajo picado.","Agrega el tomate y cocina a fuego lento durante 10 minutos.","Cuece la pasta, escúrrela y mézclala con la salsa.")
        picture("comida.jpg",350,0,290,88)
        place(View(this).apply { background=GradientDrawable(GradientDrawable.Orientation.LEFT_RIGHT,
            intArrayOf(Color.rgb(16,18,22),Color.TRANSPARENT)) },350,0,145,88)
        label("Pasta al pomodoro",26,23,9,333,40,Color.WHITE,true)
        label("Vol + siguiente · Vol − anterior",14,24,49,322,27,muted)
        place(View(this).apply { background=recipeSurface(Color.rgb(27,36,46)) },16,91,204,188)
        label("INGREDIENTES",13,32,103,172,30,ice,true)
        label("180 g de pasta\n250 g de tomate\n1 diente de ajo\nAceite y sal",17,32,137,176,125)
        label("PASO ${step+1} DE 3",13,238,97,370,30,ice,true)
        label(steps[step],20,238,128,376,90)
        place(recipeButton(if(step==2) "Repetir" else "Siguiente paso") { setAuto(false); recipe((step+1)%3) },464,225,155,54)
        place(recipeButton("Temporizador") { manual(12) },230,225,155,54)
        physicalHints.invalidate()
    }

    private fun updateLocationIndicator() {
        val section = labels[current] + if (pages[current] == "receta") " · Paso ${recipeStep + 1} de 3" else ""
        selector.text = "ESTÁS EN · $section\nVista local ${current + 1} de ${pages.size} · cambiar"
        selector.contentDescription = "Estás en $section. Vista local ${current + 1} de ${pages.size}. Pulsa para cambiar de sección."
    }

    private fun recipeSurface(color: Int) = GradientDrawable().apply {
        setColor(color)
        cornerRadius=dp(18).toFloat()
        setStroke(dp(1),Color.rgb(55,78,94))
    }

    private fun recipeButton(text: String, action: () -> Unit) = button(text,action).apply {
        backgroundTintList=null
        val surfaces=StateListDrawable().apply {
            addState(intArrayOf(android.R.attr.state_focused),recipeSurface(Color.rgb(40,68,87)))
            addState(intArrayOf(android.R.attr.state_hovered),recipeSurface(Color.rgb(40,68,87)))
            addState(intArrayOf(),recipeSurface(Color.rgb(27,45,59)))
        }
        background=RippleDrawable(ColorStateList.valueOf(0x4494DAFA),surfaces,
            recipeSurface(Color.WHITE))
        elevation=dp(2).toFloat()
    }

    private fun news() {
        label("El diario de Bobik",29,0,6,640,52,Color.WHITE,true,true).typeface=Typeface.SERIF
        picture("paisaje.jpg",22,67,271,205)
        label("NATURALEZA    /    EJEMPLO",13,314,67,307,29,ice,true)
        label("Un sendero para\nvolver al lago",27,314,98,306,77,Color.WHITE,true).typeface=Typeface.SERIF
        label("La nueva ruta entre abetos lleva al refugio y abre las vistas al valle desde la orilla norte.",16,314,177,305,98,muted)
    }

    private var seconds=720
    private var totalSeconds=720
    private var counting=false
    private var deadline=0L
    private lateinit var time:TextView
    private lateinit var ring:View
    private lateinit var toggle:Button
    private val tick=Runnable { updateTimer() }
    private fun updateTimer() {
        stage.removeCallbacks(tick)
        if(counting) seconds=maxOf(0L,deadline-SystemClock.elapsedRealtime()+999).div(1000).toInt()
        if(seconds==0) counting=false
        time.text=String.format(Locale.ROOT,"%02d:%02d",seconds/60,seconds%60)
        toggle.text=when { counting -> "Pausar"; seconds==0 -> "Repetir"; else -> "Iniciar" }
        ring.invalidate()
        physicalHints.invalidate()
        if(counting && running) stage.postDelayed(tick,1000)
    }

    private fun timer() {
        ring=object: View(this) {
            private val pen=Paint(Paint.ANTI_ALIAS_FLAG).apply { style=Paint.Style.STROKE; strokeWidth=dp(8).toFloat(); strokeCap=Paint.Cap.ROUND }
            override fun onDraw(canvas:Canvas) {
                val d=pen.strokeWidth
                pen.color=Color.rgb(42,48,58)
                canvas.drawOval(d,d,width-d,height-d,pen)
                pen.color=ice
                canvas.drawArc(d,d,width-d,height-d, -90f,360f*seconds/totalSeconds,false,pen)
            }
        }
        place(ring,24,20,252,252)
        ring.rotation=-32f; ring.scaleX=.91f; ring.scaleY=.91f
        transition(ring,0,420,ease,rotation=0f,scaleX=1f,scaleY=1f)
        time=label("",50,25,100,250,84,Color.WHITE,true,true)
        label("MINUTOS",13,25,177,250,26,muted,true,true)
        label("Temporizador",29,311,54,325,54,Color.WHITE,true)
        label("Vol + / −: detener · Sin sonido",15,312,108,310,33,muted)
        toggle=button("") {
            setAuto(false)
            if(seconds==0) seconds=totalSeconds
            counting=!counting
            if(counting) deadline=SystemClock.elapsedRealtime()+seconds*1000L
            updateTimer()
        }
        place(toggle,306,161,100,54)
        place(button("+1 min") {
            setAuto(false)
            if(seconds<=5939) { seconds+=60; totalSeconds+=60; deadline+=60000 }
            updateTimer()
        },408,161,96,54)
        place(button("Reiniciar") { setAuto(false); counting=false; totalSeconds=720; seconds=720; updateTimer() },506,161,110,54)
        updateTimer()
    }

    private fun updateAlarmStatus() {
        physicalHints.invalidate()
        alarmStatus?.text = when {
            alarmRinging -> "Sonando · Vol + detener · Vol − posponer 5 min"
            alarmAt > 0L -> {
                val remaining = ((alarmAt-System.currentTimeMillis()+999)/1000).coerceAtLeast(0)
                String.format(Locale.ROOT,"En %02d:%02d:%02d · Vol + detener · Vol − +5 min",
                    remaining/3600, remaining/60%60, remaining%60)
            }
            else -> "Sin alarma programada"
        }
    }

    private fun silenceAlarm() {
        alarmTone?.stopTone()
        alarmTone?.release()
        alarmTone=null
        alarmRinging=false
    }

    private fun stopAlarm() {
        alarmAt=0L
        stage.removeCallbacks(alarmTick)
        silenceAlarm()
        updateAlarmStatus()
    }

    private fun scheduleAlarm(at: Long) {
        stopAlarm()
        alarmAt=at
        if (running) alarmTick.run()
        updateAlarmStatus()
    }

    private fun snoozeAlarm() {
        if (alarmAt > 0L || alarmRinging) scheduleAlarm(System.currentTimeMillis()+5*60*1000L)
    }

    private fun alarm() {
        label("Alarma",30,24,15,592,46,Color.WHITE,true)
        label("Solo con esta pantalla de ejemplos abierta",16,24,65,592,30,ice)
        label("Se cancela al salir o poner la aplicación en segundo plano.",14,24,100,592,30,muted)
        alarmStatus=label("",18,24,137,592,52,Color.WHITE,true)
        place(button("Elegir hora") {
            setAuto(false)
            val now=Calendar.getInstance()
            TimePickerDialog(this, { _, hour, minute ->
                val target=Calendar.getInstance().apply {
                    set(Calendar.HOUR_OF_DAY,hour); set(Calendar.MINUTE,minute)
                    set(Calendar.SECOND,0); set(Calendar.MILLISECOND,0)
                    if (timeInMillis <= System.currentTimeMillis()) add(Calendar.DAY_OF_YEAR,1)
                }
                scheduleAlarm(target.timeInMillis)
            },now.get(Calendar.HOUR_OF_DAY),now.get(Calendar.MINUTE),true).also { box ->
                box.setOnKeyListener { _,_,event -> consumeVolumeKey(event,false) }
                box.show()
            }
        },24,211,145,54)
        place(button("Probar en 10 s") { setAuto(false); scheduleAlarm(System.currentTimeMillis()+10000) },175,211,145,54)
        place(button("Detener") { setAuto(false); stopAlarm() },326,211,130,54)
        place(button("Posponer 5 min") { setAuto(false); snoozeAlarm() },462,211,154,54)
        updateAlarmStatus()
    }

    private fun stopAnimation() {
        stage.removeCallbacks(next); stage.removeCallbacks(pulse); stage.removeCallbacks(tick)
        cat?.stop()
        // Una pausa durante un retardo de entrada no debe dejar texto invisible al volver.
        val unfinished=transitions.toList()
        transitions.clear()
        for ((view,destination) in unfinished) {
            view.animate().cancel()
            destination.apply(view)
        }
        for (n in 0 until stage.childCount) (stage.getChildAt(n) as? ShowcasePanels)?.finishEntry()
    }
    private fun startAnimation() {
        started=SystemClock.uptimeMillis()
        cat?.start()
        if(pages[current] in listOf("respuesta","escucha")) pulse.run()
        if(pages[current]=="temporizador") updateTimer()
    }
    override fun onResume() {
        super.onResume()
        running=true
        physicalHints.invalidate()
        window.decorView.systemUiVisibility=View.SYSTEM_UI_FLAG_FULLSCREEN or View.SYSTEM_UI_FLAG_HIDE_NAVIGATION or View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY
        startAnimation()
        stage.removeCallbacks(alarmTick)
        if (alarmAt > 0L || alarmRinging) alarmTick.run()
    }
    override fun onPause() {
        stage.removeCallbacks(volumeEscape)
        volumePresses.clear()
        physicalHints.clearPresses()
        stopAlarm()
        running=false; setAuto(false); stopAnimation()
        super.onPause()
    }
    override fun onWindowFocusChanged(hasFocus: Boolean) {
        super.onWindowFocusChanged(hasFocus)
        if (!hasFocus && ::physicalHints.isInitialized) {
            stage.removeCallbacks(volumeEscape)
            volumePresses.clear()
            physicalHints.clearPresses()
        }
    }
    override fun onSaveInstanceState(outState:Bundle) {
        outState.putInt("page",current)
        outState.putInt("seconds",seconds)
        outState.putInt("totalSeconds",totalSeconds)
        outState.putLong("deadline",deadline)
        outState.putBoolean("counting",counting)
        outState.putInt("recipeStep",recipeStep)
        outState.putLong("alarmAt",alarmAt)
        super.onSaveInstanceState(outState)
    }
}
