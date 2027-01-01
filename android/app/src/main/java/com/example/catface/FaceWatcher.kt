@file:Suppress("DEPRECATION")

package com.example.catface

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Matrix
import android.graphics.Paint
import android.graphics.PointF
import android.graphics.SurfaceTexture
import android.hardware.Camera
import android.media.FaceDetector
import android.os.Handler
import android.os.HandlerThread
import android.os.Looper
import android.util.Log
import java.util.Random

/**
 * Busca caras con la cámara frontal (todo en el móvil, sin guardar ni enviar nada)
 * y avisa de hacia dónde mirar. Con varias caras va cambiando entre ellas al azar.
 * onLook(x, y): -1..1 en pantalla; onLost(): ya no hay caras.
 */
class FaceWatcher(
    private val onLook: (x: Float, y: Float) -> Unit,
    private val onLost: () -> Unit
) {
    private val ui = Handler(Looper.getMainLooper())
    private val random = Random()
    @Volatile private var worker: Handler? = null
    @Volatile private var session = 0L

    // Solo se usan desde el hilo de la cámara
    private var camera: Camera? = null
    private var texture: SurfaceTexture? = null
    private var target: PointF? = null
    private var nextSwitch = 0L
    private var lastSeen = 0L
    @Volatile private var running = false

    /** displayDegrees: giro actual de la pantalla (0, 90, 180 o 270). */
    fun start(displayDegrees: Int) {
        if (running) return
        running = true
        val id = ++session
        // El cierre pendiente y la siguiente apertura se ejecutan en la misma cola.
        val w = worker ?: Handler(HandlerThread("caras").apply { start() }.looper)
        worker = w
        w.post { if (running && session == id) open(displayDegrees,id) }
    }

    fun stop() {
        if (!running) return
        running = false
        val id = ++session
        val w = worker ?: return
        w.post {
            close()
            ui.post {
                if (!running && session == id && worker === w) {
                    worker = null
                    w.looper.quit()
                }
            }
        }
    }

    private fun open(displayDegrees: Int, sessionId: Long) {
        try {
            val info = Camera.CameraInfo()
            var id = 0
            for (i in 0 until Camera.getNumberOfCameras()) {
                Camera.getCameraInfo(i, info)
                if (info.facing == Camera.CameraInfo.CAMERA_FACING_FRONT) {
                    id = i
                    break
                }
            }
            Camera.getCameraInfo(id, info)
            val front = info.facing == Camera.CameraInfo.CAMERA_FACING_FRONT
            // Giro que hay que aplicar a la imagen para que quede derecha
            val rotation = if (front) (info.orientation + displayDegrees) % 360
                else (info.orientation - displayDegrees + 360) % 360

            val cam = Camera.open(id)
            camera = cam
            val params = cam.parameters
            val size = params.supportedPreviewSizes
                .filter { it.width >= 320 && it.height >= 240 && it.width % 2 == 0 && it.height % 2 == 0 }
                .minBy { it.width * it.height } ?: params.previewSize
            params.setPreviewSize(size.width, size.height)
            cam.parameters = params

            val tex = SurfaceTexture(10)
            texture = tex
            cam.setPreviewTexture(tex)

            val detector = Detector(size.width, size.height, rotation)
            val bytes = size.width * size.height * 3 / 2
            cam.addCallbackBuffer(ByteArray(bytes))
            cam.setPreviewCallbackWithBuffer { data, c ->
                if (running && session == sessionId && c === camera && data != null) {
                    look(detector.find(data),sessionId)
                    // Unas 4 veces por segundo, para no saturar el móvil
                    worker?.postDelayed({ if (running && c===camera) runCatching { c.addCallbackBuffer(data) } }, 250)
                }
            }
            cam.startPreview()
            Log.i(TAG, "camara $id ${size.width}x${size.height} giro $rotation")
        } catch (e: Exception) {
            // Sin cámara (ocupada por otra app o sin permiso): el gato sigue sin ver
            Log.w(TAG, "no se pudo abrir la camara", e)
            close()
        }
    }

    private fun close() {
        camera?.let {
            runCatching { it.setPreviewCallbackWithBuffer(null) }
            runCatching { it.stopPreview() }
            runCatching { it.release() }
        }
        camera = null
        texture?.release()
        texture = null
        target = null
    }

    /** faces: centros en la imagen derecha, de 0 a 1. */
    private fun look(faces: List<PointF>, sessionId: Long) {
        val now = System.currentTimeMillis()
        if (faces.isEmpty()) {
            if (target != null && now - lastSeen > 1500) {
                target = null
                ui.post { if (running && session == sessionId) onLost() }
            }
            return
        }
        lastSeen = now
        val old = target
        // La cara que ya estaba mirando es la más cercana a la anterior
        var chosen = if (old == null) faces[random.nextInt(faces.size)]
            else faces.minBy { distance(it, old) }
        if (old == null || now >= nextSwitch) {
            val others = faces.filter { it !== chosen }
            if (old != null && others.isNotEmpty()) chosen = others[random.nextInt(others.size)]
            nextSwitch = now + 2000 + random.nextInt(2500)
        }
        target = chosen
        // La cámara ve al revés que quien mira la pantalla: se invierte la x
        val x = 1f - 2f * chosen.x
        val y = 2f * chosen.y - 1f
        ui.post { if (running && session == sessionId) onLook(x, y) }
    }

    private fun distance(a: PointF, b: PointF) = (a.x - b.x) * (a.x - b.x) + (a.y - b.y) * (a.y - b.y)

    /** android.media.FaceDetector sobre el brillo (plano Y) de cada imagen. */
    private class Detector(private val w: Int, private val h: Int, rotation: Int) {
        private val outW = (if (rotation % 180 == 0) w else h) and 1.inv()
        private val outH = if (rotation % 180 == 0) h else w
        private val pixels = IntArray(w * h)
        private val source = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888)
        private val upright = Bitmap.createBitmap(outW, outH, Bitmap.Config.RGB_565)
        private val canvas = Canvas(upright)
        private val paint = Paint()
        private val matrix = Matrix().apply {
            postTranslate(-w / 2f, -h / 2f)
            postRotate(rotation.toFloat())
            postTranslate(outW / 2f, outH / 2f)
        }
        private val detector = FaceDetector(outW, outH, MAX_FACES)
        private val found = arrayOfNulls<FaceDetector.Face>(MAX_FACES)

        fun find(nv21: ByteArray): List<PointF> {
            for (i in pixels.indices) {
                val g = nv21[i].toInt() and 0xff
                pixels[i] = -0x1000000 or (g shl 16) or (g shl 8) or g
            }
            source.setPixels(pixels, 0, w, 0, 0, w, h)
            canvas.drawBitmap(source, matrix, paint)
            val n = detector.findFaces(upright, found)
            val result = ArrayList<PointF>()
            val mid = PointF()
            for (i in 0 until n) {
                val face = found[i] ?: continue
                if (face.confidence() < 0.4f) continue
                face.getMidPoint(mid)
                result.add(PointF(mid.x / outW, mid.y / outH))
            }
            return result
        }
    }

    private companion object {
        const val TAG = "CatFace"
        const val MAX_FACES = 4
    }
}
