package com.example.catface

import android.content.Context
import android.hardware.Sensor
import android.hardware.SensorEvent
import android.hardware.SensorEventListener
import android.hardware.SensorManager
import android.os.Handler
import android.os.Looper
import java.util.Random
import kotlin.math.abs
import kotlin.math.sqrt

/**
 * Decide el estado del gato: normal, a veces mirar, y dormido tras 1 minuto
 * sin movimiento. Usa el giroscopio (o el acelerómetro si no hay).
 */
class GyroSensorManager(
    context: Context,
    private val onModeChange: (modo: String) -> Unit
) : SensorEventListener {

    private val sensorManager =
        context.getSystemService(Context.SENSOR_SERVICE) as SensorManager
    private val sensor: Sensor? =
        sensorManager.getDefaultSensor(Sensor.TYPE_GYROSCOPE)
            ?: sensorManager.getDefaultSensor(Sensor.TYPE_ACCELEROMETER)

    private val handler = Handler(Looper.getMainLooper())
    private val random = Random()
    private var asleep = false
    private var lastAccel: FloatArray? = null

    private val sleepTask = Runnable {
        asleep = true
        handler.removeCallbacks(lookTask)
        handler.removeCallbacks(normalTask)
        onModeChange("dormido")
    }

    private val lookTask: Runnable = Runnable {
        onModeChange("mirar")
        handler.postDelayed(normalTask, 3000L + random.nextInt(3000))
    }

    private val normalTask: Runnable = Runnable { goNormal() }

    private fun goNormal() {
        onModeChange("normal")
        // Vuelve a mirar dentro de 8 a 20 segundos
        handler.postDelayed(lookTask, 8000L + random.nextInt(12000))
    }

    fun start() {
        asleep = false
        lastAccel = null
        goNormal()
        handler.postDelayed(sleepTask, SLEEP_AFTER_MS)
        if (sensor != null) {
            sensorManager.registerListener(this, sensor, SensorManager.SENSOR_DELAY_NORMAL)
        }
    }

    fun stop() {
        sensorManager.unregisterListener(this)
        handler.removeCallbacksAndMessages(null)
    }

    override fun onSensorChanged(event: SensorEvent) {
        val v = event.values
        val moved = if (event.sensor.type == Sensor.TYPE_GYROSCOPE) {
            sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2]) > GYRO_THRESHOLD
        } else {
            val old = lastAccel
            lastAccel = v.clone()
            old != null && abs(v[0] - old[0]) + abs(v[1] - old[1]) + abs(v[2] - old[2]) > ACCEL_THRESHOLD
        }
        if (!moved) return
        wake()
    }

    fun wake() {
        if (asleep) {
            asleep = false
            goNormal()
        }
        keepAwake()
    }

    /** Reinicia la cuenta de 1 minuto (movimiento o una cara delante). */
    fun keepAwake() {
        if (asleep) return
        handler.removeCallbacks(sleepTask)
        handler.postDelayed(sleepTask, SLEEP_AFTER_MS)
    }

    override fun onAccuracyChanged(sensor: Sensor?, accuracy: Int) {}

    private companion object {
        const val SLEEP_AFTER_MS = 60_000L
        const val GYRO_THRESHOLD = 0.2f   // rad/s
        const val ACCEL_THRESHOLD = 0.8f  // m/s2
    }
}
