package com.example.catface

import android.content.Context
import android.security.KeyPairGeneratorSpec
import android.util.Base64
import java.math.BigInteger
import java.security.KeyPairGenerator
import java.security.KeyStore
import java.util.Calendar
import javax.crypto.Cipher
import javax.security.auth.x500.X500Principal

/** RSA wrapping works on API 21/22, where AndroidKeyStore has no AES support. */
object MobileCredential {
    private const val alias = "bobik-server2-mobile"
    private fun store() = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }

    @Suppress("DEPRECATION")
    fun save(context: Context, token: String) {
        require(token.length in 16..190) { "Token de dispositivo inválido" }
        var keys = store()
        if (!keys.containsAlias(alias)) {
            val start = Calendar.getInstance()
            val end = Calendar.getInstance().apply { add(Calendar.YEAR, 20) }
            val spec = KeyPairGeneratorSpec.Builder(context).setAlias(alias)
                .setSubject(X500Principal("CN=BOBIK Mobile"))
                .setSerialNumber(BigInteger.ONE).setStartDate(start.time).setEndDate(end.time)
                .setKeySize(2048).build()
            KeyPairGenerator.getInstance("RSA", "AndroidKeyStore").apply { initialize(spec) }.generateKeyPair()
            keys = store()
        }
        val cipher = Cipher.getInstance("RSA/ECB/PKCS1Padding")
        cipher.init(Cipher.ENCRYPT_MODE, keys.getCertificate(alias).publicKey)
        val encrypted = Base64.encodeToString(cipher.doFinal(token.toByteArray(Charsets.UTF_8)), Base64.NO_WRAP)
        context.getSharedPreferences("bobik", Context.MODE_PRIVATE).edit().putString("mobile_credential", encrypted).apply()
    }

    fun read(context: Context): String {
        val encrypted = context.getSharedPreferences("bobik", Context.MODE_PRIVATE).getString("mobile_credential", null) ?: return ""
        val cipher = Cipher.getInstance("RSA/ECB/PKCS1Padding")
        cipher.init(Cipher.DECRYPT_MODE, store().getKey(alias, null))
        return String(cipher.doFinal(Base64.decode(encrypted, Base64.NO_WRAP)), Charsets.UTF_8)
    }
}
