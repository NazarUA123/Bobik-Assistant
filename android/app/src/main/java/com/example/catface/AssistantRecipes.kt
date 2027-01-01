package com.example.catface

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject
import java.text.Normalizer
import java.util.Locale
import java.util.UUID

/** Small persistent cookbook. Validate before saving any provider-generated material. */
internal class AssistantRecipes(context: Context) {
    private val prefs = context.getSharedPreferences("bobik_recipes", Context.MODE_PRIVATE)
    data class Recipe(val id: String, val title: String, val ingredients: List<String>, val steps: List<String>, val servings: Int?) {
        fun json() = JSONObject().put("id", id).put("title", title)
            .put("ingredients", JSONArray(ingredients)).put("steps", JSONArray(steps))
            .apply { servings?.let { put("servings", it) } }
    }

    fun parse(value: JSONObject): Recipe? {
        val id = value.optString("id")
        if (runCatching { UUID.fromString(id) }.isFailure) return null
        val title = value.optString("title").trim()
        if (title.isEmpty() || title.length > 150) return null
        fun strings(key: String, maxCount: Int, maxLength: Int): List<String>? {
            val array = value.optJSONArray(key) ?: return null
            if (array.length() !in 1..maxCount) return null
            return (0 until array.length()).map { i ->
                val item = array.opt(i) as? String ?: return null
                item.trim().takeIf { it.isNotEmpty() && it.length <= maxLength } ?: return null
            }
        }
        val ingredients = strings("ingredients", 40, 300) ?: return null
        val steps = strings("steps", 30, 1000) ?: return null
        val servings = if (value.has("servings") && !value.isNull("servings")) {
            val count = value.optInt("servings", 0)
            if (count !in 1..100) return null
            count
        } else null
        return Recipe(id, title, ingredients, steps, servings)
    }

    fun all(): List<Recipe> {
        val raw = prefs.getString("recipes", "[]").orEmpty()
        if (raw.length > 1_500_000) return emptyList()
        val array = runCatching { JSONArray(raw) }.getOrNull() ?: return emptyList()
        return (0 until minOf(array.length(), 40)).mapNotNull { i -> array.optJSONObject(i)?.let(::parse) }
    }

    fun save(recipe: Recipe): Boolean {
        val recipes = listOf(recipe) + all().filterNot { it.id == recipe.id }
        if (recipes.size > 40) return false
        // commit reports write failures; never claim that an unsaved recipe was saved.
        return prefs.edit().putString("recipes", JSONArray(recipes.map { it.json() }).toString()).commit()
    }

    fun step(recipe: Recipe) = prefs.getInt("step_${recipe.id}", 0).coerceIn(0, recipe.steps.lastIndex)
    fun setStep(recipe: Recipe, index: Int) { prefs.edit().putInt("step_${recipe.id}", index).apply() }
    fun selected() = prefs.getString("selected", null)?.let { id -> all().firstOrNull { it.id == id } }
    fun select(recipe: Recipe) { prefs.edit().putString("selected", recipe.id).apply() }
    fun find(name: String): List<Recipe> {
        val query = normalize(name)
        if (query.isEmpty()) return emptyList()
        val recipes = all()
        val exact = recipes.filter { normalize(it.title) == query }
        return exact.ifEmpty { recipes.filter { normalize(it.title).contains(query) } }
    }

    private fun normalize(value: String) = Normalizer.normalize(value, Normalizer.Form.NFD)
        .replace(Regex("\\p{M}+"), "").lowercase(Locale.ROOT).trim()
}
