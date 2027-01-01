package android.util

import java.util.regex.Pattern

@Suppress("UNUSED_PARAMETER")
object Log {
    fun i(tag: String, message: String) = 0
    fun w(tag: String, message: String, error: Throwable) = 0
}

object Patterns {
    // Solo las direcciones ficticias de la prueba. No valida el parser de Android.
    val IP_ADDRESS: Pattern = Pattern.compile("""192\.0\.2\.[12]""")
}
