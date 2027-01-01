package com.example.catface

import android.content.Context
import android.hardware.Sensor
import android.hardware.SensorEvent
import android.hardware.SensorEventListener
import android.hardware.SensorManager
import android.os.Handler
import android.os.Looper
import kotlin.math.abs

/**
 * Gestiona el sensor de giroscopio para detectar si el dispositivo está quieto
 * (gato dormido) o en movimiento (gato despierto).
 *
 * Por ahora no se usa activamente: los botones del HTML controlan el modo.
 * Cuando se quiten los botones, esta clase inyectará JavaScript para cambiar
 * el modo a 'dormido' o 'despierto' según el movimiento.
 */
class GyroSensorManager(
    private val context: Context,
    private val onModeChange: (modo: String) -> Unit
) : SensorEventListener {

    private val sensorManager: SensorManager =
        context.getSystemService(Context.SENSOR_SERVICE) as SensorManager

    private val gyroSensor: Sensor? = sensorManager.getDefaultSensor(Sensor.TYPE_GYROSCOPE)

    private val handler = Handler(Looper.getMainLooper())

    // Umbral de movimiento: por debajo se considera "quieto" (dormido)
    private val movementThreshold = 0.15f

    // Tiempo de estabilidad para cambiar de modo (ms)
    private val stabilityTimeMs = 1500L

    // Estado actual
    private var currentMode = "despierto"
    private var lastMovementTime = 0L

    // Últimos valores del giroscopio
    private var lastX = 0f
    private var lastY = 0f
    private var lastZ = 0f

    fun start() {
        if (gyroSensor != null) {
            sensorManager.registerListener(this, gyroSensor, SensorManager.SENSOR_DELAY_NORMAL)
        } else {
            // Si no hay giroscopio, asumimos siempre despierto
            currentMode = "despierto"
            onModeChange(currentMode)
        }
    }

    fun stop() {
        sensorManager.unregisterListener(this)
        handler.removeCallbacksAndMessages(null)
    }

    override fun onSensorChanged(event: SensorEvent?) {
        if (event == null || event.sensor.type != Sensor.TYPE_GYROSCOPE) return

        val x = event.values[0]
        val y = event.values[1]
        val z = event.values[2]

        // Calcular movimiento total respecto a la última lectura
        val movement = abs(x - lastX) + abs(y - lastY) + abs(z - lastZ)

        lastX = x
        lastY = y
        lastZ = z

        val now = System.currentTimeMillis()

        if (movement > movementThreshold) {
            // Hay movimiento: el gato está despierto
            lastMovementTime = now
            if (currentMode != "despierto") {
                currentMode = "despierto"
                handler.post { onModeChange("despierto") }
            }
        } else {
            // Sin movimiento: verificar si ha pasado suficiente tiempo para dormir
            if (now - lastMovementTime > stabilityTimeMs) {
                if (currentMode != "dormido") {
                    currentMode = "dormido"
                    handler.post { onModeChange("dormido") }
                }
            }
        }
    }

    override fun onAccuracyChanged(sensor: Sensor?, accuracy: Int) {
        // No se usa
    }
}
