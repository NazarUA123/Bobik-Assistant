package com.example.catface

import android.util.Log
import java.net.DatagramPacket
import java.net.DatagramSocket
import java.net.InetAddress

/** Envía 20 veces por segundo "izq,der" (-255..255) a la ESP32 por UDP. */
class CarLink {
    @Volatile var left = 0
    @Volatile var right = 0
    @Volatile private var running = false
    private var thread: Thread? = null

    fun start() {
        if (running) return
        running = true
        thread = Thread {
            try {
                val socket = DatagramSocket()
                val car = InetAddress.getByName("192.168.4.1")
                fun send(l: Int, r: Int) {
                    val data = "$l,$r".toByteArray()
                    try {
                        socket.send(DatagramPacket(data, data.size, car, 4210))
                    } catch (e: Exception) {
                        // Sin WiFi del coche: se reintenta en el siguiente ciclo
                    }
                }
                while (running) {
                    send(left, right)
                    Thread.sleep(50)
                }
                send(0, 0)
                socket.close()
            } catch (e: Exception) {
                Log.w("CatFace", "enlace con el coche", e)
            }
        }.also { it.start() }
    }

    fun stop() {
        halt()
        running = false
        try { thread?.join(500) } catch (e: InterruptedException) { }
        thread = null
    }

    fun halt() {
        left = 0
        right = 0
    }
}
