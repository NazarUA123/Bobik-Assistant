package com.example.catface

import android.content.Context
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import androidx.appcompat.widget.AppCompatTextView
import androidx.core.view.ViewCompat

/** A fixed location label: voice status and scrolling content must not replace it. */
internal class SectionIndicator(context: Context, section: String) : AppCompatTextView(context) {
    private fun dp(value: Int) = (value * resources.displayMetrics.density + .5f).toInt()

    init {
        textSize = 12f
        typeface = Typeface.create("sans-serif-medium", Typeface.NORMAL)
        setTextColor(Color.rgb(117, 228, 196))
        setPadding(dp(9), dp(4), dp(9), dp(4))
        background = GradientDrawable().apply {
            setColor(Color.rgb(26, 49, 48))
            cornerRadius = dp(8).toFloat()
            setStroke(dp(1), Color.rgb(49, 96, 85))
        }
        accessibilityLiveRegion = ACCESSIBILITY_LIVE_REGION_POLITE
        ViewCompat.setAccessibilityHeading(this, true)
        showSection(section)
    }

    fun showSection(section: String) {
        val label = "ESTÁS EN · $section"
        if (text.toString() == label) return
        text = label
        contentDescription = "Estás en $section"
    }
}
