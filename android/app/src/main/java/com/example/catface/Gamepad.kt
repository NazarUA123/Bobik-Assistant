package com.example.catface

import android.util.Log
import android.view.InputDevice
import android.view.MotionEvent
import kotlin.math.abs

/** Modo tanque: stick izquierdo = ruedas izquierdas, stick derecho = derechas. */
object Gamepad {
    private const val DEAD_ZONE = 0.15f
    private const val MAX_SPEED = 200   // de 255
    private var lastLog = 0L

    fun isJoystick(event: MotionEvent) =
        event.source and InputDevice.SOURCE_JOYSTICK == InputDevice.SOURCE_JOYSTICK

    fun drive(event: MotionEvent, car: CarLink) {
        val leftY = event.getAxisValue(MotionEvent.AXIS_Y)
        // Según cómo reconozca Android el mando, el stick derecho es RZ o RY
        val device = event.device
        val rightAxis = if (device?.getMotionRange(MotionEvent.AXIS_RZ) != null)
            MotionEvent.AXIS_RZ else MotionEvent.AXIS_RY
        val rightY = event.getAxisValue(rightAxis)
        car.drive(speed(leftY),speed(rightY))
        log(event)
    }

    // Arriba en el stick es negativo: se invierte
    private fun speed(v: Float): Int {
        if (abs(v) < DEAD_ZONE) return 0
        val amount = (abs(v) - DEAD_ZONE) / (1f - DEAD_ZONE)
        val s = (amount.coerceAtMost(1f) * MAX_SPEED).toInt()
        return if (v < 0) s else -s
    }

    private fun log(e: MotionEvent) {
        val now = System.currentTimeMillis()
        if (now - lastLog < 500) return
        lastLog = now
        Log.i("CatFace", "ejes X=%.2f Y=%.2f Z=%.2f RX=%.2f RY=%.2f RZ=%.2f".format(
            e.getAxisValue(MotionEvent.AXIS_X), e.getAxisValue(MotionEvent.AXIS_Y),
            e.getAxisValue(MotionEvent.AXIS_Z), e.getAxisValue(MotionEvent.AXIS_RX),
            e.getAxisValue(MotionEvent.AXIS_RY), e.getAxisValue(MotionEvent.AXIS_RZ)))
    }
}
