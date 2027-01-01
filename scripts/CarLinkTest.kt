package com.example.catface

import android.view.InputDevice
import android.view.MotionEvent

object BuildConfig {
    const val CAR_IP = "192.0.2.1"
}

// Simula exclusivamente el estado activo. Nunca llamar a start(): abriría UDP.
private fun CarLink.activateOffline() {
    CarLink::class.java.getDeclaredField("running").apply {
        isAccessible = true
        setBoolean(this@activateOffline, true)
    }
}

fun main() {
    val car = CarLink()
    val rz = InputDevice(MotionEvent.AXIS_RZ)
    val ry = InputDevice(MotionEvent.AXIS_RY)
    fun sticks(left: Float, right: Float, device: InputDevice? = rz) {
        // Valores opuestos para detectar si se lee el eje derecho equivocado.
        val event = if (device === rz) MotionEvent(left, -right, right, device)
                    else MotionEvent(left, right, -right, device)
        check(Gamepad.isJoystick(event))
        Gamepad.drive(event, car)
    }
    fun expect(step: String, left: Int = 0, right: Int = 0) {
        check(car.left == left && car.right == right) {
            "$step: se esperaba $left,$right; recibido ${car.left},${car.right}"
        }
    }

    sticks(0f, 0f)
    sticks(-1f, -1f)
    expect("enlace inactivo")
    car.activateOffline()
    sticks(-1f, -1f)
    expect("el neutro anterior al arranque no cuenta")
    sticks(0f, -1f)
    expect("solo izquierda en neutro")
    sticks(-1f, 0f)
    expect("solo derecha en neutro")
    sticks(-1f, -1f)
    expect("el neutro debe ser simultaneo")
    sticks(0.14f, -0.14f)
    expect("zona muerta")
    sticks(-1f, 1f)
    expect("rearme y eje RZ", 200, -200)
    sticks(1.5f, -2f, ry)
    expect("saturacion y eje RY", -200, 200)
    sticks(-0.6f, 0.6f, null)
    expect("velocidad intermedia sin dispositivo", 105, -105)

    car.halt()
    expect("parada inmediata")
    sticks(1f, 1f)
    expect("mando mantenido tras parada")
    sticks(0f, 0f)
    sticks(0f, -1f)
    expect("rearme tras parada", 0, 200)
    car.setAddress("192.0.2.2")
    expect("parada al cambiar destino")
    sticks(-1f, 1f)
    expect("nuevo destino requiere neutro")
    sticks(0f, 0f)
    sticks(-1f, -1f)
    expect("rearme tras cambiar destino", 200, 200)

    car.stop()
    expect("cierre")
    sticks(0f, 0f)
    sticks(-1f, -1f)
    expect("cierre ignora ordenes")
    car.activateOffline()
    sticks(-1f, -1f)
    expect("reactivacion requiere nuevo neutro")
    sticks(0f, 0f)
    sticks(1f, 1f)
    expect("rearme tras reactivacion", -200, -200)
    car.stop()
    println("OK CarLink + Gamepad: parada, rearme, cambio de destino, ejes y limites")
}
