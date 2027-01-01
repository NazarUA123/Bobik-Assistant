package com.example.catface

import android.util.Log
import java.net.DatagramPacket
import java.net.DatagramSocket
import java.net.InetAddress
import java.net.NetworkInterface

/** Envía 20 veces por segundo "izq,der" (-255..255) a la ESP32 por UDP. */
class CarLink {
    @Volatile private var wheels = Pair(0,0)
    val left get() = wheels.first
    val right get() = wheels.second
    private var needsNeutral = true
    @Synchronized fun drive(l:Int,r:Int) {
        if (!running) return
        if (l==0 && r==0) needsNeutral=false
        if (!needsNeutral) wheels=Pair(l,r)
    }
    @Volatile private var running = false
    @Volatile private var address = BuildConfig.CAR_IP
    fun setAddress(ip: String) {
        if (ip == address || !android.util.Patterns.IP_ADDRESS.matcher(ip).matches() || ':' in ip) return
        halt()
        address = ip
    }
    @Volatile private var thread: Thread? = null

    fun start() {
        if (running) return
        halt()
        running = true
        thread = Thread {
            try {
                DatagramSocket().use { socket ->
                var destination = address
                var car = InetAddress.getByName(destination)
                var fallback = false
                var cycles = 0
                fun send(l: Int, r: Int) {
                    val data = "$l,$r".toByteArray()
                    try {
                        socket.send(DatagramPacket(data, data.size, car, 4210))
                    } catch (e: Exception) {
                        halt()
                    }
                }
                try {
                while (running && thread===Thread.currentThread()) {
                    if (cycles++ % 40 == 0) {
                        fallback = runCatching {
                            NetworkInterface.getNetworkInterfaces().toList().any { nic ->
                                nic.name.startsWith("wlan") && nic.inetAddresses.toList().any {
                                    it.hostAddress?.startsWith("192.168.4.") == true
                                }
                            }
                        }.getOrElse { halt(); false }
                    }
                    val next = if (fallback) "192.168.4.1" else address
                    if (next != destination) {
                        send(0, 0)
                        halt()
                        destination = next
                        car = InetAddress.getByName(next)
                    }
                    val speeds=wheels
                    send(speeds.first,speeds.second)
                    Thread.sleep(50)
                }
                } finally {
                    send(0, 0)
                }
                }
            } catch (e: Exception) {
                halt()
                Log.w("CatFace", "enlace con el coche", e)
            }
        }
        thread?.start()
    }

    fun stop() {
        halt()
        running = false
        try { thread?.join(500) } catch (e: InterruptedException) { }
        thread = null
    }

    @Synchronized fun halt() {
        needsNeutral=true
        wheels=Pair(0,0)
    }
}
