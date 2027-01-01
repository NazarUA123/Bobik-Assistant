package com.example.catface

import android.Manifest
import android.app.Activity
import android.app.AlarmManager
import android.app.NotificationManager
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.content.pm.PackageManager
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.media.AudioManager
import android.net.Uri
import android.os.Build
import android.os.Looper
import android.provider.Settings
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.widget.Button
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import androidx.core.app.NotificationManagerCompat
import org.json.JSONObject
import java.text.DateFormat
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import java.util.UUID
import kotlin.math.roundToInt

/** Invoke on the UI thread. A return value is the truthful local response to speak. */
class AssistantActions(private val activity: Activity, private val root: FrameLayout, private val status: (String) -> Unit) {
    companion object { const val NOTIFICATION_PERMISSION_REQUEST = 6431 }
    private var overlay: View? = null
    private var overlayMode = ""
    private var destroyed = false
    private val cookbook = AssistantRecipes(activity)
    private val shopping = AssistantShoppingList(activity)
    /** Main owns navigation; callbacks must not cancel the voice turn executing this action. */
    var onNavigate: (String) -> String? = { destination ->
        if (destination in setOf("back", "home")) { closePanel(); "Ya estás en el inicio." }
        else "No he podido abrir ese menú."
    }
    private val ink = Color.rgb(246, 248, 251)
    private val soft = Color.rgb(174, 191, 207)
    private val blue = Color.rgb(148, 218, 250)
    private val mint = Color.rgb(117, 228, 196)
    private val receiver = object : BroadcastReceiver() {
        override fun onReceive(context: Context, intent: Intent) { if (overlayMode == "agenda") showAgenda() }
    }

    init {
        androidx.core.content.ContextCompat.registerReceiver(activity, receiver,
            IntentFilter(AssistantSchedule.CHANGED), androidx.core.content.ContextCompat.RECEIVER_NOT_EXPORTED)
        // Manual launch also repairs alarms removed by Android's force-stop/permission handling.
        AssistantSchedule.restore(activity)
    }

    fun execute(action: JSONObject): String? {
        if (destroyed) return "La pantalla de BOBIK ya no está disponible."
        if (Looper.myLooper() != Looper.getMainLooper()) return "No he podido ejecutar la acción en la pantalla del móvil."
        return try {
            when (action.optString("type")) {
                "weather" -> weather(action)
                "volume" -> volume(action)
                "schedule" -> schedule(action)
                "agenda", "list_schedules" -> { showAgenda(); "Aquí tienes tus próximos avisos." }
                "cancel_schedule" -> cancel(action)
                "close_panel" -> onNavigate("home")
                "navigate" -> onNavigate(action.optString("destination"))
                "recipe" -> saveRecipe(action)
                "recipes", "list_recipes" -> recipes()
                "recipe_open" -> openRecipe(action)
                "recipe_step" -> recipeStep(action)
                "search_results" -> searchResults(action)
                "shopping_list" -> showShoppingList(action.optInt("page", 1))
                "shopping_add", "shopping_remove", "shopping_check", "shopping_clear" -> changeShoppingList(action)
                "help" -> help()
                else -> "Esta acción todavía no está disponible en el móvil."
            }
        } catch (error: Exception) {
            android.util.Log.e("BobikAssistant", "Acción no completada", error)
            "No he podido completar la acción: ${error.message?.take(150) ?: "error del móvil"}."
        }
    }

    private fun shoppingNames(action: JSONObject): List<String>? {
        val items = action.optJSONArray("items") ?: return null
        if (items.length() !in 1..20) return null
        return (0 until items.length()).map { index ->
            val name = items.opt(index) as? String ?: return null
            name.trim().takeIf { it.length in 1..120 && it.none { character -> character.isISOControl() } } ?: return null
        }
    }

    private fun changeShoppingList(action: JSONObject): String {
        val type = action.optString("type")
        val names = if (type == "shopping_clear") emptyList() else shoppingNames(action)
            ?: return "No he recibido productos válidos para cambiar tu lista."
        if (type == "shopping_check" && action.opt("completed") !is Boolean)
            return "No he entendido si esos productos están comprados o pendientes."
        val change = when (type) {
            "shopping_add" -> shopping.add(names)
            "shopping_remove" -> shopping.change(names, remove = true)
            "shopping_check" -> shopping.change(names, completed = action.optBoolean("completed"))
            else -> shopping.clear()
        }
        change.error?.let { return it }
        showShoppingList()
        if (type == "shopping_clear") return if (change.changed.isEmpty()) "Tu lista de la compra ya estaba vacía." else "He vaciado la lista de la compra del móvil."
        val reply = mutableListOf<String>()
        if (change.changed.isNotEmpty()) {
            val verb = when (type) {
                "shopping_add" -> "He añadido a la lista"
                "shopping_remove" -> "He quitado de la lista"
                else -> if (action.optBoolean("completed")) "He marcado como comprado" else "He marcado como pendiente"
            }
            reply += "$verb: ${change.changed.joinToString(", ")}."
        }
        if (change.unchanged.isNotEmpty()) reply += "Ya estaba así: ${change.unchanged.distinct().joinToString(", ")}."
        if (change.missing.isNotEmpty()) reply += "No encuentro en tu lista: ${change.missing.distinct().joinToString(", ")}."
        if (change.ambiguous.isNotEmpty()) reply += "Hay varios productos que coinciden con ${change.ambiguous.distinct().joinToString(", ")}. Dime su nombre completo."
        return reply.joinToString(" ").ifBlank { "La lista no ha cambiado." }
    }

    private fun showShoppingList(requestedPage: Int = 1): String {
        val items = shopping.all()
        val pending = items.count { !it.completed }
        val pages = maxOf(1, (items.size + 19) / 20)
        val page = requestedPage.coerceIn(1, pages)
        val offset = (page - 1) * 20
        val displayed = items.drop(offset).take(20)
        val body = panel("Compra · $pending pendientes · página $page de $pages", "Lista de la compra")
        overlayMode = "shopping"
        body.addView(text("Di «añade leche y pan a la lista de la compra», «marca leche como comprada», «quita pan de la lista de la compra» o «salir».", 14f, soft)
            .apply { setPadding(0, dp(8), 0, dp(10)) })
        if (items.isEmpty()) {
            body.addView(text("Tu lista está vacía. Pulsa Vol + y dime qué necesitas comprar.", 22f, ink)
                .apply { setPadding(0, dp(20), 0, dp(20)) })
            return "Tu lista de la compra está vacía. Dime, por ejemplo: añade leche y pan a la lista de la compra."
        }
        displayed.forEachIndexed { index, item ->
            val card = LinearLayout(activity).apply {
                orientation = LinearLayout.HORIZONTAL; gravity = Gravity.CENTER_VERTICAL
                setPadding(dp(14), dp(10), dp(10), dp(10))
                background = surface(Color.rgb(27, 36, 46), 16f)
            }
            val labels = LinearLayout(activity).apply { orientation = LinearLayout.VERTICAL }
            labels.addView(text("${offset + index + 1}. ${item.name}", 19f, if (item.completed) soft else ink, true))
            labels.addView(text(if (item.completed) "Comprado" else "Pendiente", 12f, if (item.completed) mint else blue))
            card.addView(labels, LinearLayout.LayoutParams(0, -2, 1f))
            card.addView(button(if (item.completed) "Pendiente" else "Comprado", false) {
                val change = shopping.change(listOf(item.name), completed = !item.completed)
                status(change.error ?: "Lista actualizada")
                showShoppingList(page)
            }, LinearLayout.LayoutParams(dp(112), dp(46)).apply { leftMargin = dp(8) })
            card.addView(button("Quitar", false) {
                val change = shopping.change(listOf(item.name), remove = true)
                status(change.error ?: "Lista actualizada")
                showShoppingList(page)
            }, LinearLayout.LayoutParams(dp(78), dp(46)).apply { leftMargin = dp(7) })
            body.addView(card, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(8) })
        }
        if (pages > 1) {
            val navigation = LinearLayout(activity).apply { orientation = LinearLayout.HORIZONTAL }
            navigation.addView(button("Anterior", false) { showShoppingList(page - 1) }, LinearLayout.LayoutParams(0, dp(46), 1f))
            navigation.addView(text("Página $page de $pages", 15f, soft).apply { gravity = Gravity.CENTER }, LinearLayout.LayoutParams(0, dp(46), 1f))
            navigation.addView(button("Siguiente", false) { showShoppingList(page + 1) }, LinearLayout.LayoutParams(0, dp(46), 1f))
            body.addView(navigation, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(10) })
        }
        val spoken = displayed.joinToString(". ") { it.name + if (it.completed) ", comprado" else ", pendiente" }
        val boundary = if (requestedPage !in 1..pages) "La lista tiene $pages páginas. " else ""
        val next = if (page < pages) " Para seguir di: lista de la compra página ${page + 1}." else ""
        return "${boundary}Tienes $pending productos pendientes de ${items.size}. Página $page de $pages. $spoken.$next"
    }

    private fun saveRecipe(action: JSONObject): String {
        val recipe = action.optJSONObject("recipe")?.let(cookbook::parse)
            ?: return "La receta recibida está incompleta. Pídeme que la cree otra vez."
        if (!cookbook.save(recipe)) return "No he podido guardar la receta. El recetario admite hasta cuarenta recetas."
        cookbook.select(recipe)
        cookbook.setStep(recipe, 0)
        showRecipe(recipe)
        return "He guardado ${recipe.title}${recipe.servings?.let { " para $it personas" }.orEmpty()}. " +
            "Di «lee los ingredientes», «siguiente paso» o «salir». Primer paso: ${recipe.steps.first()}"
    }

    private fun recipes(): String {
        val recipes = cookbook.all()
        val body = panel("Recetario", "Recetas guardadas")
        overlayMode = "recipes"
        body.addView(text("Di «crea una receta de…», «abre la receta de…» o «salir». Mantén Vol − para volver al inicio.", 14f, soft))
        body.addView(button("Crear receta · pulsa Vol + y di qué quieres cocinar", true) { onNavigate("create_recipe") },
            LinearLayout.LayoutParams(-1, dp(48)).apply { topMargin = dp(8) })
        if (recipes.isEmpty()) {
            body.addView(text("Todavía no tienes recetas. Pulsa Vol + y pide una receta con tus ingredientes.", 20f, ink)
                .apply { setPadding(0, dp(20), 0, dp(20)) })
            return "Todavía no tienes recetas guardadas. Dime, por ejemplo: crea una receta de pasta para dos personas."
        }
        recipes.forEachIndexed { index, recipe ->
            body.addView(button("${index + 1}. ${recipe.title}", false) {
                cookbook.select(recipe); showRecipe(recipe)
            }, LinearLayout.LayoutParams(-1, dp(52)).apply { topMargin = dp(8) })
        }
        return "Tienes ${recipes.size} recetas. " + recipes.take(8).mapIndexed { i, r -> "${i + 1}, ${r.title}" }.joinToString(". ") +
            ". Di abre la receta y su nombre${if (recipes.size > 8) "; en pantalla hay más recetas" else ""}."
    }

    private fun openRecipe(action: JSONObject): String {
        val index = action.optInt("index", 0)
        val name = action.optString("name").trim()
        val matches = when {
            index == -1 -> listOfNotNull(cookbook.all().firstOrNull())
            index > 0 -> listOfNotNull(cookbook.all().getOrNull(index - 1))
            else -> cookbook.find(name)
        }
        if (matches.isEmpty()) return "No encuentro esa receta guardada. Di «mis recetas» para consultar los nombres."
        if (matches.size > 1) return "Hay varias recetas con ese nombre: ${matches.take(4).joinToString(", ") { it.title }}. Dime el nombre completo."
        val recipe = matches.first()
        action.put("recipe", recipe.json()) // Context only; the device owns the saved cookbook.
        cookbook.select(recipe)
        showRecipe(recipe)
        return "${recipe.title}. ${spokenStep(recipe)}"
    }

    private fun recipeStep(action: JSONObject): String {
        val recipe = cookbook.selected() ?: return "Primero abre una receta guardada o pídeme que cree una."
        action.put("recipe", recipe.json())
        val old = cookbook.step(recipe)
        if (action.optString("direction") == "ingredients") {
            showRecipe(recipe)
            return "Ingredientes de ${recipe.title}: ${recipe.ingredients.joinToString(". ")}."
        }
        val requested = action.optInt("index", 0)
        if (requested > recipe.steps.size || requested < 0) return "Esta receta tiene ${recipe.steps.size} pasos."
        val next = if (requested > 0) requested - 1 else when (action.optString("direction")) {
            "next" -> (old + 1).coerceAtMost(recipe.steps.lastIndex)
            "previous" -> (old - 1).coerceAtLeast(0)
            "start" -> 0
            "repeat" -> old
            else -> return "Di siguiente paso, paso anterior, repite el paso o lee los ingredientes."
        }
        cookbook.setStep(recipe, next)
        showRecipe(recipe)
        val edge = if (action.optString("direction") == "next" && old == recipe.steps.lastIndex) "Ya estás en el último paso. " else ""
        return edge + spokenStep(recipe)
    }

    private fun spokenStep(recipe: AssistantRecipes.Recipe): String {
        val index = cookbook.step(recipe)
        return "Paso ${index + 1} de ${recipe.steps.size}: ${recipe.steps[index]}"
    }

    private fun showRecipe(recipe: AssistantRecipes.Recipe) {
        val index = cookbook.step(recipe)
        val body = panel("Receta · paso ${index + 1} de ${recipe.steps.size}${recipe.servings?.let { " · $it personas" }.orEmpty()}", recipe.title)
        overlayMode = "recipe"
        val columns = LinearLayout(activity).apply { orientation = LinearLayout.HORIZONTAL; setPadding(0, dp(10), 0, dp(8)) }
        val ingredients = LinearLayout(activity).apply {
            orientation = LinearLayout.VERTICAL; setPadding(dp(15), dp(12), dp(15), dp(12))
            background = surface(Color.rgb(27, 36, 46), 18f)
        }
        ingredients.addView(text("INGREDIENTES", 12f, blue, true))
        ingredients.addView(text(recipe.ingredients.joinToString("\n"), 16f, ink).apply { setPadding(0, dp(10), 0, 0) })
        columns.addView(ingredients, LinearLayout.LayoutParams(0, -2, .36f))
        val steps = LinearLayout(activity).apply { orientation = LinearLayout.VERTICAL; setPadding(dp(18), 0, 0, 0) }
        steps.addView(text("PASO ${index + 1} DE ${recipe.steps.size}", 12f, blue, true))
        steps.addView(text(recipe.steps[index], 21f, ink).apply { setPadding(0, dp(10), 0, dp(18)) })
        val controls = LinearLayout(activity).apply { orientation = LinearLayout.HORIZONTAL }
        controls.addView(button("Anterior", false) { recipeStep(JSONObject().put("direction", "previous")) }, LinearLayout.LayoutParams(0, dp(48), 1f))
        controls.addView(button(if (index == recipe.steps.lastIndex) "Repetir paso" else "Siguiente paso", true) {
            recipeStep(JSONObject().put("direction", if (index == recipe.steps.lastIndex) "repeat" else "next"))
        }, LinearLayout.LayoutParams(0, dp(48), 1.4f).apply { leftMargin = dp(8) })
        steps.addView(controls)
        steps.addView(text("Di «siguiente paso», «lee los ingredientes» o «salir». Vol + escucha · mantén Vol − para salir.", 12f, soft)
            .apply { setPadding(0, dp(12), 0, 0) })
        columns.addView(steps, LinearLayout.LayoutParams(0, -2, .64f))
        body.addView(columns)
        body.contentDescription = "${recipe.title}. ${spokenStep(recipe)}"
    }

    private fun searchResults(action: JSONObject): String? {
        val results = action.optJSONArray("results") ?: return "La búsqueda no ha devuelto resultados legibles."
        val body = panel("Búsqueda en internet", action.optString("query").take(160).ifBlank { "Resultados" })
        overlayMode = "search"
        val summary = action.optString("summary").trim().take(2000)
        if (summary.isNotEmpty()) body.addView(text(summary, 17f, ink).apply { setPadding(0, dp(8), 0, dp(8)) })
        var count = 0
        for (i in 0 until minOf(results.length(), 6)) {
            val result = results.optJSONObject(i) ?: continue
            val uri = Uri.parse(result.optString("url"))
            if (uri.scheme !in setOf("https", "http") || uri.host.isNullOrBlank()) continue
            val card = LinearLayout(activity).apply {
                orientation = LinearLayout.VERTICAL; setPadding(dp(14), dp(10), dp(14), dp(10))
                background = surface(Color.rgb(27, 36, 46), 16f)
            }
            card.addView(text(result.optString("title").take(250), 18f, blue, true))
            card.addView(text(result.optString("snippet").take(1000), 15f, ink))
            card.addView(text(uri.host.orEmpty() + " · " + result.optString("url").take(300), 11f, soft))
            body.addView(card, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(8) })
            count++
        }
        body.addView(text("Puedes preguntar sobre estos resultados o decir «salir». Vol + escucha · mantén Vol − para volver.", 12f, soft)
            .apply { setPadding(0, dp(12), 0, 0) })
        return if (count == 0) "No he recibido resultados de búsqueda con fuentes válidas." else null
    }

    private fun help(): String {
        val body = panel("Ayuda sin tocar la pantalla", "Lo que puedes pedir")
        overlayMode = "help"
        val instructions = listOf(
            "Vol +: escuchar. Vol −: detener. Mantén Vol −: volver al inicio.",
            "Di «salir», «atrás», «inicio» o «abre el menú».",
            "«Crea una receta de arroz para dos», «mis recetas», «siguiente paso», «lee los ingredientes».",
            "«Busca en internet…», «repite la respuesta» o «nueva conversación».",
            "«Abre la lista de la compra», «añade leche y pan a la lista de la compra» o «marca leche como comprada».",
            "«Qué tiempo hace», «temporizador de cinco minutos», «recuérdame…», «sube el volumen».",
            "Conserva contexto de los últimos diez mensajes de la conversación. Live espera ocho segundos tras responder."
        )
        instructions.forEach { body.addView(text(it, 17f, ink).apply { setPadding(0, dp(8), 0, dp(8)) }) }
        return "Pulsa volumen más para hablar y mantén volumen menos para volver al inicio. Puedes decir salir, crea una receta, mis recetas, busca en internet, repite la respuesta o nueva conversación."
    }

    private fun volume(action: JSONObject): String {
        val direction = when (action.optString("direction")) {
            "up" -> AudioManager.ADJUST_RAISE
            "down" -> AudioManager.ADJUST_LOWER
            else -> return "No he entendido si quieres subir o bajar el volumen."
        }
        val manager = activity.getSystemService(Context.AUDIO_SERVICE) as AudioManager
        if (Build.VERSION.SDK_INT >= 21 && manager.isVolumeFixed) return "Este móvil tiene el volumen fijo y Android no permite cambiarlo."
        repeat(action.optInt("steps", 1).coerceIn(1, 15)) { manager.adjustStreamVolume(AudioManager.STREAM_MUSIC, direction, 0) }
        val max = manager.getStreamMaxVolume(AudioManager.STREAM_MUSIC)
        val current = manager.getStreamVolume(AudioManager.STREAM_MUSIC)
        val answer = "Volumen del móvil al ${if (max > 0) (current * 100f / max).roundToInt() else 0} por ciento."
        status(answer)
        return answer
    }

    private fun schedule(action: JSONObject): String {
        val id = action.optString("id")
        try { UUID.fromString(id) } catch (_: IllegalArgumentException) { return "No he recibido un identificador válido para guardar el aviso." }
        val kind = action.optString("kind")
        if (kind !in setOf("timer", "alarm", "reminder")) return "No he entendido qué tipo de aviso quieres guardar."
        val old = AssistantSchedule.find(activity, id)
        if (old != null && old.state != "failed") {
            showAgenda()
            return when (old.state) {
                "scheduled", "pending" -> "Ese aviso ya estaba guardado${if (old.approximate) " con hora aproximada" else ""}; no lo he duplicado."
                "ringing" -> "Ese aviso ya ha sonado. Puedes detenerlo o posponerlo en la agenda."
                else -> "Ese aviso ya se había cancelado o completado; no lo he vuelto a crear."
            }
        }
        val due = action.optLong("due_at_ms", 0L)
        if (due <= System.currentTimeMillis()) return "La hora del aviso ya ha pasado. Dime una hora futura."
        if (!notificationsReady(kind)) return "Necesito que actives las notificaciones de BOBIK para avisarte. Cuando estén activadas, vuelve a pedirme el aviso. Todavía no lo he guardado."
        val record = AssistantEvent(id, kind, due, action.optString("title").trim().take(160).ifEmpty { AssistantSchedule.label(kind) }, action.optLong("duration_ms", 0L).coerceAtLeast(0L), "pending")
        AssistantSchedule.save(activity, record)
        val saved = try {
            AssistantSchedule.arm(activity, record).also { AssistantSchedule.save(activity, it) }
        } catch (error: Exception) {
            AssistantSchedule.cancelAlarm(activity, id)
            AssistantSchedule.save(activity, record.copy(state = "failed"))
            throw error
        }
        showAgenda()
        val answer = buildString {
            append("${AssistantSchedule.label(kind)} guardado para ${spokenDate(due)}.")
            if (saved.approximate) append(" La hora es aproximada: Android no ha autorizado las alarmas exactas y puede retrasarlo.")
            val audio = activity.getSystemService(Context.AUDIO_SERVICE) as AudioManager
            if (audio.getStreamVolume(AudioManager.STREAM_ALARM) == 0) append(" El volumen de alarmas del móvil está a cero.")
            if (Build.VERSION.SDK_INT >= 26) {
                val manager = activity.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
                val channel = manager.getNotificationChannel(if (kind == "reminder") AssistantSchedule.FALLBACK_CHANNEL else AssistantSchedule.ALARM_CHANNEL)
                if (channel?.importance == NotificationManager.IMPORTANCE_NONE) append(" El canal de avisos está silenciado en los ajustes de Android.")
            }
        }
        status(answer)
        return answer
    }

    private fun cancel(action: JSONObject): String {
        val id = action.optString("id")
        val event = AssistantSchedule.find(activity, id) ?: return "No encuentro ese aviso en el móvil."
        if (event.state in setOf("done", "cancelled", "failed")) return "Ese aviso ya no está pendiente."
        AssistantSchedule.dismiss(activity, id, true)
        showAgenda()
        return "He cancelado ${event.title}."
    }

    private fun notificationsReady(kind: String): Boolean {
        AssistantSchedule.channels(activity)
        if (Build.VERSION.SDK_INT >= 33 && activity.checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
            permissionCard("Activa las notificaciones", "BOBIK necesita este permiso para que tus avisos aparezcan aunque estés en otra aplicación.", "Abrir ajustes") { openNotificationSettings() }
            activity.requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), NOTIFICATION_PERMISSION_REQUEST)
            return false
        }
        if (!NotificationManagerCompat.from(activity).areNotificationsEnabled()) {
            permissionCard("Tus avisos necesitan notificaciones", "Android ha desactivado las notificaciones de BOBIK. Actívalas y vuelve a pedirme el aviso.", "Abrir ajustes") { openNotificationSettings() }
            return false
        }
        if (Build.VERSION.SDK_INT >= 26) {
            val manager = activity.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
            val channelId = if (kind == "reminder") AssistantSchedule.FALLBACK_CHANNEL else AssistantSchedule.ALARM_CHANNEL
            if (manager.getNotificationChannel(channelId)?.importance == NotificationManager.IMPORTANCE_NONE) {
                permissionCard("El canal de avisos está desactivado", "Activa las alarmas y recordatorios en los ajustes de notificaciones de BOBIK y vuelve a pedirme el aviso.", "Abrir ajustes") { openNotificationSettings() }
                return false
            }
        }
        return true
    }

    private fun weather(action: JSONObject): String? {
        val location = action.optString("location").ifBlank { "Móstoles" }
        if (action.optBoolean("unavailable")) {
            val message = action.optString("message").trim().ifBlank { "Ahora mismo no hay datos del tiempo disponibles." }
            val body = panel("Tiempo", "Tiempo · $location")
            overlayMode = "weather"
            body.addView(text(message, 22f, ink).apply { setPadding(0, dp(20), 0, dp(20)) })
            body.contentDescription = message
            status(message)
            return message
        }
        val view = ShowcasePanels(activity)
        if (!view.displayWeather(action)) return "No he recibido datos válidos del tiempo."
        val current = action.getJSONObject("current")
        val fetched = action.optLong("fetched_at_ms", 0L)
        val source = action.optString("source").ifBlank { "Previsión meteorológica" }
        val updated = if (fetched > 0L) " · ${SimpleDateFormat("HH:mm", Locale.getDefault()).format(Date(fetched))}${if (System.currentTimeMillis() - fetched > 3_600_000L) " · datos antiguos" else ""}" else ""
        close()
        val layer = LinearLayout(activity).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(Color.rgb(16, 18, 22))
            isClickable = true
            isFocusable = true
        }
        val gutter = if (PhysicalButtonPositions.visible(activity)) dp(20) else 0
        val holder = FrameLayout(activity).apply {
            setPadding(gutter, gutter, gutter, gutter)
            addView(view, FrameLayout.LayoutParams(-1, -1))
        }
        layer.addView(holder, LinearLayout.LayoutParams(-1, 0, 1f))
        val nav = LinearLayout(activity).apply {
            gravity = Gravity.CENTER_VERTICAL
            setPadding(dp(10), 0, dp(10), 0)
            setBackgroundColor(Color.rgb(10, 13, 18))
        }
        val labels = LinearLayout(activity).apply { orientation = LinearLayout.VERTICAL; setPadding(dp(8), 0, 0, 0) }
        labels.addView(SectionIndicator(activity, "Tiempo · $location"))
        labels.addView(text("$source$updated", 10f, soft))
        nav.addView(labels, LinearLayout.LayoutParams(0, -2, 1f))
        nav.addView(button("Salir", false) { close() }.apply { textSize = 14f }, LinearLayout.LayoutParams(dp(100), dp(48)))
        layer.addView(nav, LinearLayout.LayoutParams(-1, dp(60)))
        root.addView(layer, FrameLayout.LayoutParams(-1, -1))
        overlay = layer
        overlayMode = "weather"
        raisePhysicalHints()
        status("Tiempo en $location · ${number(current.getDouble("temperature"))}° · ${current.optString("condition")}")
        return null
    }

    private fun showAgenda() {
        if (destroyed) return
        val content = panel("Agenda", "Alarmas, temporizadores y recordatorios")
        overlayMode = "agenda"
        val events = AssistantSchedule.events(activity).filter { it.state in setOf("scheduled", "pending", "ringing") }.sortedBy { it.dueAt }
        if (events.isEmpty()) content.addView(text("No tienes avisos pendientes.", 19f, soft).apply { setPadding(0, dp(24), 0, dp(24)) })
        events.forEach { event ->
            val row = LinearLayout(activity).apply {
                orientation = LinearLayout.HORIZONTAL; gravity = Gravity.CENTER_VERTICAL
                setPadding(dp(13), dp(10), dp(10), dp(10)); background = surface(0xFF242E3B.toInt(), 14f)
            }
            val info = LinearLayout(activity).apply { orientation = LinearLayout.VERTICAL }
            info.addView(text("${AssistantSchedule.label(event.kind).uppercase(Locale.getDefault())}${if (event.state == "ringing") " · AVISO RECIBIDO" else if (event.approximate) " · HORA APROXIMADA" else ""}", 10f, mint, true))
            info.addView(text(event.title, 18f, ink, true))
            info.addView(text(spokenDate(event.dueAt), 13f, soft))
            row.addView(info, LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f))
            if (event.state == "ringing") row.addView(button("+5 min", false) {
                try {
                    val next = AssistantSchedule.snooze(activity, event.id)
                    if (next != null) status("Pospuesto 5 minutos${if (next.approximate) "; Android puede retrasarlo" else ""}.")
                    showAgenda()
                } catch (error: Exception) { status("No se ha podido posponer: ${error.message}") }
            })
            row.addView(button(if (event.state == "ringing") "Detener" else "Cancelar", false) {
                try { AssistantSchedule.dismiss(activity, event.id, true); status("Cancelado: ${event.title}"); showAgenda() }
                catch (error: Exception) { status("No se ha podido cancelar: ${error.message}") }
            })
            content.addView(row, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply { topMargin = dp(8) })
        }
        if (Build.VERSION.SDK_INT >= 31 && !(activity.getSystemService(Context.ALARM_SERVICE) as AlarmManager).canScheduleExactAlarms()) {
            content.addView(text("Android puede retrasar los avisos. Autoriza las alarmas exactas para mayor precisión.", 12f, soft).apply { setPadding(0, dp(12), 0, 0) })
            content.addView(button("Permitir alarmas exactas", true) { safeSettings(Intent(Settings.ACTION_REQUEST_SCHEDULE_EXACT_ALARM, Uri.parse("package:${activity.packageName}"))) })
        }
        if (Build.VERSION.SDK_INT >= 34 && !(activity.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager).canUseFullScreenIntent()) {
            content.addView(button("Permitir pantalla de alarma", false) { safeSettings(Intent(Settings.ACTION_MANAGE_APP_USE_FULL_SCREEN_INTENT, Uri.parse("package:${activity.packageName}"))) })
        }
        content.addView(button("Ajustes de notificaciones", false) { openNotificationSettings() })
    }

    private fun permissionCard(title: String, message: String, label: String, click: () -> Unit) {
        val content = panel("Permisos de Android", title)
        content.addView(text(message, 17f, soft).apply { setPadding(0, dp(15), 0, dp(12)) })
        content.addView(button(label, true, click))
        overlayMode = "permission"
    }

    private fun panel(kicker: String, title: String): LinearLayout {
        close()
        val layer = FrameLayout(activity).apply { setBackgroundColor(0xE510141C.toInt()); isClickable = true; isFocusable = true }
        val outer = LinearLayout(activity).apply {
            orientation = LinearLayout.VERTICAL; setPadding(dp(22), dp(14), dp(22), dp(14))
            background = surface(0xFF151C26.toInt(), 22f)
        }
        val heading = LinearLayout(activity).apply { orientation = LinearLayout.HORIZONTAL; gravity = Gravity.CENTER_VERTICAL }
        val titles = LinearLayout(activity).apply { orientation = LinearLayout.VERTICAL }
        titles.addView(SectionIndicator(activity, kicker), LinearLayout.LayoutParams(-2, -2))
        titles.addView(text(title, 21f, ink, true).apply { setPadding(0, dp(4), 0, 0) })
        heading.addView(titles, LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f))
        heading.addView(button("Cerrar ×", false) { close() })
        outer.addView(heading)
        val body = LinearLayout(activity).apply { orientation = LinearLayout.VERTICAL; setPadding(0, dp(5), 0, 0) }
        val scroll = ScrollView(activity).apply { isFillViewport = false; addView(body) }
        outer.addView(scroll, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f))
        layer.addView(outer, FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT).apply {
            setMargins(dp(15), dp(10), dp(15), dp(10)); gravity = Gravity.CENTER
        })
        root.addView(layer, FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT))
        overlay = layer
        layer.bringToFront()
        raisePhysicalHints()
        return body
    }

    private fun raisePhysicalHints() {
        for (index in 0 until root.childCount) {
            val child = root.getChildAt(index)
            if (child is PhysicalButtonHints) child.bringToFront()
        }
    }

    fun hasPanel(): Boolean = overlay != null
    fun closePanel(): Boolean { val hadPanel = overlay != null; close(); return hadPanel }
    private fun close() { overlay?.let { root.removeView(it) }; overlay = null; overlayMode = "" }
    fun destroy() {
        if (destroyed) return
        destroyed = true
        close()
        try { activity.unregisterReceiver(receiver) } catch (_: IllegalArgumentException) { }
    }

    private fun openNotificationSettings() {
        val intent = if (Build.VERSION.SDK_INT >= 26) Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS).putExtra(Settings.EXTRA_APP_PACKAGE, activity.packageName)
        else Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.parse("package:${activity.packageName}"))
        safeSettings(intent)
    }
    private fun safeSettings(intent: Intent) {
        try { activity.startActivity(intent) }
        catch (_: Exception) {
            try { activity.startActivity(Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.parse("package:${activity.packageName}"))) }
            catch (_: Exception) { status("No se han podido abrir los ajustes de Android.") }
        }
    }
    private fun text(value: String, size: Float, color: Int, bold: Boolean = false) = TextView(activity).apply {
        text = value; textSize = size; setTextColor(color); typeface = Typeface.create("sans-serif", if (bold) Typeface.BOLD else Typeface.NORMAL)
    }
    private fun button(value: String, filled: Boolean, action: () -> Unit) = Button(activity).apply {
        text = value; textSize = 12f; isAllCaps = false; setTextColor(if (filled) Color.rgb(16, 24, 31) else blue)
        setPadding(dp(12), 0, dp(12), 0); minWidth = 0; minimumWidth = 0; minHeight = dp(42); minimumHeight = dp(42)
        background = surface(if (filled) blue else 0xFF263344.toInt(), 12f)
        isSoundEffectsEnabled = false
        setOnClickListener { action() }
    }
    private fun surface(color: Int, radius: Float) = GradientDrawable().apply { setColor(color); cornerRadius = dp(radius).toFloat() }
    private fun dp(value: Int) = (value * activity.resources.displayMetrics.density).roundToInt()
    private fun dp(value: Float) = (value * activity.resources.displayMetrics.density).roundToInt()
    private fun number(value: Double) = if (value == value.toInt().toDouble()) value.toInt().toString() else String.format(Locale.getDefault(), "%.1f", value)
    private fun spokenDate(value: Long) = DateFormat.getDateTimeInstance(DateFormat.SHORT, DateFormat.SHORT, Locale.getDefault()).format(Date(value))
}
