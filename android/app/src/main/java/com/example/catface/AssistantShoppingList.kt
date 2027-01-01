package com.example.catface

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject
import java.text.Normalizer
import java.util.Locale
import java.util.UUID

/** Small device-owned list; a failed commit never produces a spoken success. */
internal class AssistantShoppingList(context: Context) {
    private val prefs = context.getSharedPreferences("bobik_shopping", Context.MODE_PRIVATE)
    data class Item(val id: String, val name: String, val completed: Boolean) {
        fun json() = JSONObject().put("id", id).put("name", name).put("completed", completed)
    }
    data class Change(val changed: List<String> = emptyList(), val missing: List<String> = emptyList(),
                      val ambiguous: List<String> = emptyList(), val unchanged: List<String> = emptyList(), val error: String? = null)

    fun all(): List<Item> {
        val raw = prefs.getString("items", "[]").orEmpty()
        if (raw.length > 100_000) return emptyList()
        val json = runCatching { JSONArray(raw) }.getOrNull() ?: return emptyList()
        return (0 until minOf(json.length(), 100)).mapNotNull { index ->
            val item = json.optJSONObject(index) ?: return@mapNotNull null
            val id = item.optString("id")
            val name = item.optString("name").trim()
            if (runCatching { UUID.fromString(id) }.isFailure || !validName(name)) null
            else Item(id, name, item.optBoolean("completed", false))
        }
    }

    private fun save(items: List<Item>): Boolean = prefs.edit()
        .putString("items", JSONArray(items.map { it.json() }).toString()).commit()

    fun clear(): Change {
        val old = all()
        if (old.isEmpty()) return Change()
        return if (save(emptyList())) Change(changed = old.map { it.name })
            else Change(error = "No he podido guardar la lista vacía.")
    }

    fun add(names: List<String>): Change {
        if (names.isEmpty() || names.size > 20 || names.any { !validName(it) }) return Change(error = "Los productos recibidos no son válidos.")
        val items = all().toMutableList()
        val added = mutableListOf<String>()
        val duplicates = mutableListOf<String>()
        names.forEach { raw ->
            val name = raw.trim()
            if (items.any { normalize(it.name) == normalize(name) }) duplicates += name
            else { items += Item(UUID.randomUUID().toString(), name, false); added += name }
        }
        if (items.size > 100) return Change(error = "La lista admite cien productos. Quita alguno antes de añadir más.")
        if (added.isNotEmpty() && !save(items)) return Change(error = "No he podido guardar los productos en el móvil.")
        return Change(changed = added, unchanged = duplicates)
    }

    fun change(names: List<String>, completed: Boolean? = null, remove: Boolean = false): Change {
        if (names.isEmpty() || names.size > 20 || names.any { !validName(it) }) return Change(error = "Los productos recibidos no son válidos.")
        val old = all()
        val result = old.toMutableList()
        val changed = mutableListOf<String>()
        val missing = mutableListOf<String>()
        val ambiguous = mutableListOf<String>()
        val unchanged = mutableListOf<String>()
        val processed = mutableSetOf<String>()
        names.forEach { name ->
            val query = normalize(name)
            val exact = old.filter { normalize(it.name) == query }
            val matches = exact.ifEmpty { old.filter { (" " + normalize(it.name) + " ").contains(" $query ") } }
            when {
                matches.isEmpty() -> missing += name
                matches.size > 1 -> ambiguous += name
                else -> {
                    val item = matches.first()
                    if (!processed.add(item.id)) return@forEach
                    val index = result.indexOfFirst { it.id == item.id }
                    if (index < 0 || !remove && item.completed == completed) unchanged += item.name
                    else {
                        if (remove) result.removeAt(index) else result[index] = item.copy(completed = completed ?: item.completed)
                        changed += item.name
                    }
                }
            }
        }
        if (changed.isNotEmpty() && !save(result)) return Change(error = "No he podido guardar el cambio en la lista del móvil.")
        return Change(changed, missing, ambiguous, unchanged)
    }

    private fun validName(name: String) = name.trim().length in 1..120 && name.none { it.isISOControl() }
    private fun normalize(value: String) = Normalizer.normalize(value, Normalizer.Form.NFD)
        .replace(Regex("\\p{M}+"), "").lowercase(Locale.ROOT).trim()
        .replace(Regex("\\s+"), " ").replace(Regex("^(?:el|la|los|las) "), "")
}
